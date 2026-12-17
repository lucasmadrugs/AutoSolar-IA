from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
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
from app.schemas.cad import UnifilarPreviewResponse, UnifilarRequest
from app.schemas.concessionarias import (
    ConcessionariaDetailResponse,
    ConcessionariasListResponse,
    DiagramLibraryResponse,
    ProjectDeliveryChecklistResponse,
    ProjectDeliveryChecklistUpdate,
)
from app.services.cad_service import generate_unifilar_bundle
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


def _get_tenant_profile(project: Project | None, db: Session, integrador_id: str) -> TechnicalProfile | None:
    if project is not None and project.technical_profile_id:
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


def _build_library_reference_project(utility_key: str) -> Project:
    """Instancia um projeto de referência em memória (não persistido) para prévia/download de modelos CAD da Biblioteca."""
    rule = get_concessionaria_rule(utility_key, preserve_legacy_key=False)
    return Project(
        id="biblioteca-modelo-ref",
        integrador_id="biblioteca-modelo-ref",
        code="MODELO-REF",
        status="modelo",
        client_name="Unidade Consumidora — Modelo de Referência",
        client_document="000.000.000-00",
        installation_address="Endereço da Unidade Consumidora (Modelo Biblioteca AutoSolar IA)",
        utility_company=rule.utility_key,
        connection_type="Bifásico",
        tariff_brl_kwh=rule.default_tariff_brl_kwh,
        consumption_history=[],
        average_consumption_kwh=650.0,
        module_power_wp=585,
        system_power_kwp=5.85,
        module_count=10,
        inverter_model="Inversor On-Grid 5,0 kW Bifásico 220V (2 MPPT)",
        inverter_power_kw=5.0,
        breaker_rating_a=32,
        ac_cable_section_mm2=6.0,
        dc_cable_section_mm2=6.0,
        estimated_monthly_generation_kwh=720.0,
        estimated_monthly_savings_brl=640.0,
        estimated_annual_savings_brl=7680.0,
        sizing_details={
            "module_model": "Módulo Fotovoltaico 585 Wp N-Type Monocristalino",
            "module_vmpp_v": 39.9,
            "module_voc_v": 47.8,
            "module_imp_a": 14.66,
            "module_beta_voc": -0.25,
            "inverter_type": "string",
            "inverter_phase": "Bifásico 220V",
            "inverter_mppt_count": 2,
            "inverter_max_dc_v": 600,
            "nominal_voltage_v": rule.v_mono,
        },
    )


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
    """Retorna a biblioteca de modelos de Diagramas Unifilares e Multifilares (Modelo Universal ABNT + 66 Concessionárias)."""
    return list_diagram_library(utility=utility, diagram_type=diagram_type, q=q)


@router.get("/concessionarias/diagram-library/preview", response_model=UnifilarPreviewResponse)
def preview_diagram_library_template(
    utility: str = Query(default="UNIVERSAL_ABNT", description="Chave da concessionária ou UNIVERSAL_ABNT"),
    mode: Literal["simplified", "complete", "multifilar"] = Query(default="complete"),
    sheet_format: Literal["A3", "A4"] = Query(default="A3"),
    include_string_box: bool = Query(default=True),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> UnifilarPreviewResponse:
    """Gera a prévia vetorial SVG (ezdxf) de qualquer modelo da Biblioteca (Universal ABNT ou Concessionária)."""
    ref_project = _build_library_reference_project(utility)
    profile = _get_tenant_profile(None, db, ctx.integrador_id)
    req = UnifilarRequest(
        mode=mode,
        sheet_format=sheet_format,
        utility_override=utility,
        include_string_box=include_string_box,
    )
    _, preview = generate_unifilar_bundle(project=ref_project, profile=profile, req=req)
    return preview


@router.get("/concessionarias/diagram-library/dxf")
def download_diagram_library_template_dxf(
    utility: str = Query(default="UNIVERSAL_ABNT", description="Chave da concessionária ou UNIVERSAL_ABNT"),
    mode: Literal["simplified", "complete", "multifilar"] = Query(default="complete"),
    sheet_format: Literal["A3", "A4"] = Query(default="A3"),
    include_string_box: bool = Query(default=True),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Baixa o arquivo .DXF nativo (AutoCAD / LibreCAD) de qualquer modelo da Biblioteca (Universal ABNT ou Concessionária)."""
    ref_project = _build_library_reference_project(utility)
    profile = _get_tenant_profile(None, db, ctx.integrador_id)
    req = UnifilarRequest(
        mode=mode,
        sheet_format=sheet_format,
        utility_override=utility,
        include_string_box=include_string_box,
    )
    dxf_bytes, preview = generate_unifilar_bundle(project=ref_project, profile=profile, req=req)
    return Response(
        content=dxf_bytes,
        media_type="application/dxf",
        headers={
            "Content-Disposition": f'attachment; filename="{preview.dxf_filename}"',
            "X-Cad-Filename": preview.dxf_filename,
        },
    )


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
