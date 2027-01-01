from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.services.utility_availability import require_available
from app.services.generation_control import generation_endpoint
from app.models.integrador import Integrador, Usuario
from app.api.v1.artifact_generation import generation_base, get_tenant_profile as _get_tenant_profile, lock_generated_base
from app.schemas.cad import UnifilarRequest
from app.schemas.diagram_editor import InteractivePreview, PreviewMap
from engine.unifilar.editor_manifest import ZoneRegistry
from app.services.audit_service import record_audit_log
from app.services.cad_service import generate_unifilar_bundle
from app.services.entitlement_service import (
    commit_extraction_and_record,
    confirm_header_enabled,
    preflight_extraction_entitlement,
    render_burned_watermark_preview_data_uri,
    should_watermark_diagram_preview,
)
from app.services.utility_modules.protocol import require_export

router = APIRouter(prefix="/projects", tags=["Diagrama Unifilar AutoCAD (DXF)"])


@router.post("/{project_id}/cad/unifilar/preview", response_model=InteractivePreview)
def preview_unifilar_cad(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> InteractivePreview:
    """Gera o diagrama unifilar CAD (ezdxf) e retorna a pré-visualização (PNG queimado sem direito DXF)."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    if payload and payload.utility_override:
        require_available(db, payload.utility_override)
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        registry = ZoneRegistry()
        _, preview = generate_unifilar_bundle(
            project=project, profile=profile, req=payload or UnifilarRequest(), editor=registry,
        )
        model = registry.result
        manifest = PreviewMap.model_validate({
            "projeto_id": model.projeto_id, "concessionaria_slug": model.concessionaria_slug,
            "modelo_id": model.modelo_id, "variante": model.variante, "revisao": model.revisao,
            "canvas": model.canvas, "mode": preview.mode, "zones": model.zones,
        }, from_attributes=True)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="cad",
        bytes_processed=len(preview.svg_preview.encode("utf-8")),
        duration_ms=int((time.monotonic() - started) * 1000),
    )
    preview_data = preview.model_dump()
    integrador = db.get(Integrador, ctx.integrador_id)
    must_wm, wm_text = (
        should_watermark_diagram_preview(db, project=project, integrador=integrador)
        if integrador is not None
        else (True, "PRÉVIA · AUTOSOLAR IA · SEM EXTRAÇÃO")
    )
    if must_wm:
        preview_data["svg_preview"] = render_burned_watermark_preview_data_uri(
            preview_data["svg_preview"], watermark_text=wm_text
        )
        preview_data["preview_watermark_applied"] = True
    return InteractivePreview(**preview_data, manifest=manifest)


@router.post("/{project_id}/cad/unifilar/pdf")
@generation_endpoint
def download_unifilar_pdf(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Gera e devolve a prancha vetorial em PDF (liberada no primeiro projeto grátis)."""
    import base64
    import time
    from weasyprint import HTML
    from app.core.pdf_security import safe_weasyprint_url_fetcher
    from app.core.resource_guards import guarded_operation
    from app.services.guided_flow_service import record_artifact_generation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    req = payload or UnifilarRequest()
    project = get_owned_project_or_403(db, project_id, ctx)
    if payload and payload.utility_override:
        require_available(db, payload.utility_override)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        _, preview = generate_unifilar_bundle(project=project, profile=profile, req=req)
        require_export(preview)
        orient_css = "portrait" if req.orientacao == "retrato" else "landscape"
        svg_b64 = base64.b64encode(preview.svg_preview.encode("utf-8")).decode("ascii")
        html_doc = (
            '<!DOCTYPE html><html><head><meta charset="utf-8"/>'
            f'<style>@page{{size:{preview.sheet_format} {orient_css};margin:3mm;}}'
            'body{margin:0;padding:0;}img{width:100%;height:auto;display:block;}</style></head>'
            f'<body><img src="data:image/svg+xml;base64,{svg_b64}" alt="Diagrama Unifilar"/></body></html>'
        )
        pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf()
    assert pdf_bytes is not None

    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="cad_pdf",
        artifact_key=preview.mode,
        payload_bytes=pdf_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    record_artifact_generation(project, profile, "diagramas", db=db)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="cad",
        bytes_processed=len(pdf_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    db.commit()
    pdf_filename = (
        preview.dxf_filename[:-4] + ".pdf"
        if preview.dxf_filename.lower().endswith(".dxf")
        else preview.dxf_filename + ".pdf"
    )
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_UNIFILAR_PDF",
        entidade="diagrama_cad",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"mode": preview.mode, "utility": preview.utility_company, "filename": pdf_filename},
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_filename}"',
            "Cache-Control": "private, no-store",
            "X-Cad-Filename": pdf_filename,
            "X-Cad-Evidence": preview.tipo_evidencia,
            "X-Cad-Utility-Slug": preview.concessionaria_slug,
            "X-Project-Version": str(project.versao),
        },
    )


@router.post("/{project_id}/cad/unifilar/dxf")
@generation_endpoint
def download_unifilar_dxf(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Gera e devolve o arquivo nativo .dxf editável (exige projeto pago ou concessão DXF)."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    if payload and payload.utility_override:
        require_available(db, payload.utility_override)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=True,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        dxf_bytes, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())

    require_export(preview)
    from app.services.guided_flow_service import record_artifact_generation

    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="cad_dxf",
        artifact_key=preview.mode,
        payload_bytes=dxf_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=True,
    )
    record_artifact_generation(project, profile, "diagramas", db=db)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="cad",
        bytes_processed=len(dxf_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    db.commit()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_UNIFILAR_DXF",
        entidade="diagrama_cad",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"mode": preview.mode, "utility": preview.utility_company, "filename": preview.dxf_filename},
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
            "X-Project-Version": str(project.versao),
        },
    )


@router.post("/{project_id}/cad/unifilar/svg")
@generation_endpoint
def download_unifilar_svg(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Gera e devolve o SVG vetorial editável (exige projeto pago ou concessão DXF)."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    if payload and payload.utility_override:
        require_available(db, payload.utility_override)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=True,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        _, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())
    require_export(preview)
    from app.services.guided_flow_service import record_artifact_generation

    svg_bytes = preview.svg_preview.encode("utf-8")
    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="cad_svg",
        artifact_key=preview.mode,
        payload_bytes=svg_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=True,
    )
    record_artifact_generation(project, profile, "diagramas", db=db)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="cad",
        bytes_processed=len(svg_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    db.commit()
    svg_filename = preview.dxf_filename.replace(".dxf", ".svg")
    return Response(
        content=svg_bytes,
        media_type="image/svg+xml",
        headers={
            "Content-Disposition": f'attachment; filename="{svg_filename}"',
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "X-Cad-Filename": svg_filename,
            "X-Cad-Evidence": preview.tipo_evidencia,
            "X-Cad-Utility-Slug": preview.concessionaria_slug,
            "X-Project-Version": str(project.versao),
        },
    )
