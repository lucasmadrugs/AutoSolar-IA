from __future__ import annotations

from fastapi import APIRouter, Depends, Query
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
from app.schemas.concessionarias import (
    ConcessionariaDetailResponse,
    ConcessionariasListResponse,
    DiagramLibraryResponse,
    ProjectDeliveryChecklistResponse,
    ProjectDeliveryChecklistUpdate,
)
from app.services.concessionarias_rules import (
    get_concessionaria_rule,
    list_concessionarias,
    list_diagram_library,
    to_detail_response,
)
from app.services.delivery_checklist_service import (
    build_project_delivery_checklist,
    update_project_delivery_checklist,
)

router = APIRouter(tags=["Concessionárias Brasil, Biblioteca de Diagramas & Entregas"])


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


@router.get("/concessionarias", response_model=ConcessionariasListResponse)
def get_all_concessionarias(
    q: str | None = Query(default=None, description="Pesquisa por nome, sigla, grupo, estado (UF) ou norma técnica"),
    uf: str | None = Query(default=None, description="Filtro por UF (ex: SP, MG, RS, BA)"),
    group: str | None = Query(default=None, description="Filtro por grupo econômico"),
) -> ConcessionariasListResponse:
    """Lista e pesquisa todas as concessionárias e principais permissionárias de energia do Brasil (27 UFs)."""
    return list_concessionarias(q=q, uf=uf, group=group)


@router.get("/concessionarias/diagram-library/all", response_model=DiagramLibraryResponse)
def get_diagram_models_library(
    utility: str | None = Query(default=None, description="Filtrar modelos por concessionária"),
    diagram_type: str | None = Query(default=None, description="simplified | complete | multifilar"),
    q: str | None = Query(default=None, description="Pesquisa livre na biblioteca de modelos"),
) -> DiagramLibraryResponse:
    """Retorna a biblioteca de modelos de Diagramas Unifilares e Multifilares (ABNT + normas das concessionárias)."""
    return list_diagram_library(utility=utility, diagram_type=diagram_type, q=q)


@router.get("/concessionarias/{utility_key}", response_model=ConcessionariaDetailResponse)
def get_concessionaria_detail(utility_key: str) -> ConcessionariaDetailResponse:
    """Retorna norma técnica, modelos de diagramas e lista completa de exigências de entrega da concessionária."""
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
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ProjectDeliveryChecklistResponse:
    """Marca/desmarca itens manuais e registra protocolo no checklist lateral de entregas da concessionária."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return update_project_delivery_checklist(db=db, project=project, profile=profile, payload=payload)
