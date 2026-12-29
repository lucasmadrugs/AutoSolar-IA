from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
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
from app.models.proposta import Proposta
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse, ProposalConfigInput
from app.services.audit_service import record_audit_log
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.pdf_service import generate_commercial_proposal_pdf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/projects", tags=["Proposta Comercial & PDF"])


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


@router.get("/{project_id}/proposal", response_model=ProposalAnalysisResponse)
def get_project_proposal(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProposalAnalysisResponse:
    """Retorna a análise financeira completa (Lei 14.300, TIR, VPL, Fluxo 25 anos) e personalização da proposta."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    analysis = build_commercial_proposal_analysis(project, profile=profile)
    analysis.project_versao = int(getattr(project, "versao", 1) or 1)
    return analysis


@router.post("/{project_id}/proposal/preview", response_model=ProposalAnalysisResponse)
def preview_project_proposal(
    project_id: str,
    payload: ProposalConfigInput,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProposalAnalysisResponse:
    """Simula em tempo real alterações de margem, preço final, premissas ou personalização visual sem alterar o banco."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    analysis = build_commercial_proposal_analysis(project, config_override=payload, profile=profile)
    analysis.project_versao = int(getattr(project, "versao", 1) or 1)
    return analysis


@router.put("/{project_id}/proposal/config", response_model=ProposalAnalysisResponse)
def save_project_proposal_config(
    project_id: str,
    payload: ProposalConfigInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProposalAnalysisResponse:
    """Persiste os parâmetros comerciais e a identidade visual da proposta no projeto e na tabela `propostas`."""
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        set_version_headers,
    )

    cc = extract_concurrency_context(
        request,
        body_versao_base=payload.versao_base,
        body_mutation_id=payload.mutation_id,
        body_draft_mode=payload.draft_mode,
    )
    requested_fields = sorted(
        k for k in payload.model_fields_set if k not in ("versao_base", "mutation_id", "draft_mode")
    )
    payload_sha = compute_payload_sha256(
        "proposta",
        payload.model_dump(exclude_unset=True, exclude={"versao_base", "mutation_id"}, mode="json"),
    )

    def _read_proposal_fields(proj: Project, fields: list[str]) -> dict:
        c = proj.proposal_config or {}
        return {f: c.get(f) for f in fields if f in c}

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section="proposta",
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_proposal_fields,
    )
    if replay is not None:
        replayed = build_commercial_proposal_analysis(project, profile=profile)
        replayed.project_versao = int(project.versao)
        set_version_headers(response, project, replayed=True)
        return replayed

    before_vals = _read_proposal_fields(project, requested_fields)
    analysis = build_commercial_proposal_analysis(project, config_override=payload, profile=profile)

    prev_cfg = project.proposal_config or {}
    financing_rate = (
        payload.financing_monthly_rate_pct
        if "financing_monthly_rate_pct" in payload.model_fields_set
        else prev_cfg.get("financing_monthly_rate_pct", payload.financing_monthly_rate_pct)
    )
    if "final_price_brl" in payload.model_fields_set or "margin_percent" in payload.model_fields_set:
        price_entered = bool(
            payload.final_price_brl and payload.final_price_brl == analysis.final_price_brl
        )
    else:
        price_entered = bool(prev_cfg.get("price_entered", False))

    cfg = {
        "base_cost_brl": analysis.base_cost_brl,
        "margin_percent": analysis.margin_percent,
        "final_price_brl": analysis.final_price_brl,
        "price_entered": price_entered,
        "cash_discount_percent": analysis.cash_discount_percent,
        "validity_days": analysis.validity_days,
        "cip_monthly_brl": analysis.cip_monthly_brl,
        "energy_inflation_annual_pct": analysis.energy_inflation_annual_pct,
        "discount_rate_annual_pct": analysis.discount_rate_annual_pct,
        "simultaneity_pct": analysis.simultaneity_pct,
        "system_losses_pct": analysis.system_losses_pct,
        "financing_monthly_rate_pct": financing_rate,
        "proposal_title": analysis.proposal_title,
        "commercial_notes": analysis.commercial_notes,
        "proposal_type": analysis.branding.proposal_type,
        "design_template": analysis.branding.design_template,
        "primary_color": analysis.branding.primary_color,
        "accent_color": analysis.branding.accent_color,
        "highlight_color": analysis.branding.highlight_color,
        "show_company_logo": analysis.branding.show_company_logo,
    }
    project.proposal_config = cfg
    from app.services.bom_service import refresh_energy
    refresh_energy(project)

    # Sincroniza tabela dedicada `propostas` com integrador_id
    proposta = db.execute(
        select(Proposta).where(
            Proposta.project_id == project.id,
            Proposta.integrador_id == ctx.integrador_id,
        )
    ).scalar_one_or_none()
    if proposta is None:
        proposta = Proposta(
            integrador_id=ctx.integrador_id,
            project_id=project.id,
            titulo=analysis.proposal_title,
            valor_final_brl=analysis.final_price_brl,
            margem_percent=analysis.margin_percent,
            payback_simples_anos=analysis.simple_payback_years or 0,
            config_json=cfg,
        )
        db.add(proposta)
    else:
        proposta.titulo = analysis.proposal_title
        proposta.valor_final_brl = analysis.final_price_brl
        proposta.margem_percent = analysis.margin_percent
        proposta.payback_simples_anos = analysis.simple_payback_years or 0
        proposta.config_json = cfg

    after_vals = _read_proposal_fields(project, requested_fields)
    changed_fields = [
        f for f in requested_fields if f not in before_vals or before_vals.get(f) != after_vals.get(f)
    ] or requested_fields
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section="proposta",
        changed_fields=changed_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_proposal_fields,
    )
    db.commit()
    db.refresh(project)
    analysis.project_versao = int(project.versao)
    set_version_headers(response, project)
    return analysis


@router.post("/{project_id}/proposal/pdf")
def generate_project_proposal_pdf_post(
    project_id: str,
    payload: ProposalConfigInput | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
) -> Response:
    """Gera e devolve o PDF A4 oficial da Proposta Comercial (Simples ou Detalhada) com a identidade visual escolhida."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        commit_extraction_and_record,
        confirm_header_enabled,
        preflight_extraction_entitlement,
    )
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    require_utility(project)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="pdf"
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    started = time.monotonic()
    try:
        with guarded_operation("pdf", tenant=ctx.integrador_id):
            analysis = build_commercial_proposal_analysis(project, config_override=payload, profile=profile)
            pdf_bytes = generate_commercial_proposal_pdf(project=project, profile=profile, analysis=analysis)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Erro ao gerar Proposta Comercial PDF do projeto %s", project_id)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao gerar Proposta Comercial PDF: {exc}",
        ) from exc

    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="proposal_pdf",
        artifact_key=analysis.branding.proposal_type,
        payload_bytes=pdf_bytes,
        confirm_free_project=confirm_free,
    )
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
        acao="DOWNLOAD_PROPOSAL_PDF",
        entidade="proposta",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "project_code": project.code,
            "proposal_type": analysis.branding.proposal_type,
            "design_template": analysis.branding.design_template,
        },
    )

    safe_code = project.code.replace("/", "-")
    mode_tag = "Simples" if analysis.branding.proposal_type == "simple" else "Detalhada"
    filename = f"Proposta_{mode_tag}_{safe_code}.pdf"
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
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
) -> Response:
    """Download direto do PDF da Proposta Comercial usando as condições comerciais e identidade salvas no projeto."""
    return generate_project_proposal_pdf_post(
        project_id, payload=None, db=db, ctx=ctx, x_confirm_free_project=x_confirm_free_project
    )
