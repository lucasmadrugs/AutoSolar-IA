from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.integrador import Integrador, Usuario
from app.schemas.entitlement import (
    DesignateProjectResponse,
    ProjectEntitlementStatusResponse,
)
from app.services.entitlement_service import (
    designate_free_project,
    get_project_entitlement_status,
    require_entitlements_schema_ready,
)

router = APIRouter(prefix="/projects", tags=["Direito de Extração e Projeto Grátis"])


@router.get("/{project_id}/entitlement", response_model=ProjectEntitlementStatusResponse)
def read_project_entitlement(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProjectEntitlementStatusResponse:
    require_entitlements_schema_ready(db)
    project = get_owned_project_or_403(db, project_id, ctx)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    data = get_project_entitlement_status(db, project=project, integrador=integrador, usuario=usuario)
    return ProjectEntitlementStatusResponse(**data)


@router.post("/{project_id}/entitlement/designate", response_model=DesignateProjectResponse)
def designate_project_as_free(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> DesignateProjectResponse:
    """Designa ou troca o projeto grátis antes da primeira extração do CNPJ."""
    require_entitlements_schema_ready(db)
    project = get_owned_project_or_403(db, project_id, ctx)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    data = designate_free_project(db, project=project, integrador=integrador, usuario=usuario)
    return DesignateProjectResponse(
        designated_project_id=data["designated_project_id"] or project.id,
        entitlement=ProjectEntitlementStatusResponse(**data),
    )
