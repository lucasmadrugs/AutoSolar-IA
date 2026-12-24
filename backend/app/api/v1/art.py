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
from app.services.utility_modules.protocol import require_utility
from app.models.technical_profile import TechnicalProfile
from app.schemas.art import ArtConfigInput, ArtDraftResponse
from app.services.art_service import build_art_draft, generate_art_mirror_pdf
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/projects", tags=["Gerador Automático de ART/TRT"])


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


@router.get("/{project_id}/art", response_model=ArtDraftResponse)
def get_project_art_draft(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ArtDraftResponse:
    """Retorna o rascunho de ART/TRT autopreenchido com dados do Perfil Técnico e do Projeto."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return build_art_draft(project=project, profile=profile)


@router.post("/{project_id}/art/preview", response_model=ArtDraftResponse)
def preview_project_art_draft(
    project_id: str,
    payload: ArtConfigInput,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ArtDraftResponse:
    """Atualiza em tempo real o rascunho e os dados estruturados da ART/TRT sem alterar o banco."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return build_art_draft(project=project, profile=profile, config_override=payload)


@router.put("/{project_id}/art/config", response_model=ArtDraftResponse)
def save_project_art_config(
    project_id: str,
    payload: ArtConfigInput,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ArtDraftResponse:
    """Persiste a configuração da ART/TRT no projeto e devolve o espelho atualizado."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    draft = build_art_draft(project=project, profile=profile, config_override=payload)

    project.art_config = {
        "document_type": draft.document_type,
        "council_name": draft.council_name,
        "protocol_number": draft.protocol_number,
        "service_preset": draft.quantification.service_preset,
        "voltage_level": draft.quantification.voltage_level,
        "contract_value_brl": draft.contract_value_brl,
        "start_date": draft.start_date,
        "expected_end_date": draft.expected_end_date,
        **({"latitude": draft.client_site.latitude, "longitude": draft.client_site.longitude}
           if draft.client_site.coordinates_source == "manual" else {}),
        "signature_mode": draft.signature_mode,
        "technical_observations": draft.technical_observations,
    }
    db.commit()
    db.refresh(project)
    return draft


@router.post("/{project_id}/art/pdf")
def generate_project_art_pdf(
    project_id: str,
    payload: ArtConfigInput | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Gera o PDF A4 oficial de Espelho / Rascunho de ART ou TRT pronto para assinatura."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    require_utility(project)
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="pdf"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    started = time.monotonic()
    with guarded_operation("pdf", tenant=ctx.integrador_id):
        draft = build_art_draft(project=project, profile=profile, config_override=payload)
        pdf_bytes = generate_art_mirror_pdf(draft=draft, profile=profile)

    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="pdf",
        bytes_processed=len(pdf_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_ART_PDF",
        entidade="art",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"document_type": draft.document_type, "signature_mode": draft.signature_mode},
    )

    safe_code = project.code.replace("/", "-")
    filename = f"Espelho_{draft.document_type}_{safe_code}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Art-Filename": filename,
        },
    )
