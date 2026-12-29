"""Edição transacional do diagrama. Pré-visualizar nunca altera o projeto."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.cad import _get_tenant_profile
from app.core.auth import CurrentIntegradorContext, get_current_integrador, get_owned_project_or_403
from app.core.database import get_db
from app.models.diagram_revision import DiagramRevision
from app.schemas.cad import UnifilarRequest
from app.schemas.diagram_editor import EditorManifest, EditorRequest, ZoneEdit
from app.services.quota_service import metered_operation
from app.services.audit_service import record_audit_log
from app.services.cad_service import generate_unifilar_bundle
from app.services.project_concurrency import (
    check_concurrency_or_replay,
    compute_payload_sha256,
    extract_concurrency_context,
    finalize_project_mutation,
    set_version_headers,
)
from engine.unifilar.editor_manifest import InvalidEdit, RevisionConflict, ZoneRegistry

router = APIRouter(prefix="/projetos/{projeto_id}/diagrama/editor", tags=["Prancheta CAD"])
Database = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


def _render(projeto_id, options, db, ctx, *, save=False, request: Request | None = None, response: Response | None = None) -> EditorManifest:
    project = get_owned_project_or_403(db, projeto_id, ctx, lock=save)
    if project.anonimizado_lgpd:
        raise HTTPException(403, "O projeto anonimizado não permite edições.")
    cc = None
    requested_fields: list[str] = []
    payload_sha = ""
    if save and request is not None:
        cc = extract_concurrency_context(request)
        overrides_keys = sorted((options.overrides_ativos or {}).keys()) if isinstance(options, EditorRequest) else []
        requested_fields = [f"diagrama.{k}" for k in overrides_keys] or ["diagrama.overrides_ativos"]
        payload_sha = compute_payload_sha256(
            "diagramas",
            options.model_dump(mode="json") if isinstance(options, EditorRequest) else {},
        )
        replay = check_concurrency_or_replay(
            db,
            project,
            ctx,
            cc=cc,
            section="diagramas",
            requested_fields=requested_fields,
            payload_sha256=payload_sha,
        )
        if replay is not None:
            profile_rep = _get_tenant_profile(project, db, ctx.integrador_id)
            reg_rep = ZoneRegistry(options if isinstance(options, EditorRequest) else None, replay=True)
            generate_unifilar_bundle(project, profile_rep, options, editor=reg_rep)
            reg_rep.result.project_versao = int(project.versao)
            from app.models.integrador import Integrador
            from app.services.entitlement_service import (
                PREVIEW_WATERMARK_TEXT,
                render_burned_watermark_preview_data_uri,
                should_watermark_diagram_preview,
            )

            integrador_rep = db.get(Integrador, ctx.integrador_id)
            if reg_rep.result.preview and reg_rep.result.preview.data:
                must_wm, wm_text = (
                    should_watermark_diagram_preview(db, project=project, integrador=integrador_rep)
                    if integrador_rep is not None
                    else (True, PREVIEW_WATERMARK_TEXT)
                )
                if must_wm:
                    reg_rep.result.preview.data = render_burned_watermark_preview_data_uri(
                        reg_rep.result.preview.data, watermark_text=wm_text
                    )
                    reg_rep.result.preview_watermark_applied = True
            if response is not None:
                set_version_headers(response, project, replayed=True)
            return reg_rep.result

    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    registry = ZoneRegistry(options if isinstance(options, EditorRequest) else None)
    try:
        with metered_operation(db, ctx, "cad"):
            generate_unifilar_bundle(project, profile, options, editor=registry)
    except InvalidEdit as exc:
        raise HTTPException(422, str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    result = registry.result
    if save:
        result.revisao += 1
        db.add(DiagramRevision(
            tenant_id=ctx.integrador_id, projeto_id=project.id, variante=result.variante,
            revisao=result.revisao, schema_version=result.schema_version,
            overrides={k: v.model_dump(exclude_defaults=True) for k, v in result.overrides_ativos.items()},
        ))
        if cc is not None:
            finalize_project_mutation(
                db,
                project,
                ctx,
                cc=cc,
                section="diagramas",
                changed_fields=requested_fields,
                payload_sha256=payload_sha,
            )
        record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, ip=ctx.client_ip,
                         acao="EDITAR_DIAGRAMA", entidade="diagrama_cad", entidade_id=project.id,
                         detalhes={"modelo": result.modelo_id, "revisao": result.revisao}, commit=False)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "Revisão em conflito. Reabra o editor para carregar a versão atual.") from exc
    else:
        db.commit()
    from app.models.integrador import Integrador
    from app.services.entitlement_service import (
        PREVIEW_WATERMARK_TEXT,
        render_burned_watermark_preview_data_uri,
        should_watermark_diagram_preview,
    )

    integrador = db.get(Integrador, ctx.integrador_id)
    if result.preview and result.preview.data:
        must_wm, wm_text = (
            should_watermark_diagram_preview(db, project=project, integrador=integrador)
            if integrador is not None
            else (True, PREVIEW_WATERMARK_TEXT)
        )
        if must_wm:
            result.preview.data = render_burned_watermark_preview_data_uri(
                result.preview.data, watermark_text=wm_text
            )
            result.preview_watermark_applied = True
    result.project_versao = int(getattr(project, "versao", 1) or 1)
    if response is not None:
        set_version_headers(response, project)
    return result


@router.get("")
def editor(projeto_id: str, options: Annotated[UnifilarRequest, Query()], request: Request, response: Response,
           db: Database, ctx: Tenant) -> EditorManifest:
    # FastAPI preenche defaults de query. A ausência da folha ativa a escolha do modelo.
    if "sheet_format" not in request.query_params:
        options.model_fields_set.discard("sheet_format")
    return _render(projeto_id, options, db, ctx, response=response)


@router.post("/preview")
def preview(projeto_id: str, payload: EditorRequest, db: Database, ctx: Tenant) -> EditorManifest:
    return _render(projeto_id, payload, db, ctx)


@router.put("")
def save(projeto_id: str, payload: EditorRequest, request: Request, response: Response, db: Database, ctx: Tenant) -> EditorManifest:
    return _render(projeto_id, payload, db, ctx, save=True, request=request, response=response)


@router.get("/revisoes/{revisao}")
def revision(projeto_id: str, revisao: int, variante: str, db: Database, ctx: Tenant) -> dict[str, ZoneEdit]:
    """Recupera somente os ajustes. A restauração passa pelo preview e cria nova revisão."""
    project = get_owned_project_or_403(db, projeto_id, ctx)
    if project.anonimizado_lgpd:
        raise HTTPException(403, "Projeto anonimizado.")
    saved = db.scalar(select(DiagramRevision).where(
        DiagramRevision.tenant_id == ctx.integrador_id, DiagramRevision.projeto_id == project.id,
        DiagramRevision.variante == variante, DiagramRevision.revisao == revisao,
        DiagramRevision.schema_version == 1,
    ))
    if saved is None:
        raise HTTPException(404, "Revisão não encontrada.")
    return saved.overrides
