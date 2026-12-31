from __future__ import annotations

import base64
import gc
import html
import io
import math
import zipfile
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from pypdf import PdfReader, PdfWriter
from app.services.utility_modules import code_for
from app.schemas.homologation import EntryData
from app.services.utility_modules import BY_SLUG, documents, module_for
from app.services.utility_modules.energisa_anexos import board
from app.services.location import confirmed, location_dxf, location_svg, read_site
from app.services.utility_modules.neo_gd import documents as neo_docs
from app.services.utility_modules.protocol import protocol_status, require_export
from sqlalchemy.orm import Session
from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration

from app.core.pdf_security import safe_weasyprint_url_fetcher
from app.api.v1.profile import _is_profile_complete
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import UnifilarRequest
from app.schemas.homologation import (
    ENERGISA_ONLY_CONFIG_KEYS,
    ComplianceCheckItem,
    DossierPackageFileItem,
    EngineeringCalculationSummary,
    EquipmentDocumentResponse,
    HomologationConfigInput,
    HomologationDossierResponse,
)
from app.services.bom_documents import appendix, protection, zip_materials
from app.services.art_service import build_art_draft
from app.services.art_evidence import attachment, inspect_stored, insert_reading_copy, public_summary, reuse_verified_pdf, verified_bytes
from app.services.bt_entry import POLES, review_entry
from app.services.canonical_source import resolve_applicant_is_holder
from app.services.normas_seed import utility_key_to_slug
from engine.unifilar import EQUATORIAL_BT, select_layout
from app.services.cad_service import _compute_strings, _supports_bt_sheet, generate_unifilar_bundle
from app.services.concessionarias_rules import ConcessionariaCadRule, get_concessionaria_rule
from app.services.equipment_library import (
    build_datasheets_and_inmetro_bundle_pdf,
    equipment_documents_linked,
    match_project_equipment_docs,
)
from app.services.engineering_engine import compute_engineering_result
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.pdf_service import _fmt_num, _load_upload_as_data_uri
from app.services.solar_engine import STANDARD_BREAKERS_A, inverter_phase_current

DEFAULT_ENTRANCE_BREAKERS_A: dict[str, int] = {
    "Monofásico": 50,
    "Bifásico": 63,
    "Trifásico": 63,
}


def _esc(val: str | None) -> str:
    return html.escape(val or "")


def compute_honest_status(
    *,
    bloqueios_exportacao: list[str] | tuple[str, ...],
    apto_para_protocolo: bool,
    art_blocked: bool = False,
) -> dict[str, str]:
    """Rótulo único honesto compartilhado por toda a jornada (StatusBar, Revisão final, Dossiê e Avançado)."""
    if bloqueios_exportacao:
        return {
            "codigo": "exportacao_bloqueada",
            "rotulo": "Estudo bloqueado — corrija erros graves antes de exportar",
            "tom": "error",
        }
    if apto_para_protocolo and not art_blocked:
        return {
            "codigo": "apto_protocolo",
            "rotulo": "Pronto para conferência final e protocolo",
            "tom": "ok",
        }
    return {
        "codigo": "estudo_exportavel",
        "rotulo": "Estudo exportável — não pronto para protocolo",
        "tom": "warning",
    }


def _default_entrance_breaker(project: Project, nominal_v: int) -> int:
    """Shim legado para delivery_checklist_service e projetos sem módulo normativo.

    Owner: AutoSolar Energisa migration. Nunca usar no fluxo oficial Energisa.
    """
    base = DEFAULT_ENTRANCE_BREAKERS_A.get(project.connection_type, 63)
    is_tri = project.connection_type == "Trifásico"
    needed_i = inverter_phase_current(project.inverter_power_kw, max(nominal_v, 1), is_tri)
    min_std = next((b for b in STANDARD_BREAKERS_A if b >= needed_i * 1.15), STANDARD_BREAKERS_A[-1])
    return max(base, min_std)


def _compute_available_power_kw(connection_type: str, nominal_v: int, entrance_breaker_a: int) -> float:
    if connection_type == "Trifásico":
        return round((math.sqrt(3) * nominal_v * entrance_breaker_a) / 1000.0, 2)
    return round((nominal_v * entrance_breaker_a) / 1000.0, 2)


def _merge_config(project: Project, config_override: HomologationConfigInput | None) -> HomologationConfigInput:
    saved = project.homologation_config or {}
    from app.services.canonical_source import read_canonical_source

    from app.services.ess_review import is_ess, checked_state
    if is_ess(project.utility_company):
        checked_state(saved)
    source = read_canonical_source(project)
    merged = dict(saved, uc_number=source.uc_number, consumer_class=source.consumer_class, subgroup=source.subgroup)
    if config_override is not None:
        merged.update(config_override.model_dump(exclude_unset=True))
    if (sizing := project.sizing_details or {}).get("bom"):
        for key in ("dc_cable_distance_m", "ac_cable_distance_m", "min_ambient_temp_c"):
            if key in sizing:
                merged.setdefault(key, sizing[key])
        for key in ("module_doc_id", "inverter_doc_id"):
            merged.setdefault(key, sizing.get("selected_" + key))
    from pydantic import ValidationError
    try:
        cfg = HomologationConfigInput(**merged)
    except ValidationError as exc:
        raise HTTPException(422, "Confira os dados salvos do formulário, da vistoria e do rateio.") from exc
    if "energisa" in project.utility_company.lower():
        from app.services.canonical_source import resolve_energisa_effective_forms
        return resolve_energisa_effective_forms(project, cfg)
    return cfg


def evaluate_homologation_dossier(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    config_override: HomologationConfigInput | None = None,
    *,
    verify_art_bytes: bool = False,
) -> HomologationDossierResponse:
    """Executa memória de cálculo completa, checklist anti-reprovação e montagem da estrutura do dossiê."""
    cfg = _merge_config(project, config_override)
    rule = get_concessionaria_rule(project.utility_company)
    proposal = build_commercial_proposal_analysis(project)
    strings = _compute_strings(project)

    sizing = project.sizing_details or {}
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_label = "220V / 380V" if nominal_v >= 380 else "127V / 220V"
    is_three_phase_inverter = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    entrance_voltage_v = int(rule.v_tri if project.connection_type == "Trifásico" else rule.v_mono)

    slug = utility_key_to_slug(get_concessionaria_rule(project.utility_company, preserve_legacy_key=False).utility_key)
    is_energisa = slug.startswith("energisa-")
    layout = select_layout(slug, "complete", rule.default_sheet, project.connection_type)
    module = BY_SLUG.get(slug)
    if not is_energisa:
        # Campos exclusivos da Energisa (incluindo legado salvo) nunca vazam para Neoenergia ou outros módulos.
        cfg.official_forms = cfg.official_forms_draft = cfg.site_survey = None
        cfg.include_trifilar = False
        cfg.ac_spd_side = None
        cfg.mono_fv_single_pole = False
        cfg.entrance_environment = None
        cfg.generation_installed = None
    if not module:
        for alloc in cfg.credit_allocations:
            alloc.document = ""
    entry = None
    if module:
        entrance_voltage_v = module.entry_voltage(code_for(module, slug), cfg.grid_voltage, POLES[project.connection_type])
    from app.services.canonical_source import is_grupo_b_subgroup

    if ((module or layout.render) and (not (layout.spec or {}).get("somente_estudo") or project.status == "modelo")
            and is_grupo_b_subgroup(cfg.subgroup) and sizing.get("inverter_type") == "string"
            and sizing.get("inverter_quantity") == 1 and sizing.get("breaker_specification")
            and sizing.get("nominal_voltage_v") and project.inverter_power_kw <= 75):
        entry = review_entry(project, slug, cfg.model_dump())
        voltage_label = entry.grid
        if cfg.grid_voltage and not module:
            fn, ff = map(int, cfg.grid_voltage.split("/"))
            entrance_voltage_v = fn if project.connection_type == "Monofásico" else ff
    # Vincula automaticamente Datasheets e Registros INMETRO da Biblioteca antes do EngineeringResult
    mod_doc, inv_doc = match_project_equipment_docs(
        db=db,
        project=project,
        module_doc_id=cfg.module_doc_id,
        inverter_doc_id=cfg.inverter_doc_id,
    )
    override_dict = config_override.model_dump(exclude_unset=True) if config_override else None
    if override_dict is not None and not is_energisa:
        for eng_key in ENERGISA_ONLY_CONFIG_KEYS:
            override_dict.pop(eng_key, None)
    eng = compute_engineering_result(
        project,
        db=db,
        config_override=override_dict,
        mod_doc=mod_doc,
        inv_doc=inv_doc,
    )

    art_draft = build_art_draft(project, profile, eng=eng, check_file=verify_art_bytes)
    review = art_draft.review
    nominal_v = eng.ac_circuit.nominal_voltage_v
    voltage_label = "220V / 380V" if nominal_v >= 380 else "127V / 220V"
    entrance_voltage_v = eng.ac_circuit.entrance_voltage_v
    if entry:
        voltage_label = entry.grid

    if cfg.entrance_breaker_a:
        entrance_breaker_a = eng.ac_circuit.entrance_breaker_a or cfg.entrance_breaker_a
        available_power_kw = eng.ac_circuit.available_power_kw or 0.0
        power_within_limit = eng.ac_circuit.power_within_limit
    elif module and getattr(module, "STRICT_STUDY_BLOCKING", False):
        entrance_breaker_a = 0
        available_power_kw = 0.0
        power_within_limit = False
    else:
        entrance_breaker_a = _default_entrance_breaker(project, entrance_voltage_v)
        available_power_kw = _compute_available_power_kw(project.connection_type, entrance_voltage_v, entrance_breaker_a)
        power_within_limit = project.inverter_power_kw <= available_power_kw + 1e-6

    rec_min_breaker = eng.ac_circuit.recommended_min_breaker_a
    max_series = eng.dc_circuit.max_series_modules
    voc_max_corrected = eng.dc_circuit.voc_max_corrected_v
    inverter_max_dc_v = eng.equipment.inverter_max_dc_v
    dc_limit = eng.dc_circuit.dc_voltage_limit_v
    voc_within_limit = eng.dc_circuit.voc_within_limit
    dc_design_current = eng.dc_circuit.dc_design_current_a
    dc_mm2 = eng.dc_circuit.dc_cable_section_mm2
    dc_ampacity_corr = float(eng.dc_circuit.dc_ampacity_corrected_a or 0.0)
    dc_dv_v = eng.dc_circuit.dc_voltage_drop_v
    dc_dv_pct = eng.dc_circuit.dc_voltage_drop_percent
    dc_formula = eng.dc_circuit.dc_formula_text
    ac_mm2 = eng.ac_circuit.ac_cable_section_mm2
    ac_nom_i = eng.ac_circuit.nominal_ac_current_a
    ac_design_i = eng.ac_circuit.design_ac_current_a
    ac_amp_base = eng.ac_circuit.ac_ampacity_base_a
    ac_amp_corr = eng.ac_circuit.ac_ampacity_corrected_a
    ac_dv_v = eng.ac_circuit.ac_voltage_drop_v
    ac_dv_pct = eng.ac_circuit.ac_voltage_drop_percent
    ac_formula = eng.ac_circuit.ac_formula_text

    module_model = str(sizing.get("module_model") or eng.equipment.module_model)
    breaker_spec = str(eng.ac_circuit.ac_breaker_spec or f"Disjuntor DIN {project.breaker_rating_a}A Curva C")
    if entry:
        breaker_spec = entry.breaker_spec
    dps_spec = str(sizing.get("dps_specification") or "DPS Classe II CA/CC")

    bom = sizing.get("bom")
    v = (bom or {}).get("values", {})
    grounding_spec = (
        eng.grounding_specification
        if bom or slug not in EQUATORIAL_BT
        else (
            "Conferir neutro na caixa de medição e haste da entrada (NT.00001, pp. 24–25). "
            "Dimensionar separadamente a malha de geração e o BEP (Anexo III, §8.5)."
        )
    )
    calculations = EngineeringCalculationSummary(
        nominal_voltage_v=nominal_v,
        voltage_label=voltage_label,
        entrance_breaker_a=entrance_breaker_a,
        available_power_kw=available_power_kw,
        inverter_power_kw=eng.inverter_power_kw,
        power_within_limit=power_within_limit,
        recommended_min_breaker_a=rec_min_breaker,
        module_model=module_model,
        module_power_wp=eng.equipment.module_power_wp,
        module_count=eng.equipment.module_count,
        system_power_kwp=eng.system_power_kwp,
        module_voc_stc_v=eng.equipment.module_voc_v,
        module_vmpp_stc_v=eng.equipment.module_vmpp_v,
        module_isc_stc_a=eng.equipment.module_isc_a,
        module_imp_stc_a=eng.equipment.module_imp_a,
        beta_voc_pct_c=eng.equipment.module_beta_voc,
        min_ambient_temp_c=cfg.min_ambient_temp_c,
        max_modules_in_series=max_series,
        voc_max_corrected_v=voc_max_corrected,
        inverter_max_dc_v=inverter_max_dc_v,
        dc_voltage_limit_v=dc_limit,
        voc_within_limit=voc_within_limit,
        dc_design_current_a=dc_design_current,
        dc_cable_section_mm2=dc_mm2,
        dc_cable_distance_m=cfg.dc_cable_distance_m,
        dc_ampacity_corrected_a=dc_ampacity_corr,
        dc_voltage_drop_v=dc_dv_v,
        dc_voltage_drop_pct=dc_dv_pct,
        dc_formula_text=dc_formula,
        ac_cable_section_mm2=ac_mm2,
        ac_cable_distance_m=cfg.ac_cable_distance_m,
        ac_nominal_current_a=round(ac_nom_i, 1),
        ac_design_current_a=ac_design_i,
        ac_breaker_rating_a=eng.ac_circuit.ac_breaker_rating_a,
        ac_breaker_specification=breaker_spec,
        ac_ampacity_base_a=ac_amp_base,
        ac_correction_factor=eng.ac_circuit.ac_correction_factor,
        ac_ampacity_corrected_a=ac_amp_corr,
        ac_voltage_drop_v=ac_dv_v,
        ac_voltage_drop_pct=ac_dv_pct,
        ac_formula_text=ac_formula,
        dps_specification=dps_spec,
        grounding_specification=grounding_spec,
        hsp_annual_avg=proposal.hsp_annual_avg,
        detected_location=proposal.detected_location,
        irradiation_detail=proposal.irradiation_detail,
        irradiation_source=proposal.irradiation_source,
        annual_generation_kwh=proposal.annual_generation_year1_kwh,
        avg_monthly_generation_kwh=proposal.avg_monthly_generation_kwh,
    )

    # ===== CHECKLIST ANTI-REPROVAÇÃO AUTOMÁTICO (4 GRUPOS: bloqueia_exportacao, bloqueia_protocolo, confirmacao_rt, informacao) =====
    checklist: list[ComplianceCheckItem] = []

    # 1. P_geração <= P_disponibilizada (REN 1.000/2021 & Lei 14.300)
    if power_within_limit:
        checklist.append(
            ComplianceCheckItem(
                code="POWER_LIMIT",
                title="Potência de Geração ≤ Potência Disponibilizada",
                status="ok",
                bucket="informacao",
                detail=(
                    f"Inversor {_fmt_num(project.inverter_power_kw, 2)} kW ≤ Padrão {entrance_breaker_a}A "
                    f"({_fmt_num(available_power_kw, 2)} kW disponibilizados em {project.connection_type})."
                ),
                target_etapa="cliente_uc",
                target_field="entrance_breaker_a",
            )
        )
    else:
        checklist.append(
            ComplianceCheckItem(
                code="POWER_LIMIT",
                title="Aumento de Carga Obrigatório (P_geração > P_disponibilizada)",
                status="error",
                bucket="bloqueia_protocolo",
                detail=(
                    f"A potência nominal do inversor ({_fmt_num(project.inverter_power_kw, 2)} kW) excede a potência "
                    f"disponibilizada pelo disjuntor geral de {entrance_breaker_a}A ({_fmt_num(available_power_kw, 2)} kW)."
                ),
                recommendation=(
                    f"Solicite aumento de carga junto à {project.utility_company} (disjuntor geral mínimo recomendado: "
                    f"{rec_min_breaker}A) antes do protocolo de acesso."
                ),
                action_label="Revisar disjuntor geral",
                target_etapa="cliente_uc",
                target_field="entrance_breaker_a",
            )
        )

    # 2. ART/TRT emitida no conselho (separa ausente, divergente, indisponível, manual/revisar e conferida)
    art_state = str(review.get("state") or "ausente")
    if art_state == "ausente":
        checklist.append(
            ComplianceCheckItem(
                code="CROSS_DOC_CONSISTENCY",
                title="ART/TRT ausente",
                status="warning",
                bucket="bloqueia_protocolo",
                detail=review["message"],
                recommendation="Anexe o PDF emitido no conselho (CREA/CFT) na etapa RT e ART/TRT.",
                action_label="Anexar ART/TRT",
                target_etapa="rt_art",
            )
        )
    elif art_state == "divergente":
        checklist.append(
            ComplianceCheckItem(
                code="CROSS_DOC_CONSISTENCY",
                title="ART/TRT divergente do projeto",
                status="error",
                bucket="bloqueia_protocolo",
                detail=review["message"],
                recommendation="Corrija os dados de origem ou substitua o PDF da ART/TRT.",
                action_label="Corrigir divergência ART",
                target_etapa="rt_art",
            )
        )
    elif art_state == "indisponivel":
        checklist.append(
            ComplianceCheckItem(
                code="CROSS_DOC_CONSISTENCY",
                title="ART/TRT indisponível ou alterada",
                status="error",
                bucket="bloqueia_protocolo",
                detail=review["message"],
                recommendation="Reanexe o PDF íntegro emitido no conselho.",
                action_label="Reanexar ART/TRT",
                target_etapa="rt_art",
            )
        )
    elif art_state == "conferido":
        checklist.append(
            ComplianceCheckItem(
                code="CROSS_DOC_CONSISTENCY",
                title="ART/TRT conferida manualmente",
                status="ok",
                bucket="informacao",
                detail=review["message"],
                target_etapa="rt_art",
            )
        )
    else:
        checklist.append(
            ComplianceCheckItem(
                code="CROSS_DOC_CONSISTENCY",
                title="ART/TRT aguardando conferência manual",
                status="warning",
                bucket="confirmacao_rt",
                detail=review["message"],
                recommendation="Confira o PDF e registre a validação na etapa RT e ART/TRT.",
                action_label="Conferir ART/TRT",
                target_etapa="rt_art",
            )
        )

    # 3. Perfil Técnico Completo (RT completo é informação, nunca aviso)
    profile_ok = _is_profile_complete(profile)
    has_sig = bool(profile and profile.signature_url)
    has_rnp = bool(profile and profile.rnp and profile.rnp.strip())
    if module and not profile_ok:
        checklist.append(
            ComplianceCheckItem(
                code="TECHNICAL_PROFILE",
                title="Responsável técnico incompleto",
                status="error",
                bucket="bloqueia_protocolo",
                detail="Complete a identificação da empresa e o registro do RT em Meu Perfil Técnico.",
                action_label="Completar perfil técnico",
                target_etapa="rt_art",
            )
        )
    elif module and profile_ok:
        checklist.append(
            ComplianceCheckItem(
                code="TECHNICAL_PROFILE",
                title="Responsável técnico completo",
                status="ok",
                bucket="informacao",
                detail=(
                    f"RT {profile.engineer_name} ({profile.registration_number}"
                    f"{f' · RNP {profile.rnp}' if has_rnp else ''}). {module.ICP}"
                ),
                target_etapa="rt_art",
            )
        )
    elif profile_ok and has_sig:
        checklist.append(
            ComplianceCheckItem(
                code="TECHNICAL_PROFILE",
                title="Perfil Técnico (CREA/CFT, RNP e Assinatura)",
                status="ok",
                bucket="informacao",
                detail=(
                    f"RT {profile.engineer_name} ({profile.registration_number}"
                    f"{f' · RNP {profile.rnp}' if has_rnp else ''}) e assinatura digitalizada prontos."
                ),
                target_etapa="rt_art",
            )
        )
    else:
        checklist.append(
            ComplianceCheckItem(
                code="TECHNICAL_PROFILE",
                title="Campos Pendentes no Perfil Técnico",
                status="error" if not profile_ok else "warning",
                bucket="bloqueia_protocolo" if not profile_ok else "confirmacao_rt",
                detail="Faltam dados obrigatórios do Responsável Técnico ou assinatura PNG transparente.",
                recommendation="Complete os dados em 'Meu Perfil Técnico' no menu lateral antes de protocolar.",
                action_label="Abrir RT e ART/TRT",
                target_etapa="rt_art",
            )
        )

    # 4. Conformidade elétrica (CC até 3%, meta CA 2%).
    electrical_ok = voc_within_limit and dc_dv_pct <= 3.0 and ac_dv_pct <= 2.0
    checklist.append(
        ComplianceCheckItem(
            code="ELECTRICAL_NORMS",
            title="Voc máxima e quedas CC / CA",
            status="ok" if electrical_ok else "error",
            bucket="informacao" if electrical_ok else "bloqueia_exportacao",
            detail=(
                f"Voc_max = {_fmt_num(voc_max_corrected, 1)}V (limite CC {dc_limit}V) · "
                f"ΔV CC = {_fmt_num(dc_dv_pct, 2)}% · ΔV CA = {_fmt_num(ac_dv_pct, 2)}%."
            ),
            recommendation=None if electrical_ok else "Aumente a seção do condutor ou ajuste o número de módulos em série.",
            action_label=None if electrical_ok else "Revisar equipamentos",
            target_etapa="equipamentos",
        )
    )

    if not ac_design_i <= project.breaker_rating_a <= ac_amp_corr:
        checklist.append(
            ComplianceCheckItem(
                code="AC_AMPACITY",
                title="Coordenação da proteção CA",
                status="error",
                bucket="bloqueia_exportacao",
                detail=f"Projeto {ac_design_i:g} A · disjuntor {project.breaker_rating_a:g} A · cabo {ac_amp_corr:g} A.",
                recommendation="Revise a proteção e a seção no configurador de equipamentos. Exige-se Ib ≤ In ≤ Iz.",
                action_label="Revisar proteção CA",
                target_etapa="equipamentos",
            )
        )

    # Confira a soma das correntes das strings ligadas à mesma entrada MPPT.
    mppt_limit = eng.equipment.inverter_max_input_current_a
    parallel = max(Counter(s.mppt_index for s in strings).values(), default=1)
    mppt_current = eng.equipment.module_imp_a * (1 if eng.equipment.inverter_type == "micro" else parallel)
    if not bom and mppt_limit and mppt_current > float(mppt_limit):
        checklist.append(
            ComplianceCheckItem(
                code="MPPT_CURRENT",
                title="Corrente de entrada do MPPT",
                status="warning",
                bucket="confirmacao_rt",
                detail=(
                    f"Corrente de operação de {_fmt_num(mppt_current, 2)} A por MPPT, "
                    f"acima dos {_fmt_num(float(mppt_limit), 2)} A do inversor."
                ),
                recommendation="Revise a distribuição das strings e confira a corrente admissível no datasheet.",
                action_label="Revisar strings",
                target_etapa="equipamentos",
            )
        )

    if bom:
        for alert in bom["alerts"]:
            lvl = alert["level"]
            checklist.append(
                ComplianceCheckItem(
                    code="BOM_" + alert["code"],
                    title="Equipamentos",
                    status=lvl,
                    bucket="bloqueia_exportacao" if lvl == "error" else ("confirmacao_rt" if lvl == "warning" else "informacao"),
                    detail=alert["message"],
                    action_label="Revisar equipamentos" if lvl != "ok" else None,
                    target_etapa="equipamentos",
                )
            )
    if module and getattr(module, "STRICT_STUDY_BLOCKING", False):
        existing_codes = {item.code for item in checklist}
        skip_codes = {
            "DISJUNTOR_GERAL_AUSENTE",
            "POTENCIA_DISPONIVEL_EXCEDIDA",
            "VOC_EXCEDE_LIMITE",
            "QUEDA_TENSAO_CC_EXCEDIDA",
            "QUEDA_TENSAO_CA_EXCEDIDA",
            "COORDENACAO_CA_VIOLADA",
            "LIMITE_TABELA5_ESS",
        }
        for finding in eng.blockers:
            eng_code = f"ENG_{finding.code}"
            if finding.code in skip_codes or eng_code in existing_codes:
                continue
            checklist.append(
                ComplianceCheckItem(
                    code=eng_code,
                    title=finding.title,
                    status="error",
                    bucket="bloqueia_exportacao",
                    detail=f"{finding.detail} ({finding.norm_ref})",
                    recommendation=finding.uncertainty or "Corrija o parâmetro técnico antes de exportar.",
                    action_label="Corrigir parâmetro",
                    target_etapa="equipamentos",
                )
            )

    # 5. Datasheets e Certificados INMETRO (Portaria 140/2022) com modelos faltantes e destino exato
    has_mod_ok, has_inv_ok = equipment_documents_linked(project, mod_doc, inv_doc)
    inmetro_ok = has_mod_ok and has_inv_ok
    missing_models: list[str] = []
    if not has_mod_ok:
        missing_models.append(f"Módulo: {module_model or 'não identificado'}")
    if not has_inv_ok:
        missing_models.append(f"Inversor: {eng.equipment.inverter_model or 'não identificado'}")
    is_elektro = slug == "neoenergia-elektro"
    inmetro_target_etapa = "documentos_concessionaria" if is_elektro else "equipamentos"
    inmetro_target_subetapa = "neo_conferencia_docs" if is_elektro else None
    inmetro_action = "Anexar ficha/INMETRO em Conferir documentos" if is_elektro else "Vincular na Biblioteca de Equipamentos"
    inmetro_detail = (
        "Fichas e documentos aplicáveis vinculados. Confira a validade dos registros."
        if inmetro_ok
        else f"Modelo não verificado. Confira modelo exato, ficha oficial e registro INMETRO ativo para: {'; '.join(missing_models)}. Referências do catálogo não comprovam registro."
    )
    if bom:
        inmetro_detail += " Inversor principal · " + v["inmetro"]
    checklist.append(
        ComplianceCheckItem(
            code="INMETRO_DOCS",
            title="Datasheets e Registros INMETRO (Portaria 140/2022)",
            status="ok" if inmetro_ok else "warning",
            bucket="informacao" if inmetro_ok else "bloqueia_protocolo",
            detail=inmetro_detail,
            recommendation=None if inmetro_ok else (
                "Anexe os PDFs oficiais (datasheet + consulta INMETRO) no Bloco 2 (Conferir documentos)."
                if is_elektro
                else "Cadastre os PDFs oficiais na Biblioteca de Equipamentos."
            ),
            action_label=None if inmetro_ok else inmetro_action,
            target_etapa=inmetro_target_etapa,
            target_subetapa=inmetro_target_subetapa,
        )
    )

    # 6. Rateio de Créditos (quando Autoconsumo Remoto ativo)
    alloc_sum = round(sum(item.percentage for item in cfg.credit_allocations), 2)
    allows_residual = bool(module and getattr(module, "ALLOWS_RESIDUAL_BENEFICIARY_SUM", False))
    is_neo = slug.startswith("neoenergia-")
    # Formulários oficiais validam percentuais e titularidade no módulo específico.
    if cfg.remote_self_consumption and not cfg.official_forms:
        if module and code_for(module, slug) == "ESS":
            from app.services.utility_modules.energisa_anexos.compensation import allocation_summary

            balance, errors = allocation_summary(item.percentage for item in cfg.credit_allocations)
            if not cfg.credit_allocations:
                errors.append("Informe as beneficiárias.")
            checklist.append(
                ComplianceCheckItem(
                    code="CREDIT_ALLOCATION",
                    title="Rateio de créditos · Anexo III",
                    status="error" if errors else "ok",
                    bucket="bloqueia_protocolo" if errors else "informacao",
                    detail=" ".join(errors) if errors else (
                        f"Beneficiárias somam {_fmt_num(float(100 - balance), 2)}%. "
                        f"Resíduo de {_fmt_num(float(balance), 2)}% mantido na UC geradora."
                    ),
                    action_label="Ajustar rateio" if errors else None,
                    target_etapa="documentos_concessionaria",
                    target_field="credit_allocations",
                )
            )
        elif allows_residual and 0.0 < alloc_sum <= 100.05 and len(cfg.credit_allocations) > 0:
            residuo = max(0.0, round(100.0 - alloc_sum, 2))
            checklist.append(
                ComplianceCheckItem(
                    code="CREDIT_ALLOCATION",
                    title="Lista de Rateio de Créditos (Autoconsumo Remoto)",
                    status="ok",
                    bucket="informacao",
                    detail=(
                        f"{len(cfg.credit_allocations)} UC(s) beneficiária(s) somando {_fmt_num(alloc_sum, 1)}% "
                        f"(resíduo de {_fmt_num(residuo, 1)}% mantido na UC geradora)."
                    ),
                    target_etapa="documentos_concessionaria",
                    target_field="credit_allocations",
                )
            )
        elif abs(alloc_sum - 100.0) < 0.05 and len(cfg.credit_allocations) > 0:
            checklist.append(
                ComplianceCheckItem(
                    code="CREDIT_ALLOCATION",
                    title="Lista de Rateio de Créditos (Autoconsumo Remoto)",
                    status="ok",
                    bucket="informacao",
                    detail=f"{len(cfg.credit_allocations)} UC(s) beneficiária(s) somando exatamente 100,0%.",
                    target_etapa="documentos_concessionaria",
                    target_subetapa="neo_conferencia_docs" if is_elektro else None,
                    target_field="credit_allocations",
                )
            )
        else:
            expected_msg = (
                "até 100,0% (com resíduo na geradora)"
                if allows_residual
                else (
                    "exatamente 100,0% nas beneficiárias (sem resíduo na geradora) e mesma titularidade CPF/CNPJ"
                    if is_neo
                    else "exatamente 100,0%"
                )
            )
            checklist.append(
                ComplianceCheckItem(
                    code="CREDIT_ALLOCATION",
                    title="Soma do Rateio de Créditos Inválida" if allows_residual else "Soma do Rateio de Créditos Divergente de 100%",
                    status="error",
                    bucket="bloqueia_protocolo",
                    detail=f"Soma atual das UCs beneficiárias: {_fmt_num(alloc_sum, 1)}% (exigido {expected_msg}).",
                    recommendation="Ajuste os percentuais na etapa de rateio (beneficiárias).",
                    action_label="Ajustar rateio",
                    target_etapa="documentos_concessionaria",
                    target_subetapa="neo_conferencia_docs" if is_elektro else None,
                    target_field="credit_allocations",
                )
            )

    # 7. Anexo Fotográfico (natureza da exigência declarada por módulo)
    photos_count = int(bool(cfg.entrance_photo_url)) + int(bool(cfg.breaker_photo_url))
    if is_elektro:
        photo_detail = (
            "Fotos do Padrão de Entrada e do Disjuntor Geral anexadas ao Memorial."
            if photos_count == 2
            else f"{photos_count}/2 fotos anexadas (obrigatório no protocolo Neoenergia Elektro)."
        )
        photo_bucket = "informacao" if photos_count == 2 else "bloqueia_protocolo"
        photo_action = None if photos_count == 2 else "Enviar fotos na Etapa 1"
    else:
        photo_detail = (
            "Fotos do Padrão de Entrada e do Disjuntor Geral anexadas ao Memorial."
            if photos_count == 2
            else f"{photos_count}/2 fotos anexadas (opcional / recomendado — o Memorial inclui quadros prontos caso ainda não tenha fotografado)."
        )
        photo_bucket = "informacao"
        photo_action = None
    checklist.append(
        ComplianceCheckItem(
            code="SITE_PHOTOS",
            title="Anexo Fotográfico do Padrão de Entrada",
            status="ok" if photos_count == 2 else "warning",
            bucket=photo_bucket,
            detail=photo_detail,
            action_label=photo_action,
            target_etapa="cliente_uc",
            target_field="entrance_photo",
        )
    )

    if entry:
        bt_bucket = "bloqueia_exportacao" if entry.errors else ("confirmacao_rt" if entry.warnings else "informacao")
        bt_parts = [f"{project.connection_type}", f"{entry.grid}", f"Disjuntor {entrance_breaker_a} A" if entrance_breaker_a else "Disjuntor pendente"]
        if entry.errors:
            bt_parts.extend(entry.errors)
        elif entry.warnings:
            bt_parts.extend(entry.warnings)
        checklist.append(
            ComplianceCheckItem(
                code="BT_ENTRY",
                title="Fases, tensão e proteção de entrada",
                status="error" if entry.errors else ("warning" if entry.warnings else "ok"),
                bucket=bt_bucket,
                detail=" · ".join(p for p in bt_parts if p),
                recommendation="Validar a categoria e a proteção com o responsável técnico." if (entry.errors or entry.warnings) else None,
                action_label="Revisar padrão de entrada" if (entry.errors or entry.warnings) else None,
                target_etapa="cliente_uc",
                target_field="grid_voltage",
            )
        )
        if not cfg.entrance_breaker_a:
            power = next(item for item in checklist if item.code == "POWER_LIMIT")
            power.title = "Potência disponível estimada"
            power.status = "warning"
            power.bucket = "confirmacao_rt"
            power.detail = "Sem corrente informada. Conferir o disjuntor geral da UC."
            power.recommendation = None
            power.action_label = "Informar disjuntor geral"
        elif slug in EQUATORIAL_BT:
            power = next(item for item in checklist if item.code == "POWER_LIMIT")
            if power.status == "ok":
                power.status = "warning"
                power.bucket = "confirmacao_rt"
                power.title = "Confirmar o fator de potência da UC"
                power.detail = (
                    "Estimativa para FP unitário. Aplicar o fator de potência da instalação "
                    "antes de confirmar o limite em kW (NT.00020, p. 45)."
                )
    mod_scope_errs = (
        module.scope_errors(project, code_for(module, slug), cfg.model_dump())
        if module and hasattr(module, "scope_errors") and slug in getattr(module, "BY_SLUG", {})
        else []
    )
    supported = bool(
        module
        and layout.render
        and _supports_bt_sheet(
            project,
            UnifilarRequest(include_string_box=not bom or v["topology"] == "String Box CC externa"),
            strings,
            cfg.model_dump(),
        )
        and not mod_scope_errs
    )
    point = confirmed(project)
    if point and cfg.uc_number.strip() != read_site(project)["uc"]:
        raise HTTPException(422, "Salve a alteração da UC antes de exportar. A localização precisará de nova confirmação.")
    if not point or point["warnings"]:
        checklist.append(
            ComplianceCheckItem(
                code="LOCATION",
                title="Localização da UC",
                status="warning",
                bucket="bloqueia_protocolo",
                detail="Estudo · confirme ou revise a localização em Cliente e UC antes do protocolo.",
                action_label="Confirmar localização",
                target_etapa="cliente_uc",
                target_field="latitude",
            )
        )
    subgroup_pending = bool(cfg.consumer_class.strip() and not cfg.subgroup.strip())
    if subgroup_pending:
        checklist.append(
            ComplianceCheckItem(
                code="SUBGROUP_CONFIRMATION",
                title="Subgrupo tarifário pendente de confirmação",
                status="warning",
                bucket="bloqueia_protocolo",
                detail=(
                    f"A classe '{cfg.consumer_class}' está sem subgrupo confirmado "
                    "(ex.: B1/B2/B3/B4 ou Grupo A). Nenhum subgrupo foi inferido."
                ),
                recommendation="Confirme manualmente o subgrupo tarifário na etapa Cliente e UC antes de protocolar.",
                action_label="Confirmar subgrupo",
                target_etapa="cliente_uc",
                target_field="subgroup",
            )
        )
    protocol = protocol_status(project, module, slug, cfg, layout, entry, supported, art_draft.client_site, checklist)
    if module and module.ID == "cpfl/ged-15303-v13" and slug != "rge-sul":
        from app.services.utility_modules.coordinates import format_sirgas_bundle
        from app.services.utility_modules.cpfl_gd.native import pending, scope_issues
        coords = format_sirgas_bundle(point["lat"], point["lon"], confirmada=True) if point else {}
        data = cfg.model_dump()
        issues = scope_issues(project, data, code_for(module, slug))
        if issues:
            protocol["alertas_normativos"].append("Anexos CPFL indisponíveis · " + " ".join(issues))
        else:
            for annex, reasons in pending(project, data, coords).items():
                if reasons:
                    protocol["alertas_normativos"].append(f"Anexo {annex} · Pendências · " + ", ".join(reasons))
    if slug.startswith("neoenergia-") and module:
        from app.services.utility_modules.neo_gd.evidence import evaluate
        evaluate(
            protocol, project, profile, cfg, eng, checklist, entry, supported, review,
            not config_override or cfg == _merge_config(project, None),
        )
    if subgroup_pending:
        protocol["apto_para_protocolo"] = False
    if len((project.client_name or "").strip()) < 2:
        protocol["bloqueios_exportacao"].append(
            "Nome do titular/cliente ausente ou incompleto (rascunho). Informe ao menos 2 caracteres em Cliente e UC."
        )
        protocol["apto_para_protocolo"] = False
    if len((project.installation_address or "").strip()) < 5:
        protocol["bloqueios_exportacao"].append(
            "Endereço da instalação ausente ou incompleto (rascunho). Informe ao menos 5 caracteres em Cliente e UC."
        )
        protocol["apto_para_protocolo"] = False
    if module:
        if cfg.include_trifilar and hasattr(module, "trifilar_errors"):
            protocol["bloqueios_exportacao"].extend(module.trifilar_errors(
                project, strings, bool(bom and v.get("disconnect") == "Sim"), cfg.ac_spd_side
            ))
        forms = getattr(module, "forms", None)
        if forms is not None:
            forms.evaluate(project, cfg, protocol, calculations, strings, mod_doc, inv_doc)
    if config_override and module:
        for key in ("uc_number", "grid_voltage", "subgroup"):
            requested = getattr(config_override, key)
            if key in config_override.model_fields_set and requested and requested != getattr(cfg, key):
                protocol["bloqueios_exportacao"].append(f"{key} diverge da fonte canônica. Revise e salve a alteração.")
                protocol["apto_para_protocolo"] = False
    if review["blocked"]:
        protocol["apto_para_protocolo"] = False
    if protocol["bloqueios_exportacao"]:
        checklist.append(
            ComplianceCheckItem(
                code="PROTOCOL",
                title="Exportação bloqueada",
                status="error",
                bucket="bloqueia_exportacao",
                detail=" ".join(protocol["bloqueios_exportacao"]),
                action_label="Ver pendências bloqueantes",
                target_etapa="revisao_final",
            )
        )
    passed_count = sum(1 for item in checklist if item.status == "ok")
    has_blocking = any(item.status == "error" for item in checklist)

    uc_display = cfg.uc_number.strip()

    plate_w, plate_h, instructions, _ = _plaque_data(project)
    package_files = [
        DossierPackageFileItem(
            filename="01_Formulario_Solicitacao_Acesso.pdf",
            title=f"Formulário de Solicitação de Acesso ({rule.utility_key} · REN 1.000/1.059)",
            file_type="PDF",
            status="ready",
            note="Inclui Lista de Rateio de Créditos"
            if cfg.remote_self_consumption
            else "Modalidade Autoconsumo Local",
        ),
        DossierPackageFileItem(
            filename="02_Memorial_Descritivo_Tecnico.pdf",
            title="Memorial Descritivo Técnico e de Cálculo (NBR 16690 / NBR 5410)",
            file_type="PDF",
            status="ready",
            note="Mapa de localização, fórmulas Voc/ΔV%, geração mensal, anexo fotográfico e assinatura RT",
        ),
        DossierPackageFileItem(
            filename="03_Diagrama_Unifilar.dxf",
            title=f"Diagrama Unifilar AutoCAD Nativo ({rule.norm_code})",
            file_type="DXF",
            status="ready",
            note="Editável em AutoCAD/ZWCAD/LibreCAD com 7 layers organizados",
        ),
        DossierPackageFileItem(
            filename="03_Diagrama_Unifilar.pdf",
            title=f"Diagrama Unifilar Prancha {rule.default_sheet} (PDF Vetorial)",
            file_type="PDF",
            status="ready",
            note="Renderização vetorial da prancha DXF completa",
        ),
        DossierPackageFileItem(
            filename=documents.ART,
            title="ART/TRT emitida no conselho",
            file_type="PDF",
            status="warning" if review["blocked"] else "ready",
            note=review["message"],
        ),
        DossierPackageFileItem(
            filename="05_Datasheets_e_Inmetro.pdf",
            title="Datasheets e Registros INMETRO (Portaria 140/2022)",
            file_type="PDF",
            status="ready" if inmetro_ok else "warning",
            note="Módulo + Inversor mesclados da Biblioteca local",
        ),
        *(
            [
                DossierPackageFileItem(
                    filename="06_Procuracao_Cliente.pdf",
                    title="Procuração Simples para Protocolo na Concessionária",
                    file_type="PDF",
                    status="ready",
                    note="Pronta para assinatura do titular da UC",
                )
            ]
            if not resolve_applicant_is_holder(project)
            else []
        ),
        DossierPackageFileItem(
            filename="07_Placa_Advertencia_Padrao.pdf",
            title=f"Placa de advertência ({plate_w} × {plate_h} mm)",
            file_type="PDF",
            status="ready",
            note=instructions,
        ),
    ]

    applicable_norms = [
        "Lei Federal nº 14.300/2022 (Marco Legal da Micro e Minigeração Distribuída)",
        "Resolução Normativa ANEEL nº 1.000/2021 (atualizada pela REN nº 1.059/2023)",
        "PRODIST — Módulo 3 (Acesso ao Sistema de Distribuição)",
        "ABNT NBR 16690:2019 (Instalações Elétricas de Arranjos Fotovoltaicos)",
        "ABNT NBR 5410:2004 (Instalações Elétricas de Baixa Tensão)",
        "ABNT NBR 16149 / NBR 16150 / NBR IEC 62116 (Interface e Anti-ilhamento)",
        "ABNT NBR 16612 (Cabos de Potência para Sistemas Fotovoltaicos)",
        "Portaria INMETRO nº 140/2022 (Requisitos de Avaliação da Conformidade)",
        f"Norma Técnica da Distribuidora: {rule.display_name} — {rule.norm_code}",
    ]

    if slug in EQUATORIAL_BT:
        # O documento gerado pelo AutoSolar não substitui os formulários da rev. 07.
        notes = {
            "01": "Conferir anexo I ou II da revisão 07. A planilha do acervo corresponde à revisão 06.",
            "02": "Completar o Anexo III, incluindo carga, fator de potência e proteções da instalação.",
            "06": "Em caso de representação por terceiros, conferir a procuração registrada (pp. 79–80).",
            "07": instructions + " Prova de estudo. Conferir fonte e fabricação.",
        }
        for item in package_files:
            if item.filename[:2] in notes:
                item.status = "warning"
                item.note = notes[item.filename[:2]]

    if entry and (entry.errors or entry.warnings):
        for item in package_files:
            if item.filename.startswith("03_Diagrama"):
                item.status = "warning"
                item.note = "Estudo com pendências de entrada. Conferir checklist antes de protocolar."

    if module:
        norms = getattr(module, "NORMS", ())
        if slug.startswith("neoenergia-") and slug != "neoenergia-elektro":
            norms = norms[:2]
        applicable_norms.extend(norms)
        if getattr(module, "SHOW_STUDY_BANNER", False):
            for item in package_files:
                key = item.filename[:2]
                notes = {
                    "01": "Anexo I · " + documents.GENERIC,
                    "02": "Anexo II · " + documents.GENERIC,
                    "03": protocol["status_desenho"] + " · " + getattr(module, "ICP", ""),
                    "06": getattr(module, "PROXY", ""),
                    "07": getattr(module, "PLATE", "") + " " + getattr(module, "ALERTS", {}).get("placa", ""),
                }
                if key in notes and notes[key].strip():
                    item.status, item.note = "warning", notes[key].strip()
        if cfg.official_forms:
            # Anexos oficiais da Energisa substituem os genéricos sem perder
            # trifilar, planta/vista e demais artefatos acrescentados abaixo.
            package_files = module.forms.package(package_files, cfg) if hasattr(module, "forms") else package_files
        elif module.ID == "cpfl/ged-15303-v13" and slug != "rge-sul":
            from app.services.utility_modules.cpfl_gd import forms as cpfl_forms
            cpfl_state = (project.homologation_config or {}).get("guided_flow") or {}
            package_files = cpfl_forms.package_items(package_files, cfg, cpfl_state, code_for(module, slug), project=project)
        else:
            if getattr(module, "INCLUDES_EXCEL_MEMORIAL", False):
                package_files.append(
                    DossierPackageFileItem(
                        filename=documents.SHEET,
                        title="Anexo II · Memorial Excel",
                        file_type="XLSX",
                        status="warning",
                        note=documents.GENERIC,
                    )
                )
            if getattr(module, "INCLUDES_SEPARATE_COMPENSATION_PDF", False):
                comp_note = (
                    documents.GENERIC
                    if (cfg.remote_self_consumption or cfg.credit_allocations)
                    else "Não aplicável — autoconsumo local sem UCs beneficiárias (registrado no dossiê)."
                )
                package_files.append(
                    DossierPackageFileItem(
                        filename=neo_docs.LIST if slug.startswith("neoenergia-") else documents.COMPENSATION,
                        title="Lista de compensação" if slug.startswith("neoenergia-") else "Anexo III · Compensação e rateio",
                        file_type="PDF",
                        status="warning" if (cfg.remote_self_consumption or cfg.credit_allocations) else "ready",
                        note=comp_note,
                    )
                )
        if protocol.get("neo_review"):
            package_files.append(DossierPackageFileItem(
                filename=neo_docs.REPORT, title="Portal GD e diagrama de blocos", file_type="PDF",
                status="ready" if protocol["apto_para_protocolo"] else "warning",
                note="Conferir originais separados no ZIP e unifilar completo editável."))
        if cfg.include_trifilar:
            for kind in ("PDF", "DXF"):
                package_files.append(DossierPackageFileItem(
                    filename=f"03C_Trifilar.{kind.lower()}", title="Trifilar FV em BT · NDU 013.04", file_type=kind,
                    status="warning", note="Estudo trifásico A1 sem transformador. Conferir circuitos e proteção com o RT."))
        if cfg.site_survey:
            for kind in ("PDF", "DXF"):
                package_files.append(DossierPackageFileItem(
                    filename=f"{board.STEM}.{kind.lower()}", title=board.TITLE, file_type=kind,
                    status="warning", note="A1 de estudo. Conferir limites, cotas e assinatura do RT."))
    if not point or point["warnings"]:
        for item in package_files:
            if item.filename.startswith(("01_", "02_", "04_")):
                item.status = "warning"
                item.note += " · Revisar localização em Cliente e UC."
    if point and point["city_code"]:
        package_files.append(DossierPackageFileItem(filename="Localizacao_SIRGAS2000_Estudo.dxf",
            title="Croqui municipal em UTM", file_type="DXF", status="warning",
            note="Somente no pacote de estudo (não entra no ZIP pronto). Planta detalhada pendente."))
    if review["state"] in {"ausente", "indisponivel", "divergente"}:
        package_files = [item for item in package_files if item.filename != documents.ART]
    is_neo_mod = slug.startswith("neoenergia-")
    portal_gd_url = rule.portal_url
    if is_neo_mod:
        from app.services.utility_modules.neo_gd.profiles import PROFILES as NEO_PROFILES
        neo_code = code_for(module, slug) if module else None
        if neo_code in NEO_PROFILES:
            portal_gd_url = NEO_PROFILES[neo_code].portal

    entry_summary = {
        "connection_type": project.connection_type,
        "grid_voltage": cfg.grid_voltage or "",
        "voltage_label": voltage_label,
        "entrance_breaker_a": cfg.entrance_breaker_a,
        "available_power_kw": available_power_kw,
        "inverter_phases": cfg.inverter_phases or "",
        "consumer_class": cfg.consumer_class or "",
        "subgroup": cfg.subgroup or "",
        "comparison": entry.comparison if entry else "",
        "errors": list(entry.errors) if entry else [],
        "warnings": list(entry.warnings) if entry else [],
    }
    if is_energisa:
        entry_summary["entrance_environment"] = cfg.entrance_environment or ""
        entry_summary["entrance_spd"] = entry.entrance_spd if entry else ""
    if module and hasattr(module, "available_modalities"):
        available_modalities = module.available_modalities(slug)
    else:
        available_modalities = []
    honest_status = compute_honest_status(
        bloqueios_exportacao=protocol["bloqueios_exportacao"],
        apto_para_protocolo=protocol["apto_para_protocolo"],
        art_blocked=review["blocked"],
    )

    return HomologationDossierResponse(
        art_review=public_summary(review),
        art_differences=[r["key"] for r in review["rows"] if r["state"] == "divergente"],
        **protocol,
        official_forms_draft=None if protocol.get("official_forms") else cfg.official_forms_draft,
        **cfg.model_dump(include=set(EntryData.model_fields)),
        declared_entrance_breaker_a=cfg.entrance_breaker_a,
        project_id=project.id,
        project_versao=int(getattr(project, "versao", 1) or 1),
        project_code=project.code,
        utility_company=project.utility_company or "",
        utility_display_name=rule.display_name,
        norm_code=rule.norm_code,
        uc_number=uc_display,
        consumer_class=cfg.consumer_class,
        subgroup=cfg.subgroup,
        latitude=art_draft.client_site.latitude if point else "",
        longitude=art_draft.client_site.longitude if point else "",
        remote_self_consumption=cfg.remote_self_consumption,
        credit_allocations=cfg.credit_allocations,
        credit_allocation_sum_pct=alloc_sum,
        entrance_photo_url=cfg.entrance_photo_url,
        breaker_photo_url=cfg.breaker_photo_url,
        linked_module_doc=EquipmentDocumentResponse.model_validate(mod_doc) if mod_doc else None,
        linked_inverter_doc=EquipmentDocumentResponse.model_validate(inv_doc) if inv_doc else None,
        calculations=calculations,
        checklist=checklist,
        checklist_passed=passed_count,
        checklist_total=len(checklist),
        has_blocking_errors=has_blocking,
        package_files=package_files,
        applicable_norms=applicable_norms,
        entry_summary=entry_summary,
        available_modalities=available_modalities,
        honest_status=honest_status,
        portal_gd_url=portal_gd_url,
    )


# ==================== GERADORES DE DOCUMENTOS PDF DO DOSSIÊ ====================


def _build_static_location_map_svg(project, dossier):
    svg = location_svg(confirmed(project)) if dossier.latitude else ""
    if not svg:
        return "Estudo sem localização validada. Verificar o ponto em Cliente e UC antes do protocolo."
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{b64}" alt="Mapa municipal" style="width:100%;height:auto;display:block;" />'


def _build_generation_bar_svg(project: Project, proposal_monthly: list[Any], avg_gen: float) -> str:
    """Gráfico vetorial SVG nativo (leve e determinístico, sem Matplotlib) de Consumo vs. Geração mensal."""
    months = [item.month.split("/")[0] for item in proposal_monthly] or ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
    gen = [max(0.0, float(item.generation_kwh)) for item in proposal_monthly] or [0.0] * len(months)
    cons = [max(0.0, float(item.consumption_kwh)) for item in proposal_monthly] or [0.0] * len(months)

    w, h = 680.0, 215.0
    left, right, top, bottom = 52.0, 14.0, 30.0, 28.0
    plot_w = w - left - right
    plot_h = h - top - bottom

    raw_max = max(max(gen, default=0.0), max(cons, default=0.0), avg_gen, 100.0)
    # Arredonda teto do eixo Y para um múltiplo limpo
    step = 100.0 if raw_max <= 600 else (250.0 if raw_max <= 1500 else (500.0 if raw_max <= 4000 else 1000.0))
    y_max = math.ceil((raw_max * 1.16) / step) * step

    def _y(val: float) -> float:
        return top + plot_h - (min(val, y_max) / y_max) * plot_h

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(w)} {int(h)}" width="{int(w)}" height="{int(h)}">',
        f'<rect width="{int(w)}" height="{int(h)}" fill="#FFFFFF"/>',
        # Legenda superior centralizada
        '<rect x="132" y="8" width="10" height="8" rx="1.5" fill="#0F172A"/>',
        '<text x="147" y="15.5" font-family="DejaVu Sans, sans-serif" font-size="9" fill="#334155">Consumo Histórico (kWh)</text>',
        '<rect x="292" y="8" width="10" height="8" rx="1.5" fill="#F59E0B"/>',
        f'<text x="307" y="15.5" font-family="DejaVu Sans, sans-serif" font-size="9" fill="#334155">Geração Estimada (Média {_fmt_num(avg_gen, 0)} kWh/mês)</text>',
        '<line x1="546" y1="12" x2="564" y2="12" stroke="#10B981" stroke-width="1.6" stroke-dasharray="4 2"/>',
        '<text x="569" y="15.5" font-family="DejaVu Sans, sans-serif" font-size="8.5" fill="#047857">Média</text>',
    ]

    # Linhas de grade horizontais (4 intervalos)
    for i in range(5):
        v = (y_max / 4.0) * i
        yy = _y(v)
        parts.append(
            f'<line x1="{left:.1f}" y1="{yy:.1f}" x2="{w - right:.1f}" y2="{yy:.1f}" '
            f'stroke="{"#CBD5E1" if i == 0 else "#E2E8F0"}" stroke-width="{"1.0" if i == 0 else "0.7"}"/>'
        )
        parts.append(
            f'<text x="{left - 6:.1f}" y="{yy + 3:.1f}" text-anchor="end" '
            f'font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#64748B">{int(round(v))}</text>'
        )

    # Eixo Y + rótulo
    parts.append(f'<line x1="{left:.1f}" y1="{top:.1f}" x2="{left:.1f}" y2="{top + plot_h:.1f}" stroke="#CBD5E1" stroke-width="1"/>')
    parts.append(
        f'<text x="14" y="{top + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 14 {top + plot_h / 2:.1f})" font-family="DejaVu Sans, sans-serif" '
        f'font-size="8.5" font-weight="bold" fill="#334155">kWh</text>'
    )

    # Linha tracejada da geração média mensal (desenhada antes dos rótulos numéricos para máxima legibilidade)
    y_avg = _y(avg_gen)
    parts.append(
        f'<line x1="{left:.1f}" y1="{y_avg:.1f}" x2="{w - right:.1f}" y2="{y_avg:.1f}" '
        'stroke="#10B981" stroke-width="1.3" stroke-dasharray="5 3"/>'
    )

    # Barras agrupadas Consumo (Navy) vs Geração (Amber)
    n = max(len(months), 1)
    slot_w = plot_w / n
    bar_w = min(18.0, slot_w * 0.34)
    for idx, m_lbl in enumerate(months):
        cx = left + (idx + 0.5) * slot_w
        c_val = cons[idx] if idx < len(cons) else 0.0
        g_val = gen[idx] if idx < len(gen) else 0.0

        yc = _y(c_val)
        hc = max(0.0, (top + plot_h) - yc)
        yg = _y(g_val)
        hg = max(0.0, (top + plot_h) - yg)

        parts.append(
            f'<rect x="{cx - bar_w - 1.2:.1f}" y="{yc:.1f}" width="{bar_w:.1f}" height="{hc:.1f}" '
            'rx="1.5" fill="#0F172A"/>'
        )
        parts.append(
            f'<rect x="{cx + 1.2:.1f}" y="{yg:.1f}" width="{bar_w:.1f}" height="{hg:.1f}" '
            'rx="1.5" fill="#F59E0B"/>'
        )
        parts.append(
            f'<text x="{cx + 1.2 + bar_w / 2:.1f}" y="{max(top + 8.0, yg - 3.0):.1f}" text-anchor="middle" '
            f'font-family="DejaVu Sans, sans-serif" font-size="7.2" font-weight="bold" fill="#B45309">{int(round(g_val))}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{top + plot_h + 14:.1f}" text-anchor="middle" '
            f'font-family="DejaVu Sans, sans-serif" font-size="8.5" font-weight="bold" fill="#334155">{_esc(m_lbl)}</text>'
        )

    parts.append("</svg>")

    svg_markup = "".join(parts)
    b64 = base64.b64encode(svg_markup.encode("utf-8")).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{b64}" alt="Estimativa de Geração Mensal" style="width:100%;height:auto;display:block;" />'


def _plaque_data(project: Project) -> tuple[int, int, str, str | None]:
    canonical = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
    layout = select_layout(utility_key_to_slug(canonical.utility_key), "complete", canonical.default_sheet, project.connection_type)
    # A placa pode estar documentada mesmo se faltar a prancha desta ligação.
    if (not layout.spec or (not layout.render and not module_for(canonical.utility_key))
            or not layout.spec.get("topologia", {}).get("placa_gd")
            or (layout.spec.get("somente_estudo") and project.status != "modelo")):
        return 250, 180, "Modelo genérico. Confirmar dimensões e instalação com a distribuidora.", None
    plate = layout.spec["topologia"]["placa_gd"]
    w, h = (n * 10 for n in plate["dimensoes_cm"])
    instruction = f"{layout.spec['norma_base']} · {plate['referencia']} · {plate['instalacao']}"
    if canonical.utility_key == "Energisa Sul-Sudeste":
        instruction += " · Dimensões ilustrativas, confirmar cotas com o RT."
    yellow = "#FFCC24" if w == h else "#FFEF00"
    texts = []
    positions = (.245, .51, .635, .84)
    if plate.get("endereco_obrigatorio"):
        positions = (.245, .47, .60, .77)
        address = " ".join((project.installation_address or "").split()) or "ENDEREÇO PENDENTE"
        size = min(12, w * .85 / len(address))
        texts.append(f'<text x="{w/2}" y="{h*.91}" font-size="{size}">{_esc(address)}</text>')
    for line, fraction, scale in zip(plate["linhas"], positions, (.118 if plate.get("endereco_obrigatorio") else .143, .078, .078, .09)):
        color = yellow if fraction < .3 else "#000000"
        texts.append(f'<text x="{w/2}" y="{h*fraction}" fill="{color}" '
                     f'font-size="{w*scale}">{_esc(line)}</text>')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
      <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{h*.09}" fill="{yellow}" stroke="black" stroke-width="2"/>
      <rect x="{w*.09}" y="{h*.055}" width="{w*.82}" height="{h*.255}" fill="black"/>
      <g text-anchor="middle" font-family="Liberation Sans, sans-serif" font-weight="bold">{''.join(texts)}</g>
    </svg>"""
    return w, h, instruction, svg


def _plaque_allows_integrator_brand(utility_company: str | None) -> bool:
    canonical = get_concessionaria_rule(utility_company, preserve_legacy_key=False)
    mod = module_for(canonical.utility_key)
    if mod and getattr(mod, "FORBIDS_INTEGRATOR_BRAND_ON_PLAQUE", False):
        return False
    return canonical.utility_key != "Cemig-D"


def _warning_plaque_svg_markup(
    rule: ConcessionariaCadRule,
    company_name: str,
    company_phone: str,
    *,
    allow_integrator_brand: bool = True,
) -> str:
    brand_line = (
        f'<text x="250" y="330" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.2" fill="#1E293B">Integradora: {_esc(company_name[:34])} · {_esc(company_phone)}</text>'
        if allow_integrator_brand
        else '<text x="250" y="330" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" fill="#1E293B">Sem logomarca ou propaganda (norma da distribuidora)</text>'
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 360" width="500" height="360">
      <rect x="6" y="6" width="488" height="348" rx="14" fill="#FACC15" stroke="#0F172A" stroke-width="10"/>
      <rect x="20" y="20" width="460" height="320" rx="8" fill="none" stroke="#0F172A" stroke-width="3"/>
      <!-- Faixa superior preta CUIDADO -->
      <rect x="28" y="28" width="444" height="64" rx="5" fill="#0F172A"/>
      <text x="250" y="72" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="36" font-weight="bold" fill="#FACC15" letter-spacing="4">CUIDADO</text>
      <!-- Triângulo de risco elétrico -->
      <g transform="translate(250, 152)">
        <polygon points="0,-46 52,42 -52,42" fill="#FACC15" stroke="#0F172A" stroke-width="7" stroke-linejoin="round"/>
        <polygon points="4,-24 -12,6 2,6 -6,32 16,-2 2,-2" fill="#0F172A"/>
      </g>
      <text x="250" y="232" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="22" font-weight="bold" fill="#0F172A">RISCO DE CHOQUE ELÉTRICO</text>
      <rect x="44" y="248" width="412" height="44" rx="5" fill="#0F172A"/>
      <text x="250" y="277" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="22" font-weight="bold" fill="#FFFFFF" letter-spacing="1.5">GERAÇÃO PRÓPRIA</text>
      <text x="250" y="313" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.2" font-weight="bold" fill="#0F172A">SISTEMA FOTOVOLTAICO CONECTADO À REDE · {_esc(rule.utility_key.upper())} ({_esc(rule.norm_code)})</text>
      {brand_line}
    </svg>"""


def generate_warning_plaque_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    *,
    font_config: Any = None,
) -> bytes:
    """Gera o arquivo 07_Placa_Advertencia_Padrao.pdf em 1 única página A4 paisagem."""
    rule = get_concessionaria_rule(project.utility_company)
    company_name = profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia"
    company_phone = profile.phone if profile and profile.phone else ""
    plate_w, plate_h, instructions, svg = _plaque_data(project)
    plaque_svg = svg or _warning_plaque_svg_markup(
        rule,
        company_name,
        company_phone,
        allow_integrator_brand=_plaque_allows_integrator_brand(project.utility_company),
    )
    guidance = ("Estudo para conferência. Validar antes de fabricar."
                if project.status == "modelo" or "ENDEREÇO PENDENTE" in plaque_svg
                else "Imprimir em A4 a 100%, sem ajuste.")
    plaque_b64 = base64.b64encode(plaque_svg.encode("utf-8")).decode("ascii")

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<style>
  @page {{ size: A4 landscape; margin: 0; }}
  body {{ font: 8pt "Liberation Sans", sans-serif; color: #0F172A; text-align: center; margin: 0; }}
  .hdr, .spec {{ position: absolute; left: 10mm; right: 10mm; }}
  .hdr {{ top: {0 if plate_h == 200 else 6}mm; }}
  .spec {{ bottom: {0 if plate_h == 200 else 6}mm; }}
  img {{ position: absolute; width: {plate_w}mm; height: {plate_h}mm;
         top: {(210-plate_h)/2}mm; left: {(297-plate_w)/2}mm; }}
</style></head><body>
  <div class="hdr">Placa de advertência · {plate_w} × {plate_h} mm · {_esc(rule.utility_key)} · {guidance}</div>
  <img src="data:image/svg+xml;base64,{plaque_b64}" alt="Placa de advertência" />
  <div class="spec">{_esc(instructions)}</div>
</body></html>"""
    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf_bytes is not None
    return pdf_bytes


def generate_technical_memorial_pdf(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    dossier: HomologationDossierResponse,
    *,
    proposal: Any = None,
    strings: list[Any] | None = None,
    font_config: Any = None,
) -> bytes:
    """Gera 02_Memorial_Descritivo_Tecnico.pdf (4 páginas A4 completas conforme NBR 16690, NBR 5410 e REN 1.000)."""
    rule = get_concessionaria_rule(project.utility_company)
    proposal = proposal or build_commercial_proposal_analysis(project)
    strings = strings if strings is not None else _compute_strings(project)
    calc = dossier.calculations

    company_name = profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia"
    company_cnpj = profile.cnpj if profile and profile.cnpj else "Não informado"
    company_phone = profile.phone if profile and profile.phone else ""
    engineer_name = profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico"
    prof_title = profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista"
    reg_num = profile.registration_number if profile and profile.registration_number else "CREA / CFT"
    rnp = profile.rnp if profile and profile.rnp else ""

    mod = module_for(project.utility_company)
    forces_icp = bool(mod and getattr(mod, "FORCES_ICP_ART", False))
    show_study = bool(mod and getattr(mod, "SHOW_STUDY_BANNER", False))
    logo_uri = (_load_upload_as_data_uri(profile.logo_url, profile.integrador_id) if profile else None)
    sig_uri = None if forces_icp else (_load_upload_as_data_uri(profile.signature_url, profile.integrador_id) if profile else None)
    entrance_uri = _load_upload_as_data_uri(dossier.entrance_photo_url, project.integrador_id)
    breaker_uri = _load_upload_as_data_uri(dossier.breaker_photo_url, project.integrador_id)

    map_img = _build_static_location_map_svg(project, dossier)
    gen_chart = _build_generation_bar_svg(project, proposal.monthly_comparison, calc.avg_monthly_generation_kwh)
    plate_w, plate_h, instructions, svg = _plaque_data(project)
    plaque_b64 = base64.b64encode(
        (
            svg
            or _warning_plaque_svg_markup(
                rule,
                company_name,
                company_phone,
                allow_integrator_brand=_plaque_allows_integrator_brand(project.utility_company),
            )
        ).encode("utf-8")
    ).decode("ascii")

    now_br = datetime.now(timezone.utc).strftime("%d/%m/%Y")

    norms_li = "\n".join(f"<li>{_esc(n)}</li>" for n in dossier.applicable_norms)
    strings_rows = "\n".join(
        f"""<tr>
          <td class="mono center">String {s.string_index} (MPPT {s.mppt_index})</td>
          <td class="mono center">{s.modules_in_series} módulos</td>
          <td class="mono right">{_fmt_num(s.estimated_vmpp_v, 1)} V</td>
          <td class="mono right">{_fmt_num(s.estimated_voc_v, 1)} V</td>
          <td class="mono right">{_fmt_num(s.estimated_imp_a, 2)} A</td>
          <td>{_esc(s.dc_cable_spec)}</td>
        </tr>"""
        for s in strings
    )
    def _render_month_rows(items: list[Any]) -> str:
        return "\n".join(
            f"""<tr>
          <td class="mono center">{_esc(m.month)}</td>
          <td class="mono right">{_fmt_num(m.consumption_kwh, 0)} kWh</td>
          <td class="mono right" style="color:#047857;font-weight:bold;">{_fmt_num(m.generation_kwh, 0)} kWh</td>
        </tr>"""
            for m in items
        )

    monthly_rows_left = _render_month_rows(proposal.monthly_comparison[:6])
    monthly_rows_right = _render_month_rows(proposal.monthly_comparison[6:])

    entrance_box = (
        f'<img src="{entrance_uri}" alt="Foto Padrão de Entrada" class="photo-img" />'
        if entrance_uri
        else '<div class="photo-empty">Foto do Padrão de Entrada<br/><span>(Anexe na aba Homologação &amp; Dossiê)</span></div>'
    )
    breaker_box = (
        f'<img src="{breaker_uri}" alt="Foto Disjuntor Geral" class="photo-img" />'
        if breaker_uri
        else '<div class="photo-empty">Foto do Disjuntor Geral / Medição<br/><span>(Anexe na aba Homologação &amp; Dossiê)</span></div>'
    )
    logo_html = (
        f'<img src="{logo_uri}" alt="Logo" style="max-height:13mm;max-width:46mm;object-fit:contain;" />'
        if logo_uri
        else f'<span style="font-weight:800;font-size:9pt;color:#0F172A;">{_esc(company_name[:22])}</span>'
    )
    sig_html = (
        f'<img src="{sig_uri}" alt="Assinatura RT" style="max-height:17mm;max-width:56mm;object-fit:contain;" />'
        if sig_uri
        else '<span style="font-size:7pt;font-style:italic;color:#94A3B8;">Assinatura Digitalizada RT</span>'
    )

    sizing = project.sizing_details or {}
    bom = sizing.get("bom")
    dc_target = 3
    def registry(doc):
        # Um número digitado na ficha privada não comprova um registro ativo.
        if not doc or doc.integrador_id is not None:
            return "Modelo não verificado"
        return doc.inmetro_registry or "Modelo não verificado"

    mod_ref = registry(dossier.linked_module_doc)
    inv_ref = registry(dossier.linked_inverter_doc)
    inv_protection = "Proteção 27/59/81O/81U + Anti-ilhamento NBR IEC 62116"
    if bom:
        if bom["values"]["exempt"] or sizing["inverter_unit_power_kw"] > 75:
            inv_ref = bom["values"]["inmetro"]
        inv_protection = protection(bom["values"])[1] + " · conferir anti-ilhamento na ficha"
    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Memorial Descritivo Técnico — {_esc(project.code)}</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 14mm 15mm 14mm;
    @top-left {{
      content: "Memorial Descritivo e de Cálculo · {_esc(project.code)}";
      font-family: "Liberation Sans", sans-serif; font-size: 7.2pt; color: #64748B;
      border-bottom: 0.5pt solid #E2E8F0; padding-bottom: 3pt;
    }}
    @top-right {{
      content: "{_esc(rule.utility_key)} ({_esc(rule.norm_code)})";
      font-family: "DejaVu Sans Mono", monospace; font-size: 7.2pt; font-weight: bold; color: #0F172A;
      border-bottom: 0.5pt solid #E2E8F0; padding-bottom: 3pt;
    }}
    @bottom-left {{
      content: "{_esc(company_name)} · RT: {_esc(engineer_name)} ({_esc(reg_num)})";
      font-family: "Liberation Sans", sans-serif; font-size: 6.8pt; color: #64748B;
      border-top: 0.5pt solid #E2E8F0; padding-top: 3pt;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "Liberation Sans", sans-serif; font-size: 7.2pt; font-weight: bold; color: #0F172A;
      border-top: 0.5pt solid #E2E8F0; padding-top: 3pt;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; font-size: 8.3pt; line-height: 1.4; }}
  .hero {{ background: #0F172A; color: #FFFFFF; padding: 11pt 14pt; border-radius: 7pt; border-bottom: 3pt solid #F59E0B; display: flex; justify-content: space-between; align-items: center; margin-bottom: 10pt; }}
  .hero h1 {{ margin: 2pt 0 0 0; font-size: 13.5pt; font-weight: 800; }}
  .hero p {{ margin: 2pt 0 0 0; font-size: 7.6pt; color: #CBD5E1; }}
  .logo-pill {{ background: #FFFFFF; border-radius: 5pt; padding: 4pt 8pt; height: 15mm; display: flex; align-items: center; justify-content: center; }}
  h2 {{ font-size: 10pt; font-weight: 800; color: #0F172A; border-bottom: 1.2pt solid #0F172A; padding-bottom: 3pt; margin: 10pt 0 6pt 0; text-transform: uppercase; letter-spacing: 0.3pt; }}
  .box {{ border: 0.8pt solid #CBD5E1; border-radius: 6pt; padding: 8pt 10pt; background: #FFFFFF; margin-bottom: 8pt; break-inside: avoid; }}
  .grid2 {{ display: flex; gap: 8pt; }}
  .col {{ flex: 1; }}
  .kv {{ display: flex; justify-content: space-between; border-bottom: 0.4pt solid #E2E8F0; padding: 2.8pt 0; font-size: 7.9pt; }}
  .kv:last-child {{ border-bottom: none; }}
  .kv span:first-child {{ color: #475569; }}
  .kv strong {{ color: #0F172A; }}
  .mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.5pt; }}
  .center {{ text-align: center; }}
  .right {{ text-align: right; }}
  table.t {{ width: 100%; border-collapse: collapse; font-size: 7.5pt; margin-top: 4pt; }}
  table.t th {{ background: #0F172A; color: #FFFFFF; padding: 4.5pt 5pt; font-size: 6.8pt; text-transform: uppercase; text-align: left; }}
  table.t td {{ padding: 4pt 5pt; border-bottom: 0.5pt solid #E2E8F0; }}
  table.t tr:nth-child(even) td {{ background: #F8FAFC; }}
  .formula {{ background: #F8FAFC; border: 0.6pt solid #CBD5E1; border-left: 2.5pt solid #F59E0B; border-radius: 4pt; padding: 5.5pt 8pt; font-family: "DejaVu Sans Mono", monospace; font-size: 7.3pt; color: #0F172A; margin: 4pt 0 6pt 0; }}
  .badge-ok {{ display: inline-block; background: #ECFDF5; color: #047857; border: 0.6pt solid #A7F3D0; border-radius: 3pt; padding: 1pt 5pt; font-size: 6.8pt; font-weight: bold; }}
  .badge-err {{ display: inline-block; background: #FEF2F2; color: #B91C1C; border: 0.6pt solid #FECACA; border-radius: 3pt; padding: 1pt 5pt; font-size: 6.8pt; font-weight: bold; }}
  .page-break {{ page-break-before: always; }}
  ul.norms {{ margin: 0; padding-left: 14pt; font-size: 7.6pt; color: #334155; }}
  ul.norms li {{ margin-bottom: 2.5pt; }}
  .photo-card {{ flex: 1; border: 0.8pt solid #CBD5E1; border-radius: 6pt; padding: 6pt; background: #F8FAFC; text-align: center; }}
  .photo-card h4 {{ margin: 0 0 5pt 0; font-size: 7.6pt; text-transform: uppercase; color: #0F172A; }}
  .photo-img {{ max-width: 100%; max-height: 46mm; object-fit: contain; border-radius: 4pt; }}
  .photo-empty {{ height: 42mm; border: 0.8pt dashed #94A3B8; border-radius: 4pt; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #64748B; font-size: 7.5pt; font-weight: bold; background: #FFFFFF; }}
  .photo-empty span {{ font-weight: normal; font-size: 6.8pt; margin-top: 2pt; }}
  .sig-block {{ margin-top: 10pt; border: 0.8pt solid #CBD5E1; border-radius: 6pt; padding: 9pt 12pt; display: flex; justify-content: space-between; align-items: flex-end; }}
</style></head><body>

  <!-- PÁGINA 1: IDENTIFICAÇÃO, PADRÃO DE ENTRADA E MAPA DE LOCALIZAÇÃO -->
  <div class="hero">
    <div>
      <div style="font-size:7pt;font-weight:bold;color:#FBBF24;letter-spacing:0.8pt;text-transform:uppercase;">SOLICITAÇÃO DE ACESSO · MICROGERAÇÃO DISTRIBUÍDA ON-GRID</div>
      {documents.banner(dossier, "Anexo II")}
      <h1>MEMORIAL DESCRITIVO TÉCNICO E DE CÁLCULO</h1>
      <p>Sistema Fotovoltaico {_fmt_num(project.system_power_kwp, 2)} kWp (CC) / {_fmt_num(project.inverter_power_kw, 2)} kW (CA) · Concessionária {_esc(rule.display_name)} ({_esc(rule.norm_code)})</p>
    </div>
    <div class="logo-pill">{logo_html}</div>
  </div>

  <h2>1. Identificação da Unidade Consumidora e Padrão de Entrada</h2>
  <div class="grid2">
    <div class="col box">
      <div class="kv"><span>Titular / Acessante</span><strong>{_esc(project.client_name)}</strong></div>
      <div class="kv"><span>CPF / CNPJ</span><strong class="mono">{_esc(project.client_document or "Não informado")}</strong></div>
      <div class="kv"><span>Nº Unidade Consumidora (UC)</span><strong class="mono">{_esc(dossier.uc_number)}</strong></div>
      <div class="kv"><span>Classe / Subgrupo</span><strong>{_esc(dossier.consumer_class)} · {_esc(dossier.subgroup)}</strong></div>
      <div class="kv"><span>Endereço da Instalação</span><strong>{_esc(project.installation_address)}</strong></div>
      <div class="kv"><span>Coordenadas (SIRGAS 2000)</span><strong class="mono">Lat {_esc(dossier.latitude or "Pendente")} | Long {_esc(dossier.longitude or "Pendente")}</strong></div>
    </div>
    <div class="col box">
      <div class="kv"><span>Distribuidora</span><strong>{_esc(rule.display_name)}</strong></div>
      <div class="kv"><span>Tipo de Ligação / Tensão</span><strong class="mono">{_esc(project.connection_type)} · {_esc(calc.voltage_label)}</strong></div>
      <div class="kv"><span>Disjuntor Geral do Padrão</span><strong class="mono">{f"{calc.entrance_breaker_a} A" + (" (estimativa)" if dossier.declared_entrance_breaker_a is None else "") if calc.entrance_breaker_a > 0 else "Não declarado"}</strong></div>
      <div class="kv"><span>Potência Disponibilizada (P_disp)</span><strong class="mono">{f"{_fmt_num(calc.available_power_kw, 2)} kW" if calc.entrance_breaker_a > 0 else "Não declarada"}</strong></div>
      <div class="kv"><span>Potência de Geração (Inversor)</span><strong class="mono">{_fmt_num(calc.inverter_power_kw, 2)} kW <span class="{'badge-ok' if calc.power_within_limit else 'badge-err'}">{'CONFORME' if calc.power_within_limit else 'AUMENTO CARGA'}</span></strong></div>
      <div class="kv"><span>Modalidade Compensação</span><strong>{'Autoconsumo Remoto' if dossier.remote_self_consumption else 'Autoconsumo Local (GD II)'}</strong></div>
    </div>
  </div>

  <h2>2. Mapa de Localização e Situação da Unidade Consumidora</h2>
  <div class="box">
    {map_img}
    {"Localização de referência. Planta 013.11 depende do levantamento da instalação." if (show_study or dossier.modulo_normativo) and bool(mod and mod.ID.startswith("energisa")) else ""}
  </div>

  <h2>3. Fundamentação Normativa e Regulatória Aplicável</h2>
  <div class="box">
    <ul class="norms">{norms_li}</ul>
  </div>

  <!-- PÁGINA 2: MEMÓRIA DE CÁLCULO DE ENGENHARIA -->
  <div class="page-break"></div>
  <h2>4. Memória de Cálculo — Arranjo Fotovoltaico e Tensão Máxima (ABNT NBR 16690)</h2>
  <div class="box">
    <div class="grid2">
      <div class="col">
        <div class="kv"><span>Módulo Especificado</span><strong>{_esc(calc.module_model)}</strong></div>
        <div class="kv"><span>Potência Instalada (CC)</span><strong class="mono">{_fmt_num(calc.system_power_kwp, 2)} kWp ({calc.module_count} × {calc.module_power_wp} Wp)</strong></div>
        <div class="kv"><span>Parâmetros STC (Voc / Vmpp)</span><strong class="mono">{_fmt_num(calc.module_voc_stc_v, 1)} V / {_fmt_num(calc.module_vmpp_stc_v, 1)} V</strong></div>
        <div class="kv"><span>Correntes STC (Isc / Impp)</span><strong class="mono">{_fmt_num(calc.module_isc_stc_a, 2)} A / {_fmt_num(calc.module_imp_stc_a, 2)} A</strong></div>
      </div>
      <div class="col">
        <div class="kv"><span>Coef. Térmico β_Voc / T_min</span><strong class="mono">{_fmt_num(calc.beta_voc_pct_c, 2)}%/°C · T_min = {_fmt_num(calc.min_ambient_temp_c, 0)}°C</strong></div>
        <div class="kv"><span>Maior String em Série</span><strong class="mono">{calc.max_modules_in_series} módulos</strong></div>
        <div class="kv"><span>Tensão Voc,max Corrigida</span><strong class="mono">{_fmt_num(calc.voc_max_corrected_v, 1)} V (Limite CC {calc.dc_voltage_limit_v} V) <span class="{'badge-ok' if calc.voc_within_limit else 'badge-err'}">{'OK' if calc.voc_within_limit else 'EXCEDE'}</span></strong></div>
        <div class="kv"><span>Corrente de Projeto CC (1,25×Isc)</span><strong class="mono">{_fmt_num(calc.dc_design_current_a, 2)} A</strong></div>
      </div>
    </div>
    <div class="formula">
      Voc,max = N_série × Voc,STC × [1 + (β_Voc/100) × (T_min - 25)] = {calc.max_modules_in_series} × {_fmt_num(calc.module_voc_stc_v, 1)} × [1 + ({_fmt_num(calc.beta_voc_pct_c, 2)}/100) × ({_fmt_num(calc.min_ambient_temp_c, 0)} - 25)] = {_fmt_num(calc.voc_max_corrected_v, 1)} V (limite do arranjo: {calc.dc_voltage_limit_v} V, inversor: {calc.inverter_max_dc_v} V)
    </div>

    <table class="t">
      <thead><tr><th class="center">String / MPPT</th><th class="center">Qtd. Série</th><th class="right">Vmpp</th><th class="right">Voc (STC)</th><th class="right">Impp</th><th>Condutor CC</th></tr></thead>
      <tbody>{strings_rows}</tbody>
    </table>
  </div>

  <h2>5. Dimensionamento de Condutores CC e CA (Ampacidade e queda de tensão)</h2>
  <div class="box">
    <p style="margin:0 0 4pt 0;"><strong>5.1 Circuito de Corrente Contínua (CC — ABNT NBR 16612 / NBR 16690):</strong> {_esc(sizing['dc_cable_specification']) if bom else 'Cabo solar flexível isolação XLPE 1,8 kV CC'}, seção <strong>{_fmt_num(calc.dc_cable_section_mm2, 0)} mm²</strong>, comprimento médio {calc.dc_cable_distance_m:g} m. Capacidade corrigida Iz' = <strong>{_fmt_num(calc.dc_ampacity_corrected_a, 1)} A</strong> ≥ I_proj,CC ({_fmt_num(calc.dc_design_current_a, 2)} A).</p>
    <div class="formula">{_esc(calc.dc_formula_text)} &nbsp;&nbsp;<span class="{'badge-ok' if calc.dc_voltage_drop_pct <= dc_target else 'badge-err'}">{f'APROVADO ≤ {dc_target}%' if calc.dc_voltage_drop_pct <= dc_target else 'REVISAR'}</span></div>

    <p>{_esc(next((item.detail for item in dossier.checklist if item.code == "BT_ENTRY"), ""))}</p>
    <p style="margin:6pt 0 4pt 0;"><strong>5.2 Circuito de Corrente Alternada (CA — ABNT NBR 5410):</strong> {_esc(sizing['ac_cable_specification']) if bom else 'Condutor de cobre PVC 70°C'}, seção <strong>{_fmt_num(calc.ac_cable_section_mm2, 1)} mm²</strong>, comprimento médio {calc.ac_cable_distance_m:g} m. Corrente nominal Inom = {_fmt_num(calc.ac_nominal_current_a, 1)} A · I_proj = 1,25 × Inom = {_fmt_num(calc.ac_design_current_a, 1)} A · Ampacidade base Iz = {_fmt_num(calc.ac_ampacity_base_a, 0)} A · Fator correção (temp./agrup.) = {_fmt_num(calc.ac_correction_factor, 2)} → <strong>Iz' = {_fmt_num(calc.ac_ampacity_corrected_a, 1)} A</strong>.</p>
    <div class="formula">{_esc(calc.ac_formula_text)} &nbsp;&nbsp;<span class="{'badge-ok' if calc.ac_voltage_drop_pct <= 2.0 else 'badge-err'}">{'APROVADO ≤ 2,0%' if calc.ac_voltage_drop_pct <= 2.0 else 'REVISAR'}</span></div>
  </div>

  <h2>6. Dimensionamento de Proteções, Interface e Aterramento</h2>
  <div class="box">
    <div class="kv"><span>Inversor Interativo (INMETRO)</span><strong>{_esc(sizing.get("inverter_model") or project.inverter_model)} · {_esc(inv_protection)}</strong></div>
    <div class="kv"><span>Disjuntor de Proteção CA</span><strong>{_esc(calc.ac_breaker_specification)}</strong></div>
    <div class="kv"><span>Proteção contra Surtos (DPS)</span><strong>{_esc(calc.dps_specification)}</strong></div>
    <div class="kv"><span>Seccionamento CC / String Box</span><strong>{_esc(protection(bom['values'])[0]) if bom else 'Chave seccionadora CC 1000V DC + DPS Classe II CC + proteção por MPPT (NBR 16690)'}</strong></div>
    <div class="kv"><span>Aterramento e Equipotencialização</span><strong>{_esc(calc.grounding_specification)}</strong></div>
  </div>

  <!-- PÁGINA 3: ESTIMATIVA DE GERAÇÃO MENSAL/ANUAL E EQUIPAMENTOS -->
  <div class="page-break"></div>
  <h2>7. Estimativa de Geração Mensal e Anual de Energia (kWh)</h2>
  <div class="box">
    <p style="margin:0 0 6pt 0;font-size:7.8pt;color:#334155;">
      {_esc(proposal.irradiation_detail or proposal.irradiation_source)} · plano horizontal para <strong>{_esc(calc.detected_location)}</strong>: HSP médio anual = <strong>{_fmt_num(calc.hsp_annual_avg, 2)} kWh/m²·dia</strong> · Performance Ratio (PR) = <strong>{_fmt_num(proposal.performance_ratio * 100, 1)}%</strong> · Geração anual estimada (Ano 1) = <strong>{_fmt_num(calc.annual_generation_kwh, 0)} kWh/ano</strong> (média {_fmt_num(calc.avg_monthly_generation_kwh, 0)} kWh/mês).
    </p>
    {gen_chart}
    <div class="grid2" style="margin-top:6pt;">
      <div class="col">
        <table class="t">
          <thead><tr><th class="center">Mês</th><th class="right">Consumo</th><th class="right">Geração Est.</th></tr></thead>
          <tbody>{monthly_rows_left}</tbody>
        </table>
      </div>
      <div class="col">
        <table class="t">
          <thead><tr><th class="center">Mês</th><th class="right">Consumo</th><th class="right">Geração Est.</th></tr></thead>
          <tbody>{monthly_rows_right}</tbody>
        </table>
      </div>
    </div>
  </div>

  <h2>8. Certificação INMETRO (Portaria 140/2022)</h2>
  <div class="box">
    <div class="kv"><span>Módulo Fotovoltaico</span><strong>{_esc(dossier.linked_module_doc.model_name if dossier.linked_module_doc else calc.module_model)} · INMETRO: {_esc(mod_ref)}</strong></div>
    <div class="kv"><span>Inversor Interativo</span><strong>{_esc(dossier.linked_inverter_doc.model_name if dossier.linked_inverter_doc else project.inverter_model)} · INMETRO: {_esc(inv_ref)}</strong></div>
  </div>

  <!-- PÁGINA 4: ANEXO FOTOGRÁFICO, PLACA DE ADVERTÊNCIA E ASSINATURA RT -->
  <div class="page-break"></div>
  <h2>9. Anexo Fotográfico do Padrão de Entrada e Proteção Geral</h2>
  <div class="grid2" style="margin-bottom:9pt;">
    <div class="photo-card">
      <h4>Foto 01 — Padrão de Entrada / Caixa de Medição</h4>
      {entrance_box}
    </div>
    <div class="photo-card">
      <h4>Foto 02 — Disjuntor geral do padrão</h4>
      {breaker_box}
    </div>
  </div>

  <h2>10. Placa de Advertência Obrigatória ({_esc(rule.utility_key)} — {_esc(rule.norm_code)})</h2>
  <div class="box" style="text-align:center;">
    <img src="data:image/svg+xml;base64,{plaque_b64}" alt="Placa de Advertência" style="width:92mm;height:auto;display:inline-block;" />
    <p style="margin:4pt 0 0 0;font-size:7.3pt;color:#475569;">
      Placa {plate_w} × {plate_h} mm. {_esc(instructions)}
    </p>
  </div>

  <h2>11. Responsabilidade Técnica</h2>
  <div class="sig-block">
    <div style="font-size:7.8pt;color:#334155;">
      <strong>{_esc(company_name)}</strong><br/>
      CNPJ: {_esc(company_cnpj)} · {_esc(company_phone)}<br/>
      Local e Data: {_esc(calc.detected_location)}, {now_br}
    </div>
    <div style="text-align:center;min-width:66mm;">
      <div style="height:18mm;display:flex;align-items:flex-end;justify-content:center;padding-bottom:3pt;">
        {_esc(dossier.status_assinatura) if dossier.status_assinatura else sig_html}
      </div>
      <div style="border-top:0.9pt solid #0F172A;padding-top:3pt;font-size:7.6pt;">
        <strong>{_esc(engineer_name)}</strong><br/>
        {_esc(prof_title)} · {_esc(reg_num)}{f" · RNP {_esc(rnp)}" if rnp else ""}
      </div>
    </div>
  </div>

{appendix(project, technical=True)}
</body></html>"""
    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf_bytes is not None
    return pdf_bytes


def generate_access_form_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    dossier: HomologationDossierResponse,
    *,
    font_config: Any = None,
) -> bytes:
    """Gera 01_Formulario_Solicitacao_Acesso.pdf (Anexo I REN 1.000/1.059 + Rateio de Créditos se ativo)."""
    rule = get_concessionaria_rule(project.utility_company)
    calc = dossier.calculations
    now_br = datetime.now(timezone.utc).strftime("%d/%m/%Y")

    company_name = profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia"
    engineer_name = profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico"
    reg_num = profile.registration_number if profile and profile.registration_number else "CREA / CFT"
    phone = profile.phone if profile and profile.phone else ""
    mod = module_for(project.utility_company)
    forces_icp = bool(mod and getattr(mod, "FORCES_ICP_ART", False))
    show_study = bool(mod and getattr(mod, "SHOW_STUDY_BANNER", False))
    sig_uri = None if forces_icp else (_load_upload_as_data_uri(profile.signature_url, profile.integrador_id) if profile else None)

    rateio_section = ""
    if dossier.remote_self_consumption and dossier.credit_allocations:
        rows = "\n".join(
            f"""<tr>
              <td class="center">{idx}</td>
              <td class="mono">{_esc(item.uc_number)}</td>
              <td>{_esc(item.holder_name)}</td>
              <td>{_esc(item.address or "Mesma área de concessão")}</td>
              <td class="mono right" style="font-weight:bold;">{_fmt_num(item.percentage, 1)}%</td>
            </tr>"""
            for idx, item in enumerate(dossier.credit_allocations, start=1)
        )
        rateio_section = f"""
        <div class="box">
          <div class="box-h">5. LISTA DE RATEIO DE CRÉDITOS — AUTOCONSUMO REMOTO / MÚLTIPLAS UCs</div>
          <div class="box-b">
            <table class="t">
              <thead><tr><th class="center">#</th><th>Nº UC Beneficiária</th><th>Titular</th><th>Endereço</th><th class="right">Percentual</th></tr></thead>
              <tbody>
                {rows}
                <tr style="background:#ECFDF5;font-weight:bold;">
                  <td colspan="4" class="right">TOTAL DO RATEIO DE CRÉDITOS:</td>
                  <td class="mono right">{_fmt_num(dossier.credit_allocation_sum_pct, 1)}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        """

    sig_html = (
        f'<img src="{sig_uri}" alt="Assinatura RT" style="max-height:15mm;max-width:52mm;object-fit:contain;" />'
        if sig_uri
        else ""
    )

    if show_study:
        installed = "Sim" if dossier.generation_installed else "Não"
        attachments = (f"Geração já instalada? {installed}. Conferir anexos, termo de responsabilidade e assinaturas. "
                       "Substituir minutas e espelhos antes de protocolar.")
    else:
        inmetro = "X" if any(c.code == "INMETRO_DOCS" and c.status == "ok" for c in dossier.checklist) else " "
        art_mark = " X " if dossier.art_review.get("state") == "conferido" else "   "
        proc_mark = "X" if not resolve_applicant_is_holder(project) else " "
        attachments = (
            f"[ X ] Memorial Descritivo Técnico e de Cálculo &nbsp;&nbsp; [ X ] Diagrama Unifilar (CAD/PDF) &nbsp;&nbsp; [{art_mark}] ART/TRT emitida no conselho<br/>"
            f"[ {inmetro} ] Certificados INMETRO (Portaria 140/2022) e Datasheets &nbsp;&nbsp; [ {proc_mark} ] Procuração do Titular &nbsp;&nbsp; [ {'X' if dossier.remote_self_consumption else ' '} ] Lista de Rateio de Créditos"
        )
    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Formulário de Solicitação de Acesso — {_esc(project.code)}</title>
<style>
  @page {{ size: A4 portrait; margin: 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; font-size: 8.2pt; line-height: 1.38; }}
  .hdr {{ border: 1.2pt solid #0F172A; border-radius: 6pt; overflow: hidden; margin-bottom: 9pt; }}
  .hdr-top {{ background: #0F172A; color: #FFFFFF; padding: 9pt 12pt; border-bottom: 2.5pt solid #F59E0B; }}
  .hdr-top h1 {{ margin: 2pt 0 0 0; font-size: 12.5pt; }}
  .hdr-sub {{ background: #F8FAFC; padding: 5pt 12pt; display: flex; justify-content: space-between; font-size: 7.6pt; }}
  .box {{ border: 0.8pt solid #CBD5E1; border-radius: 5pt; overflow: hidden; margin-bottom: 8pt; break-inside: avoid; }}
  .box-h {{ background: #F1F5F9; border-bottom: 0.7pt solid #CBD5E1; padding: 4.5pt 9pt; font-weight: 800; font-size: 7.8pt; }}
  .box-b {{ padding: 7pt 9pt; }}
  .grid {{ display: flex; flex-wrap: wrap; gap: 5pt 10pt; }}
  .f {{ flex: 1 1 30%; min-width: 44mm; }}
  .f.w {{ flex: 1 1 62%; }}
  .f.full {{ flex: 1 1 100%; }}
  .lbl {{ font-size: 6.4pt; font-weight: bold; text-transform: uppercase; color: #64748B; }}
  .val {{ background: #F8FAFC; border: 0.5pt solid #E2E8F0; border-radius: 3pt; padding: 3pt 6pt; font-weight: 600; font-size: 8.1pt; }}
  .mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.6pt; }}
  .center {{ text-align: center; }}
  .right {{ text-align: right; }}
  table.t {{ width: 100%; border-collapse: collapse; font-size: 7.5pt; }}
  table.t th {{ background: #0F172A; color: #FFF; padding: 4pt 5pt; font-size: 6.8pt; text-transform: uppercase; text-align: left; }}
  table.t td {{ padding: 4pt 5pt; border-bottom: 0.5pt solid #E2E8F0; }}
  .sigs {{ display: flex; gap: 16pt; margin-top: 10pt; }}
  .scol {{ flex: 1; text-align: center; }}
  .sline {{ border-top: 0.8pt solid #0F172A; padding-top: 3pt; font-size: 7.5pt; }}
</style></head><body>
  <div class="hdr">
    <div class="hdr-top">
      <div style="font-size:7pt;color:#FBBF24;font-weight:bold;">ANEXO I — REN ANEEL Nº 1.000/2021 (ATUALIZADA PELA REN Nº 1.059/2023) · LEI 14.300/2022</div>
      {documents.banner(dossier, "Anexo I")}
      <h1>FORMULÁRIO DE SOLICITAÇÃO DE ACESSO / ORÇAMENTO DE CONEXÃO</h1>
    </div>
    <div class="hdr-sub">
      <div>Distribuidora: <strong>{_esc(rule.display_name)} ({_esc(rule.norm_code)})</strong></div>
      <div>Projeto: <strong class="mono">{_esc(project.code)}</strong> · Data: <strong>{now_br}</strong></div>
    </div>
  </div>

  <div class="box">
    <div class="box-h">1. IDENTIFICAÇÃO DA UNIDADE CONSUMIDORA (UC) E DO ACESSANTE</div>
    <div class="box-b"><div class="grid">
      <div class="f"><div class="lbl">Nº da UC</div><div class="val mono">{_esc(dossier.uc_number)}</div></div>
      <div class="f w"><div class="lbl">Nome do Titular / Razão Social</div><div class="val">{_esc(project.client_name)}</div></div>
      <div class="f"><div class="lbl">CPF / CNPJ</div><div class="val mono">{_esc(project.client_document or "Não informado")}</div></div>
      <div class="f"><div class="lbl">Classe / Subgrupo</div><div class="val">{_esc(dossier.consumer_class)} ({_esc(dossier.subgroup)})</div></div>
      <div class="f"><div class="lbl">Tipo de Ligação / Tensão</div><div class="val mono">{_esc(project.connection_type)} · {_esc(calc.voltage_label)}</div></div>
      <div class="f full"><div class="lbl">Endereço Completo da Instalação</div><div class="val">{_esc(project.installation_address)}</div></div>
    </div></div>
  </div>

  <div class="box">
    <div class="box-h">2. DADOS DA CENTRAL GERADORA FOTOVOLTAICA (MICROGERAÇÃO ≤ 75 kW)</div>
    <div class="box-b"><div class="grid">
      <div class="f"><div class="lbl">Fonte de Geração</div><div class="val">Solar Fotovoltaica (UFV)</div></div>
      <div class="f"><div class="lbl">Potência Instalada (Módulos)</div><div class="val mono">{_fmt_num(project.system_power_kwp, 2)} kWp</div></div>
      <div class="f"><div class="lbl">Potência Nominal (Inversor)</div><div class="val mono">{_fmt_num(project.inverter_power_kw, 2)} kW</div></div>
      <div class="f"><div class="lbl">Potência Disponibilizada Padrão</div><div class="val mono">{f"{_fmt_num(calc.available_power_kw, 2)} kW ({calc.entrance_breaker_a}A)" if calc.entrance_breaker_a > 0 else "Não declarada"}</div></div>
      <div class="f"><div class="lbl">Latitude (SIRGAS 2000)</div><div class="val mono">{_esc(dossier.latitude or "Pendente")}</div></div>
      <div class="f"><div class="lbl">Longitude (SIRGAS 2000)</div><div class="val mono">{_esc(dossier.longitude or "Pendente")}</div></div>
      <div class="f w"><div class="lbl">Módulos / Inversor</div><div class="val">{project.module_count}× {_esc(calc.module_model)} | {_esc(project.inverter_model)}</div></div>
      <div class="f"><div class="lbl">Modalidade SCEE</div><div class="val">{'Autoconsumo Remoto' if dossier.remote_self_consumption else 'Geração na Própria UC'}</div></div>
    </div></div>
  </div>

  <div class="box">
    <div class="box-h">3. RESPONSÁVEL TÉCNICO E INTEGRADORA</div>
    <div class="box-b"><div class="grid">
      <div class="f w"><div class="lbl">Responsável Técnico</div><div class="val">{_esc(engineer_name)} · {_esc(reg_num)}</div></div>
      <div class="f"><div class="lbl">Telefone / Contato</div><div class="val mono">{_esc(phone or "Não informado")}</div></div>
      <div class="f full"><div class="lbl">Empresa Integradora</div><div class="val">{_esc(company_name)}</div></div>
    </div></div>
  </div>

  <div class="box">
    <div class="box-h">4. {"CONFERÊNCIA PARA PROTOCOLO" if show_study else "DOCUMENTOS ANEXADOS AO PROTOCOLO"} ({_esc(rule.utility_key)})</div>
    <div class="box-b" style="font-size:7.6pt;">
      {attachments}
    </div>
  </div>

  {rateio_section}

  <div class="sigs">
    <div class="scol">
      <div style="height:17mm;display:flex;align-items:flex-end;justify-content:center;padding-bottom:3pt;">{_esc(dossier.status_assinatura) if dossier.status_assinatura else sig_html}</div>
      <div class="sline"><strong>{_esc(engineer_name)}</strong><br/>Responsável Técnico · {_esc(reg_num)}</div>
    </div>
    <div class="scol">
      <div style="height:17mm;"></div>
      <div class="sline"><strong>{_esc(project.client_name)}</strong><br/>Acessante / Titular da UC · Data: ____/____/{now_br[-4:]}</div>
    </div>
  </div>
</body></html>"""
    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf_bytes is not None
    return pdf_bytes


def generate_power_of_attorney_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    dossier: HomologationDossierResponse,
    *,
    font_config: Any = None,
) -> bytes:
    """Gera 06_Procuracao_Cliente.pdf (Procuração Simples para homologação junto à distribuidora)."""
    rule = get_concessionaria_rule(project.utility_company)
    mod = module_for(project.utility_company)
    proxy_notice = getattr(mod, "PROXY", "") if mod else ""
    company_name = profile.company_name if profile and profile.company_name else "Empresa Integradora"
    company_cnpj = profile.cnpj if profile and profile.cnpj else "Não informado"
    company_address = profile.address if profile and profile.address else "Não informado"
    engineer_name = profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico"
    reg_num = profile.registration_number if profile and profile.registration_number else "CREA / CFT"
    now_br = datetime.now(timezone.utc).strftime("%d/%m/%Y")

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Procuração para Homologação — {_esc(project.code)}</title>
<style>
  @page {{ size: A4 portrait; margin: 22mm 20mm; }}
  body {{ font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; font-size: 10pt; line-height: 1.65; margin: 0; }}
  h1 {{ text-align: center; font-size: 15pt; letter-spacing: 1pt; margin: 0 0 4pt 0; color: #0F172A; }}
  .sub {{ text-align: center; font-size: 8.5pt; color: #64748B; margin-bottom: 18pt; border-bottom: 1.5pt solid #F59E0B; padding-bottom: 8pt; }}
  .party {{ background: #F8FAFC; border: 0.8pt solid #CBD5E1; border-radius: 6pt; padding: 10pt 12pt; margin-bottom: 12pt; font-size: 9.2pt; }}
  p {{ text-align: justify; margin: 0 0 10pt 0; }}
  .sig {{ margin-top: 26mm; text-align: center; }}
  .sig-line {{ width: 95mm; margin: 0 auto; border-top: 1pt solid #0F172A; padding-top: 5pt; font-size: 9pt; }}
</style></head><body>
  {documents.banner(dossier, "Procuração de terceiro")}
  {f'<div style="background:#f8fafc;border:0.8pt solid #cbd5e1;border-radius:4pt;padding:6pt 9pt;margin-bottom:10pt;font-size:8.4pt;color:#334155;">{_esc(proxy_notice)}</div>' if proxy_notice else ""}
  <h1>PROCURAÇÃO PARTICULAR</h1>
  <div class="sub">OUTORGA DE PODERES PARA SOLICITAÇÃO DE ACESSO E HOMOLOGAÇÃO FOTOVOLTAICA · {_esc(rule.display_name.upper())}</div>

  <div class="party">
    <strong>OUTORGANTE (TITULAR DA UNIDADE CONSUMIDORA):</strong><br/>
    <strong>{_esc(project.client_name)}</strong>, inscrito(a) no CPF/CNPJ sob o nº <strong>{_esc(project.client_document or "______________________")}</strong>, titular da Unidade Consumidora nº <strong>{_esc(dossier.uc_number)}</strong>, localizada em {_esc(project.installation_address)}.
  </div>

  <div class="party">
    <strong>OUTORGADO (EMPRESA INTEGRADORA / RESPONSÁVEL TÉCNICO):</strong><br/>
    <strong>{_esc(company_name)}</strong>, pessoa jurídica inscrita no CNPJ sob o nº <strong>{_esc(company_cnpj)}</strong>, estabelecida em {_esc(company_address)}, neste ato representada por seu Responsável Técnico <strong>{_esc(engineer_name)}</strong> ({_esc(reg_num)}).
  </div>

  <p>
    <strong>PODERES:</strong> Pelo presente instrumento particular de mandato, o(a) OUTORGANTE nomeia e constitui o(a) OUTORGADO(A) como seu bastante procurador para, perante a concessionária de energia elétrica <strong>{_esc(rule.display_name)}</strong>, praticar todos os atos necessários ao protocolo, acompanhamento, cumprimento de exigências técnicas, solicitação de vistoria, troca de medidor para medição bidirecional e homologação do sistema de microgeração distribuída fotovoltaica com potência instalada de <strong>{_fmt_num(project.system_power_kwp, 2)} kWp</strong> (potência nominal do inversor <strong>{_fmt_num(project.inverter_power_kw, 2)} kW</strong>), em conformidade com a Lei Federal nº 14.300/2022 e a Resolução Normativa ANEEL nº 1.000/2021 (REN 1.059/2023).
  </p>

  <p>
    Os poderes ora outorgados incluem assinar formulários de solicitação de acesso (Orçamento de Conexão), contratos/termos de relacionamento operacional, indicação ou atualização de rateio de créditos do Sistema de Compensação de Energia Elétrica (SCEE) e recebimento de notificações técnicas referentes exclusivamente ao projeto <strong>{_esc(project.code)}</strong>.
  </p>

  <p>
    Esta procuração é válida pelo prazo de 180 (cento e oitenta) dias a contar da data de sua assinatura, podendo ser revogada a qualquer tempo mediante comunicação expressa.
  </p>

  <p style="margin-top: 16pt;">
    {_esc(dossier.calculations.detected_location)}, ______ de ________________________ de {now_br[-4:]}.
  </p>

  <div class="sig">
    <div class="sig-line">
      <strong>{_esc(project.client_name)}</strong><br/>
      OUTORGANTE · CPF/CNPJ: {_esc(project.client_document or "______________________")}
    </div>
  </div>
</body></html>"""
    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf_bytes is not None
    return pdf_bytes


def generate_unifilar_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    *,
    config_override: HomologationConfigInput | None = None,
    font_config: Any = None,
    trifilar: bool = False,
    neo_review_digest: str | None = None,
) -> tuple[bytes, bytes]:
    """DXF e PDF do mesmo desenho em paisagem."""
    sheet = get_concessionaria_rule(project.utility_company).default_sheet
    dxf_bytes, cad_preview = generate_unifilar_bundle(
        project=project,
        profile=profile,
        req=UnifilarRequest(mode="multifilar" if trifilar else "complete", sheet_format=sheet),
        neo_review_digest=neo_review_digest,
        config_override=config_override.model_dump(exclude_unset=True) if config_override else None,
    )
    if cad_preview.bloqueios_exportacao:
        raise HTTPException(422, " ".join(cad_preview.bloqueios_exportacao))
    svg_b64 = base64.b64encode(cad_preview.svg_preview.encode("utf-8")).decode("ascii")
    del cad_preview
    html_doc = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"/>'
        f'<style>@page{{size:{sheet} landscape;margin:3mm;}}' 'body{margin:0;padding:0;}'
        'img{width:100%;height:auto;display:block;}</style></head>'
        f'<body><img src="data:image/svg+xml;base64,{svg_b64}" alt="Diagrama Unifilar"/></body></html>'
    )
    del svg_b64
    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    del html_doc
    assert pdf_bytes is not None
    return dxf_bytes, pdf_bytes


CPFL_FREE_NOTE = (
    "Atenção CPFL (pacote grátis): os Anexos oficiais E (.docx), F (.xlsx) e G.1/G.2 (.xlsx/.docx) "
    "só existem em formato editável (sem equivalente PDF oficial nesta versão) e ficam reservados "
    "a projetos pagos ou com concessão do administrador. O pacote grátis CPFL entrega o Espelho do Serviço 60 "
    "e os documentos técnicos em PDF e não compõe dossiê completo para protocolo sem os anexos editáveis."
)


EDITABLE_EXPORT_EXTENSIONS: tuple[str, ...] = (
    ".dxf",
    ".svg",
    ".dwg",
    ".xlsx",
    ".xlsm",
    ".xls",
    ".docx",
    ".doc",
    ".csv",
)


def _is_editable_export_file(filename: str) -> bool:
    return filename.lower().endswith(EDITABLE_EXPORT_EXTENSIONS)


def limit_pdf_only_dossier(dossier: HomologationDossierResponse) -> None:
    """A prévia da API deve anunciar apenas os arquivos disponíveis neste pacote."""
    from app.services.utility_modules.cpfl_gd.profiles import is_sp_automatic

    dossier.package_files = [
        item for item in dossier.package_files if not _is_editable_export_file(item.filename)
    ]
    if is_sp_automatic(dossier.sigla_distribuidora):
        dossier.entregaveis = {
            key: value for key, value in dossier.entregaveis.items()
            if key not in {"anexo_e", "anexo_f", "anexo_g1", "anexo_g2"}
        }
        dossier.alertas_normativos.append(CPFL_FREE_NOTE)


@reuse_verified_pdf()
def _build_all_dossier_artifacts(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    config_override: HomologationConfigInput | None = None,
    *,
    include_dxf: bool = True,
    include_zip_extras: bool = True,
    can_export_editables: bool,
    font_config: Any = None,
) -> tuple[HomologationDossierResponse, dict[str, bytes]]:
    """Constrói os arquivos padronizados do dossiê de homologação compartilhando FontConfiguration e liberando memória intermediária."""
    fc = font_config or FontConfiguration()
    stage = "Avaliação do Dossiê"
    try:
        dossier = evaluate_homologation_dossier(db, project, profile, config_override, verify_art_bytes=True)
        require_export(dossier)
        proposal = build_commercial_proposal_analysis(project)
        strings = _compute_strings(project)
        mod_doc, inv_doc = match_project_equipment_docs(
            db,
            project,
            module_doc_id=(config_override.module_doc_id if config_override else None) or (project.homologation_config or {}).get("module_doc_id"),
            inverter_doc_id=(config_override.inverter_doc_id if config_override else None) or (project.homologation_config or {}).get("inverter_doc_id"),
        )

        from app.services.utility_modules.cpfl_gd import forms as cpfl_forms

        is_cpfl_sp = cpfl_forms.is_sp_automatic(dossier.sigla_distribuidora)
        if is_cpfl_sp and config_override and _merge_config(project, config_override) != _merge_config(project, None):
            raise HTTPException(422, "CPFL_CONFIG_NAO_SALVA · Salve os dados antes de exportar os anexos.")
        cpfl_official_files: dict[str, bytes] = {}
        if dossier.official_forms:
            stage = "Anexos oficiais"
            module = module_for(project.utility_company)
            official_files = module.forms.generate(project, _merge_config(project, config_override), dossier.sigla_distribuidora)
        elif is_cpfl_sp:
            stage = "Anexos oficiais CPFL (GED 15303 v13.0)"
            from app.services.utility_modules.coordinates import format_sirgas_bundle
            eng_cpfl = compute_engineering_result(project, db=db, mod_doc=mod_doc, inv_doc=inv_doc,
                config_override=config_override.model_dump(exclude_unset=True) if config_override else None)
            coords_cpfl = format_sirgas_bundle(dossier.latitude, dossier.longitude, confirmada=bool(dossier.latitude and dossier.longitude))
            cpfl_official_files = cpfl_forms.generate_package_files(
                project,
                _merge_config(project, config_override),
                profile,
                dossier.sigla_distribuidora,
                dossier,
                eng_cpfl,
                coords_cpfl,
                can_export_editables=can_export_editables,
                mod_doc=mod_doc,
                inv_doc=inv_doc,
                font_config=fc,
            )
            form_pdf = b""
            memorial_pdf = b""
        else:
            stage = "01 · Formulário de Solicitação de Acesso"
            form_pdf = generate_access_form_pdf(project, profile, dossier, font_config=fc)

            stage = "02 · Memorial Descritivo Técnico"
            memorial_pdf = generate_technical_memorial_pdf(
                db,
                project,
                profile,
                dossier,
                proposal=proposal,
                strings=strings,
                font_config=fc,
            )

        stage = "03 · Diagrama Unifilar (CAD/PDF)"
        neo_ready = dossier.apto_para_protocolo and dossier.neo_review
        dxf_bytes, unifilar_pdf = generate_unifilar_pdf(
            project, profile, config_override=config_override, font_config=fc,
            neo_review_digest=dossier.neo_review["digest"] if neo_ready else None,
        )
        if not include_dxf:
            del dxf_bytes
            dxf_bytes = b""
        gc.collect()

        mod = module_for(project.utility_company)
        forces_icp = bool(mod and getattr(mod, "FORCES_ICP_ART", False))
        includes_excel = bool(mod and getattr(mod, "INCLUDES_EXCEL_MEMORIAL", False))
        includes_comp = bool(mod and getattr(mod, "INCLUDES_SEPARATE_COMPENSATION_PDF", False))

        stage = "04 · ART / TRT"
        art_pdf = None
        if any(item.filename == documents.ART for item in dossier.package_files):
            art_pdf = verified_bytes(project)
            if not art_pdf:
                raise HTTPException(422, "O PDF da ART/TRT não está disponível. Refaça a conferência.")
        stage = "05 · Datasheets e INMETRO"
        datasheets_pdf = (neo_docs.equipment_index(dossier, fc) if neo_ready else
                          build_datasheets_and_inmetro_bundle_pdf(project, mod_doc, inv_doc))

        needs_procuracao = not resolve_applicant_is_holder(project)
        procuracao_pdf: bytes | None = None
        if needs_procuracao:
            stage = "06 · Procuração do Cliente"
            procuracao_pdf = generate_power_of_attorney_pdf(project, profile, dossier, font_config=fc)

        stage = "07 · Placa de Advertência"
        placa_pdf = generate_warning_plaque_pdf(project, profile, font_config=fc)
        gc.collect()
    except HTTPException:
        raise
    except Exception as exc:
        raise RuntimeError(f"Falha na etapa '{stage}': {exc}") from exc

    files = {
        **(official_files if dossier.official_forms else (cpfl_official_files if is_cpfl_sp else {"01_Formulario_Solicitacao_Acesso.pdf": form_pdf})),
        "03_Diagrama_Unifilar.pdf": unifilar_pdf,
        **({documents.ART: art_pdf} if art_pdf else {}),
        "05_Datasheets_e_Inmetro.pdf": datasheets_pdf,
        **({"06_Procuracao_Cliente.pdf": procuracao_pdf} if procuracao_pdf is not None else {}),
        "07_Placa_Advertencia_Padrao.pdf": placa_pdf,
    }
    if dossier.modulo_normativo and dossier.include_trifilar:
        tri_dxf, files["03C_Trifilar.pdf"] = generate_unifilar_pdf(project, profile, config_override=config_override, font_config=fc, trifilar=True)
        if include_dxf:
            files["03C_Trifilar.dxf"] = tri_dxf
    if dossier.modulo_normativo and dossier.site_survey:
        site_dxf, files[board.STEM + ".pdf"] = board.generate(project, profile, dossier, fc)
        if include_dxf:
            files[board.STEM + ".dxf"] = site_dxf
    if include_dxf:
        files["03_Diagrama_Unifilar.dxf"] = dxf_bytes
    pdf_only_note = (
        "Pacote grátis somente em PDF: diagramas .DXF, planilhas Excel (.XLSX/.XLSM), "
        "documentos Word (.DOCX) e CSV editáveis ficam disponíveis em projetos pagos ou com concessão do administrador."
    )
    if dossier.official_forms:
        if include_zip_extras:
            listed_official = [
                k for k in official_files if include_dxf or not _is_editable_export_file(k)
            ]
            lines = [
                "Arquivos para revisão e assinatura pelo responsável técnico", *listed_official,
                dossier.status_desenho, dossier.status_assinatura, *dossier.alertas_normativos,
                *(f"{key} · {value}" for key, value in dossier.entregaveis.items()),
            ]
            if not include_dxf:
                lines.append(pdf_only_note)
            files["00_Pendencias.txt"] = "\n".join(lines).encode()
        return dossier, files
    if is_cpfl_sp:
        if include_zip_extras:
            has_benef = bool(dossier.credit_allocations)
            g_note = "Anexo G.1/G.2 incluído conforme aplicabilidade." if has_benef else "Anexo G.1: não aplicável — autoconsumo local sem UCs beneficiárias."
            if has_benef and not include_dxf:
                g_note = "Anexo G aplicável, ausente do pacote grátis."
            listed_cpfl = [
                k for k in cpfl_official_files if include_dxf or not _is_editable_export_file(k)
            ]
            lines = [
                "Pacote CPFL de estudo/revisão no escopo BT (apto_para_protocolo = False até prova externa).",
                "Modelos oficiais incluídos: " + (", ".join(listed_cpfl) if listed_cpfl else "nenhum arquivo oficial PDF nesta configuração."),
                "Anexo F substitui o memorial descritivo genérico (não anexar duplicado).",
                g_note,
                dossier.status_desenho,
                dossier.status_assinatura,
                *dossier.alertas_normativos,
            ]
            if not include_dxf:
                lines.append(CPFL_FREE_NOTE)
                lines.append(pdf_only_note)
            files["00_Pendencias.txt"] = "\n".join(lines).encode()
        return dossier, files
    memorial = ("02_Memorial_Descritivo_Tecnico.pdf", memorial_pdf)
    if dossier.sigla_distribuidora in neo_docs.PROFILES:
        eng = compute_engineering_result(project, db=db, mod_doc=mod_doc, inv_doc=inv_doc,
            config_override=config_override.model_dump(exclude_unset=True) if config_override else None)
        neo_docs.add_documents(project, dossier, eng, files, fc)
    elif includes_comp:
        files[documents.COMPENSATION] = documents.compensation_pdf(project, dossier, fc)
    if includes_excel and include_zip_extras:
        if include_dxf:
            documents.insert_memorial(files, memorial, (documents.SHEET, documents.memorial_sheet(project, dossier)))
        else:
            files[memorial[0]] = memorial_pdf
        lines = [
            dossier.status_desenho, dossier.status_assinatura, *dossier.alertas_normativos,
            *(f"{key} · {value}" for key, value in dossier.entregaveis.items()),
        ]
        if not include_dxf:
            lines.append(pdf_only_note)
        files["00_Pendencias.txt"] = "\n".join(lines).encode()
    else:
        files[memorial[0]] = memorial_pdf
        if not include_dxf and include_zip_extras and "00_Pendencias.txt" not in files:
            files["00_Pendencias.txt"] = pdf_only_note.encode()
    return dossier, files


def generate_homologation_zip(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    config_override: HomologationConfigInput | None = None,
    *,
    export_mode: str = "estudo",
    approved_by: str | None = None,
    declaration: str | None = None,
    crosscheck_overrides: dict[str, dict[str, Any]] | None = None,
    include_dxf: bool = True,
) -> tuple[bytes, str]:
    """Empacota todo o dossiê de homologação em um arquivo .ZIP padronizado com manifesto verificável."""
    import json
    import re as _re
    from app.services.dossier_crosscheck import generated_sheet_cells, run_dossier_crosscheck
    from app.services.dossier_manifest import build_dossier_manifest, export_manifest, reject_unsaved_export
    from app.services.ess_review import STUDY_NOTICE, is_ess

    reject_unsaved_export(export_mode, config_override)
    if export_mode == "pronto" and is_ess(project.utility_company):
        raise HTTPException(422, ["ESS_ESTUDO · " + STUDY_NOTICE])
    dossier, files = _build_all_dossier_artifacts(
        db,
        project,
        profile,
        config_override,
        include_dxf=include_dxf,
        include_zip_extras=True,
        can_export_editables=include_dxf,
    )
    if export_mode != "pronto":
        if is_ess(project.utility_company) and "00_Pendencias.txt" in files:
            files["00_Pendencias.txt"] = (STUDY_NOTICE + "\n").encode() + files["00_Pendencias.txt"]
        zip_materials(project, files)
        if include_dxf and (drawing := location_dxf(project)):
            files["Localizacao_SIRGAS2000_Estudo.dxf"] = drawing
    else:
        safe_annex_re = _re.compile(r"^Anexos/[a-z0-9_]+/[a-z0-9_]+\.(pdf|jpg|jpeg|png|webp)$")
        allowed_pronto = {
            item.filename
            for item in dossier.package_files
            if item.filename != "Localizacao_SIRGAS2000_Estudo.dxf"
            and (include_dxf or not _is_editable_export_file(item.filename))
        }
        files = {
            fname: content
            for fname, content in files.items()
            if (fname in allowed_pronto or safe_annex_re.fullmatch(fname))
            and (include_dxf or not _is_editable_export_file(fname))
        }

    crosscheck_files = dict(files)
    eng = compute_engineering_result(project, db=db, config_override=config_override.model_dump(exclude_unset=True) if config_override else None)
    art_draft = build_art_draft(project, profile, eng=eng)
    proposal = build_commercial_proposal_analysis(project)
    crosscheck = run_dossier_crosscheck(
        project,
        dossier,
        eng,
        art_draft,
        proposal,
        dxf_bytes=crosscheck_files.get("03_Diagrama_Unifilar.dxf"),
        generated_files=crosscheck_files,
        xlsm_cells=generated_sheet_cells(crosscheck_files),
        overrides=crosscheck_overrides,
    )
    if not include_dxf:
        files = {
            fname: content
            for fname, content in files.items()
            if not _is_editable_export_file(fname)
        }
    manifest = build_dossier_manifest(
        project,
        profile,
        dossier,
        eng,
        crosscheck,
        files_bytes=files,
        export_mode=export_mode,
        approved_by=approved_by,
        declaration=declaration,
    )
    if export_mode == "pronto" and manifest["readiness_reasons"]:
        raise HTTPException(422, manifest["readiness_reasons"])
    files["00_Manifesto_Dossie.json"] = json.dumps(export_manifest(manifest), ensure_ascii=False, indent=2).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname, content in files.items():
            zf.writestr(fname, content)
    files.clear()
    gc.collect()
    safe_code = project.code.replace("/", "-")
    safe_util = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in dossier.utility_company).strip("_")
    zip_name = f"Dossie_Homologacao_{safe_util}_{safe_code}_{export_mode}.zip"
    return buf.getvalue(), zip_name


def generate_unified_dossier_pdf(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    config_override: HomologationConfigInput | None = None,
    *,
    export_mode: str = "estudo",
    can_export_editables: bool = False,
) -> tuple[bytes, str]:
    """Mescla os PDFs do dossiê em um único PDF com capa institucional, declaração de escopo/modelos e índice paginado."""
    from app.services.dossier_manifest import reject_unsaved_export
    from app.services.ess_review import STUDY_NOTICE, is_ess

    reject_unsaved_export(export_mode, config_override)
    if export_mode == "pronto" and is_ess(project.utility_company):
        raise HTTPException(422, ["ESS_ESTUDO · " + STUDY_NOTICE])
    fc = FontConfiguration()
    dossier, files = _build_all_dossier_artifacts(
        db,
        project,
        profile,
        config_override,
        include_dxf=False,
        include_zip_extras=False,
        can_export_editables=can_export_editables,
        font_config=fc,
    )
    # O fluxo inicial avalia a versão salva. O ZIP também confere o manifesto,
    # mas o PDF consolidado precisa verificar os dados efetivos antes da montagem.
    if export_mode == "pronto" and dossier.art_review.get("blocked", True):
        raise HTTPException(422, ["ART/TRT · " + dossier.art_review.get("message", "Revise o anexo.")])
    rule = get_concessionaria_rule(project.utility_company)
    mod = module_for(project.utility_company)
    forces_icp = bool(mod and getattr(mod, "FORCES_ICP_ART", False))
    includes_comp = bool(mod and getattr(mod, "INCLUDES_SEPARATE_COMPENSATION_PDF", False))
    from app.services.utility_modules import manifest_for

    manifest = manifest_for(rule.utility_key, fallback_rule=rule)
    company_name = profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia"
    engineer_name = profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico"
    reg_num = profile.registration_number if profile and profile.registration_number else "CREA / CFT"
    logo_uri = (_load_upload_as_data_uri(profile.logo_url, profile.integrador_id) if profile else None)
    now_br = datetime.now(timezone.utc).strftime("%d/%m/%Y")

    ordered_specs: list[tuple[str, str, str]] = [
        ("01", "Formulário de Solicitação de Acesso (REN 1.000/1.059)", "01_Formulario_Solicitacao_Acesso.pdf"),
        ("02", "Memorial Descritivo Técnico e de Cálculo (NBR 16690 / NBR 5410)", "02_Memorial_Descritivo_Tecnico.pdf"),
        ("03", f"Diagrama Unifilar Completo — Prancha {rule.default_sheet} ({rule.norm_code})", "03_Diagrama_Unifilar.pdf"),
        ("04", "ART/TRT anexada · "+dossier.art_review["state"]+" · cópia para leitura", documents.ART),
        ("05", "Datasheets Técnicos e Certificados INMETRO (Portaria 140/2022)", "05_Datasheets_e_Inmetro.pdf"),
        *(
            [("06", "Procuração do Titular da Unidade Consumidora", "06_Procuracao_Cliente.pdf")]
            if "06_Procuracao_Cliente.pdf" in files
            else []
        ),
        ("07", "Placa de advertência", "07_Placa_Advertencia_Padrao.pdf"),
    ]

    from app.services.utility_modules.cpfl_gd import PORTAL_MIRROR_PDF

    if forces_icp:
        if dossier.official_forms:
            ordered_specs = module_for(project.utility_company).forms.ordered(ordered_specs, dossier)
        elif includes_comp:
            comp_label = (
                "Anexo III · Compensação (genérico)"
                if (dossier.remote_self_consumption or dossier.credit_allocations)
                else "Anexo III · Compensação (não aplicável — autoconsumo local)"
            )
            ordered_specs.append(("08", comp_label, documents.COMPENSATION))
        if dossier.include_trifilar:
            index = next(i for i, row in enumerate(ordered_specs) if row[0] == "03")
            ordered_specs.insert(index + 1, ("03C", "Trifilar FV de estudo", "03C_Trifilar.pdf"))
        if dossier.site_survey:
            index = next(i for i, row in enumerate(ordered_specs) if row[0] == "03")
            ordered_specs.insert(index + 1, ("03B", board.TITLE, board.STEM + ".pdf"))
    elif PORTAL_MIRROR_PDF in files:
        ordered_specs = [row for row in ordered_specs if row[0] not in ("01", "02")]
        ordered_specs.insert(0, ("08", "Espelho Assistido · Serviço 60 CPFL (anexos oficiais E/F/G em .docx/.xlsx sob projeto pago ou concessão)", PORTAL_MIRROR_PDF))
    elif neo_docs.LIST in files:
        ordered_specs.append(("08", "Lista de compensação", neo_docs.LIST))
        if neo_docs.REPORT in files:
            ordered_specs.append(("09", "Portal GD e blocos", neo_docs.REPORT))
        from app.services.dossier_crosscheck import run_dossier_crosscheck
        from app.services.dossier_manifest import build_dossier_manifest
        eng = compute_engineering_result(project, db=db,
            config_override=config_override.model_dump(exclude_unset=True) if config_override else None)
        check = run_dossier_crosscheck(project, dossier, eng, build_art_draft(project, profile, eng=eng),
                                       build_commercial_proposal_analysis(project), generated_files=files)
        package = build_dossier_manifest(project, profile, dossier, eng, check, files_bytes=files, export_mode=export_mode)
        if export_mode == "pronto" and package["readiness_reasons"]:
            raise HTTPException(422, package["readiness_reasons"])
        files[neo_docs.INDEX] = neo_docs.index_pdf(dossier, package, fc)
        ordered_specs.append(("10", "Manifesto SHA-256", neo_docs.INDEX))
    elif includes_comp:
        comp_label = (
            "Anexo III · Compensação (genérico)"
            if (dossier.remote_self_consumption or dossier.credit_allocations)
            else "Anexo III · Compensação (não aplicável — autoconsumo local)"
        )
        ordered_specs.append(("08", comp_label, documents.COMPENSATION))
    # Conta páginas reais de cada documento para montar o índice paginado exato (Capa+Índice = página 1)
    toc_entries: list[tuple[str, str, int, int]] = []
    ordered_pdfs: list[bytes] = []
    external_pdf = None
    insert_at = 0
    cursor_page = 2  # Página 1 é a Capa + Índice do Dossiê
    for num, title, key in ordered_specs:
        if key == documents.ART and key not in files:
            continue
        pdf_bytes = files.pop(key)
        if key == documents.ART:
            external_pdf = pdf_bytes
            insert_at = cursor_page - 1
            pg_count = attachment(project).get("page_count")
            if not pg_count:
                pg_count = len(inspect_stored(pdf_bytes,project.integrador_id)["pages"])
        else:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            pg_count = len(reader.pages)
            del reader
            ordered_pdfs.append(pdf_bytes)
        toc_entries.append((num, title, cursor_page, pg_count))
        cursor_page += pg_count

    total_pages = cursor_page - 1

    toc_rows = "\n".join(
        f"""<tr>
          <td class="mono center" style="font-weight:bold;color:#D97706;">{num}</td>
          <td style="font-weight:600;color:#0F172A;">{_esc(title)}</td>
          <td class="mono center">{pg_count} pág.</td>
          <td class="mono right" style="font-weight:bold;color:#0F172A;">Pág. {start_pg:02d}</td>
        </tr>"""
        for num, title, start_pg, pg_count in toc_entries
    )

    logo_html = (
        f'<div class="logo-box"><img src="{logo_uri}" alt="Logo" /></div>'
        if logo_uri
        else f'<div class="logo-txt">{_esc(company_name[:26])}</div>'
    )

    non_official_docs = (
        [d.nome_oficial for d in manifest.documentos if d.status_template != "oficial_preenchido"]
        if manifest
        else []
    )
    non_applicable_notes: list[str] = []
    if not dossier.remote_self_consumption and not dossier.credit_allocations:
        non_applicable_notes.append("Sistema de Compensação / Rateio (Autoconsumo local sem UCs beneficiárias)")
    norm_summary = (
        " · ".join(f"{n.codigo} ({n.revisao})" for n in manifest.identidade.normas[:2])
        if manifest and manifest.identidade.normas
        else rule.norm_code
    )
    scope_summary = (
        f"Ligações {', '.join(manifest.escopo.ligacoes_suportadas)} · até {manifest.escopo.potencia_max_kw:g} kW"
        if manifest
        else "Microgeração BT até 75 kW"
    )
    readiness_label = (
        "APTO PARA PROTOCOLO (após assinaturas do RT e titular)"
        if dossier.apto_para_protocolo
        else "PACOTE DE ESTUDO / CONFERÊNCIA — substituir modelos ausentes e revisar pendências antes do protocolo"
    )

    if is_ess(project.utility_company):
        readiness_label = STUDY_NOTICE

    if dossier.sigla_distribuidora in neo_docs.PROFILES:
        scope_summary = manifest.escopo.resumo_suportado
        readiness_label = (
            "Conferência interna registrada. Originais no ZIP. A distribuidora decide sobre o pedido."
            if export_mode == "pronto" and dossier.apto_para_protocolo else "Estudo para conferência do responsável técnico."
        )
    cover_html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Dossiê Unificado de Homologação — {_esc(project.code)}</title>
<style>
  @page {{ size: A4 portrait; margin: 0; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; background: #F8FAFC; }}
  .top {{ background: #0F172A; color: #FFF; padding: 14mm 18mm 12mm 18mm; border-bottom: 4pt solid #F59E0B; }}
  .top-row {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8mm; }}
  .logo-box {{ background: #FFF; border-radius: 7pt; padding: 5pt 10pt; height: 15mm; display: flex; align-items: center; }}
  .logo-box img {{ max-height: 12mm; max-width: 54mm; object-fit: contain; }}
  .logo-txt {{ color: #F59E0B; font-weight: 800; font-size: 11pt; }}
  .kicker {{ display: inline-block; background: rgba(245,158,11,0.18); color: #FBBF24; border: 0.8pt solid rgba(245,158,11,0.45); border-radius: 4pt; padding: 2.5pt 8pt; font-size: 7.2pt; font-weight: bold; letter-spacing: 0.8pt; }}
  h1 {{ margin: 5mm 0 2mm 0; font-size: 19pt; font-weight: 800; line-height: 1.15; }}
  .sub {{ margin: 0; font-size: 9pt; color: #CBD5E1; }}
  .content {{ padding: 9mm 18mm; }}
  .info-card {{ background: #FFF; border: 0.9pt solid #CBD5E1; border-radius: 8pt; padding: 9pt 12pt; margin-bottom: 6mm; }}
  .decl-card {{ background: #FFFBEB; border: 0.9pt solid #F59E0B; border-radius: 6pt; padding: 7pt 10pt; margin-bottom: 6mm; font-size: 7.4pt; line-height: 1.38; color: #78350F; }}
  .decl-card p {{ margin: 0 0 2.5pt 0; }}
  .grid {{ display: flex; gap: 12pt; font-size: 8.2pt; }}
  .col {{ flex: 1; }}
  .col p {{ margin: 0 0 3.5pt 0; }}
  h2 {{ font-size: 9.5pt; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5pt; margin: 0 0 5pt 0; color: #0F172A; }}
  table {{ width: 100%; border-collapse: collapse; background: #FFF; border: 0.9pt solid #CBD5E1; border-radius: 6pt; overflow: hidden; font-size: 8.1pt; }}
  th {{ background: #0F172A; color: #FFF; padding: 5.5pt 8pt; font-size: 7pt; text-transform: uppercase; text-align: left; }}
  td {{ padding: 5.5pt 8pt; border-bottom: 0.6pt solid #E2E8F0; }}
  .mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.8pt; }}
  .center {{ text-align: center; }}
  .right {{ text-align: right; }}
  .foot {{ position: fixed; bottom: 0; left: 0; right: 0; background: #FFF; border-top: 0.8pt solid #E2E8F0; padding: 8pt 18mm; display: flex; justify-content: space-between; font-size: 7.6pt; color: #475569; }}
</style></head><body>
  <div class="top">
    <div class="top-row">
      {logo_html}
      <div style="text-align:right;font-size:8.2pt;color:#CBD5E1;">
        <strong style="color:#F59E0B;font-family:'DejaVu Sans Mono',monospace;font-size:10pt;">{_esc(project.code)}</strong><br/>
        Protocolo {_esc(rule.utility_key)} ({_esc(rule.norm_code)})<br/>
        Emissão: {now_br} · Total: {total_pages} páginas
      </div>
    </div>
    <div class="kicker">{"DOSSIÊ PARA REVISÃO" if dossier.modulo_normativo else "DOSSIÊ COMPLETO DE HOMOLOGAÇÃO"} · LEI 14.300 / REN 1.000 (1.059)</div>
    {"Modelos oficiais para revisão · assinatura e validação da prancha pendentes" if dossier.official_forms else documents.banner(dossier, "Estudo · Anexos I, II e III")}
    <h1>Solicitação de Acesso — Microgeração Fotovoltaica</h1>
    <p class="sub">{_esc(project.client_name)} · UC {_esc(dossier.uc_number)} · {_fmt_num(project.system_power_kwp, 2)} kWp (CC) / {_fmt_num(project.inverter_power_kw, 2)} kW (CA)</p>
  </div>

  <div class="content">
    <div class="info-card">
      <div class="grid">
        <div class="col">
          <p><strong>Titular / Acessante:</strong> {_esc(project.client_name)}</p>
          <p><strong>CPF/CNPJ:</strong> {_esc(project.client_document or "Não informado")}</p>
          <p><strong>Unidade Consumidora (UC):</strong> {_esc(dossier.uc_number)}</p>
          <p><strong>Endereço:</strong> {_esc(project.installation_address)}</p>
        </div>
        <div class="col">
          <p><strong>Concessionária:</strong> {_esc(rule.display_name)}</p>
          <p><strong>Padrão de Entrada:</strong> {_esc(project.connection_type)} · {f"{dossier.calculations.entrance_breaker_a}A ({_fmt_num(dossier.calculations.available_power_kw, 2)} kW)" if dossier.calculations.entrance_breaker_a > 0 else "Disjuntor geral não declarado"}</p>
          <p><strong>Inversor:</strong> {_esc(project.inverter_model)}</p>
          <p><strong>Responsável Técnico:</strong> {_esc(engineer_name)} ({_esc(reg_num)})</p>
        </div>
      </div>
    </div>

    <div class="decl-card">
      <p><strong>Estado do Pacote:</strong> {_esc(readiness_label)}</p>
      <p><strong>Norma / Revisão e Escopo:</strong> {_esc(norm_summary)} · Escopo declarado: {_esc(scope_summary)}.</p>
      {f'<p><strong>Documentos sem modelo oficial gerado pela plataforma:</strong> {_esc(", ".join(non_official_docs[:5]))}.</p>' if non_official_docs else ''}
      {f'<p><strong>Documentos não aplicáveis neste projeto:</strong> {_esc("; ".join(non_applicable_notes))}.</p>' if non_applicable_notes else ''}
    </div>

    <h2>Índice Paginado do Dossiê Técnico ({total_pages} páginas)</h2>
    <table>
      <thead><tr><th class="center" style="width:10%;">Doc.</th><th>Descrição do Documento</th><th class="center" style="width:14%;">Extensão</th><th class="right" style="width:16%;">Página</th></tr></thead>
      <tbody>{toc_rows}</tbody>
    </table>
  </div>

  <div class="foot">
    <div><strong>{_esc(company_name)}</strong> · Dossiê consolidado via AutoSolar IA</div>
    <div>Checklist Conformidade: <strong>{dossier.checklist_passed}/{dossier.checklist_total} itens aprovados</strong></div>
  </div>
</body></html>"""

    cover_pdf_bytes = HTML(string=cover_html, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=fc)
    assert cover_pdf_bytes is not None

    writer = PdfWriter()
    writer.add_metadata({
        "/ArtSHA256": dossier.art_review.get("sha256") or "",
        "/ArtEstado": dossier.art_review["state"],
    })
    for pg in PdfReader(io.BytesIO(cover_pdf_bytes)).pages:
        writer.add_page(pg)
    del cover_pdf_bytes

    while ordered_pdfs:
        pdf_chunk = ordered_pdfs.pop(0)
        reader = PdfReader(io.BytesIO(pdf_chunk))
        for pg in reader.pages:
            writer.add_page(pg)
        del reader
        del pdf_chunk

    out_buf = io.BytesIO()
    writer.write(out_buf)
    del writer
    gc.collect()
    safe_code = project.code.replace("/", "-")
    safe_util = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in dossier.utility_company).strip("_")
    pdf_name = f"Dossie_Unificado_{safe_util}_{safe_code}.pdf"
    result = out_buf.getvalue()
    if external_pdf:
        result = insert_reading_copy(result,external_pdf,insert_at,project.integrador_id)
    return result, pdf_name
