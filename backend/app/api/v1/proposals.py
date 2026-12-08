from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse, ProposalConfigInput
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.pdf_service import generate_commercial_proposal_pdf

router = APIRouter(prefix="/projects", tags=["Proposta Comercial & PDF"])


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


@router.get("/{project_id}/proposal", response_model=ProposalAnalysisResponse)
def get_project_proposal(project_id: str, db: Session = Depends(get_db)) -> ProposalAnalysisResponse:
    """Retorna a análise financeira completa (Lei 14.300, TIR, VPL, Payback e Fluxo 25 anos) do projeto."""
    project = _get_project_or_404(project_id, db)
    return build_commercial_proposal_analysis(project)


@router.post("/{project_id}/proposal/preview", response_model=ProposalAnalysisResponse)
def preview_project_proposal(
    project_id: str,
    payload: ProposalConfigInput,
    db: Session = Depends(get_db),
) -> ProposalAnalysisResponse:
    """Simula em tempo real alterações de margem, preço final, CIP, inflação ou desconto sem alterar o banco."""
    project = _get_project_or_404(project_id, db)
    return build_commercial_proposal_analysis(project, config_override=payload)


@router.put("/{project_id}/proposal/config", response_model=ProposalAnalysisResponse)
def save_project_proposal_config(
    project_id: str,
    payload: ProposalConfigInput,
    db: Session = Depends(get_db),
) -> ProposalAnalysisResponse:
    """Persiste os parâmetros comerciais da proposta no projeto e retorna a análise atualizada."""
    project = _get_project_or_404(project_id, db)
    analysis = build_commercial_proposal_analysis(project, config_override=payload)

    project.proposal_config = {
        "base_cost_brl": analysis.base_cost_brl,
        "margin_percent": analysis.margin_percent,
        "final_price_brl": analysis.final_price_brl,
        "cash_discount_percent": analysis.cash_discount_percent,
        "validity_days": analysis.validity_days,
        "cip_monthly_brl": analysis.cip_monthly_brl,
        "energy_inflation_annual_pct": analysis.energy_inflation_annual_pct,
        "discount_rate_annual_pct": analysis.discount_rate_annual_pct,
        "simultaneity_pct": analysis.simultaneity_pct,
        "system_losses_pct": analysis.system_losses_pct,
        "financing_monthly_rate_pct": payload.financing_monthly_rate_pct,
        "proposal_title": analysis.proposal_title,
        "commercial_notes": analysis.commercial_notes,
    }
    db.commit()
    db.refresh(project)
    return analysis


@router.post("/{project_id}/proposal/pdf")
def generate_project_proposal_pdf_post(
    project_id: str,
    payload: ProposalConfigInput | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Gera e devolve o PDF A4 oficial da Proposta Comercial com os parâmetros informados ou salvos."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    analysis = build_commercial_proposal_analysis(project, config_override=payload)
    pdf_bytes = generate_commercial_proposal_pdf(project=project, profile=profile, analysis=analysis)

    safe_code = project.code.replace("/", "-")
    filename = f"Proposta_Comercial_{safe_code}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Proposal-Filename": filename,
        },
    )


@router.get("/{project_id}/proposal/pdf")
def generate_project_proposal_pdf_get(
    project_id: str,
    db: Session = Depends(get_db),
) -> Response:
    """Download direto do PDF da Proposta Comercial usando as condições comerciais salvas no projeto."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    analysis = build_commercial_proposal_analysis(project)
    pdf_bytes = generate_commercial_proposal_pdf(project=project, profile=profile, analysis=analysis)

    safe_code = project.code.replace("/", "-")
    filename = f"Proposta_Comercial_{safe_code}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Proposal-Filename": filename,
        },
    )
