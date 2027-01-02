from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.services.utility_availability import paused_keys, require_available
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import SheetFormat, UnifilarPreviewResponse, UnifilarRequest
from app.schemas.concessionarias import (
    ConcessionariaDetailResponse,
    ConcessionariasListResponse,
    DiagramLibraryResponse,
    ExigenciasCatalogResponse,
    ProjectDeliveryChecklistResponse,
    ProjectDeliveryChecklistUpdate,
)
from app.services.quota_service import metered_operation
from app.services.cad_reference import reference_project
from app.services.utility_modules import (
    list_requirements_catalog,
    module_for,
    requirements_guide_for,
)
from app.services.utility_modules.manifest import (
    GuiaExigenciasConcessionaria,
    default_email_channel_status,
)
from app.services.cad_service import generate_unifilar_bundle
from app.services.concessionarias_rules import (
    NORM_BOOKS,
    requires_utility_review,
    get_norm_book,
    get_concessionaria_rule,
    list_concessionarias,
    list_diagram_library,
    to_detail_response,
)
from app.services.normas_seed import utility_key_to_slug
from engine.unifilar import select_layout
from app.services.delivery_checklist_service import (
    build_project_delivery_checklist,
    update_project_delivery_checklist,
)

router = APIRouter(tags=["Concessionárias Brasil, Biblioteca de Diagramas & Entregas"])


def _get_tenant_profile(project: Project | None, db: Session, integrador_id: str) -> TechnicalProfile | None:
    if project is not None and project.technical_profile_id:
        profile = db.execute(
            select(TechnicalProfile).where(
                TechnicalProfile.id == project.technical_profile_id,
                TechnicalProfile.integrador_id == integrador_id,
            )
        ).scalar_one_or_none()
        if profile is not None:
            return profile
    return db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()


def _build_library_reference_project(utility_key: str) -> Project:
    """Instancia um projeto de referência em memória (não persistido) para prévia/download de modelos CAD da Biblioteca."""
    rule = get_concessionaria_rule(utility_key, preserve_legacy_key=False)
    # A referência da Biblioteca deve passar nas mesmas verificações de MPPT das provas.
    slug = utility_key_to_slug(rule.utility_key)
    for phase in ("Bifásico", "Monofásico"):
        if select_layout(slug, "complete", rule.default_sheet, phase).render:
            return reference_project(rule.utility_key, phase, 8, 555, 500)
    return reference_project(rule.utility_key, "Bifásico", 10, 585, 650)


@router.get("/concessionarias", response_model=ConcessionariasListResponse)
def get_all_concessionarias(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, description="Pesquisa por nome, sigla, grupo, estado (UF) ou norma técnica"),
    uf: str | None = Query(default=None, description="Filtro por UF (ex: SP, MG, RS, BA)"),
    group: str | None = Query(default=None, description="Filtro por grupo econômico"),
) -> ConcessionariasListResponse:
    """Lista e pesquisa todas as concessionárias e principais permissionárias de energia do Brasil (27 UFs)."""
    result = list_concessionarias(q=q, uf=uf, group=group)
    paused = paused_keys(db)
    for item in result.items:
        item.enabled = item.utility_key not in paused
    return result


@router.get("/concessionarias/diagram-library/all", response_model=DiagramLibraryResponse)
def get_diagram_models_library(
    db: Session = Depends(get_db),
    utility: str | None = Query(default=None, description="Filtrar modelos por concessionária"),
    diagram_type: str | None = Query(default=None, description="simplified | complete | multifilar"),
    q: str | None = Query(default=None, description="Pesquisa livre na biblioteca de modelos"),
) -> DiagramLibraryResponse:
    """Retorna a biblioteca de modelos de Diagramas Unifilares e Multifilares (Modelo Universal ABNT + 66 Concessionárias)."""
    require_available(db, utility)
    return list_diagram_library(utility=utility, diagram_type=diagram_type, q=q, paused=paused_keys(db))


@router.get("/concessionarias/diagram-library/modelo-norma")
def get_library_norm_pdf(
    utility: str,
    db: Session = Depends(get_db),
    download: bool = False,
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> FileResponse:
    """Caderno global de recortes. Nenhum caminho de arquivo vem da requisição."""
    require_available(db, utility)
    book = get_norm_book(utility)
    if not book:
        raise HTTPException(404, "Modelo Norma indisponível para esta concessionária.")
    return FileResponse(
        NORM_BOOKS / book.filename,
        media_type="application/pdf",
        filename=book.filename,
        content_disposition_type="attachment" if download else "inline",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/concessionarias/diagram-library/preview", response_model=UnifilarPreviewResponse)
def preview_diagram_library_template(
    utility: str = Query(default="UNIVERSAL_ABNT", description="Chave da concessionária ou UNIVERSAL_ABNT"),
    mode: Literal["simplified", "complete", "multifilar"] = Query(default="complete"),
    sheet_format: SheetFormat | None = Query(default=None),
    include_string_box: bool = Query(default=True),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> UnifilarPreviewResponse:
    """Gera a prévia da Biblioteca (PNG queimado sem direito pago ou concessão DXF)."""
    from app.models.integrador import Integrador
    from app.services.entitlement_service import (
        render_burned_watermark_preview_data_uri,
        should_watermark_library_preview,
    )

    require_available(db, utility)
    if utility != "UNIVERSAL_ABNT" and requires_utility_review(utility):
        raise HTTPException(404, "Distribuidora ausente ou desativada.")
    ref_project = _build_library_reference_project(utility)
    profile = _get_tenant_profile(None, db, ctx.integrador_id)
    req = UnifilarRequest(
        mode=mode,
        sheet_format=sheet_format or get_concessionaria_rule(utility).default_sheet,
        utility_override=utility,
        include_string_box=include_string_box,
    )
    with metered_operation(db, ctx, "cad"):
        _, preview = generate_unifilar_bundle(project=ref_project, profile=profile, req=req)
    db.commit()
    integrador = db.get(Integrador, ctx.integrador_id)
    if integrador is None or should_watermark_library_preview(db, integrador=integrador):
        preview.svg_preview = render_burned_watermark_preview_data_uri(preview.svg_preview)
        preview.preview_watermark_applied = True
    return preview


@router.get("/concessionarias/diagram-library/dxf")
def download_diagram_library_template_dxf(
    utility: str = Query(default="UNIVERSAL_ABNT", description="Chave da concessionária ou UNIVERSAL_ABNT"),
    mode: Literal["simplified", "complete", "multifilar"] = Query(default="complete"),
    sheet_format: SheetFormat | None = Query(default=None),
    include_string_box: bool = Query(default=True),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Baixa o arquivo .DXF editável da Biblioteca (exige projeto pago ou concessão DXF)."""
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        preflight_library_dxf_entitlement,
        record_library_dxf_extraction,
    )

    require_available(db, utility)
    if utility != "UNIVERSAL_ABNT" and requires_utility_review(utility):
        raise HTTPException(404, "Distribuidora ausente ou desativada.")
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    cnpj_hash, _ = preflight_library_dxf_entitlement(db, integrador=integrador, usuario=usuario)
    ref_project = _build_library_reference_project(utility)
    profile = _get_tenant_profile(None, db, ctx.integrador_id)
    req = UnifilarRequest(
        mode=mode,
        sheet_format=sheet_format or get_concessionaria_rule(utility).default_sheet,
        utility_override=utility,
        include_string_box=include_string_box,
    )
    with metered_operation(db, ctx, "cad"):
        dxf_bytes, preview = generate_unifilar_bundle(project=ref_project, profile=profile, req=req)
    db.commit()
    record_library_dxf_extraction(
        db,
        integrador=integrador,
        usuario=usuario,
        cnpj_hash=cnpj_hash,
        artifact_key=f"{utility}:{mode}",
        payload_bytes=dxf_bytes,
    )
    return Response(
        content=dxf_bytes,
        media_type="application/dxf",
        headers={
            "Content-Disposition": f'attachment; filename="{preview.dxf_filename}"',
            "Cache-Control": "private, no-store",
            "X-Cad-Filename": preview.dxf_filename,
            "X-Cad-Evidence": preview.tipo_evidencia,
            "X-Cad-Utility-Slug": preview.concessionaria_slug,
        },
    )


@router.get("/concessionarias/exigencias/catalog", response_model=ExigenciasCatalogResponse)
def get_requirements_catalog(
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ExigenciasCatalogResponse:
    """Lista apenas distribuidoras cujo guia 'O que a concessionária exige' foi validado em norma oficial."""
    _ = ctx
    response.headers["Cache-Control"] = "private, no-store"
    email = default_email_channel_status()
    return ExigenciasCatalogResponse(
        itens=list_requirements_catalog(paused=paused_keys(db)),
        envio_email_disponivel=email.disponivel,
        envio_email_status=email.status,
        envio_email_motivo=email.motivo,
    )


@router.get("/concessionarias/exigencias", response_model=GuiaExigenciasConcessionaria)
def get_utility_requirements_guide(
    response: Response,
    utility: str = Query(..., min_length=1, max_length=120, description="Chave ou sigla da distribuidora"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuiaExigenciasConcessionaria:
    """Retorna o guia de exigências de campo exclusivo do módulo da distribuidora (sem vazamento entre módulos)."""
    _ = ctx
    response.headers["Cache-Control"] = "private, no-store"
    require_available(db, utility)
    if requires_utility_review(utility):
        raise HTTPException(
            404,
            "Distribuidora ausente ou desativada.",
            headers={"Cache-Control": "private, no-store"},
        )
    rule = get_concessionaria_rule(utility, preserve_legacy_key=False)
    require_available(db, rule.utility_key)
    guide = requirements_guide_for(rule.utility_key, fallback_rule=rule)
    if guide is None:
        raise HTTPException(
            404,
            "Guia de exigências indisponível para esta distribuidora.",
            headers={"Cache-Control": "private, no-store"},
        )
    return guide


@router.get("/concessionarias/{utility_key}/manifesto")
def module_manifest(utility_key: str, db: Session = Depends(get_db)):
    from app.services.utility_modules import manifest_for
    require_available(db, utility_key)
    name = get_concessionaria_rule(utility_key, preserve_legacy_key=False).utility_key
    module = module_for(name)
    if not module:
        raise HTTPException(404, "Módulo normativo indisponível.")
    manifest = manifest_for(name)
    if hasattr(module, "manifest_for_code"):
        code = module.CODES[name]
        return {
            "id": manifest.identidade.id, "siglas": manifest.identidade.distribuidoras,
            "normas": [n.codigo + " " + n.revisao for n in manifest.identidade.normas],
            "fontes": manifest.identidade.fontes,
            "entregaveis": module.DELIVERABLES if manifest.documentos else {"estudo": manifest.identidade.promessa_honesta},
            "tabelas": {code: module.TABLES[code]}, "manifesto": manifest.model_dump(),
        }
    return {
        **getattr(module, "MANIFEST", {}),
        "entregaveis": getattr(module, "DELIVERABLES", ()),
        "tabelas": getattr(module, "TABLES", ()),
        "manifesto": manifest.model_dump(),
    }


@router.get("/concessionarias/{utility_key}", response_model=ConcessionariaDetailResponse)
def get_concessionaria_detail(utility_key: str, db: Session = Depends(get_db)) -> ConcessionariaDetailResponse:
    """Retorna norma técnica, modelos de diagramas e lista completa de exigências de entrega da concessionária."""
    require_available(db, utility_key)
    if requires_utility_review(utility_key):
        raise HTTPException(404, "Distribuidora ausente ou desativada.")
    rule = get_concessionaria_rule(utility_key, preserve_legacy_key=False)
    return to_detail_response(rule)


@router.get("/projects/{project_id}/delivery-checklist", response_model=ProjectDeliveryChecklistResponse)
def get_project_delivery_checklist(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProjectDeliveryChecklistResponse:
    """Retorna o checklist lateral de entregas obrigatório/condicional para a concessionária do projeto."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return build_project_delivery_checklist(db=db, project=project, profile=profile)


@router.put("/projects/{project_id}/delivery-checklist", response_model=ProjectDeliveryChecklistResponse)
def save_project_delivery_checklist(
    project_id: str,
    payload: ProjectDeliveryChecklistUpdate,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProjectDeliveryChecklistResponse:
    """Marca/desmarca itens manuais e registra protocolo no checklist lateral de entregas da concessionária."""
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        set_version_headers,
    )

    cc = extract_concurrency_context(request)
    requested_fields = sorted(
        f"delivery_{k}" for k in payload.model_fields_set
    ) or ["delivery_checklist_manual"]
    payload_sha = compute_payload_sha256(
        "documentos_concessionaria",
        payload.model_dump(exclude_unset=True, mode="json"),
    )

    def _read_delivery_fields(proj: Project, fields: list[str]) -> dict:
        cfg = proj.homologation_config or {}
        mapping = {
            "delivery_manual_checked_codes": cfg.get("delivery_checklist_manual") or [],
            "delivery_toggle_code": cfg.get("delivery_checklist_manual") or [],
            "delivery_checked": cfg.get("delivery_checklist_manual") or [],
            "delivery_protocol_number": cfg.get("delivery_protocol_number") or "",
        }
        return {f: mapping[f] for f in fields if f in mapping}

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section="documentos_concessionaria",
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_delivery_fields,
    )
    if replay is not None:
        set_version_headers(response, project, replayed=True)
        return build_project_delivery_checklist(db=db, project=project, profile=profile)

    result = update_project_delivery_checklist(
        db=db, project=project, profile=profile, payload=payload, commit=False
    )
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section="documentos_concessionaria",
        changed_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_delivery_fields,
    )
    db.commit()
    db.refresh(project)
    set_version_headers(response, project)
    return result
