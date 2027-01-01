from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.concessionarias import (
    ProjectDeliveryChecklistItem,
    ProjectDeliveryChecklistResponse,
    ProjectDeliveryChecklistUpdate,
)
from app.services.bt_entry import POLES
from app.services.utility_modules import module_for
from app.services.concessionarias_rules import DeliveryRequirementSpec, get_concessionaria_rule
from app.services.homologation_service import (
    _compute_available_power_kw,
    _default_entrance_breaker,
)
from app.services.equipment_library import equipment_documents_linked, match_project_equipment_docs


def _evaluate_auto_check(
    req: DeliveryRequirementSpec,
    *,
    project: Project,
    profile: TechnicalProfile | None,
    hom_cfg: dict[str, Any],
    power_within_limit: bool,
    has_module_doc: bool,
    has_inverter_doc: bool,
) -> tuple[bool, str, str]:
    """
    Avalia automaticamente a prontidão técnica de cada item do checklist da concessionária.
    Retorna (is_auto_verified, auto_status ['ok'|'warning'|'pending'], auto_detail).
    """
    from app.services.location import confirmed
    src = req.auto_check_source
    if src == "art_profile_ready":
        from app.services.art_service import build_art_draft
        from app.services.engineering_engine import compute_engineering_result
        from sqlalchemy.orm import object_session

        review = build_art_draft(
            project, profile, eng=compute_engineering_result(project, db=object_session(project)), check_file=False
        ).review
        ready = review["state"] == "conferido"
        return ready, "ok" if ready else "pending", review["message"]
    if src in ("coords_ready", "memorial_power_ok", "uc_and_form_ready") and (
        src != "uc_and_form_ready" or hom_cfg.get("uc_number")
    ):
        point = confirmed(project)
        if not point:
            return False, "pending", "Confirme a localização em Cliente e UC."
        if point["warnings"]:
            return False, "warning", "Revisar divergência geográfica registrada em Cliente e UC."
    module = module_for(get_concessionaria_rule(project.utility_company, preserve_legacy_key=False).utility_key)
    checklist_overrides = getattr(module, "CHECKLIST", None) or {}
    if module and src in checklist_overrides:
        return False, "warning", checklist_overrides[src]
    uc_number = str(hom_cfg.get("uc_number") or "").strip()
    entrance_photo = bool(hom_cfg.get("entrance_photo_url"))
    breaker_photo = bool(hom_cfg.get("breaker_photo_url"))
    remote = bool(hom_cfg.get("remote_self_consumption", False))
    allocations = hom_cfg.get("credit_allocations") or []
    alloc_sum = round(sum(float(a.get("percentage", 0) or 0) for a in allocations), 2)

    if src == "uc_and_form_ready":
        if uc_number:
            return True, "ok", f"UC {uc_number} preenchida · Formulário pronto para exportação no Dossiê."
        return False, "warning", "Formulário pré-preenchido — informe o Nº da UC na aba Homologação."

    if src == "cad_ready":
        return True, "ok", f"Pronto na aba Diagramas CAD (.DXF / .SVG) no padrão {project.utility_company}."

    if src == "memorial_power_ok":
        if power_within_limit:
            return True, "ok", f"Memorial validado ({project.inverter_power_kw:.1f} kW dentro do padrão de entrada)."
        return False, "warning", "Atenção: potência do inversor excede o disjuntor de entrada — verificar aumento de carga."

    if src == "inmetro_docs_linked":
        if has_module_doc and has_inverter_doc:
            return True, "ok", "Fichas e documentos aplicáveis vinculados. Confira a validade dos registros."
        if has_module_doc or has_inverter_doc:
            return False, "warning", ("Confira fabricante, código e ficha oficial do módulo." if not has_module_doc
                                      else "Confira a ficha e o INMETRO do inversor.")
        return False, "pending", "Confira as fichas oficiais dos modelos exatos e a comprovação INMETRO do inversor."

    if src == "client_doc_ready":
        has_doc = bool((project.client_document or "").strip())
        if has_doc:
            return True, "ok", "Procuração gerada com titular e CPF/CNPJ — falta apenas colher assinatura."
        return False, "warning", "Informe o CPF/CNPJ do titular para finalizar a Procuração automática."

    if src == "invoice_attached":
        has_inv = any(att.category == "invoice" for att in (project.attachments or []))
        if has_inv:
            return True, "ok", "Fatura anexada no projeto; lembre de juntar RG/CNH (ou Contrato Social PJ)."
        return False, "pending", "Anexe a fatura de energia e o documento com foto do titular."

    if src == "photos_uploaded":
        if entrance_photo and breaker_photo:
            return True, "ok", "Fotos do Padrão de Entrada e do Disjuntor Geral anexadas ao Memorial."
        if entrance_photo or breaker_photo:
            return False, "warning", "1 foto anexada — envie ambas (Padrão de Entrada + Disjuntor Geral)."
        return False, "pending", "Envie as fotos do Padrão e Disjuntor Geral na aba Homologação."

    if src == "plaque_ready":
        return True, "ok", "Arte da Placa de Advertência gerada automaticamente no Dossiê (.PDF)."

    if src == "coords_ready":
        if "cemig" in (project.utility_company or "").casefold():
            return False, "warning", "Validar a tolerância de 100 m com a referência cadastrada da Cemig. O CEP é aproximado."
        return True, "ok", "Padrão de entrada confirmado em SIRGAS 2000. Confira a planta de situação."

    if src == "credit_allocation_if_remote":
        if not remote:
            return True, "ok", "Autoconsumo local (sem rateio remoto) — anexo dispensado."
        if abs(alloc_sum - 100.0) <= 0.01 and len(allocations) > 0:
            return True, "ok", f"Lista de rateio validada com {len(allocations)} UC(s) somando 100%."
        return False, "warning", f"Autoconsumo remoto ativo: soma atual {alloc_sum:.1f}% (ajustar para 100%)."

    return False, "pending", "Confirme manualmente após concluir a etapa no portal da concessionária."


def build_project_delivery_checklist(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
) -> ProjectDeliveryChecklistResponse:
    """Monta o checklist lateral de entregas específico para a concessionária do projeto."""
    rule = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
    hom_cfg: dict[str, Any] = dict(project.homologation_config or {})
    manual_checked_set = set(str(c) for c in (hom_cfg.get("delivery_checklist_manual") or []))
    protocol_number = str(hom_cfg.get("delivery_protocol_number") or "")

    entrance_voltage_v = int(rule.v_tri if project.connection_type == "Trifásico" else rule.v_mono)
    module = module_for(rule.utility_key)
    if module:
        entrance_voltage_v = module.entry_voltage(module.CODES[rule.utility_key], hom_cfg.get("grid_voltage"), POLES[project.connection_type])
    entrance_breaker_a = int(hom_cfg.get("entrance_breaker_a") or _default_entrance_breaker(project, entrance_voltage_v))
    available_power_kw = _compute_available_power_kw(project.connection_type, entrance_voltage_v, entrance_breaker_a)
    power_within_limit = project.inverter_power_kw <= available_power_kw + 1e-6

    module_doc, inverter_doc = match_project_equipment_docs(
        db,
        project,
        module_doc_id=hom_cfg.get("module_doc_id"),
        inverter_doc_id=hom_cfg.get("inverter_doc_id"),
    )

    module_ready, inverter_ready = equipment_documents_linked(project, module_doc, inverter_doc)
    items: list[ProjectDeliveryChecklistItem] = []
    for req in rule.delivery_requirements:
        is_auto_ok, auto_status, auto_detail = _evaluate_auto_check(
            req,
            project=project,
            profile=profile,
            hom_cfg=hom_cfg,
            power_within_limit=power_within_limit,
            has_module_doc=module_ready,
            has_inverter_doc=inverter_ready,
        )
        manual_checked = req.code in manual_checked_set and req.auto_check_source not in (
            "coords_ready", "art_profile_ready", "inmetro_docs_linked",
        )
        # Itens manuais (ex: protocolo) só concluem com marcação manual; itens automáticos concluem via auto-check ou confirmação manual
        completed = manual_checked if req.auto_check_source == "manual_only" else (is_auto_ok or manual_checked)
        items.append(
            ProjectDeliveryChecklistItem(
                code=req.code,
                title=req.title,
                category=req.category,
                requirement_level=req.requirement_level,
                norm_ref=req.norm_ref,
                description=req.description,
                action_tab=req.action_tab,
                auto_check_source=req.auto_check_source,
                is_auto_verified=is_auto_ok and req.code != "art_trt",
                auto_status=auto_status,
                auto_detail=auto_detail,
                manual_checked=manual_checked,
                completed=completed,
            )
        )

    mandatory_items = [i for i in items if i.requirement_level == "obrigatorio"]
    mandatory_completed = sum(1 for i in mandatory_items if i.completed)
    total_completed = sum(1 for i in items if i.completed)
    progress_pct = round((mandatory_completed / len(mandatory_items)) * 100) if mandatory_items else 0

    return ProjectDeliveryChecklistResponse(
        project_id=project.id,
        project_code=project.code,
        utility_key=rule.utility_key,
        utility_display_name=rule.display_name,
        utility_group=rule.group_name,
        states=list(rule.states),
        norm_code=rule.norm_code,
        norm_title=rule.norm_title,
        portal_name=rule.portal_name,
        portal_url=rule.portal_url,
        budget_deadline_days=rule.budget_deadline_days,
        inspection_deadline_days=rule.inspection_deadline_days,
        requires_visible_ac_disconnect=rule.requires_visible_ac_disconnect,
        mandatory_completed=mandatory_completed,
        mandatory_total=len(mandatory_items),
        total_completed=total_completed,
        total_items=len(items),
        progress_percent=progress_pct,
        protocol_number=protocol_number,
        items=items,
    )


def update_project_delivery_checklist(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    payload: ProjectDeliveryChecklistUpdate,
    *,
    commit: bool = True,
) -> ProjectDeliveryChecklistResponse:
    """Atualiza marcações manuais e nº de protocolo do checklist lateral de entregas."""
    hom_cfg: dict[str, Any] = dict(project.homologation_config or {})
    current_manual = set(str(c) for c in (hom_cfg.get("delivery_checklist_manual") or []))

    if payload.manual_checked_codes is not None:
        current_manual = set(payload.manual_checked_codes)

    if payload.toggle_code:
        if payload.checked is True:
            current_manual.add(payload.toggle_code)
        elif payload.checked is False:
            current_manual.discard(payload.toggle_code)
        else:
            if payload.toggle_code in current_manual:
                current_manual.remove(payload.toggle_code)
            else:
                current_manual.add(payload.toggle_code)

    hom_cfg["delivery_checklist_manual"] = sorted(current_manual)

    if payload.protocol_number is not None:
        hom_cfg["delivery_protocol_number"] = payload.protocol_number.strip()

    project.homologation_config = hom_cfg
    db.add(project)
    if commit:
        db.commit()
        db.refresh(project)

    return build_project_delivery_checklist(db=db, project=project, profile=profile)
