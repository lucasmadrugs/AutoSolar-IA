from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import UnifilarRequest
from app.schemas.diagram_editor import InteractivePreview, PreviewMap
from engine.unifilar.editor_manifest import ZoneRegistry
from app.services.audit_service import record_audit_log
from app.services.cad_service import generate_unifilar_bundle
from app.services.utility_modules.protocol import require_export

router = APIRouter(prefix="/projects", tags=["Diagrama Unifilar AutoCAD (DXF)"])


def _get_tenant_profile(project: Project, db: Session, integrador_id: str) -> TechnicalProfile | None:
    if project.technical_profile_id:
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


@router.post("/{project_id}/cad/unifilar/preview", response_model=InteractivePreview)
def preview_unifilar_cad(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> InteractivePreview:
    """Gera o diagrama unifilar CAD (ezdxf) e retorna a pré-visualização vetorial SVG + metadados."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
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
    return InteractivePreview(**preview.model_dump(), manifest=manifest)


@router.post("/{project_id}/cad/unifilar/dxf")
def download_unifilar_dxf(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Gera e devolve o arquivo nativo .dxf editável (AutoCAD / ZWCAD / LibreCAD)."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        dxf_bytes, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())

    require_export(preview)
    from app.services.guided_flow_service import record_artifact_generation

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
            "X-Cad-Filename": preview.dxf_filename,
            "X-Cad-Evidence": preview.tipo_evidencia,
            "X-Cad-Utility-Slug": preview.concessionaria_slug,
            "X-Project-Version": str(project.versao),
        },
    )


@router.post("/{project_id}/cad/unifilar/svg")
def download_unifilar_svg(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Gera e devolve a renderização vetorial .svg de alta resolução do diagrama unifilar."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=getattr(ctx, "plano", "free_dev"), operation="cad"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    started = time.monotonic()
    with guarded_operation("cad", tenant=ctx.integrador_id):
        _, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())
    require_export(preview)
    from app.services.guided_flow_service import record_artifact_generation

    record_artifact_generation(project, profile, "diagramas", db=db)
    svg_bytes = preview.svg_preview.encode("utf-8")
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
