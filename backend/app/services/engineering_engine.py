"""Motor único de resultado de engenharia versionado (EngineeringResult v1)."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.services.utility_modules import code_for
from app.schemas.engineering import (
    ENGINEERING_RULES_VERSION,
    ENGINEERING_SCHEMA_VERSION,
    EngineeringAcCircuit,
    EngineeringCommercialSummary,
    EngineeringDcCircuit,
    EngineeringEquipment,
    EngineeringFinding,
    EngineeringResult,
    EngineeringStringItem,
)
from app.services.bt_entry import POLES
from app.services.canonical_source import read_canonical_source, resolve_canonical_grounding
from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.normas_seed import utility_key_to_slug
from app.services.solar_engine import (
    CABLE_AMPACITY_NBR5410,
    COPPER_RESISTIVITY_OHM_MM2_M,
    MODULE_CATALOG,
    STANDARD_BREAKERS_A,
    TEMPERATURE_GROUPING_FACTOR,
    corrected_module_voc,
    dc_drop_pct,
    dc_voltage_limit,
    inverter_phase_current,
    plan_dc_strings,
)
from app.services.utility_modules import BY_SLUG

DEFAULT_BETA_VMP_PCT_PER_C = -0.35  # Premissa conservadora registrada (ABNT NBR 16690 / fichas Si-c)
CELL_TEMP_MAX_HOT_C = 70.0
STC_TEMP_C = 25.0


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (TypeError, ValueError):
        return None


def _base_ampacity(section_mm2: float) -> float:
    for sec, amp in CABLE_AMPACITY_NBR5410:
        if sec >= section_mm2:
            return amp
    return CABLE_AMPACITY_NBR5410[-1][1]


def _parse_mppt_range(raw: str | None) -> tuple[float | None, float | None]:
    if not raw:
        return None, None
    nums = [float(m.replace(",", ".")) for m in re.findall(r"\d+(?:[.,]\d+)?", str(raw))]
    if len(nums) >= 2:
        return min(nums[0], nums[1]), max(nums[0], nums[1])
    return None, None


def _compute_available_power_kw(connection_type: str, nominal_v: int, entrance_breaker_a: int) -> float:
    if connection_type == "Trifásico":
        return round((math.sqrt(3) * nominal_v * entrance_breaker_a) / 1000.0, 2)
    return round((nominal_v * entrance_breaker_a) / 1000.0, 2)


def _recommended_min_breaker_a(connection_type: str, nominal_v: int, inverter_kw: float) -> int:
    is_tri = connection_type == "Trifásico"
    req_i = inverter_phase_current(inverter_kw, max(nominal_v, 1), is_tri)
    return next((b for b in STANDARD_BREAKERS_A if b >= req_i), STANDARD_BREAKERS_A[-1])


def _select_stc_from_catalog(wp: int) -> dict[str, float]:
    spec = MODULE_CATALOG.get(wp) or dict.fromkeys(("voc", "vmpp", "isc", "imp", "beta_voc"), 0.0)
    return {
        "voc": float(spec["voc"]),
        "vmpp": float(spec["vmpp"]),
        "isc": float(spec["isc"]),
        "imp": float(spec["imp"]),
        "beta_voc": float(spec["beta_voc"]),
    }


def _corrected_vmp_hot(vmpp: float, beta_vmp_pct: float, t_cell_c: float = CELL_TEMP_MAX_HOT_C) -> float:
    return round(vmpp * (1.0 + (beta_vmp_pct / 100.0) * (t_cell_c - STC_TEMP_C)), 2)


def _corrected_vmp_cold(vmpp: float, beta_vmp_pct: float, t_min_c: float) -> float:
    return round(vmpp * (1.0 + (beta_vmp_pct / 100.0) * (t_min_c - STC_TEMP_C)), 2)


def _build_grounding_spec(project: Any, utility_slug: str, bom_vals: dict[str, Any]) -> tuple[str, float | None]:
    grounding = resolve_canonical_grounding(project)
    if bom_vals and "topology" in bom_vals:
        from app.services.bom_documents import protection

        spec_text = str(protection(bom_vals)[2])
        return spec_text, grounding.resistance_ohm
    parts: list[str] = []
    if grounding.earth_mm2 is not None:
        parts.append(f"condutor terra {grounding.earth_mm2:g} mm²")
    if grounding.rods is not None:
        rod_label = f" ({grounding.rod_spec})" if grounding.rod_spec else ""
        parts.append(f"{grounding.rods} haste(s){rod_label}")
    if grounding.resistance_ohm is not None:
        parts.append(f"R medida = {grounding.resistance_ohm:g} Ω")
    else:
        parts.append("resistência de aterramento pendente de medição")
    module = BY_SLUG.get(utility_slug)
    base_spec = getattr(module, "GROUNDING_SPEC", None) or "Malha de aterramento e BEP (ABNT NBR 5410 / NBR 16690)."
    return f"{base_spec} ({'; '.join(parts)})", grounding.resistance_ohm


def _build_strings(
    project: Any,
    sizing: dict[str, Any],
    *,
    voc_mod: float,
    vmpp_mod: float,
    isc_mod: float,
    imp_mod: float,
    beta_voc: float,
    beta_vmp: float,
    min_temp_c: float,
    dc_mm2: float,
) -> list[EngineeringStringItem]:
    total_modules = int(getattr(project, "module_count", 0) or 0)
    if total_modules <= 0:
        return []
    mppt_count = max(1, int(sizing.get("inverter_mppt_count") or 2))
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or getattr(project, "connection_type", ""))
    inv_type = str(sizing.get("inverter_type") or "string")
    max_dc_v = int(sizing.get("inverter_max_dc_v") or (1000 if is_three_phase else 600))
    bom_vals = (sizing.get("bom") or {}).get("values", {})
    bom_strings = (sizing.get("bom") or {}).get("strings") or []
    if bom_vals:
        dc_spec = str(sizing.get("dc_cable_specification") or f"2x(1x{dc_mm2:g}mm²) Solar 1,8kV CC")
    elif inv_type == "micro":
        dc_spec = f"MC4 Solar {dc_mm2:g}mm² (MLPE)"
    else:
        dc_spec = f"2x(1x{dc_mm2:g}mm²) Solar 1,8kV CC"

    voc_cold_mod = corrected_module_voc(voc_mod, beta_voc, min_temp_c)
    vmpp_hot_mod = _corrected_vmp_hot(vmpp_mod, beta_vmp)

    raw_pairs: list[tuple[int, int]] = []
    if bom_strings:
        raw_pairs = [(int(n), int(mppt)) for n, mppt in bom_strings]
    elif inv_type == "micro":
        mods_per_ch = 2 if max_dc_v >= 100 and total_modules >= 2 else 1
        channels = max(1, math.ceil(total_modules / mods_per_ch))
        base, rem = divmod(total_modules, channels)
        for idx in range(channels):
            raw_pairs.append((base + (1 if idx < rem else 0), (idx % mppt_count) + 1))
    else:
        raw_pairs = plan_dc_strings(total_modules, mppt_count, max_dc_v, voc_cold_mod)

    counts_per_mppt = Counter(mppt for _, mppt in raw_pairs)
    items: list[EngineeringStringItem] = []
    for idx, (n_mods, mppt) in enumerate(raw_pairs, 1):
        parallel = counts_per_mppt[mppt]
        if bom_vals and bom_vals.get("fuse"):
            fuse = (
                str(bom_vals["fuse"])
                if bom_vals["fuse"] == "Sem fusível"
                else f"Fusível gPV {bom_vals.get('fuse_a', 15):g}A/{bom_vals.get('dc_v', max_dc_v)}V · {bom_vals['fuse']}"
            )
        elif inv_type == "micro":
            fuse = "Entrada independente Microinversor (MLPE)"
        else:
            fuse = f"Fusível gPV {math.ceil(isc_mod * 1.5)}A (revisar coordenação)" if parallel >= 3 else "Sem fusível"

        items.append(
            EngineeringStringItem(
                string_index=idx,
                mppt_index=mppt,
                modules_in_series=n_mods,
                parallel_in_mppt=parallel,
                vmpp_stc_v=round(n_mods * vmpp_mod, 1),
                vmpp_hot_v=round(n_mods * vmpp_hot_mod, 1),
                voc_stc_v=round(n_mods * voc_mod, 1),
                voc_cold_v=round(n_mods * voc_cold_mod, 1),
                imp_a=round(imp_mod, 2),
                isc_a=round(isc_mod, 2),
                dc_cable_section_mm2=dc_mm2,
                dc_cable_spec=dc_spec,
                fuse_spec=fuse,
            )
        )
    return items


def _resolve_documents(project, cfg_dict, db, mod_doc, inv_doc):
    if db is None and hasattr(project, "_sa_instance_state"):
        from sqlalchemy.orm import object_session
        db = object_session(project)
    if db is not None and (mod_doc is None or inv_doc is None) and hasattr(project, "integrador_id"):
        from app.services.equipment_library import match_project_equipment_docs

        m_doc, i_doc = match_project_equipment_docs(
            db=db,
            project=project,
            module_doc_id=cfg_dict.get("module_doc_id"),
            inverter_doc_id=cfg_dict.get("inverter_doc_id"),
        )
        if mod_doc is None:
            mod_doc = m_doc
        if inv_doc is None:
            inv_doc = i_doc
    return mod_doc, inv_doc


def build_frozen_inputs(
    project: Any,
    cfg_dict: dict[str, Any],
    *,
    db: Session | None = None,
    mod_doc: Any = None,
    inv_doc: Any = None,
) -> dict[str, Any]:
    """Congela todas as entradas técnicas e comerciais para cálculo reproduzível e fingerprint SHA-256."""
    if db is not None:
        mod_doc, inv_doc = _resolve_documents(project, cfg_dict, db, mod_doc, inv_doc)
    snap = read_canonical_source(project)
    sizing = dict(getattr(project, "sizing_details", None) or {})
    def digest(data):
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

    def document(doc):
        return {key: getattr(doc, key, None) for key in (
            "id", "model_name", "specs_json", "inmetro_registry", "inmetro_url",
            "datasheet_url", "updated_at", "datasheet_filename", "inmetro_filename",
        )}

    from app.schemas.homologation import ENERGISA_ONLY_CONFIG_KEYS

    is_energisa = "energisa" in (snap.utility_company or "").lower()
    hashed_cfg = {
        k: v
        for k, v in cfg_dict.items()
        if k != "guided_flow" and v is not None and (is_energisa or k not in ENERGISA_ONLY_CONFIG_KEYS)
    }
    raw_t_min = cfg_dict.get("min_ambient_temp_c")
    if raw_t_min is None:
        raw_t_min = sizing.get("min_ambient_temp_c")
    if raw_t_min is None:
        raw_t_min = 5.0
    return {
        "rules_version": ENGINEERING_RULES_VERSION,
        "utility_company": snap.utility_company,
        "connection_type": snap.connection_type,
        "subgroup": snap.subgroup,
        "grid_voltage": snap.grid_voltage,
        "uc_hash": digest(snap.uc_number),
        "sizing_hash": digest(sizing),
        "config_hash": digest(hashed_cfg),
        "documents_hash": digest([document(mod_doc), document(inv_doc)]),
        "grounding_hash": digest(snap.grounding.model_dump()),
        "commercial_hash": digest([_resolve_contract_value(project, sizing, sizing.get("bom")),
            getattr(project, "estimated_monthly_generation_kwh", None),
            getattr(project, "estimated_monthly_savings_brl", None),
            getattr(project, "estimated_annual_savings_brl", None)]),
        "module_power_wp": int(getattr(project, "module_power_wp", 0) or 0),
        "module_count": int(getattr(project, "module_count", 0) or 0),
        "system_power_kwp": round(float(getattr(project, "system_power_kwp", 0.0) or 0.0), 4),
        "inverter_model": str(getattr(project, "inverter_model", "") or ""),
        "inverter_power_kw": round(float(getattr(project, "inverter_power_kw", 0.0) or 0.0), 4),
        "inverter_quantity": int(sizing.get("inverter_quantity", 1) or 0),
        "inverter_type": str(sizing.get("inverter_type") or "string"),
        "inverter_phase": str(sizing.get("inverter_phase") or ""),
        "nominal_voltage_v": sizing.get("nominal_voltage_v"),
        "breaker_rating_a": int(getattr(project, "breaker_rating_a", 0) or 0),
        "ac_cable_section_mm2": float(getattr(project, "ac_cable_section_mm2", None) or sizing.get("ac_cable_section_mm2") or 0.0),
        "dc_cable_section_mm2": float(getattr(project, "dc_cable_section_mm2", None) or sizing.get("dc_cable_section_mm2") or 0.0),
        "ac_cable_distance_m": float(cfg_dict.get("ac_cable_distance_m") or sizing.get("ac_cable_distance_m") or 15.0),
        "dc_cable_distance_m": float(cfg_dict.get("dc_cable_distance_m") or sizing.get("dc_cable_distance_m") or 12.0),
        "min_ambient_temp_c": float(raw_t_min),
        "entrance_breaker_a": cfg_dict.get("entrance_breaker_a"),
        "entrance_environment": cfg_dict.get("entrance_environment") if is_energisa else None,
        "module_doc_id": cfg_dict.get("module_doc_id") or sizing.get("selected_module_doc_id"),
        "inverter_doc_id": cfg_dict.get("inverter_doc_id") or sizing.get("selected_inverter_doc_id"),
        "tariff_brl_kwh": float(getattr(project, "tariff_brl_kwh", 0.0) or 0.0),
        "grounding_resistance_ohm": snap.grounding.resistance_ohm,
        "grounding_earth_mm2": snap.grounding.earth_mm2,
        "grounding_rods": snap.grounding.rods,
    }


def compute_input_fingerprint(frozen_inputs: dict[str, Any]) -> str:
    raw = json.dumps(frozen_inputs, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _resolve_contract_value(
    project: Any,
    sizing: dict[str, Any],
    bom: dict[str, Any] | None,
) -> tuple[float | None, str]:
    if bom and isinstance(bom.get("totals"), dict) and bom["totals"].get("final") is not None:
        return round(float(bom["totals"]["final"]), 2), "bom"
    proposta = getattr(project, "proposta", None)
    if proposta is not None and getattr(proposta, "valor_total", None):
        return round(float(proposta.valor_total), 2), "proposta"
    prop_cfg = getattr(project, "proposal_config", None) or {}
    if isinstance(prop_cfg, dict) and isinstance(prop_cfg.get("final_price_brl"), (int, float)) and prop_cfg["final_price_brl"] > 0:
        return round(float(prop_cfg["final_price_brl"]), 2), "proposta"
    art_cfg = getattr(project, "art_config", None) or {}
    if isinstance(art_cfg, dict) and art_cfg.get("contract_value_brl") is not None:
        return round(float(art_cfg["contract_value_brl"]), 2), "art_manual"
    if isinstance(sizing.get("estimated_capex_brl"), (int, float)) and sizing["estimated_capex_brl"] > 0:
        return round(float(sizing["estimated_capex_brl"]), 2), "estimado_sizing"
    return None, "ausente"


def compute_engineering_result(
    project: Any,
    *,
    db: Session | None = None,
    config_override: dict[str, Any] | None = None,
    mod_doc: Any = None,
    inv_doc: Any = None,
) -> EngineeringResult:
    """Produz o snapshot EngineeringResult único, sem fabricar disjuntor geral ou valores comerciais."""
    cfg_dict = dict(getattr(project, "homologation_config", None) or {})
    if config_override:
        cfg_dict.update({k: v for k, v in config_override.items() if v is not None})

    sizing = dict(getattr(project, "sizing_details", None) or {})
    bom = sizing.get("bom") if isinstance(sizing.get("bom"), dict) else None
    bom_vals = bom.get("values", {}) if bom and isinstance(bom.get("values"), dict) else {}

    mod_doc, inv_doc = _resolve_documents(project, cfg_dict, db, mod_doc, inv_doc)

    rule = get_concessionaria_rule(getattr(project, "utility_company", ""))
    canonical_rule = get_concessionaria_rule(getattr(project, "utility_company", ""), preserve_legacy_key=False)
    slug = utility_key_to_slug(canonical_rule.utility_key)
    module = BY_SLUG.get(slug)

    frozen = build_frozen_inputs(project, cfg_dict, mod_doc=mod_doc, inv_doc=inv_doc)
    fingerprint = compute_input_fingerprint(frozen)

    conn_type = frozen["connection_type"] or "Bifásico"
    is_tri_inv = "Trifásico" in str(sizing.get("inverter_phase") or conn_type)
    nominal_v = int(sizing.get("nominal_voltage_v") or (rule.v_tri if is_tri_inv else rule.v_mono))
    entrance_v = int(rule.v_tri if conn_type == "Trifásico" else rule.v_mono)
    if module and conn_type in POLES:
        entrance_v = module.entry_voltage(code_for(module, slug), frozen.get("grid_voltage") or cfg_dict.get("grid_voltage"), POLES[conn_type])
    elif frozen.get("grid_voltage") and "/" in str(frozen["grid_voltage"]):
        try:
            fn, ff = map(int, str(frozen["grid_voltage"]).split("/", 1))
            entrance_v = fn if conn_type == "Monofásico" else ff
        except ValueError:
            pass

    wp = frozen["module_power_wp"]
    cat_stc = _select_stc_from_catalog(wp)
    mod_specs = (getattr(mod_doc, "specs_json", None) or {}) if mod_doc is not None else {}
    inv_specs = (getattr(inv_doc, "specs_json", None) or {}) if inv_doc is not None else {}

    # Ficha do modelo vinculado prevalece sobre o cache do dimensionamento anterior.
    from app.services.engineering_validations import _models_compatible
    if _models_compatible(sizing.get("module_model"), getattr(mod_doc, "model_name", "")):
        for key, field in (("voc", "voc_v"), ("vmpp", "vmpp_v"), ("imp", "imp_a"),
                           ("isc", "isc_a"), ("beta_voc", "beta_voc"), ("beta_vmp", "beta_vmp")):
            if mod_specs.get(key) is not None:
                sizing["module_" + field] = mod_specs[key]
    if _models_compatible(frozen["inverter_model"], getattr(inv_doc, "model_name", "")):
        for key in ("mppt_count", "max_input_current_a", "strings_per_mppt", "max_isc_a", "max_dc_voltage_v"):
            if inv_specs.get(key):
                field = "inverter_" + ("max_dc_v" if key == "max_dc_voltage_v" else key)
                sizing[field] = min(float(sizing.get(field) or inv_specs[key]), float(inv_specs[key]))

    voc_mod = float(sizing.get("module_voc_v") or mod_specs.get("voc") or cat_stc["voc"])
    vmpp_mod = float(sizing.get("module_vmpp_v") or mod_specs.get("vmpp") or cat_stc["vmpp"])
    isc_mod = float(sizing.get("module_isc_a") or mod_specs.get("isc") or cat_stc["isc"])
    imp_mod = float(sizing.get("module_imp_a") or mod_specs.get("imp") or cat_stc["imp"])
    beta_voc = float(sizing.get("module_beta_voc") or mod_specs.get("beta_voc") or cat_stc["beta_voc"])
    raw_beta_vmp = sizing.get("module_beta_vmp") if sizing.get("module_beta_vmp") is not None else mod_specs.get("beta_vmp")
    has_beta_vmp = raw_beta_vmp is not None
    beta_vmp = float(raw_beta_vmp) if has_beta_vmp else DEFAULT_BETA_VMP_PCT_PER_C

    mppt_min, mppt_max = _parse_mppt_range(sizing.get("inverter_mppt_range_v"))
    if mppt_min is None and inv_specs.get("mppt_min_v") is not None:
        mppt_min = _to_float(inv_specs.get("mppt_min_v"))
    if mppt_max is None and inv_specs.get("mppt_max_v") is not None:
        mppt_max = _to_float(inv_specs.get("mppt_max_v"))
    if _models_compatible(frozen["inverter_model"], getattr(inv_doc, "model_name", "")):
        if inv_specs.get("mppt_min_v"):
            mppt_min = max(mppt_min or 0, float(inv_specs["mppt_min_v"]))
        if inv_specs.get("mppt_max_v"):
            mppt_max = min(mppt_max or math.inf, float(inv_specs["mppt_max_v"]))
    mppt_count = int(sizing.get("inverter_mppt_count") or inv_specs.get("mppt_count") or 0)
    inv_max_dc = int(sizing.get("inverter_max_dc_v") or inv_specs.get("max_dc_voltage_v") or (1000 if is_tri_inv else 600))
    inv_max_i = _to_float(sizing.get("inverter_max_input_current_a") or inv_specs.get("max_input_current_a"))
    inv_max_isc = _to_float(sizing.get("inverter_max_isc_a") or inv_specs.get("max_isc_a") or inv_specs.get("max_isc"))
    inv_strings_per_mppt = int(sizing.get("inverter_strings_per_mppt") or inv_specs.get("strings_per_mppt")) if (sizing.get("inverter_strings_per_mppt") or inv_specs.get("strings_per_mppt")) else None
    mod_max_fuse = _to_float(sizing.get("module_max_fuse_a") or mod_specs.get("max_series_fuse_a") or mod_specs.get("max_fuse_a") or bom_vals.get("max_fuse"))

    dc_mm2 = float(getattr(project, "dc_cable_section_mm2", None) or sizing.get("dc_cable_section_mm2") or 6.0)
    ac_mm2 = float(getattr(project, "ac_cable_section_mm2", None) or sizing.get("ac_cable_section_mm2") or 6.0)
    dc_dist = float(frozen["dc_cable_distance_m"])
    ac_dist = float(frozen["ac_cable_distance_m"])
    t_min = float(frozen["min_ambient_temp_c"])

    strings = _build_strings(
        project,
        dict(sizing, inverter_mppt_count=mppt_count or 2, inverter_max_dc_v=inv_max_dc),
        voc_mod=voc_mod,
        vmpp_mod=vmpp_mod,
        isc_mod=isc_mod,
        imp_mod=imp_mod,
        beta_voc=beta_voc,
        beta_vmp=beta_vmp,
        min_temp_c=t_min,
        dc_mm2=dc_mm2,
    )

    max_series = max((s.modules_in_series for s in strings), default=max(frozen["module_count"] // 2, 1))
    min_series = min((s.modules_in_series for s in strings), default=max_series)
    voc_max_corr = round(max_series * corrected_module_voc(voc_mod, beta_voc, t_min), 1)
    vmpp_min_hot = _corrected_vmp_hot(min_series * vmpp_mod, beta_vmp)
    vmpp_max_cold = _corrected_vmp_cold(max_series * vmpp_mod, beta_vmp, t_min)
    dc_limit = dc_voltage_limit(inv_max_dc)
    voc_within_limit = voc_max_corr <= dc_limit + 1e-6

    is_micro = frozen["inverter_type"] == "micro"
    eff_dc_dist = 1.5 if is_micro else dc_dist
    dc_amp_base = 55.0 if dc_mm2 >= 6.0 else 41.0
    dc_amp_corr = round(dc_amp_base * 0.82, 1)
    dc_dv_pct = round(dc_drop_pct(2 * eff_dc_dist, imp_mod, dc_mm2, max(min_series * vmpp_mod, 1.0)), 2)
    dc_dv_v = round(dc_dv_pct * (min_series * vmpp_mod) / 100.0, 2)
    dc_design_i = round(1.25 * isc_mod, 2)
    dc_formula = (
        f"ΔV_CC = (2 × 0,01724 × (1 + 0,00393 × 70) × {eff_dc_dist:g} m × {imp_mod:.2f} A) / "
        f"({dc_mm2:g} mm² × {min_series * vmpp_mod:.1f} V) × 100 = {dc_dv_pct:.2f}% · menor série"
    )

    # Corrente CA unificada com FP = 0,99 (mesma fórmula de solar_engine)
    inv_kw = float(getattr(project, "inverter_power_kw", 0.0) or 0.0)
    ac_nom_i = inverter_phase_current(inv_kw, nominal_v, is_tri_inv)
    ac_design_i = round(ac_nom_i * 1.25, 1)
    ac_amp_base = _base_ampacity(ac_mm2)
    ac_corr_factor = TEMPERATURE_GROUPING_FACTOR
    ac_amp_corr = round(ac_amp_base * ac_corr_factor, 1)
    k_phase = math.sqrt(3) if is_tri_inv else 2.0
    k_label = "√3" if is_tri_inv else "2"
    ac_dv_v = round((k_phase * COPPER_RESISTIVITY_OHM_MM2_M * ac_dist * ac_nom_i) / max(ac_mm2, 0.5), 2)
    ac_dv_pct = round((ac_dv_v / max(nominal_v, 1)) * 100.0, 2)
    ac_formula = (
        f"ΔV_CA = ({k_label} × 0,01724 × {ac_dist:g} m × {ac_nom_i:.1f} A) / "
        f"({ac_mm2:g} mm² × {nominal_v} V) × 100 = {ac_dv_pct:.2f}%"
    )

    # Reaplica o método de instalação do BOM às entradas atuais, sem alterar o projeto.
    cable_errors = []
    if bom_vals.get("method") and bom_vals.get("dc_insulation") and vmpp_mod > 0 and inv_kw > 0:
        from app.services.bom_electrical import cables
        values = dict(bom_vals, vmpp=vmpp_mod, voltage=nominal_v, dc_section=dc_mm2,
                      ac_section=ac_mm2, breaker=frozen["breaker_rating_a"],
                      max_parallel=max((s.parallel_in_mppt for s in strings), default=1))
        values["dc_distance"] = 2 * dc_dist
        values["ac_distance"] = max(0, ac_dist - values["feed_distance"])
        if ac_dist < values["feed_distance"]:
            cable_errors.append("Distância CA inferior ao alimentador informado no BOM.")
        branch = dict(sizing, inverter_power_kw=inv_kw)
        cables(branch, values, min_series, {"isc": isc_mod, "imp": imp_mod}, ac_nom_i,
               ac_design_i, is_tri_inv, lambda _, msg: cable_errors.append(msg), lambda *_: None)
        dc_design_i, dc_amp_corr = values["dc_design"], values["dc_corrected"]
        dc_dv_v, dc_dv_pct = values["dc_drop_v"], branch["dc_voltage_drop_percent"]
        ac_amp_base, ac_amp_corr = values["ac_base"], values["ac_corrected"]
        ac_corr_factor = values["correction"]
        ac_dv_pct = branch["voltage_drop_percent"]
        ac_dv_v = round(ac_dv_pct * nominal_v / 100, 3)
        dc_formula = f"ΔV_CC · percurso {values['dc_distance']:g} m + {values['slack']:g}% = {dc_dv_pct:g}%"
        ac_formula = f"ΔV_CA · ramal {values['drop_ac']:g}% + alimentador {values['drop_feed']:g}% = {ac_dv_pct:g}%"

    max_parallel = max((s.parallel_in_mppt for s in strings), default=1)
    gpv_required = max_parallel >= 3
    gpv_min_a = round(1.5 * isc_mod, 2) if gpv_required else None

    declared_brk_raw = cfg_dict.get("entrance_breaker_a")
    entrance_breaker_a = int(declared_brk_raw) if declared_brk_raw else None
    entrance_is_declared = entrance_breaker_a is not None
    available_kw = (
        _compute_available_power_kw(conn_type, entrance_v, entrance_breaker_a)
        if entrance_breaker_a is not None
        else None
    )
    power_within_limit = bool(available_kw is not None and inv_kw <= available_kw + 1e-6)
    rec_min_breaker = _recommended_min_breaker_a(conn_type, entrance_v, inv_kw)

    contract_val, contract_src = _resolve_contract_value(project, sizing, bom)
    grounding_spec, grounding_ohm = _build_grounding_spec(project, slug, bom_vals)

    blockers: list[EngineeringFinding] = []
    pronto_blockers: list[EngineeringFinding] = []
    alerts: list[EngineeringFinding] = []

    if not entrance_is_declared:
        blockers.append(
            EngineeringFinding(
                code="DISJUNTOR_GERAL_AUSENTE",
                title="Disjuntor geral da entrada não declarado",
                detail="Nenhum disjuntor geral real foi informado. O motor não fabrica mais 50/63 A silenciosamente.",
                norm_ref=f"{rule.norm_code} · REN 1.000/2021",
                severity="hard_blocker",
                source_rule="engineering_engine.entrance_breaker",
            )
        )

    if not has_beta_vmp:
        alerts.append(
            EngineeringFinding(
                code="BETA_VMP_DEFAULT",
                title="Coeficiente térmico βVmp não informado na ficha",
                detail=f"Adotada premissa conservadora {DEFAULT_BETA_VMP_PCT_PER_C:.2f} %/°C para Vmp quente (70 °C).",
                norm_ref="ABNT NBR 16690",
                severity="info",
                uncertainty="Confirmar βVmp real no datasheet do módulo.",
            )
        )

    from app.services.engineering_validations import INACTIVE_INMETRO_STATUSES, active_certificate

    derived_kwp = round(frozen["module_count"] * wp / 1000, 4)
    if module and getattr(module, "STRICT_STUDY_BLOCKING", False):
        def require(key, valid, detail=None):
            if not valid:
                pronto_blockers.append(EngineeringFinding(
                    code=f"PREMISSA_{key.upper()}", title=f"Confirmar {key}",
                    detail=detail or f"Somente estudo. Informe {key} com base no levantamento ou ficha técnica.",
                    norm_ref="Dados de projeto", source_rule=key, severity="pronto_blocker",
                ))

        def block(code, detail):
            blockers.append(EngineeringFinding(code=code, title=detail, detail=detail,
                norm_ref="Consistência do projeto", severity="hard_blocker"))

        # O pré-dimensionamento também devolve números estimados para fichas parciais.
        explicit = bom["config"].get("values", {}) if bom and "config" in bom else {}

        def documented(category, specs, field):
            if not sizing.get(f"selected_{category}_doc_id"):
                return True
            return specs.get(field) is not None or explicit.get(field) is not None

        for key, spec in (("module_voc_v", "voc"), ("module_vmpp_v", "vmpp"),
                          ("module_imp_a", "imp"), ("module_isc_a", "isc"), ("module_beta_voc", "beta_voc")):
            require(key, (sizing.get(key) or mod_specs.get(spec)) and documented("module", mod_specs, spec))
        require("module_beta_vmp", has_beta_vmp)
        require("module_power_wp", wp > 0)
        require("inverter_max_dc_v", inv_max_dc > 0 and documented("inverter", inv_specs, "max_dc_voltage_v")
                and (sizing.get("inverter_max_dc_v") or inv_specs.get("max_dc_voltage_v")))
        require("inverter_mppt_count", mppt_count > 0 and documented("inverter", inv_specs, "mppt_count"))
        require("inverter_max_input_current_a", (inv_max_i or 0) > 0 and documented("inverter", inv_specs, "max_input_current_a"))
        require("inverter_mppt_range_v", mppt_min and mppt_max and 0 < mppt_min < mppt_max
                and all(documented("inverter", inv_specs, k) for k in ("mppt_min_v", "mppt_max_v")))
        require("inverter_strings_per_mppt", (inv_strings_per_mppt or 0) > 0)
        declared = explicit if bom and "config" in bom else bom_vals
        for key, source in (("dc_cable_section_mm2", "dc_section"), ("ac_cable_section_mm2", "ac_section"),
                            ("breaker_rating_a", "breaker")):
            require(key, frozen[key] > 0 and (not bom or "config" not in bom or declared.get(source) == frozen[key]))
        pending = set(cfg_dict.get("study_defaults") or [])
        if bom and "config" in bom and "study_defaults" not in cfg_dict:
            for key, source in (("min_ambient_temp_c", "min_temp"), ("dc_cable_distance_m", "dc_distance"),
                                ("ac_cable_distance_m", "ac_distance")):
                if declared.get(source) is None:
                    pending.add(key)
        for key in ("dc_cable_distance_m", "ac_cable_distance_m"):
            require(key, key not in pending and (cfg_dict.get(key) or sizing.get(key) or 0) > 0)
        require("min_ambient_temp_c", "min_ambient_temp_c" not in pending and (
            cfg_dict.get("min_ambient_temp_c") is not None or sizing.get("min_ambient_temp_c") is not None))
        for key in ("uc", "ucpv"):
            require(key, (_to_float(declared.get(key)) or 0) > 0 and declared.get(key) == bom_vals.get(key), f"Informe {key} do DPS. Uso exclusivo para estudo.")
        for error in cable_errors:
            block("CABOS_BOM", error)
        if frozen["inverter_quantity"] != 1:
            block("INVERSORES_FORA_RECORTE", "Este recorte suporta apenas um inversor.")
        if abs(frozen["system_power_kwp"] - derived_kwp) > 0.005001:
            block("POTENCIA_KWP_DIVERGENTE", "Potência salva diverge da quantidade × potência dos módulos.")
        if sum(s.modules_in_series for s in strings) != frozen["module_count"] or any(
            s.mppt_index < 1 or (mppt_count and s.mppt_index > mppt_count) or s.modules_in_series <= 0 for s in strings
        ):
            block("ARRANJO_DIVERGENTE", "Revise a distribuição dos módulos por MPPT.")
        if inv_strings_per_mppt and max_parallel > inv_strings_per_mppt:
            block("STRINGS_MPPT_EXCEDIDAS", "Quantidade de strings excede o limite por MPPT.")
        if canonical_rule.utility_key == "Energisa Sul-Sudeste":
            if gpv_required or bom_vals.get("fuse") not in (None, "Sem fusível"):
                require("gpv", bool(bom_vals.get("fuse") and bom_vals.get("fuse_a") and mod_max_fuse),
                        "Informe o gPV e o limite de fusível da ficha do módulo para conferir a coordenação.")
        elif gpv_required:
            require("gpv", False, "Lucas/RT deve confirmar a coordenação gPV. BOM legado 1,4 × Isc e motor 1,5 × Isc.")

    def registry_status(kind, specs, verified):
        # Um aviso negativo sem ficha continua exigindo revisão. Um cache positivo nunca comprova o registro.
        status = str(specs.get("inmetro_status") or "").strip()
        if verified or status.casefold() in INACTIVE_INMETRO_STATUSES:
            return status
        previous = str(sizing.get(kind + "_inmetro_status") or "").strip()
        return previous if previous.casefold() in INACTIVE_INMETRO_STATUSES else ""

    mod_has_ds = bool(mod_doc and getattr(mod_doc, "datasheet_url", None))
    mod_has_inm = active_certificate(mod_doc, sizing.get("module_model"))
    inv_has_ds = bool(inv_doc and getattr(inv_doc, "datasheet_url", None))
    inv_has_inm = active_certificate(inv_doc, frozen["inverter_model"])

    result = EngineeringResult(
        schema_version=ENGINEERING_SCHEMA_VERSION,
        rules_version=ENGINEERING_RULES_VERSION,
        input_fingerprint=fingerprint,
        computed_at=_now_iso(),
        utility_company=frozen["utility_company"],
        norm_ref=rule.norm_code,
        frozen_inputs=frozen,
        premises={
            "t_cell_max_hot_c": CELL_TEMP_MAX_HOT_C,
            "t_min_ambient_c": t_min,
            "beta_vmp_pct_per_c": beta_vmp,
            "beta_vmp_is_default": not has_beta_vmp,
            "power_factor": 0.99,
            "copper_resistivity_20c": COPPER_RESISTIVITY_OHM_MM2_M,
            "temperature_grouping_factor": ac_corr_factor,
        },
        equipment=EngineeringEquipment(
            module_model=str(sizing.get("module_model") or f"Módulo {wp} Wp"),
            module_power_wp=wp,
            module_count=frozen["module_count"],
            module_voc_v=voc_mod,
            module_vmpp_v=vmpp_mod,
            module_isc_a=isc_mod,
            module_imp_a=imp_mod,
            module_beta_voc=beta_voc,
            module_beta_vmp=beta_vmp,
            module_beta_vmp_is_default=not has_beta_vmp,
            module_doc_id=getattr(mod_doc, "id", None),
            module_inmetro_registry=mod_doc.inmetro_registry if mod_has_inm else "",
            module_inmetro_status=registry_status("module", mod_specs, mod_has_inm),
            module_has_datasheet=mod_has_ds,
            module_has_inmetro=mod_has_inm,
            module_doc_model=str(getattr(mod_doc, "model_name", "") or ""),
            module_max_fuse_a=mod_max_fuse,
            inverter_model=frozen["inverter_model"],
            inverter_power_kw=inv_kw,
            inverter_quantity=frozen["inverter_quantity"],
            inverter_type=frozen["inverter_type"],
            inverter_phase=frozen["inverter_phase"],
            inverter_mppt_count=mppt_count or 2,
            inverter_strings_per_mppt=inv_strings_per_mppt,
            inverter_max_dc_v=inv_max_dc,
            inverter_mppt_min_v=mppt_min,
            inverter_mppt_max_v=mppt_max,
            inverter_max_input_current_a=inv_max_i,
            inverter_max_isc_a=inv_max_isc,
            inverter_doc_id=getattr(inv_doc, "id", None),
            inverter_inmetro_registry=inv_doc.inmetro_registry if inv_has_inm else "",
            inverter_inmetro_status=registry_status("inverter", inv_specs, inv_has_inm),
            inverter_has_datasheet=inv_has_ds,
            inverter_has_inmetro=inv_has_inm,
            inverter_doc_model=str(getattr(inv_doc, "model_name", "") or ""),
        ),
        strings=strings,
        dc_circuit=EngineeringDcCircuit(
            max_series_modules=max_series,
            min_series_modules=min_series,
            voc_max_corrected_v=voc_max_corr,
            voc_within_limit=voc_within_limit,
            vmpp_min_hot_v=vmpp_min_hot,
            vmpp_max_cold_v=vmpp_max_cold,
            dc_voltage_limit_v=dc_limit,
            dc_design_current_a=dc_design_i,
            dc_cable_section_mm2=dc_mm2,
            dc_cable_distance_m=eff_dc_dist,
            dc_voltage_drop_v=dc_dv_v,
            dc_voltage_drop_percent=dc_dv_pct,
            dc_ampacity_corrected_a=dc_amp_corr,
            dc_formula_text=dc_formula,
            dc_spd_spec=str(sizing.get("dps_dc_voltage") or ""),
            dc_spd_ucpv_v=_to_float(bom_vals.get("ucpv")),
            dc_spd_in_ka=_to_float(bom_vals.get("dc_in_ka")),
            dc_spd_imax_ka=_to_float(bom_vals.get("dc_max")),
            dc_breaker_a=_to_float(bom_vals.get("dc_breaker")),
            gpv_fuse_required=gpv_required,
            gpv_fuse_min_a=gpv_min_a,
        ),
        ac_circuit=EngineeringAcCircuit(
            nominal_voltage_v=nominal_v,
            entrance_voltage_v=entrance_v,
            entrance_breaker_a=entrance_breaker_a,
            entrance_breaker_is_declared=entrance_is_declared,
            available_power_kw=available_kw,
            power_within_limit=power_within_limit,
            recommended_min_breaker_a=rec_min_breaker,
            nominal_ac_current_a=round(ac_nom_i, 2),
            design_ac_current_a=ac_design_i,
            ac_breaker_rating_a=int(getattr(project, "breaker_rating_a", 0) or 0),
            ac_breaker_spec=str(sizing.get("breaker_specification") or ""),
            ac_cable_section_mm2=ac_mm2,
            ac_cable_distance_m=ac_dist,
            ac_ampacity_base_a=ac_amp_base,
            ac_correction_factor=ac_corr_factor,
            ac_ampacity_corrected_a=ac_amp_corr,
            ac_voltage_drop_v=ac_dv_v,
            ac_voltage_drop_percent=ac_dv_pct,
            ac_formula_text=ac_formula,
            ac_spd_spec=str(sizing.get("dps_ac_voltage") or ""),
            ac_spd_uc_v=_to_float(bom_vals.get("uc")),
            ac_spd_in_ka=_to_float(bom_vals.get("ac_in_ka")),
            ac_spd_imax_ka=_to_float(bom_vals.get("ac_max")),
            short_circuit_icu_ka=_to_float(bom_vals.get("icu")),
            presumed_fault_ka=_to_float(bom_vals.get("fault")),
            power_factor=0.99,
        ),
        commercial=EngineeringCommercialSummary(
            estimated_monthly_generation_kwh=float(getattr(project, "estimated_monthly_generation_kwh", 0.0) or 0.0),
            estimated_annual_generation_kwh=float(sizing.get("estimated_annual_generation_kwh") or 0.0),
            estimated_monthly_savings_brl=float(getattr(project, "estimated_monthly_savings_brl", 0.0) or 0.0),
            estimated_annual_savings_brl=float(getattr(project, "estimated_annual_savings_brl", 0.0) or 0.0),
            contract_value_brl=contract_val,
            contract_value_source=contract_src,  # type: ignore[arg-type]
        ),
        system_power_kwp=derived_kwp,
        inverter_power_kw=inv_kw,
        grounding_specification=grounding_spec,
        grounding_measured_ohm=grounding_ohm,
        alerts=alerts,
        blockers=blockers,
        pronto_blockers=pronto_blockers,
        value_origins={
            "stc_source": "sizing_details" if sizing.get("module_voc_v") else ("equipment_doc" if mod_specs.get("voc") else "solar_engine.MODULE_CATALOG"),
            "ac_current_formula": "solar_engine.inverter_phase_current (FP=0.99)",
            "contract_value": contract_src,
            "entrance_breaker": "declarado" if entrance_is_declared else "ausente",
            "bom_reconciled": "sim" if bom else "nao",
        },
    )
    if not mod_has_inm:
        from app.services.equipment_library import module_registry_warning

        result.alerts.append(EngineeringFinding(
            code="MODULO_INMETRO_AVISO",
            title="INMETRO do módulo",
            detail=module_registry_warning(result.equipment.module_inmetro_status),
            norm_ref="Portaria INMETRO 140/2022 · comercialização",
            severity="warning",
            source_rule="module_registry_commercial",
        ))
    if module and getattr(module, "STRICT_STUDY_BLOCKING", False):
        from app.services.engineering_validations import evaluate_electrical_validations

        hard_v, pronto_v, alerts_v = evaluate_electrical_validations(
            project, result, cfg_dict, mod_doc=mod_doc, inv_doc=inv_doc
        )
        seen_b = {f.code for f in result.blockers}
        seen_p = {f.code for f in result.pronto_blockers}
        seen_a = {f.code for f in result.alerts}
        result.blockers.extend(f for f in hard_v if f.code not in seen_b)
        result.pronto_blockers.extend(f for f in pronto_v if f.code not in seen_p)
        result.alerts.extend(f for f in alerts_v if f.code not in seen_a)
    return result


def sync_project_engineering_result(
    project: Any,
    *,
    db: Session | None = None,
    config_override: dict[str, Any] | None = None,
) -> EngineeringResult:
    """Computa e persiste o snapshot EngineeringResult em project.engineering_result."""
    res = compute_engineering_result(project, db=db, config_override=config_override)
    if hasattr(project, "engineering_result"):
        project.engineering_result = res.model_dump()
    return res
