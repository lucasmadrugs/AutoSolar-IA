from __future__ import annotations

import hashlib
import json
from urllib.parse import quote
import logging
from typing import Literal

from fastapi import Header
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import asc, desc, or_, select
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
    require_platform_permission,
)
from app.core.database import get_db
from app.services.generation_control import generation_endpoint
from app.core.permissions import PERM_GLOBAL_CATALOG_SYNC
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.api.v1.artifact_generation import generation_base, get_tenant_profile, lock_generated_base
from app.schemas.homologation import (
    EntryData,
    EquipmentDocumentResponse,
    EquipmentSyncResponse,
    HomologationConfigInput,
    HomologationDossierResponse,
    SupplierInfoResponse,
)
from app.services.quota_service import metered_operation
from app.services.audit_service import record_audit_log
from app.services.company_catalog import audit, require_manager, require_unlinked
from app.services.equipment_catalog import MAJOR_BRAZILIAN_SUPPLIERS
from app.services.equipment_library import (
    build_datasheets_and_inmetro_bundle_pdf,
    equipment_response,
    match_project_equipment_docs,
    save_equipment_pdf,
    sync_suppliers_equipment_library,
)
from app.services.location import invalidate
from app.services.utility_modules.protocol import require_export
from app.services.utility_modules import module_for
from app.services.homologation_service import _merge_config
from app.services.homologation_service import (
    evaluate_homologation_dossier,
    generate_access_form_pdf,
    generate_homologation_zip,
    generate_power_of_attorney_pdf,
    generate_technical_memorial_pdf,
    generate_unified_dossier_pdf,
    generate_warning_plaque_pdf,
    limit_pdf_only_dossier,
)
from app.services.storage_service import delete_private_file, save_uploaded_file

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Homologação, Memorial & Biblioteca INMETRO"])


# ==================== BIBLIOTECA DE DATASHEETS E INMETRO ====================


@router.get("/equipment-library/suppliers", response_model=list[SupplierInfoResponse])
def list_major_suppliers(
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[SupplierInfoResponse]:
    """Lista os principais distribuidores/fornecedores de equipamentos solares sincronizados no Brasil."""
    return [SupplierInfoResponse(**s) for s in MAJOR_BRAZILIAN_SUPPLIERS]


@router.post("/equipment-library/sync-suppliers", response_model=EquipmentSyncResponse)
def sync_equipment_library_with_suppliers(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_permission(PERM_GLOBAL_CATALOG_SYNC)),
) -> EquipmentSyncResponse:
    """Sincroniza a biblioteca global de equipamentos (permissão de plataforma + trava de concorrência + cooldown)."""
    import time
    from app.services.quota_service import (
        acquire_global_sync_lock,
        sync_heartbeat,
        record_usage_event,
        release_global_sync_lock,
    )

    owner_id = acquire_global_sync_lock(db, actor_id=ctx.usuario_id)
    started = time.monotonic()
    run_status = "error"
    summary: dict = {}
    try:
        with sync_heartbeat(db, owner_id):
            result = sync_suppliers_equipment_library(db)
        run_status = "ok"
        summary = {
            "total_synced": result["total_synced"],
            "official_datasheets_count": result["official_datasheets_count"],
        }
    finally:
        db.rollback()
        release_global_sync_lock(db, owner_id=owner_id, run_status=run_status, summary=summary)

    record_usage_event(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="global_sync",
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="GLOBAL_CATALOG_SYNC",
        entidade="equipment_library",
        ip=ctx.client_ip,
        detalhes={
            "platform_role": ctx.platform_role,
            "total_synced": result["total_synced"],
            "official_datasheets_count": result["official_datasheets_count"],
        },
    )
    return EquipmentSyncResponse(**result)


@router.get("/equipment-library", response_model=list[EquipmentDocumentResponse])
def list_equipment_library(
    category: Literal["module", "inverter"] | None = None,
    search: str | None = Query(default=None, description="Pesquisar por marca, modelo, potência ou fornecedor"),
    brand: str | None = Query(default=None, description="Filtrar por fabricante"),
    supplier: str | None = Query(default=None, description="Filtrar por distribuidor/fornecedor"),
    inverter_type: Literal["string", "micro", "hybrid"] | None = Query(default=None),
    popular_only: bool = Query(default=False, description="Exibir apenas os mais usados no Brasil"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[EquipmentDocumentResponse]:
    """Lista o catálogo sincronizado dos grandes fornecedores + equipamentos customizados do integrador."""
    stmt = (
        select(EquipmentDocument)
        .where(
            or_(
                EquipmentDocument.integrador_id.is_(None),
                EquipmentDocument.integrador_id == ctx.integrador_id,
            )
        )
        .order_by(asc(EquipmentDocument.popularity_rank), desc(EquipmentDocument.created_at))
    )
    if category:
        stmt = stmt.where(EquipmentDocument.category == category)
    if popular_only:
        stmt = stmt.where(EquipmentDocument.is_popular.is_(True))
    docs = db.execute(stmt).scalars().all()

    if not any(d.integrador_id is None and d.specs_json for d in docs):
        import logging
        logging.getLogger(__name__).warning("Catálogo incompleto. Solicite sincronização à plataforma.")

    if brand and brand != "ALL":
        brand_l = brand.strip().lower()
        docs = [d for d in docs if d.brand.lower() == brand_l]
    if supplier and supplier != "ALL":
        sup_l = supplier.strip().lower()
        docs = [d for d in docs if any(sup_l in str(s).lower() for s in (d.suppliers_json or []))]
    if inverter_type:
        docs = [
            d
            for d in docs
            if d.category == "inverter" and str((d.specs_json or {}).get("inverter_type", "string")) == inverter_type
        ]
    if search and search.strip():
        term = search.strip().lower()
        docs = [
            d
            for d in docs
            if term in d.brand.lower()
            or term in d.model_name.lower()
            or term in d.power_label.lower()
            or term in d.inmetro_registry.lower()
            or any(term in str(s).lower() for s in (d.suppliers_json or []))
            or term in str((d.specs_json or {}).get("technology", "")).lower()
            or term in str((d.specs_json or {}).get("phase", "")).lower()
        ]

    return [equipment_response(d) for d in docs]


@router.post("/equipment-library", response_model=EquipmentDocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_equipment_document(
    category: Literal["module", "inverter"] = Form(...),
    brand: str = Form(...),
    model_name: str = Form(...),
    power_label: str = Form(default=""),
    inmetro_registry: str = Form(default=""),
    specs_json: str = Form(default="{}"),
    suppliers_json: str = Form(default="[]"),
    datasheet_file: UploadFile | None = File(default=None),
    inmetro_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> EquipmentDocumentResponse:
    """Cadastra equipamento customizado exclusivo do integrador autenticado com upload privado."""
    require_manager(ctx)
    parsed_specs: dict = {}
    if specs_json and specs_json.strip():
        try:
            raw_parsed = json.loads(specs_json)
            if isinstance(raw_parsed, dict):
                parsed_specs = raw_parsed
        except Exception:
            parsed_specs = {}

    evidence = {} if category == "module" else None
    if category == "module":
        from app.services.manual_module import validate_specs
        from app.services.equipment_library import module_registry_warning
        from app.services.engineering_validations import INACTIVE_INMETRO_STATUSES

        if datasheet_file is None:
            raise HTTPException(422, "Anexe o datasheet PDF do módulo.")
        registry_status = str(parsed_specs.get("inmetro_status") or "").strip().casefold()
        parsed_specs = validate_specs(brand.strip(), model_name.strip(), parsed_specs)
        if registry_status in INACTIVE_INMETRO_STATUSES:
            parsed_specs["inmetro_status"] = registry_status
        parsed_specs["inmetro_warning"] = module_registry_warning(registry_status)
        power_label = f"{parsed_specs['power_wp']} Wp"
    if len(inmetro_registry.strip()) > 120:
        raise HTTPException(422, "Confira o número de registro INMETRO.")

    ds_url = inm_url = None
    try:
        ds_name, ds_url = await save_equipment_pdf(
            datasheet_file, "datasheet", db=db, integrador_id=ctx.integrador_id, evidence=evidence,
        )
        inm_name, inm_url = await save_equipment_pdf(
            inmetro_file, "inmetro", db=db, integrador_id=ctx.integrador_id,
        )
        parsed_specs.update(evidence or {})

        parsed_suppliers: list[str] = []
        if suppliers_json and suppliers_json.strip():
            try:
                raw_sup = json.loads(suppliers_json)
                if isinstance(raw_sup, list):
                    parsed_suppliers = [str(s).strip() for s in raw_sup if str(s).strip()]
            except Exception:
                parsed_suppliers = []
        if not parsed_suppliers:
            parsed_suppliers = ["Cadastro Próprio da Integradora"]

        doc = EquipmentDocument(
            integrador_id=ctx.integrador_id,
            category=category,
            brand=brand.strip(),
            model_name=model_name.strip(),
            power_label=power_label.strip(),
            inmetro_registry=inmetro_registry.strip(),
            datasheet_filename=ds_name,
            datasheet_url=ds_url,
            inmetro_filename=inm_name,
            inmetro_url=inm_url,
            specs_json=parsed_specs,
            suppliers_json=parsed_suppliers,
            is_popular=False,
            popularity_rank=500,
            datasheet_source_type="custom_upload" if ds_url else "reference",
        )
        db.add(doc)
        db.flush()
        audit(db, ctx, "CREATE_CUSTOM_EQUIPMENT", doc, details=evidence)
        db.commit()
    except Exception:
        db.rollback()
        for url in (ds_url, inm_url):
            if url:
                delete_private_file(url)
        raise
    db.refresh(doc)
    return EquipmentDocumentResponse.model_validate(doc)


@router.delete("/equipment-library/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_equipment_document(
    doc_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> None:
    require_manager(ctx)
    doc = db.scalar(select(EquipmentDocument).filter_by(id=doc_id, integrador_id=ctx.integrador_id)
                    .with_for_update())
    if doc is None:
        raise HTTPException(403, "Equipamento indisponível para exclusão.")
    require_unlinked(db, ctx.integrador_id, doc)
    files = (doc.datasheet_url, doc.inmetro_url)
    audit(db, ctx, "DELETE_CUSTOM_EQUIPMENT", doc)
    db.delete(doc)
    db.commit()
    for url in files:
        delete_private_file(url)


# ==================== HOMOLOGAÇÃO & DOSSIÊ DO PROJETO ====================


def _maybe_degrade_homologation_preview(
    db: Session, project: Project, ctx: CurrentIntegradorContext, dossier: HomologationDossierResponse
) -> HomologationDossierResponse:
    from app.models.integrador import Integrador
    from app.services.entitlement_service import (
        degrade_homologation_for_preview,
        get_project_entitlement_status,
        should_watermark_project_preview,
    )

    integrador = db.get(Integrador, ctx.integrador_id)
    if integrador is None or should_watermark_project_preview(db, project=project, integrador=integrador):
        degrade_homologation_for_preview(dossier)
    elif not get_project_entitlement_status(db, project=project, integrador=integrador)["can_extract_dxf"]:
        limit_pdf_only_dossier(dossier)
    return dossier


@router.get("/projects/{project_id}/homologation", response_model=HomologationDossierResponse)
def get_project_homologation(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> HomologationDossierResponse:
    """Retorna memória de cálculo, checklist anti-reprovação e status do dossiê de homologação."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    dossier = evaluate_homologation_dossier(db, project, profile)
    return _maybe_degrade_homologation_preview(db, project, ctx, dossier)


def _validate_homologation_photo_refs(payload: HomologationConfigInput, integrador_id: str) -> None:
    from app.core.file_security import validate_tenant_asset_ref

    if payload.entrance_photo_url is not None:
        payload.entrance_photo_url = validate_tenant_asset_ref(payload.entrance_photo_url, integrador_id)
    if payload.breaker_photo_url is not None:
        payload.breaker_photo_url = validate_tenant_asset_ref(payload.breaker_photo_url, integrador_id)


@router.post("/projects/{project_id}/homologation/preview", response_model=HomologationDossierResponse)
def preview_project_homologation(
    project_id: str,
    payload: HomologationConfigInput,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> HomologationDossierResponse:
    """Recalcula em tempo real a memória de cálculo e o checklist anti-reprovação."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    _validate_homologation_photo_refs(payload, ctx.integrador_id)
    dossier = evaluate_homologation_dossier(db, project, profile, config_override=payload)
    return _maybe_degrade_homologation_preview(db, project, ctx, dossier)


@router.put("/projects/{project_id}/homologation/config", response_model=HomologationDossierResponse)
def save_project_homologation_config(
    project_id: str,
    payload: HomologationConfigInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> HomologationDossierResponse:
    """Persiste a configuração de homologação (UC, padrão de entrada, rateio, fotos e vínculos INMETRO)."""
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
    section = "cliente_uc" if requested_fields and set(requested_fields).issubset(
        {"uc_number", "consumer_class", "subgroup", "grid_voltage", "entrance_breaker_a", "inverter_phases", "entrance_environment", "generation_installed", "entrance_photo_url", "breaker_photo_url"}
    ) else "documentos_concessionaria"
    payload_sha = compute_payload_sha256(
        section,
        payload.model_dump(exclude_unset=True, exclude={"versao_base", "mutation_id"}, mode="json"),
    )

    def _read_hom_fields(proj: Project, fields: list[str]) -> dict:
        c = proj.homologation_config or {}
        vals = {}
        for f in fields:
            if f in ("uc_number", "consumer_class", "subgroup", "grid_voltage"):
                vals[f] = getattr(proj, f, None) or c.get(f, "")
            else:
                vals[f] = c.get(f)
        return vals

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section=section,
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_hom_fields,
    )
    if replay is not None:
        set_version_headers(response, project, replayed=True)
        return _maybe_degrade_homologation_preview(db, project, ctx, evaluate_homologation_dossier(db, project, profile))

    before_hom_vals = _read_hom_fields(project, requested_fields)
    _validate_homologation_photo_refs(payload, ctx.integrador_id)
    from app.services.invoice_merge import _read_current_values, record_manual_changes
    from app.services.canonical_source import apply_canonical_update
    before = _read_current_values(project)
    saved_cfg = project.homologation_config or {}
    old_uc = str(getattr(project, "uc_number", None) or saved_cfg.get("uc_number") or "").strip()
    if (
        "uc_number" in payload.model_fields_set
        and payload.uc_number.strip() != old_uc
        and (old_uc or saved_cfg.get("localizacao_v1"))
    ):
        from app.services.bom_service import refresh_energy
        invalidate(project)
        refresh_energy(project)
    active_module = module_for(project.utility_company)
    is_energisa = bool(active_module is not None and active_module.ID.startswith("energisa"))
    from app.schemas.homologation import ENERGISA_ONLY_CONFIG_KEYS, ENERGISA_ONLY_ENTRY_FIELDS

    updates = payload.model_dump(exclude_unset=True, mode="json")
    if "grid_voltage" in updates and updates["grid_voltage"] is None:
        updates["grid_voltage"] = ""
    if not is_energisa:
        for eng_field in ENERGISA_ONLY_CONFIG_KEYS:
            updates.pop(eng_field, None)
    forms = (updates.get("official_forms") or {}) if is_energisa else {}
    survey = (updates.get("site_survey") or {}) if is_energisa else {}
    canonical_in = {**updates}
    if is_energisa:
        canonical_in["loads"] = forms.get("loads")
        canonical_in["declarations"] = forms.get("declarations")
        canonical_in["grounding"] = {
            "earth_mm2": survey.get("earth_mm2", forms.get("earth_mm2")),
            "resistance_ohm": survey.get("resistance"),
            "rods": survey.get("rods"),
        }
    apply_canonical_update(project, canonical_in)
    dossier = evaluate_homologation_dossier(db, project, profile, config_override=payload)

    previous_cfg = dict(project.homologation_config or {})
    existing_cfg = dict(previous_cfg)
    allowed_entry_keys = set(EntryData.model_fields)
    if not is_energisa:
        allowed_entry_keys -= {"site_survey", "include_trifilar", *ENERGISA_ONLY_ENTRY_FIELDS}
    existing_cfg.update(payload.model_dump(exclude_unset=True, include=allowed_entry_keys))
    if not is_energisa:
        for eng_key in ENERGISA_ONLY_CONFIG_KEYS:
            existing_cfg.pop(eng_key, None)
    existing_cfg.update(
        {
            "uc_number": dossier.uc_number,
            "consumer_class": dossier.consumer_class,
            "subgroup": dossier.subgroup,
            "entrance_breaker_a": dossier.declared_entrance_breaker_a,
            "inverter_phases": dossier.inverter_phases,
            "grid_voltage": dossier.grid_voltage,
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
    )
    if is_energisa:
        existing_cfg["mono_fv_single_pole"] = dossier.mono_fv_single_pole
        if dossier.official_forms:
            existing_cfg.pop("official_forms_draft", None)
            existing_cfg["official_forms"] = dossier.official_forms.model_dump(mode="json")
        else:
            existing_cfg.pop("official_forms", None)
            if payload.official_forms_draft is not None:
                existing_cfg["official_forms_draft"] = payload.official_forms_draft.model_dump(mode="json")
            elif "official_forms_draft" in payload.model_fields_set:
                existing_cfg.pop("official_forms_draft", None)

    from app.services.attachment_retention import (
        PHOTO_KINDS,
        archive_replaced_version,
        cap_photo_history_with_evicted,
        drain_project_pending_purges,
        enqueue_evicted_photo_purges,
        owns_project_key,
    )
    from app.services.storage_service import extract_storage_key_from_ref
    from app.services.utility_modules.neo_gd import retention

    is_elektro_now = project.utility_company == "Neoenergia Elektro"
    needs_purge = False
    for photo_field, photo_kind in (("entrance_photo_url", "entrance_photo"), ("breaker_photo_url", "breaker_photo")):
        old_ref = previous_cfg.get(photo_field)
        new_ref = existing_cfg.get(photo_field)
        if old_ref and old_ref != new_ref:
            neo_photos = dict(existing_cfg.get("neo_photos") or {})
            if prior := neo_photos.pop(photo_kind, None):
                existing_cfg["neo_photos"] = neo_photos
                gf_state = dict(existing_cfg.get("guided_flow") or {})
                retention.archive(db, ctx, project, gf_state, [prior])
                existing_cfg["guided_flow"] = gf_state
                needs_purge = needs_purge or bool(gf_state.get("pending_purges"))
            else:
                old_key = extract_storage_key_from_ref(str(old_ref))
                if old_key and owns_project_key(project, photo_kind, old_key):
                    gf_state = dict(existing_cfg.get("guided_flow") or {})
                    archive_replaced_version(
                        db, ctx, project, gf_state,
                        [{"doc_kind": photo_kind, "storage_key": old_key}],
                        history_key="attachment_history",
                        audit_action="ATTACHMENT_HISTORY_PURGED",
                        allowed_kinds=PHOTO_KINDS,
                    )
                    existing_cfg["guided_flow"] = gf_state
                    needs_purge = needs_purge or bool(gf_state.get("pending_purges"))
                else:
                    kept_hist, evicted_hist = cap_photo_history_with_evicted(
                        existing_cfg, photo_kind, {"file_url": str(old_ref)}
                    )
                    existing_cfg["photo_history"] = kept_hist
                    if enqueue_evicted_photo_purges(db, ctx, project, existing_cfg, evicted_hist):
                        needs_purge = True

    # Não promova a sugestão exibida no estudo a medição declarada.
    for key in ("min_ambient_temp_c", "dc_cable_distance_m", "ac_cable_distance_m"):
        if key not in updates and key not in (project.homologation_config or {}):
            existing_cfg.pop(key, None)
    existing_cfg["study_defaults"] = [
        key for key in existing_cfg.get("study_defaults", []) if key not in updates
    ]
    project.homologation_config = existing_cfg

    survey_data = (
        existing_cfg.get("site_survey")
        if is_energisa and isinstance(existing_cfg.get("site_survey"), dict)
        else {}
    )
    canonical_payload = {
        "uc_number": dossier.uc_number,
        "consumer_class": dossier.consumer_class,
        "subgroup": dossier.subgroup,
        "grid_voltage": dossier.grid_voltage,
    }
    if survey_data:
        canonical_payload["grounding"] = {
            "earth_mm2": survey_data.get("earth_mm2"),
            "rods": survey_data.get("rods"),
            "resistance_ohm": survey_data.get("resistance"),
        }
    apply_canonical_update(project, canonical_payload)
    record_manual_changes(project, before, ctx.usuario_id)
    from app.services.engineering_engine import sync_project_engineering_result

    sync_project_engineering_result(project, db=db)
    after_hom_vals = _read_hom_fields(project, requested_fields)
    changed_fields = [
        f for f in requested_fields if f not in before_hom_vals or before_hom_vals.get(f) != after_hom_vals.get(f)
    ] or requested_fields
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section=section,
        changed_fields=changed_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_hom_fields,
    )
    db.commit()
    if needs_purge:
        drain_project_pending_purges(
            db,
            ctx,
            project_id,
            delete_fn=retention.delete_private_file if is_elektro_now else delete_private_file,
        )
    db.refresh(project)
    dossier.project_versao = int(project.versao)
    set_version_headers(response, project)
    return _maybe_degrade_homologation_preview(db, project, ctx, dossier)


@router.post("/projects/{project_id}/homologation/photo/{photo_type}")
async def upload_homologation_photo(
    project_id: str,
    photo_type: Literal["entrance_photo", "breaker_photo"],
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict[str, str]:
    """Faz upload privado da foto do Padrão de Entrada ou Disjuntor Geral sob tenants/{tid}/projetos/{pid}/."""
    from app.services.attachment_retention import (
        PHOTO_KINDS,
        archive_replaced_version,
        cap_photo_history_with_evicted,
        drain_project_pending_purges,
        enqueue_evicted_photo_purges,
        enqueue_pending_purges,
        owns_project_key,
    )
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        precheck_version_only,
        set_version_headers,
    )
    from app.services.quota_service import record_usage_event
    from app.services.storage_service import extract_storage_key_from_ref
    from app.services.utility_modules.neo_gd import retention

    cc = extract_concurrency_context(request)
    photo_field = "entrance_photo_url" if photo_type == "entrance_photo" else "breaker_photo_url"
    requested_fields = [photo_field]
    payload_sha = compute_payload_sha256("cliente_uc", {"photo_type": photo_type, "filename": file.filename or ""})

    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    if project.anonimizado_lgpd:
        raise HTTPException(409, "Projeto anonimizado.")
    replay_pre = precheck_version_only(
        db, project, ctx, cc=cc, section="cliente_uc", requested_fields=requested_fields, payload_sha256=payload_sha
    )
    if replay_pre is not None:
        cfg_rep = project.homologation_config or {}
        set_version_headers(response, project, replayed=True)
        return {
            "photo_type": photo_type,
            "file_url": str(cfg_rep.get(photo_field) or ""),
            "original_filename": file.filename or "",
            "project_versao": str(project.versao),
        }
    is_elektro = project.utility_company == "Neoenergia Elektro"
    if is_elektro:
        version = retention.upload_version(project, photo_type)
    else:
        cfg_prev = project.homologation_config or {}
        version = (project.updated_at, project.utility_company, cfg_prev.get(photo_field))

    saved = await save_uploaded_file(
        file,
        db=db,
        category=photo_type,
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    file_url = str(saved["file_url"])
    new_key = str(saved["storage_key"])
    new_sha = hashlib.sha256(saved["raw_bytes"]).hexdigest()

    try:
        # Mantém a ordem canônica quota:storage -> projects FOR UPDATE em todas as distribuidoras.
        db.expire_all()
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        if project.anonimizado_lgpd:
            raise HTTPException(409, "Projeto anonimizado.")
        replay = check_concurrency_or_replay(
            db, project, ctx, cc=cc, section="cliente_uc", requested_fields=requested_fields, payload_sha256=payload_sha
        )
        if replay is not None:
            delete_private_file(new_key, missing_ok=True)
            cfg_rep = project.homologation_config or {}
            set_version_headers(response, project, replayed=True)
            return {
                "photo_type": photo_type,
                "file_url": str(cfg_rep.get(photo_field) or ""),
                "original_filename": str(saved["original_filename"]),
                "project_versao": str(project.versao),
            }
        is_elektro_now = project.utility_company == "Neoenergia Elektro"
        if is_elektro != is_elektro_now:
            raise HTTPException(409, "A distribuidora mudou durante o envio. Reabra a etapa.")
        if is_elektro_now:
            current_version = retention.upload_version(project, photo_type)
        else:
            cfg_now = project.homologation_config or {}
            current_version = (project.updated_at, project.utility_company, cfg_now.get(photo_field))
        if current_version != version:
            raise HTTPException(409, "O projeto mudou durante o envio. Reabra a etapa.")

        cfg = dict(project.homologation_config or {})
        state = dict(cfg.get("guided_flow") or {})
        if is_elektro_now:
            photos = dict(cfg.get("neo_photos") or {})
            if prior := photos.get(photo_type):
                retention.archive(db, ctx, project, state, [prior])
                cfg["guided_flow"] = state
            photos[photo_type] = {
                "doc_kind": photo_type,
                "storage_key": new_key,
                "sha256": new_sha,
                "file_size": saved["file_size"],
            }
            cfg["neo_photos"] = photos
        else:
            old_url = cfg.get(photo_field)
            if old_url:
                old_key = extract_storage_key_from_ref(str(old_url))
                if old_key and owns_project_key(project, photo_type, old_key):
                    archive_replaced_version(
                        db, ctx, project, state,
                        [{"doc_kind": photo_type, "storage_key": old_key}],
                        history_key="attachment_history",
                        audit_action="ATTACHMENT_HISTORY_PURGED",
                        allowed_kinds=PHOTO_KINDS,
                        delete_fn=delete_private_file,
                    )
                    cfg["guided_flow"] = state
                else:
                    kept_hist, evicted_hist = cap_photo_history_with_evicted(
                        cfg, photo_type, {"file_url": str(old_url)}
                    )
                    cfg["photo_history"] = kept_hist
                    enqueue_evicted_photo_purges(db, ctx, project, cfg, evicted_hist)
        cfg[photo_field] = file_url
        project.homologation_config = cfg
        finalize_project_mutation(
            db, project, ctx, cc=cc, section="cliente_uc", changed_fields=requested_fields, payload_sha256=payload_sha
        )
        record_usage_event(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            operation="upload",
            bytes_processed=int(saved["file_size"] or 0),
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        try:
            removed = delete_private_file(new_key, missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            current = get_owned_project_or_403(db, project_id, ctx, lock=True)
            enqueue_pending_purges(
                db, ctx, current,
                [{"storage_key": new_key, "doc_kind": photo_type, "sha256": new_sha, "reason": "photo_rollback_failed"}],
            )
            db.commit()
        raise

    drain_project_pending_purges(
        db,
        ctx,
        project_id,
        delete_fn=retention.delete_private_file if is_elektro_now else delete_private_file,
    )
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPLOAD_HOMOLOGATION_PHOTO",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"photo_type": photo_type, "storage_key": new_key},
    )

    set_version_headers(response, project)
    return {
        "photo_type": photo_type,
        "file_url": file_url,
        "original_filename": str(saved["original_filename"]),
        "project_versao": str(project.versao),
    }


def _record_saved_generation(db, project, profile, key, payload):
    from app.services.guided_flow_service import record_artifact_generation

    # Uma simulação com alterações efêmeras não atualiza os artefatos da versão salva.
    if payload is not None and payload.model_fields_set:
        return
    generated = ((project.homologation_config or {}).get("guided_flow") or {}).get("generated_fingerprints") or {}
    if key != "dossie" or not any(name.startswith("documento_") for name in generated):
        record_artifact_generation(project, profile, key, db=db)
        return

    # O pacote completo substitui os avulsos, inclusive os de distribuidoras anteriores.
    # Não marca um desenho do editor como regenerado. Grava uma só vez sem alterar a versão.
    from app.services.project_concurrency import persist_artifact_fingerprint_without_bump

    record_artifact_generation(project, profile, key)
    config = dict(project.homologation_config)
    state = dict(config["guided_flow"])
    state["generated_fingerprints"] = {
        name: fp for name, fp in state["generated_fingerprints"].items() if not name.startswith("documento_")
    }
    db.expire(project, ["homologation_config"])
    persist_artifact_fingerprint_without_bump(db, project, {**config, "guided_flow": state})


@router.post("/projects/{project_id}/homologation/document/{doc_key}")
@generation_endpoint
def download_individual_homologation_pdf(
    project_id: str,
    doc_key: Literal["memorial", "access_form", "procuracao", "plaque", "datasheets", "official_sheet", "official_print", "official_compensation", "cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1", "cpfl_anexo_g2", "cpfl_portal_mirror", "cad_pdf", "cad_dxf", "site_pdf", "site_dxf", "tri_pdf", "tri_dxf"],
    payload: HomologationConfigInput | None = None,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Baixa individualmente qualquer documento PDF do dossiê de homologação."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        commit_extraction_and_record,
        confirm_header_enabled,
        preflight_extraction_entitlement,
    )
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    from app.services.ess_review import is_ess
    if is_ess(project.utility_company) and payload and payload.model_fields_set:
        raise HTTPException(422, "CONFIG_NAO_SALVA · Salve e revise os dados da ESS antes de gerar o documento.")
    active_module = module_for(project.utility_company)
    if doc_key.startswith("cpfl_") and payload and _merge_config(project, payload) != _merge_config(project, None):
        raise HTTPException(422, "CPFL_CONFIG_NAO_SALVA · Salve os dados antes de exportar os anexos.")
    is_print = doc_key == "official_print" or (
        doc_key in ("access_form", "memorial")
        and active_module is not None
        and active_module.ID.startswith("energisa")
    )
    op_kind = "cad" if doc_key.startswith(("cad_", "site_", "tri_")) else ("libreoffice" if is_print else "pdf")
    _EDITABLE_HOMOLOGATION_DOC_KEYS = frozenset(
        {
            "cad_dxf",
            "site_dxf",
            "tri_dxf",
            "official_sheet",
            "cpfl_anexo_e",
            "cpfl_anexo_f",
            "cpfl_anexo_g1",
            "cpfl_anexo_g2",
        }
    )
    requires_dxf = doc_key in _EDITABLE_HOMOLOGATION_DOC_KEYS
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=requires_dxf,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation=op_kind
    )
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)
    dossier = evaluate_homologation_dossier(db, project, profile, config_override=payload, verify_art_bytes=True)
    require_export(dossier)
    started = time.monotonic()
    try:
        with guarded_operation(op_kind, tenant=ctx.integrador_id):
            safe_code = project.code.replace("/", "-")

            media_type = "application/pdf"
            if doc_key.startswith("cpfl_"):
                from app.services.engineering_engine import compute_engineering_result
                from app.services.utility_modules.coordinates import format_sirgas_bundle
                from app.services.utility_modules.cpfl_gd import forms as cpfl_forms

                mod_doc, inv_doc = match_project_equipment_docs(
                    db,
                    project,
                    module_doc_id=(payload.module_doc_id if payload else None) or (project.homologation_config or {}).get("module_doc_id"),
                    inverter_doc_id=(payload.inverter_doc_id if payload else None) or (project.homologation_config or {}).get("inverter_doc_id"),
                )
                eng_cpfl = compute_engineering_result(
                    project, db=db, mod_doc=mod_doc, inv_doc=inv_doc,
                    config_override=payload.model_dump(exclude_unset=True) if payload else None,
                )
                coords_cpfl = format_sirgas_bundle(
                    dossier.latitude, dossier.longitude, confirmada=bool(dossier.latitude and dossier.longitude)
                )
                filename, pdf_bytes = cpfl_forms.generate_package_files(
                    project, _merge_config(project, payload), profile, dossier.sigla_distribuidora,
                    dossier, eng_cpfl, coords_cpfl, mod_doc=mod_doc, inv_doc=inv_doc, key=doc_key,
                    can_export_editables=preflight.allow_dxf,
                )
                if filename.lower().endswith(".docx"):
                    media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                elif filename.lower().endswith(".xlsx"):
                    media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            elif doc_key in ("site_pdf", "site_dxf"):
                from app.services.utility_modules.energisa_anexos import board
                if not dossier.modulo_normativo or not dossier.site_survey:
                    raise HTTPException(422, "Informe o levantamento da entrada para gerar a prancha 03B.")
                dxf, drawing = board.generate(project, profile, dossier)
                if doc_key == "site_dxf":
                    filename, pdf_bytes, media_type = board.STEM + ".dxf", dxf, "image/vnd.dxf"
                else:
                    filename, pdf_bytes = board.STEM + ".pdf", drawing
            elif doc_key in ("cad_pdf", "cad_dxf", "tri_pdf", "tri_dxf"):
                if not dossier.modulo_normativo:
                    raise HTTPException(422, "Use o fluxo de diagramas da concessionária selecionada.")
                from app.services.homologation_service import generate_unifilar_pdf
                trifilar = doc_key.startswith("tri_")
                if trifilar and not dossier.include_trifilar:
                    raise HTTPException(422, "Selecione o trifilar de estudo na homologação.")
                stem = "03C_Trifilar" if trifilar else "03_Diagrama_Unifilar"
                dxf, drawing = generate_unifilar_pdf(project, profile, config_override=payload, trifilar=trifilar)
                if doc_key.endswith("_dxf"):
                    filename, pdf_bytes, media_type = stem + ".dxf", dxf, "image/vnd.dxf"
                else:
                    filename, pdf_bytes = stem + ".pdf", drawing
            elif doc_key.startswith("official_") or (dossier.official_forms and doc_key in ("access_form","memorial")):
                module = module_for(project.utility_company)
                if not module or not dossier.official_forms:
                    raise HTTPException(422, "Modelo oficial não aplicável ao projeto.")
                key = "official_print" if doc_key in ("access_form","memorial") else doc_key
                filename, pdf_bytes = module.forms.generate(project, _merge_config(project, payload), dossier.sigla_distribuidora, key)
                if key == "official_sheet":
                    media_type = "application/vnd.ms-excel.sheet.macroEnabled.12"
            elif doc_key == "memorial":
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
                if dossier.sigla_distribuidora == "NEO-ELEKTRO" and dossier.apto_para_protocolo:
                    from weasyprint.text.fonts import FontConfiguration
                    from app.services.utility_modules.neo_gd import documents as neo_docs
                    pdf_bytes = neo_docs.equipment_index(dossier, FontConfiguration())
                else:
                    mod_doc, inv_doc = match_project_equipment_docs(
                        db,
                        project,
                        module_doc_id=(payload.module_doc_id if payload else None) or (project.homologation_config or {}).get("module_doc_id"),
                        inverter_doc_id=(payload.inverter_doc_id if payload else None) or (project.homologation_config or {}).get("inverter_doc_id"),
                    )
                    pdf_bytes = build_datasheets_and_inmetro_bundle_pdf(project, mod_doc, inv_doc)
                filename = f"05_Datasheets_e_Inmetro_{safe_code}.pdf"
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Erro ao gerar documento '%s' do projeto %s", doc_key, project_id)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao gerar documento '{doc_key}'.",
        ) from exc

    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="homologation_document",
        artifact_key=doc_key,
        payload_bytes=pdf_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=requires_dxf,
    )
    _record_saved_generation(db, project, profile, f"documento_{doc_key}", payload)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation=op_kind,
        bytes_processed=len(pdf_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_HOMOLOGATION_DOCUMENT",
        entidade="dossie",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"doc_key": doc_key, "filename": filename},
    )

    return Response(
        content=pdf_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "X-Homologation-Filename": quote(filename),
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/projects/{project_id}/homologation/manifest")
def get_project_homologation_manifest(
    project_id: str,
    export_mode: Literal["estudo", "pronto"] = Query(default="estudo"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict:
    """Retorna o manifesto verificável do dossiê (versões, hashes de templates, equipamentos, alertas e conferência cruzada)."""
    from app.services.art_service import build_art_draft
    from app.services.dossier_crosscheck import run_dossier_crosscheck
    from app.services.dossier_manifest import build_dossier_manifest, export_manifest
    from app.services.engineering_engine import compute_engineering_result
    from app.services.financial_engine import build_commercial_proposal_analysis

    project = get_owned_project_or_403(db, project_id, ctx)
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    dossier = evaluate_homologation_dossier(db, project, profile)
    eng = compute_engineering_result(project, db=db)
    art_draft = build_art_draft(project, profile, eng=eng)
    proposal = build_commercial_proposal_analysis(project)
    crosscheck = run_dossier_crosscheck(project, dossier, eng, art_draft, proposal)
    manifest = build_dossier_manifest(
        project,
        profile,
        dossier,
        eng,
        crosscheck,
        export_mode=export_mode,
        approved_by=ctx.usuario_nome or ctx.usuario_id,
    )
    return export_manifest(manifest)


def _check_export(db, project, profile, mode, payload):
    from app.services.dossier_manifest import reject_unsaved_export
    from app.services.guided_flow_service import build_guided_flow_response

    reject_unsaved_export(mode, payload)
    if mode != "pronto":
        return
    review = build_guided_flow_response(db, project, profile).revisao_final
    if review.bloqueado_exportacao_pronto:
        reasons = list(review.motivos_pronto)
        has_allocation_error = any(reason.startswith("ESS_RATEIO ·") for reason in reasons)
        reasons.extend(
            f"{p.codigo} · {p.titulo}" for p in review.pendencias
            if p.severidade in {"erro_grave", "pendencia"}
            and not (has_allocation_error and p.codigo == "CHK_CREDIT_ALLOCATION")
        )
        raise HTTPException(422, list(dict.fromkeys(reasons)))


@router.post("/projects/{project_id}/homologation/dossier/zip")
@generation_endpoint
def download_homologation_zip(
    project_id: str,
    payload: HomologationConfigInput | None = None,
    export_mode: Literal["estudo", "pronto"] = Query(default="estudo"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_declaracao: Literal["revisao-tecnica-v1"] = Header(...),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Gera e devolve o Dossiê Completo (.ZIP) padronizado para upload nos portais das concessionárias."""
    import time
    from app.core.resource_guards import guarded_operation
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        commit_extraction_and_record,
        confirm_header_enabled,
        preflight_extraction_entitlement,
    )
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="zip"
    )
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)

    _check_export(db, project, profile, export_mode, payload)
    started = time.monotonic()
    try:
        with guarded_operation("zip", tenant=ctx.integrador_id):
            zip_bytes, zip_name = generate_homologation_zip(
                db,
                project,
                profile,
                config_override=payload,
                export_mode=export_mode,
                approved_by=ctx.usuario_nome or ctx.usuario_id,
                declaration=x_declaracao,
                include_dxf=preflight.allow_dxf,
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Erro ao empacotar Dossiê .ZIP do projeto %s", project_id)
        raise HTTPException(
            status_code=500,
            detail="Erro ao empacotar Dossiê .ZIP.",
        ) from exc

    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="dossier_zip",
        artifact_key=export_mode,
        payload_bytes=zip_bytes,
        confirm_free_project=confirm_free,
    )
    _record_saved_generation(db, project, profile, "dossie", payload)
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="zip",
        bytes_processed=len(zip_bytes),
        duration_ms=int((time.monotonic() - started) * 1000),
        commit=False,
    )
    db.commit()

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_DOSSIER_ZIP",
        entidade="dossie",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "declaracao": x_declaracao,
            "export_mode": export_mode,
            "filename": zip_name,
            "size_bytes": len(zip_bytes),
        },
    )

    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zip_name}"',
            "X-Homologation-Filename": zip_name,
            "X-Project-Version": str(project.versao),
        },
    )


@router.post("/projects/{project_id}/homologation/dossier/unified-pdf")
@generation_endpoint
def download_homologation_unified_pdf(
    project_id: str,
    payload: HomologationConfigInput | None = None,
    export_mode: Literal["estudo", "pronto"] = Query(default="estudo"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_declaracao: Literal["revisao-tecnica-v1"] = Header(...),
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
    idempotency_key: str | None = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=128),
) -> Response:
    """Gera e devolve o Dossiê Unificado em PDF Único com capa e índice paginado."""
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        commit_extraction_and_record,
        confirm_header_enabled,
        preflight_extraction_entitlement,
    )

    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    base = generation_base(project, profile)

    try:
        with metered_operation(db, ctx, "pdf"):
            _check_export(db, project, profile, export_mode, payload)
            pdf_bytes, pdf_name = generate_unified_dossier_pdf(
                db, project, profile, config_override=payload, export_mode=export_mode,
                can_export_editables=preflight.allow_dxf,
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Erro ao gerar Dossiê Unificado PDF do projeto %s", project_id)
        raise HTTPException(
            status_code=500,
            detail="Erro ao gerar Dossiê Unificado PDF.",
        ) from exc

    # Libera transação de uso antes de abrir a sessão curta do livro (evita lock duplo no SQLite).
    db.commit()
    project, profile = lock_generated_base(db, project_id, ctx, base)
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="dossier_unified_pdf",
        artifact_key=export_mode,
        payload_bytes=pdf_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    _record_saved_generation(db, project, profile, "dossie", payload)
    db.commit()

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_DOSSIER_UNIFIED_PDF",
        entidade="dossie",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "declaracao": x_declaracao,
            "export_mode": export_mode,
            "filename": pdf_name,
            "size_bytes": len(pdf_bytes),
        },
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_name}"',
            "X-Homologation-Filename": pdf_name,
            "X-Project-Version": str(project.versao),
        },
    )
