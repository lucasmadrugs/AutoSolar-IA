from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.profile import _is_profile_complete
from app.core.database import get_db
from app.models.attachment import ProjectAttachment
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.project import (
    DashboardSummaryResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.schemas.sizing import MonthlyConsumptionItem, QuickSizingRequest
from app.services.solar_engine import calculate_quick_sizing

router = APIRouter(prefix="/projects", tags=["Projetos Fotovoltaicos"])


def _generate_project_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.execute(select(func.count(Project.id))).scalar_one()
    seq = count + 1
    while True:
        candidate = f"AS-{year}-{seq:04d}"
        exists = db.execute(select(Project.id).where(Project.code == candidate)).scalar_one_or_none()
        if not exists:
            return candidate
        seq += 1


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    """Retorna métricas consolidadas para o Dashboard do integrador."""
    projects = (
        db.execute(
            select(Project).options(selectinload(Project.attachments)).order_by(desc(Project.created_at))
        )
        .scalars()
        .all()
    )
    profile = db.execute(select(TechnicalProfile).limit(1)).scalar_one_or_none()

    total_projects = len(projects)
    total_power_kwp = round(sum(p.system_power_kwp for p in projects), 2)
    total_modules = sum(p.module_count for p in projects)
    total_monthly_savings = round(sum(p.estimated_monthly_savings_brl for p in projects), 2)
    total_annual_savings = round(sum(p.estimated_annual_savings_brl for p in projects), 2)
    avg_kwp = round(total_power_kwp / total_projects, 2) if total_projects else 0.0

    return DashboardSummaryResponse(
        total_projects=total_projects,
        total_power_kwp=total_power_kwp,
        total_modules=total_modules,
        total_monthly_savings_brl=total_monthly_savings,
        total_annual_savings_brl=total_annual_savings,
        average_system_kwp=avg_kwp,
        profile_complete=_is_profile_complete(profile),
        profile_company_name=profile.company_name if profile and profile.company_name else None,
        profile_engineer_name=profile.engineer_name if profile and profile.engineer_name else None,
        recent_projects=[ProjectResponse.model_validate(p) for p in projects[:6]],
    )


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    search: str | None = Query(default=None, description="Filtrar por cliente, código ou endereço"),
    utility: str | None = Query(default=None, description="Filtrar por concessionária"),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    """Lista todos os projetos cadastrados pelo integrador."""
    stmt = select(Project).options(selectinload(Project.attachments)).order_by(desc(Project.created_at))
    if utility and utility != "ALL":
        stmt = stmt.where(Project.utility_company == utility)

    projects = db.execute(stmt).scalars().all()
    if search:
        term = search.strip().lower()
        projects = [
            p
            for p in projects
            if term in p.client_name.lower()
            or term in p.code.lower()
            or term in p.installation_address.lower()
            or term in p.client_document.lower()
        ]
    return [ProjectResponse.model_validate(p) for p in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)) -> ProjectResponse:
    project = (
        db.execute(
            select(Project).options(selectinload(Project.attachments)).where(Project.id == project_id)
        )
        .scalar_one_or_none()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return ProjectResponse.model_validate(project)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectResponse:
    """Cria um novo projeto fotovoltaico executando o dimensionamento determinístico oficial."""
    sizing = calculate_quick_sizing(
        QuickSizingRequest(
            utility_company=payload.utility_company,
            connection_type=payload.connection_type,
            tariff_brl_kwh=payload.tariff_brl_kwh,
            consumption_history=payload.consumption_history,
            module_power_wp=payload.module_power_wp,
        )
    )

    profile = db.execute(select(TechnicalProfile).limit(1)).scalar_one_or_none()

    project = Project(
        code=_generate_project_code(db),
        status="dimensionado",
        technical_profile_id=profile.id if profile else None,
        client_name=payload.client_name.strip(),
        client_document=payload.client_document.strip(),
        installation_address=payload.installation_address.strip(),
        utility_company=payload.utility_company,
        connection_type=payload.connection_type,
        tariff_brl_kwh=payload.tariff_brl_kwh,
        consumption_history=[item.model_dump() for item in payload.consumption_history],
        average_consumption_kwh=sizing.average_consumption_kwh,
        module_power_wp=sizing.module_power_wp,
        system_power_kwp=sizing.system_power_kwp,
        module_count=sizing.module_count,
        inverter_model=sizing.inverter_model,
        inverter_power_kw=sizing.inverter_power_kw,
        breaker_rating_a=sizing.breaker_rating_a,
        ac_cable_section_mm2=sizing.ac_cable_section_mm2,
        dc_cable_section_mm2=sizing.dc_cable_section_mm2,
        estimated_monthly_generation_kwh=sizing.estimated_monthly_generation_kwh,
        estimated_monthly_savings_brl=sizing.estimated_monthly_savings_brl,
        estimated_annual_savings_brl=sizing.estimated_annual_savings_brl,
        sizing_details=sizing.model_dump(),
        notes=payload.notes.strip() if payload.notes else None,
    )

    for att in payload.attachments:
        project.attachments.append(
            ProjectAttachment(
                category=att.category,
                original_filename=att.original_filename,
                stored_filename=att.stored_filename,
                content_type=att.content_type,
                file_size=att.file_size,
                file_url=att.file_url,
            )
        )

    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project = (
        db.execute(
            select(Project).options(selectinload(Project.attachments)).where(Project.id == project_id)
        )
        .scalar_one_or_none()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")

    recalculate = False
    if payload.client_name is not None:
        project.client_name = payload.client_name.strip()
    if payload.client_document is not None:
        project.client_document = payload.client_document.strip()
    if payload.installation_address is not None:
        project.installation_address = payload.installation_address.strip()
    if payload.status is not None:
        project.status = payload.status.strip()
    if payload.notes is not None:
        project.notes = payload.notes.strip()

    if payload.utility_company is not None:
        project.utility_company = payload.utility_company
        recalculate = True
    if payload.connection_type is not None:
        project.connection_type = payload.connection_type
        recalculate = True
    if payload.tariff_brl_kwh is not None:
        project.tariff_brl_kwh = payload.tariff_brl_kwh
        recalculate = True
    if payload.module_power_wp is not None:
        project.module_power_wp = payload.module_power_wp
        recalculate = True
    if payload.consumption_history is not None:
        project.consumption_history = [item.model_dump() for item in payload.consumption_history]
        recalculate = True

    if recalculate:
        history_items = [MonthlyConsumptionItem(**item) for item in project.consumption_history]
        sizing = calculate_quick_sizing(
            QuickSizingRequest(
                utility_company=project.utility_company,  # type: ignore[arg-type]
                connection_type=project.connection_type,  # type: ignore[arg-type]
                tariff_brl_kwh=project.tariff_brl_kwh,
                consumption_history=history_items,
                module_power_wp=project.module_power_wp,
            )
        )
        project.average_consumption_kwh = sizing.average_consumption_kwh
        project.system_power_kwp = sizing.system_power_kwp
        project.module_count = sizing.module_count
        project.inverter_model = sizing.inverter_model
        project.inverter_power_kw = sizing.inverter_power_kw
        project.breaker_rating_a = sizing.breaker_rating_a
        project.ac_cable_section_mm2 = sizing.ac_cable_section_mm2
        project.dc_cable_section_mm2 = sizing.dc_cable_section_mm2
        project.estimated_monthly_generation_kwh = sizing.estimated_monthly_generation_kwh
        project.estimated_monthly_savings_brl = sizing.estimated_monthly_savings_brl
        project.estimated_annual_savings_brl = sizing.estimated_annual_savings_brl
        project.sizing_details = sizing.model_dump()

    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, db: Session = Depends(get_db)) -> None:
    project = db.execute(select(Project).where(Project.id == project_id)).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    db.delete(project)
    db.commit()
