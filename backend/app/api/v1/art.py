from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.art import ArtConfigInput, ArtDraftResponse
from app.services.art_service import build_art_draft, generate_art_mirror_pdf

router = APIRouter(prefix="/projects", tags=["Gerador Automático de ART/TRT"])


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = (
        db.execute(
            select(Project).options(selectinload(Project.attachments)).where(Project.id == project_id)
        )
        .scalar_one_or_none()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return project


def _get_profile(project: Project, db: Session) -> TechnicalProfile | None:
    if project.technical_profile_id:
        profile = db.execute(
            select(TechnicalProfile).where(TechnicalProfile.id == project.technical_profile_id)
        ).scalar_one_or_none()
        if profile is not None:
            return profile
    return db.execute(select(TechnicalProfile).limit(1)).scalar_one_or_none()


@router.get("/{project_id}/art", response_model=ArtDraftResponse)
def get_project_art_draft(project_id: str, db: Session = Depends(get_db)) -> ArtDraftResponse:
    """Retorna o rascunho de ART/TRT autopreenchido com dados do Perfil Técnico e do Projeto."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    return build_art_draft(project=project, profile=profile)


@router.post("/{project_id}/art/preview", response_model=ArtDraftResponse)
def preview_project_art_draft(
    project_id: str,
    payload: ArtConfigInput,
    db: Session = Depends(get_db),
) -> ArtDraftResponse:
    """Atualiza em tempo real o rascunho e os dados estruturados da ART/TRT sem alterar o banco."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    return build_art_draft(project=project, profile=profile, config_override=payload)


@router.put("/{project_id}/art/config", response_model=ArtDraftResponse)
def save_project_art_config(
    project_id: str,
    payload: ArtConfigInput,
    db: Session = Depends(get_db),
) -> ArtDraftResponse:
    """Persiste a configuração da ART/TRT no projeto e devolve o espelho atualizado."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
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
        "latitude": draft.client_site.latitude,
        "longitude": draft.client_site.longitude,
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
) -> Response:
    """Gera o PDF A4 oficial de Espelho / Rascunho de ART ou TRT pronto para assinatura."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    draft = build_art_draft(project=project, profile=profile, config_override=payload)
    pdf_bytes = generate_art_mirror_pdf(draft=draft, profile=profile)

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
