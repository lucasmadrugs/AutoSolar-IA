from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.services.utility_availability import require_available
from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services import irradiation
from app.services.financial_engine import quick_site_preview

router = APIRouter(prefix="/sizing", tags=["Engine de Dimensionamento FV"])


@router.post("/quick", response_model=QuickSizingResponse)
def quick_sizing(
    payload: QuickSizingRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> QuickSizingResponse:
    """Executa o dimensionamento fotovoltaico (Rápido ou Completo com equipamentos selecionados) em tempo real."""
    require_available(db, payload.utility_company)
    return quick_site_preview(payload, db=db, integrador_id=ctx.integrador_id)


class IrradiationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cep: str | None = Field(None, pattern=r"^[0-9]{5}-?[0-9]{3}$")
    project_id: str | None = Field(None, min_length=1, max_length=64)


@router.post("/irradiation")
def solar_history(
    payload: IrradiationRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    """Histórico mensal para um CEP ou para a instalação do projeto autenticado."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    if bool(payload.cep) == bool(payload.project_id):
        raise HTTPException(422, "Informe um CEP ou um projeto.")
    attempt_id = enforce_operation_quota(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        plano=ctx.plano,
        operation="external_nasa",
    )
    started = time.monotonic()
    if payload.cep:
        base = irradiation.reference(payload.cep, "UNIVERSAL_ABNT")
        if base["origin"] != "cep":
            raise HTTPException(404, "CEP ausente da base local.")
        with guarded_operation("external_nasa", tenant=ctx.integrador_id):
            res = irradiation.history(base, {}, base)
        record_usage_event(
            db,
            attempt_id=attempt_id,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            operation="external_nasa",
            duration_ms=int((time.monotonic() - started) * 1000),
        )
        return res
    project = get_owned_project_or_403(db, payload.project_id, ctx)
    if project.anonimizado_lgpd:
        raise HTTPException(422, "Projeto anonimizado.")
    values = (project.sizing_details or {}).get("bom", {}).get("values", {})
    with guarded_operation("external_nasa", tenant=ctx.integrador_id):
        res = irradiation.history(
            irradiation.project_reference(project),
            values,
            irradiation.project_profile(project),
        )
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="external_nasa",
        duration_ms=int((time.monotonic() - started) * 1000),
    )
    return res
