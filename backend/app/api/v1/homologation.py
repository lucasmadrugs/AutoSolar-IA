from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.homologation import (
    EquipmentDocumentResponse,
    HomologationConfigInput,
    HomologationDossierResponse,
)
from app.services.equipment_library import (
    build_datasheets_and_inmetro_bundle_pdf,
    ensure_default_equipment_library,
    match_project_equipment_docs,
    save_equipment_pdf,
)
from app.services.homologation_service import (
    evaluate_homologation_dossier,
    generate_access_form_pdf,
    generate_homologation_zip,
    generate_power_of_attorney_pdf,
    generate_technical_memorial_pdf,
    generate_unified_dossier_pdf,
    generate_warning_plaque_pdf,
)
from app.services.storage_service import save_uploaded_file

router = APIRouter(tags=["Homologação, Memorial & Biblioteca INMETRO"])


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


# ==================== BIBLIOTECA DE DATASHEETS E INMETRO ====================


@router.get("/equipment-library", response_model=list[EquipmentDocumentResponse])
def list_equipment_library(
    category: Literal["module", "inverter"] | None = None,
    db: Session = Depends(get_db),
) -> list[EquipmentDocumentResponse]:
    """Lista os Datasheets e Registros INMETRO (Portaria 140/2022) cadastrados em /backend/assets/equipamentos."""
    ensure_default_equipment_library(db)
    stmt = select(EquipmentDocument).order_by(desc(EquipmentDocument.created_at))
    if category:
        stmt = stmt.where(EquipmentDocument.category == category)
    docs = db.execute(stmt).scalars().all()
    return [EquipmentDocumentResponse.model_validate(d) for d in docs]


@router.post("/equipment-library", response_model=EquipmentDocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_equipment_document(
    category: Literal["module", "inverter"] = Form(...),
    brand: str = Form(...),
    model_name: str = Form(...),
    power_label: str = Form(default=""),
    inmetro_registry: str = Form(default=""),
    datasheet_file: UploadFile | None = File(default=None),
    inmetro_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
) -> EquipmentDocumentResponse:
    """Cadastra um módulo ou inversor na biblioteca com upload de Datasheet PDF e Registro INMETRO PDF."""
    ds_name, ds_url = await save_equipment_pdf(datasheet_file, prefix="datasheet")
    inm_name, inm_url = await save_equipment_pdf(inmetro_file, prefix="inmetro")

    doc = EquipmentDocument(
        category=category,
        brand=brand.strip(),
        model_name=model_name.strip(),
        power_label=power_label.strip(),
        inmetro_registry=inmetro_registry.strip(),
        datasheet_filename=ds_name,
        datasheet_url=ds_url,
        inmetro_filename=inm_name,
        inmetro_url=inm_url,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return EquipmentDocumentResponse.model_validate(doc)


@router.delete("/equipment-library/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_equipment_document(doc_id: str, db: Session = Depends(get_db)) -> None:
    doc = db.execute(select(EquipmentDocument).where(EquipmentDocument.id == doc_id)).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Registro de equipamento não encontrado.")
    db.delete(doc)
    db.commit()


# ==================== HOMOLOGAÇÃO & DOSSIÊ DO PROJETO ====================


@router.get("/projects/{project_id}/homologation", response_model=HomologationDossierResponse)
def get_project_homologation(
    project_id: str,
    db: Session = Depends(get_db),
) -> HomologationDossierResponse:
    """Retorna memória de cálculo, checklist anti-reprovação e status do dossiê de homologação."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    return evaluate_homologation_dossier(db, project, profile)


@router.post("/projects/{project_id}/homologation/preview", response_model=HomologationDossierResponse)
def preview_project_homologation(
    project_id: str,
    payload: HomologationConfigInput,
    db: Session = Depends(get_db),
) -> HomologationDossierResponse:
    """Recalcula em tempo real a memória de cálculo e o checklist anti-reprovação."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    return evaluate_homologation_dossier(db, project, profile, config_override=payload)


@router.put("/projects/{project_id}/homologation/config", response_model=HomologationDossierResponse)
def save_project_homologation_config(
    project_id: str,
    payload: HomologationConfigInput,
    db: Session = Depends(get_db),
) -> HomologationDossierResponse:
    """Persiste a configuração de homologação (UC, padrão de entrada, rateio, fotos e vínculos INMETRO)."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    dossier = evaluate_homologation_dossier(db, project, profile, config_override=payload)

    project.homologation_config = {
        "uc_number": dossier.uc_number,
        "consumer_class": dossier.consumer_class,
        "subgroup": dossier.subgroup,
        "entrance_breaker_a": dossier.calculations.entrance_breaker_a,
        "dc_cable_distance_m": dossier.calculations.dc_cable_distance_m,
        "ac_cable_distance_m": dossier.calculations.ac_cable_distance_m,
        "min_ambient_temp_c": dossier.calculations.min_ambient_temp_c,
        "remote_self_consumption": dossier.remote_self_consumption,
        "credit_allocations": [item.model_dump() for item in dossier.credit_allocations],
        "entrance_photo_url": dossier.entrance_photo_url,
        "breaker_photo_url": dossier.breaker_photo_url,
        "module_doc_id": dossier.linked_module_doc.id if dossier.linked_module_doc else None,
        "inverter_doc_id": dossier.linked_inverter_doc.id if dossier.linked_inverter_doc else None,
    }
    db.commit()
    db.refresh(project)
    return dossier


@router.post("/projects/{project_id}/homologation/photo/{photo_type}")
async def upload_homologation_photo(
    project_id: str,
    photo_type: Literal["entrance_photo", "breaker_photo"],
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Faz upload da foto do Padrão de Entrada ou Disjuntor Geral e vincula ao Memorial Descritivo."""
    project = _get_project_or_404(project_id, db)
    saved = await save_uploaded_file(file, category=photo_type)
    file_url = str(saved["file_url"])

    cfg = dict(project.homologation_config or {})
    if photo_type == "entrance_photo":
        cfg["entrance_photo_url"] = file_url
    else:
        cfg["breaker_photo_url"] = file_url
    project.homologation_config = cfg
    db.commit()

    return {
        "photo_type": photo_type,
        "file_url": file_url,
        "original_filename": str(saved["original_filename"]),
    }


@router.post("/projects/{project_id}/homologation/document/{doc_key}")
def download_individual_homologation_pdf(
    project_id: str,
    doc_key: Literal["memorial", "access_form", "procuracao", "plaque", "datasheets"],
    payload: HomologationConfigInput | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Baixa individualmente qualquer documento PDF do dossiê de homologação."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    dossier = evaluate_homologation_dossier(db, project, profile, config_override=payload)
    safe_code = project.code.replace("/", "-")

    if doc_key == "memorial":
        pdf_bytes = generate_technical_memorial_pdf(db, project, profile, dossier)
        filename = f"02_Memorial_Descritivo_{safe_code}.pdf"
    elif doc_key == "access_form":
        pdf_bytes = generate_access_form_pdf(project, profile, dossier)
        filename = f"01_Formulario_Solicitacao_Acesso_{safe_code}.pdf"
    elif doc_key == "procuracao":
        pdf_bytes = generate_power_of_attorney_pdf(project, profile, dossier)
        filename = f"06_Procuracao_Cliente_{safe_code}.pdf"
    elif doc_key == "plaque":
        pdf_bytes = generate_warning_plaque_pdf(project, profile)
        filename = f"07_Placa_Advertencia_{safe_code}.pdf"
    else:
        mod_doc, inv_doc = match_project_equipment_docs(
            db,
            project,
            module_doc_id=(payload.module_doc_id if payload else None) or (project.homologation_config or {}).get("module_doc_id"),
            inverter_doc_id=(payload.inverter_doc_id if payload else None) or (project.homologation_config or {}).get("inverter_doc_id"),
        )
        pdf_bytes = build_datasheets_and_inmetro_bundle_pdf(project, mod_doc, inv_doc)
        filename = f"05_Datasheets_e_Inmetro_{safe_code}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Homologation-Filename": filename,
        },
    )


@router.post("/projects/{project_id}/homologation/dossier/zip")
def download_homologation_zip(
    project_id: str,
    payload: HomologationConfigInput | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Gera e devolve o Dossiê Completo (.ZIP) padronizado para upload nos portais das concessionárias."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    zip_bytes, zip_name = generate_homologation_zip(db, project, profile, config_override=payload)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zip_name}"',
            "X-Homologation-Filename": zip_name,
        },
    )


@router.post("/projects/{project_id}/homologation/dossier/unified-pdf")
def download_homologation_unified_pdf(
    project_id: str,
    payload: HomologationConfigInput | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Gera e devolve o Dossiê Unificado em PDF Único com capa e índice paginado."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    pdf_bytes, pdf_name = generate_unified_dossier_pdf(db, project, profile, config_override=payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_name}"',
            "X-Homologation-Filename": pdf_name,
        },
    )
