from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.equipment_document import EquipmentDocument
from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services.concessionarias_rules import get_concessionaria_rule, requires_utility_review
from app.services.irradiation import reference
from app.services.equipment_library import (
    exact_document,
    module_registry_warning,
    verified_catalog_document,
    get_accessible_equipment_doc,
)


# Referências internas por concessionária usadas na prévia sem endereço.
def _get_utility_profile(utility_company: str) -> dict[str, float | int | str]:
    rule = get_concessionaria_rule(utility_company)
    return {
        "hsp": rule.hsp,
        "v_mono": rule.v_mono,
        "v_tri": rule.v_tri,
        "region": " / ".join(rule.states),
    }


UTILITY_PROFILES: dict[str, dict[str, float | int | str]] = {
    "CPFL": {"hsp": 4.88, "v_mono": 220, "v_tri": 220, "region": "SP / RS"},
    "Enel": {"hsp": 4.92, "v_mono": 220, "v_tri": 220, "region": "SP / RJ / CE"},
    "Cemig": {"hsp": 5.28, "v_mono": 220, "v_tri": 220, "region": "MG"},
    "Neoenergia": {"hsp": 5.48, "v_mono": 220, "v_tri": 380, "region": "BA / PE / RN / DF / SP"},
    "Copel": {"hsp": 4.65, "v_mono": 220, "v_tri": 220, "region": "PR"},
    "Celesc": {"hsp": 4.55, "v_mono": 220, "v_tri": 380, "region": "SC"},
    "Equatorial": {"hsp": 5.22, "v_mono": 220, "v_tri": 380, "region": "PA / MA / PI / AL / GO / RS"},
}

# Custo de disponibilidade conforme REN 1000/2021 ANEEL (kWh/mês)
AVAILABILITY_COST_KWH: dict[str, int] = {
    "Monofásico": 30,
    "Bifásico": 50,
    "Trifásico": 100,
}

# Catálogo fallback de módulos fotovoltaicos referência de mercado no Brasil
MODULE_CATALOG: dict[int, dict[str, float | str]] = {
    550: {
        "brand": "Canadian Solar",
        "model": "Canadian Solar HiKu6 550W Mono PERC",
        "technology": "Mono PERC",
        "area_m2": 2.58,
        "voc": 49.6,
        "vmpp": 41.7,
        "isc": 14.0,
        "imp": 13.2,
        "beta_voc": -0.26,
        "efficiency_pct": 21.3,
    },
    555: {
        "brand": "Jinko",
        "model": "Jinko Tiger Neo N-Type 555W TOPCon",
        "technology": "N-Type TOPCon",
        "area_m2": 2.58,
        "voc": 50.1,
        "vmpp": 42.1,
        "isc": 13.98,
        "imp": 13.19,
        "beta_voc": -0.25,
        "efficiency_pct": 21.5,
    },
    585: {
        "brand": "Trina",
        "model": "Trina Vertex N 585W N-Type Bifacial",
        "technology": "N-Type i-TOPCon Bifacial",
        "area_m2": 2.70,
        "voc": 47.8,
        "vmpp": 39.9,
        "isc": 15.62,
        "imp": 14.66,
        "beta_voc": -0.24,
        "efficiency_pct": 21.7,
    },
    610: {
        "brand": "LONGi",
        "model": "LONGi Hi-MO 7 610W N-Type Bifacial (LR7-72HGD-610M)",
        "technology": "N-Type HPDC Bifacial",
        "area_m2": 2.70,
        "voc": 52.84,
        "vmpp": 44.36,
        "isc": 14.62,
        "imp": 13.75,
        "beta_voc": -0.23,
        "efficiency_pct": 22.6,
    },
}


@dataclass(frozen=True)
class InverterSpec:
    brand: str
    model: str
    power_kw: float
    phase: str  # "Monofásico/Bifásico 220V" | "Trifásico 220V" | "Trifásico 380V"
    mppt_count: int
    max_dc_kwp: float
    max_dc_voltage_v: int = 600
    mppt_min_v: int = 80
    mppt_max_v: int = 550
    max_input_current_a: float = 16.0
    inverter_type: str = "string"
    modules_per_unit: int = 0
    strings_per_mppt: int = 1


INVERTER_CATALOG_SINGLE_220V: list[InverterSpec] = [
    InverterSpec("Growatt", "Growatt MIN 2500TL-X (2,5 kW)", 2.5, "Monofásico/Bifásico 220V", 2, 3.5, 550, 80, 550, 13.5),
    InverterSpec("Growatt", "Growatt MIN 3000TL-X (3,0 kW)", 3.0, "Monofásico/Bifásico 220V", 2, 4.2, 550, 80, 550, 13.5),
    InverterSpec("Sungrow", "Sungrow SG4.0RS (4,0 kW)", 4.0, "Monofásico/Bifásico 220V", 2, 6.0, 600, 40, 560, 16.0),
    InverterSpec("Growatt", "Growatt MIN 5000TL-X (5,0 kW)", 5.0, "Monofásico/Bifásico 220V", 2, 7.0, 550, 80, 550, 13.5),
    InverterSpec("Growatt", "Growatt MIN 6000TL-X (6,0 kW)", 6.0, "Monofásico/Bifásico 220V", 2, 8.1, 550, 80, 550, 13.5),
    InverterSpec("Deye", "Deye SUN-8K-G03 (8,0 kW)", 8.0, "Monofásico/Bifásico 220V", 2, 10.4, 550, 80, 500, 26.0),
    InverterSpec("Intelbras", "Intelbras EGT 10000 PRO G2 (10,0 kW)", 10.0, "Monofásico/Bifásico 220V", 3, 13.5, 600, 60, 550, 26.0),
]

INVERTER_CATALOG_THREE_220V: list[InverterSpec] = [
    InverterSpec("Growatt", "Growatt MOD 8KTL3-X LV (8,0 kW)", 8.0, "Trifásico 220V", 2, 11.2, 1000, 140, 950, 16.0),
    InverterSpec("Deye", "Deye SUN-10K-G04-LV (10,0 kW)", 10.0, "Trifásico 220V", 2, 13.0, 800, 200, 700, 26.0),
    InverterSpec("Deye", "Deye SUN-12K-G04-LV (12,0 kW)", 12.0, "Trifásico 220V", 2, 15.6, 800, 200, 700, 26.0),
    InverterSpec("Sungrow", "Sungrow SG15RT-LV (15,0 kW)", 15.0, "Trifásico 220V", 2, 22.5, 1100, 160, 1000, 25.0),
    InverterSpec("Sungrow", "Sungrow SG20RT-LV (20,0 kW)", 20.0, "Trifásico 220V", 2, 30.0, 1100, 160, 1000, 25.0),
    InverterSpec("Growatt", "Growatt MAC 25KTL3-XL (25,0 kW)", 25.0, "Trifásico 220V", 3, 35.0, 1100, 200, 1000, 26.0),
    InverterSpec("Growatt", "Growatt MAC 50KTL3-XL (50,0 kW)", 50.0, "Trifásico 220V", 4, 65.0, 1100, 200, 1000, 32.0),
]

INVERTER_CATALOG_THREE_380V: list[InverterSpec] = [
    InverterSpec("Sungrow", "Sungrow SG15RT (15,0 kW — 380V)", 15.0, "Trifásico 380V", 2, 22.5, 1100, 160, 1000, 25.0),
    InverterSpec("Sungrow", "Sungrow SG25CX-P2 (25,0 kW — 380V)", 25.0, "Trifásico 380V", 3, 37.5, 1100, 180, 1000, 30.0),
    InverterSpec("Sungrow", "Sungrow SG50CX-P2 (50,0 kW — 380V)", 50.0, "Trifásico 380V", 4, 75.0, 1100, 180, 1000, 30.0),
    InverterSpec("Sungrow", "Sungrow SG75CX-P2 (75,0 kW — 380V)", 75.0, "Trifásico 380V", 6, 97.5, 1100, 180, 1000, 30.0),
]

# Disjuntores termomagnéticos comerciais padrão IEC (Curva C)
STANDARD_BREAKERS_A: list[int] = [10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630]

# Tabela NBR 5410 — Cobre isolação PVC 70°C, método B1 (2 ou 3 condutores carregados)
CABLE_AMPACITY_NBR5410: list[tuple[float, float]] = [
    (2.5, 21.0),
    (4.0, 28.0),
    (6.0, 36.0),
    (10.0, 50.0),
    (16.0, 68.0),
    (25.0, 89.0),
    (35.0, 110.0),
    (50.0, 134.0),
    (70.0, 171.0),
    (95.0, 207.0),
    (120.0, 239.0),
    (150.0, 275.0),
    (185.0, 314.0),
    (240.0, 370.0),
]

COPPER_RESISTIVITY_OHM_MM2_M = 0.01724
TEMPERATURE_GROUPING_FACTOR = 0.82


def _parse_first_number(text: str, default: float) -> float:
    m = re.search(r"(\d+(?:[.,]\d+)?)", text or "")
    if not m:
        return default
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return default


def _module_spec_from_doc(doc: EquipmentDocument, fallback_wp: int) -> dict[str, Any]:
    from app.services.manual_module import valid_sheet
    verified = verified_catalog_document(doc, require_registry=True)
    s = doc.specs_json or {}
    wp = int(_parse_first_number(str(s.get("power_wp") or doc.power_label), float(fallback_wp)))
    wp = max(330, min(750, wp))
    vmpp = float(s.get("vmpp") or s.get("vmpp_v") or 42.1)
    voc = float(s.get("voc") or s.get("voc_v") or round(vmpp * 1.19, 2))
    imp = float(s.get("imp") or s.get("imp_a") or round(wp / max(vmpp, 1.0), 2))
    isc = float(s.get("isc") or s.get("isc_a") or round(imp * 1.06, 2))
    return {
        "doc_id": doc.id,
        "verified_sheet": verified or verified_catalog_document(doc) or valid_sheet(doc, doc.integrador_id),
        "brand": doc.brand,
        "model": doc.model_name,
        "power_wp": wp,
        "technology": str(s.get("technology") or "Monocristalino"),
        "area_m2": float(s.get("area_m2") or 2.60),
        "voc": voc,
        "vmpp": vmpp,
        "isc": isc,
        "imp": imp,
        "beta_voc": float(s.get("beta_voc") or -0.25),
        "efficiency_pct": float(s.get("efficiency_pct") or 21.8),
        "inmetro_registry": doc.inmetro_registry if verified else "",
        "datasheet_url": doc.datasheet_url,
        "inmetro_url": doc.inmetro_url if verified else None,
    }


def _inverter_spec_from_doc(doc: EquipmentDocument) -> InverterSpec:
    s = doc.specs_json or {}
    power_kw = float(s.get("power_kw") or _parse_first_number(doc.power_label or doc.model_name, 5.0))
    power_kw = max(0.5, power_kw)
    inv_type = str(s.get("inverter_type") or ("micro" if "micro" in doc.model_name.lower() else "string"))
    phase = str(s.get("phase") or ("Trifásico 220V" if power_kw > 10.0 else "Monofásico/Bifásico 220V"))
    mppt_count = int(s.get("mppt_count") or (4 if inv_type == "micro" else 2))
    max_dc_v = int(s.get("max_dc_voltage_v") or (65 if inv_type == "micro" else (1000 if "Trifásico" in phase else 600)))
    mppt_min = int(s.get("mppt_min_v") or (16 if inv_type == "micro" else 80))
    mppt_max = int(s.get("mppt_max_v") or (60 if inv_type == "micro" else min(max_dc_v - 50, 950)))
    max_dc_kwp = float(s.get("max_dc_kwp") or round(power_kw * 1.35, 2))
    max_in_i = float(s.get("max_input_current_a") or 16.0)
    mods_per_unit = int(s.get("modules_per_unit") or (4 if inv_type == "micro" else 0))
    strings_per_mppt = int(s.get("strings_per_mppt") or 1)
    return InverterSpec(
        brand=doc.brand,
        model=doc.model_name,
        power_kw=power_kw,
        phase=phase,
        mppt_count=mppt_count,
        max_dc_kwp=max_dc_kwp,
        max_dc_voltage_v=max_dc_v,
        mppt_min_v=mppt_min,
        mppt_max_v=mppt_max,
        max_input_current_a=max_in_i,
        inverter_type=inv_type,
        modules_per_unit=mods_per_unit,
        strings_per_mppt=strings_per_mppt,
    )


def _find_matching_library_doc(
    db: Session | None,
    category: str,
    *,
    model_hint: str,
    power_hint: str,
    integrador_id: str | None = None,
) -> EquipmentDocument | None:
    if db is None:
        return None
    stmt = (
        select(EquipmentDocument)
        .where(EquipmentDocument.category == category)
        .order_by(EquipmentDocument.popularity_rank.asc())
    )
    if integrador_id:
        stmt = stmt.where(
            or_(
                EquipmentDocument.integrador_id.is_(None),
                EquipmentDocument.integrador_id == integrador_id,
            )
        )
    else:
        stmt = stmt.where(EquipmentDocument.integrador_id.is_(None))
    if integrador_id:
        from app.models.bom import CatalogItem
        archived = select(CatalogItem.chave).filter_by(tenant_id=integrador_id, ativo=False)
        stmt = stmt.where((category + ":" + EquipmentDocument.id).not_in(archived))
    docs = db.execute(stmt).scalars().all()
    if not docs:
        return None
    hint_l = (model_hint or "").strip()
    if category == "module":
        # A potência faz parte da identidade. Seleção ambígua não vincula ficha.
        docs = [
            doc for doc in docs
            if _parse_first_number(str((doc.specs_json or {}).get("power_wp") or doc.power_label), 0)
            == float(power_hint)
        ]
    return exact_document(docs, hint_l)


def _select_module_spec(
    module_power_wp: int,
    *,
    db: Session | None = None,
    module_doc_id: str | None = None,
    integrador_id: str | None = None,
) -> dict[str, Any]:
    if db is not None and module_doc_id:
        doc = get_accessible_equipment_doc(db, module_doc_id, category="module", integrador_id=integrador_id)
        if doc is not None:
            return _module_spec_from_doc(doc, module_power_wp)
        raise HTTPException(422, "Modelo não verificado. Selecione novamente o módulo.")

    base = MODULE_CATALOG.get(module_power_wp)
    if db is not None:
        hint_model = str(base["model"]) if base else ""
        matched_doc = _find_matching_library_doc(
            db,
            "module",
            model_hint=hint_model,
            power_hint=str(module_power_wp),
            integrador_id=integrador_id,
        )
        if matched_doc is not None:
            return _module_spec_from_doc(matched_doc, module_power_wp)

    if base:
        return {
            "doc_id": None,
            "power_wp": module_power_wp,
            "inmetro_registry": "",
            "datasheet_url": None,
            "inmetro_url": None,
            **base,
        }
    vmpp = 42.0
    imp = round(module_power_wp / vmpp, 2)
    return {
        "doc_id": None,
        "brand": "Sem ficha vinculada",
        "model": f"Referência preliminar {module_power_wp} Wp",
        "power_wp": module_power_wp,
        "technology": "N-Type TOPCon",
        "area_m2": 2.62,
        "voc": 50.0,
        "vmpp": vmpp,
        "isc": round(imp * 1.06, 2),
        "imp": imp,
        "beta_voc": -0.25,
        "efficiency_pct": 21.5,
        "inmetro_registry": "",
        "datasheet_url": None,
        "inmetro_url": None,
    }


def _select_inverter(
    system_power_kwp: float,
    connection_type: str,
    nominal_voltage_v: int,
    notes: list[str],
    three_phase_voltage_v: int = 220,
) -> tuple[InverterSpec, int, int]:
    """Seleciona inversor comercial respeitando fase e FDI (oversizing CC/CA <= 130%)."""
    if connection_type == "Trifásico":
        catalog = INVERTER_CATALOG_THREE_380V if nominal_voltage_v >= 380 else INVERTER_CATALOG_THREE_220V
        effective_voltage = nominal_voltage_v
    else:
        catalog = INVERTER_CATALOG_SINGLE_220V
        effective_voltage = 220

    if connection_type in ("Monofásico", "Bifásico") and system_power_kwp > 12.8:
        use_380 = three_phase_voltage_v >= 380
        notes.append(
            f"A potência estimada ({system_power_kwp:.2f} kWp) excede o limite típico para ligação {connection_type}. "
            f"Inversor trifásico ({'380V' if use_380 else '220V'}) recomendado com solicitação de aumento de carga / troca de padrão junto à concessionária."
        )
        catalog = INVERTER_CATALOG_THREE_380V if use_380 else INVERTER_CATALOG_THREE_220V
        effective_voltage = 380 if use_380 else 220

    selected = catalog[-1]
    for inv in catalog:
        if system_power_kwp <= inv.power_kw * 1.30 and system_power_kwp <= inv.max_dc_kwp:
            selected = inv
            break

    units = 1
    fdi = (system_power_kwp / selected.power_kw) * 100.0
    if fdi > 130.0:
        units = math.ceil(system_power_kwp / (selected.power_kw * 1.25))
        notes.append(
            f"Sistema de grande porte dimensionado com associação em paralelo ({units}x {selected.model})."
        )

    return selected, effective_voltage, units


def _select_breaker(design_current_a: float) -> int:
    for rating in STANDARD_BREAKERS_A:
        if rating >= design_current_a:
            return rating
    raise HTTPException(422, f"Corrente de projeto de {design_current_a:.2f} A acima da série de disjuntores. Dimensione o alimentador no modo completo.")


def _select_ac_cable(
    breaker_rating_a: int,
    nominal_current_a: float,
    voltage_v: int,
    is_three_phase: bool,
    distance_m: float,
) -> tuple[float, float]:
    """Calcula a menor seção comercial de cabo de cobre atendendo ampacidade NBR 5410 e ΔV <= 2%."""
    phase_factor = math.sqrt(3) if is_three_phase else 2.0

    for section_mm2, base_ampacity in CABLE_AMPACITY_NBR5410:
        corrected_iz = base_ampacity * TEMPERATURE_GROUPING_FACTOR
        if corrected_iz < breaker_rating_a:
            continue

        delta_v = (phase_factor * COPPER_RESISTIVITY_OHM_MM2_M * distance_m * nominal_current_a) / section_mm2
        delta_v_pct = (delta_v / voltage_v) * 100.0
        if delta_v_pct <= 2.0:
            return section_mm2, round(delta_v_pct, 2)

    raise HTTPException(422, f"Nenhum cabo CA da tabela rápida atende a In = {breaker_rating_a} A com ampacidade corrigida e queda ≤ 2%. Dimensione os circuitos no modo completo.")


# A string box, os fusíveis e o DPS CC indicados no projeto são de 1.000 V.
# O limite do arranjo não altera a tensão nominal de entrada do datasheet.
DC_PROTECTION_LIMIT_V = 1000


def dc_voltage_limit(inverter_max_dc_v: int) -> int:
    return min(inverter_max_dc_v, DC_PROTECTION_LIMIT_V)


def corrected_module_voc(voc: float, beta_voc: float, min_temp_c: float) -> float:
    return voc * (1.0 + (beta_voc / 100.0) * (min_temp_c - 25.0))


def plan_dc_strings(
    module_count: int, mppt_count: int, inverter_max_dc_v: int, voc_cold: float
) -> list[tuple[int, int]]:
    """Pares (módulos em série, MPPT) usados pelo dimensionamento, CAD e memorial."""
    max_series = max(1, math.floor(dc_voltage_limit(inverter_max_dc_v) / max(voc_cold, 1.0)))
    minimum = math.ceil(module_count / max_series)
    count = max(minimum, mppt_count if module_count >= mppt_count * 3 else 1)
    base, extra = divmod(module_count, count)

    # Em paralelo, separe comprimentos diferentes em grupos distintos de MPPTs.
    if count > mppt_count > 1 and extra:
        long_mppts = max(1, min(mppt_count - 1, round(mppt_count * extra / count)))
        short_mppts = mppt_count - long_mppts
        return (
            [(base + 1, 1 + i % long_mppts) for i in range(extra)]
            + [(base, 1 + long_mppts + i % short_mppts) for i in range(count - extra)]
        )

    return [(base + int(i < extra), 1 + i % mppt_count) for i in range(count)]


def _build_string_plan(
    module_count: int,
    mppt_count: int,
    max_dc_voltage_v: int,
    voc_corrected_per_module: float,
    inverter_type: str,
    inverter_qty: int,
    strings_per_mppt: int,
) -> tuple[str, int, int, int]:
    """Resumo do arranjo, maior e menor série e maior número de strings em paralelo por MPPT."""
    if inverter_type == "micro":
        # APsystems DS3D liga 2 módulos em série por MPPT (max_dc 120V); Hoymiles/Deye ligam 1 módulo por MPPT (60-65V)
        max_series = 2 if (max_dc_voltage_v >= 100 and strings_per_mppt >= 2 and module_count >= 2) else 1
        label = (
            f"{inverter_qty} microinversor(es) · {module_count} módulo(s) ({mppt_count} MPPTs independentes)"
        )
        return label, max_series, 1 if module_count % max_series else max_series, 1

    plan = plan_dc_strings(module_count, mppt_count, max_dc_voltage_v, voc_corrected_per_module)
    strings = len(plan)
    base, rem = divmod(module_count, strings)
    max_series = max(modules for modules, _ in plan)
    parallel = max(Counter(mppt for _, mppt in plan).values())
    if rem == 0:
        label = f"{strings} string(s) de {base} módulos ({mppt_count} MPPTs)"
    else:
        label = f"{rem} string(s) de {base + 1} mód. + {strings - rem} string(s) de {base} mód. ({mppt_count} MPPTs)"
    return label, max_series, base, parallel


def _estimate_capex_brl_per_wp(system_power_kwp: float, inverter_type: str = "string") -> float:
    """Referência de mercado brasileiro (chave na mão — equipamentos + instalação + homologação)."""
    if system_power_kwp <= 4.0:
        base = 3.35
    elif system_power_kwp <= 8.0:
        base = 2.95
    elif system_power_kwp <= 15.0:
        base = 2.65
    elif system_power_kwp <= 35.0:
        base = 2.40
    else:
        base = 2.20

    if inverter_type == "micro":
        return round(base * 1.12, 2)
    if inverter_type == "hybrid":
        return round(base * 1.38, 2)
    return base


def inverter_phase_current(power_kw: float, voltage_v: int, three_phase: bool) -> float:
    """Corrente por fase sem arredondamento para a comparação com a proteção geral."""
    power_factor = 0.99
    divisor = math.sqrt(3) * voltage_v if three_phase else voltage_v
    return (power_kw * 1000.0) / (divisor * power_factor)


def dc_drop_pct(loop_m, amps, section, voltage, resistance=None):
    """Cobre a 90 °C. A resistência de serviço informada em Ω/km prevalece."""
    ohms_m = resistance / 1000 if resistance else COPPER_RESISTIVITY_OHM_MM2_M * (1 + 0.00393 * 70) / section
    return 100 * ohms_m * loop_m * amps / voltage


def calculate_quick_sizing(
    payload: QuickSizingRequest,
    *,
    db: Session | None = None,
    integrador_id: str | None = None,
    for_bom: bool = False,
    daily_hsp: float | None = None,
) -> QuickSizingResponse:
    """Engine determinística de dimensionamento fotovoltaico (Rápido & Completo com equipamentos reais)."""
    utility = UTILITY_PROFILES.get(payload.utility_company) or _get_utility_profile(payload.utility_company)
    if daily_hsp is None and payload.installation_address:
        daily_hsp = reference(payload.installation_address, payload.utility_company)["hsp"]
    hsp = daily_hsp or float(utility["hsp"])
    pr = payload.performance_ratio
    availability_cost = AVAILABILITY_COST_KWH[payload.connection_type]
    notes: list[str] = []

    if requires_utility_review(payload.utility_company):
        notes.append("Estudo. Selecione a distribuidora para conferir tensão e regras de conexão.")

    if payload.consumption_history:
        avg_consumption = sum(x.kwh for x in payload.consumption_history) / len(payload.consumption_history)
    elif payload.average_consumption_kwh is not None:
        avg_consumption = payload.average_consumption_kwh
    else:
        avg_consumption = 350.0
        notes.append("Histórico ausente. Referência preliminar de 350 kWh/mês.")
    avg_consumption = round(avg_consumption, 1)
    if avg_consumption <= availability_cost:
        notes.append("Consumo até o custo de disponibilidade. Confira a viabilidade antes de contratar.")
    compensable_kwh = max(avg_consumption - availability_cost, 0.0)
    monthly_kwh_per_kwp = hsp * (365 / 12 if daily_hsp else 30) * pr
    required_kwp = compensable_kwh / monthly_kwh_per_kwp

    # 1. Módulo fotovoltaico (selecionado na biblioteca ou padrão pela potência)
    module_spec = _select_module_spec(
        payload.module_power_wp,
        db=db,
        module_doc_id=payload.module_doc_id,
        integrador_id=integrador_id,
    )
    if not module_spec.get("doc_id") and not MODULE_CATALOG.get(payload.module_power_wp):
        notes.append("Potência sem ficha correspondente. Dados elétricos preliminares, confirme a ficha antes do projeto.")
    effective_module_wp = int(module_spec["power_wp"])
    if payload.module_count_override is not None:
        module_count = max(1, payload.module_count_override)
    else:
        module_count = max(math.ceil((required_kwp * 1000.0) / effective_module_wp), 2)

    system_power_kwp = module_count * effective_module_wp / 1000.0
    roof_area_m2 = round(module_count * float(module_spec["area_m2"]), 1)

    est_monthly_gen = round(system_power_kwp * monthly_kwh_per_kwp, 1)
    est_annual_gen = round(est_monthly_gen * 12.0, 1)
    energy_offset_pct = round(min((est_monthly_gen / avg_consumption if avg_consumption else 0) * 100.0, 100.0), 1)

    # 2. Inversor / Microinversor / Híbrido (selecionado explicitamente ou automático)
    default_voltage = int(utility["v_tri"]) if payload.connection_type == "Trifásico" else int(utility["v_mono"])
    selected_inv_doc: EquipmentDocument | None = None
    if db is not None and payload.inverter_doc_id:
        selected_inv_doc = get_accessible_equipment_doc(
            db,
            payload.inverter_doc_id,
            category="inverter",
            integrador_id=integrador_id,
        )

        if selected_inv_doc is None:
            raise HTTPException(422, "Modelo não verificado. Selecione novamente o inversor.")

    if selected_inv_doc is not None:
        unit_inv = _inverter_spec_from_doc(selected_inv_doc)
        if payload.inverter_quantity is not None:
            inv_qty = max(1, payload.inverter_quantity)
        elif unit_inv.inverter_type == "micro":
            mods_per_micro = max(1, unit_inv.modules_per_unit or 4)
            inv_qty = max(1, math.ceil(module_count / mods_per_micro))
        else:
            inv_qty = 1
        # Preservar a tensão de placa selecionada antes de calcular corrente, cabos e proteção.
        phase_label = "".join(unit_inv.phase.upper().split())
        nominal_voltage_v = 127 if phase_label == "MONOFÁSICO127V" else (380 if "380V" in phase_label else 220)
    else:
        unit_inv, nominal_voltage_v, auto_qty = _select_inverter(
            system_power_kwp=system_power_kwp,
            connection_type=payload.connection_type,
            nominal_voltage_v=default_voltage,
            notes=notes,
            three_phase_voltage_v=int(utility["v_tri"]),
        )
        inv_qty = payload.inverter_quantity or auto_qty
        if db is not None:
            selected_inv_doc = _find_matching_library_doc(
                db,
                "inverter",
                model_hint=unit_inv.model,
                power_hint=f"{unit_inv.power_kw:g}",
                integrador_id=integrador_id,
            )

    total_inverter_kw = round(unit_inv.power_kw * inv_qty, 2)
    total_mppt_count = unit_inv.mppt_count * inv_qty
    inverter_display_model = f"{inv_qty}x {unit_inv.model}" if inv_qty > 1 else unit_inv.model
    is_three_phase = "Trifásico" in unit_inv.phase

    # Verificação de compatibilidade de fase/tensão
    phase_compatible = True
    if nominal_voltage_v == 127 and payload.connection_type != "Monofásico":
        phase_compatible = False
        notes.append("Inversor 127 V fase-neutro. Confira a ligação da UC e redimensione o circuito.")
    elif is_three_phase and payload.connection_type != "Trifásico":
        phase_compatible = False
        notes.append(
            f"Atenção: o inversor selecionado ({unit_inv.phase}) é trifásico, mas a unidade está cadastrada como {payload.connection_type}. "
            "Verifique a necessidade de aumento de carga / alteração para padrão trifásico junto à concessionária."
        )
    elif is_three_phase and "380V" in unit_inv.phase and int(utility["v_tri"]) < 380:
        phase_compatible = False
        notes.append(
            f"Atenção: inversor Trifásico 380V selecionado em área com tensão trifásica típica de {utility['v_tri']}V ({payload.utility_company}). "
            "Confirme a tensão fase-fase da UC ou opte por inversor Trifásico 220V (LV)."
        )

    # FDI / Oversizing CC/CA
    fdi_percent = round((system_power_kwp / max(total_inverter_kw, 0.1)) * 100.0, 1)
    max_total_dc_kwp = round(unit_inv.max_dc_kwp * inv_qty, 2)
    if fdi_percent > 150.0 or system_power_kwp > max_total_dc_kwp * 1.10:
        fdi_status = "error"
        notes.append(
            f"Sobredimensionamento elevado: FDI em {fdi_percent:.0f}% ({system_power_kwp:.2f} kWp para {total_inverter_kw:.2f} kW CA, máx. datasheet {max_total_dc_kwp:.2f} kWp). "
            "Selecione um inversor de maior potência ou aumente a quantidade de inversores."
        )
    elif fdi_percent > 130.0:
        fdi_status = "warning"
        notes.append(
            f"Oversizing CC/CA em {fdi_percent:.0f}% (acima de 130% padrão — verifique o limite de clipping no datasheet do fabricante)."
        )
    elif fdi_percent < 75.0:
        fdi_status = "warning"
        notes.append(
            f"Inversor superdimensionado (FDI em {fdi_percent:.0f}%). Há folga para futura expansão de módulos ou você pode escolher um inversor menor."
        )
    else:
        fdi_status = "ok"
        if fdi_percent > 120.0:
            notes.append(
                f"Oversizing CC/CA em {fdi_percent:.0f}% (dentro da faixa recomendada de até 130%)."
            )

    # 3. Strings & Correção Térmica Voc_max (NBR 16690)
    mod_voc = float(module_spec["voc"])
    mod_vmpp = float(module_spec["vmpp"])
    mod_isc = float(module_spec["isc"])
    mod_imp = float(module_spec["imp"])
    mod_beta_voc = float(module_spec["beta_voc"])

    voc_per_mod_cold = corrected_module_voc(mod_voc, mod_beta_voc, payload.min_ambient_temp_c)
    dc_limit = dc_voltage_limit(unit_inv.max_dc_voltage_v)

    string_config, max_series, min_series, parallel = _build_string_plan(
        module_count=module_count,
        mppt_count=total_mppt_count,
        max_dc_voltage_v=unit_inv.max_dc_voltage_v,
        voc_corrected_per_module=voc_per_mod_cold,
        inverter_type=unit_inv.inverter_type,
        inverter_qty=inv_qty,
        strings_per_mppt=unit_inv.strings_per_mppt,
    )
    voc_max = max_series * voc_per_mod_cold
    voc_max_corrected_v = round(voc_max, 1)
    voc_within_limit = voc_max <= dc_limit + 1e-6
    if not voc_within_limit:
        notes.append(
            f"Atenção NBR 16690: Voc_max corrigido ({voc_max_corrected_v:.1f} V a {payload.min_ambient_temp_c:g}°C) "
            f"ultrapassa o limite CC do arranjo ({dc_limit} V)."
        )

    mppt_current = mod_imp * parallel
    mppt_current_compatible = mppt_current <= unit_inv.max_input_current_a
    if not mppt_current_compatible:
        notes.append(
            f"A corrente no MPPT ({parallel} × {mod_imp:.2f} A = {mppt_current:.2f} A) excede o limite "
            f"de {unit_inv.max_input_current_a:.1f} A. Revise o arranjo e o inversor."
        )

    # 4. Corrente CA nominal e disjuntor de proteção (NBR 5410 / NBR 16690)
    nominal_ac_current = inverter_phase_current(total_inverter_kw, nominal_voltage_v, is_three_phase)
    if is_three_phase:
        breaker_poles = "Tripolar (3P)"
    elif payload.connection_type == "Bifásico":
        breaker_poles = "Bipolar (2P)"
    else:
        breaker_poles = "Monopolar/Bipolar (1P/2P)"

    design_ac_current = nominal_ac_current * 1.25
    # O BOM dimensiona seus próprios circuitos e pode ter cabos em paralelo.
    breaker_rating = 0 if for_bom else _select_breaker(design_ac_current)
    breaker_spec = f"Disjuntor {'DIN' if breaker_rating <= 125 else 'caixa moldada'} {breaker_rating}A — Curva C — {breaker_poles} (6 kA)"

    # 5. Cabo CA (NBR 5410) e Cabo CC Solar (NBR 16612)
    ac_cable_mm2, voltage_drop_pct = (0, 0) if for_bom else _select_ac_cable(
        breaker_rating_a=breaker_rating,
        nominal_current_a=nominal_ac_current,
        voltage_v=nominal_voltage_v,
        is_three_phase=is_three_phase,
        distance_m=payload.cable_distance_m,
    )
    conductors_label = "3F + N + T" if is_three_phase else ("2F + T" if payload.connection_type == "Bifásico" else "F + N + T")
    ac_cable_spec = f"Cabo Cobre Flexível {ac_cable_mm2:g} mm² (750V/1kV — {conductors_label})"

    dc_cable_mm2 = 6.0 if mod_imp >= 12.5 else 4.0
    if unit_inv.inverter_type == "micro":
        dps_cc_v = ""
        dc_eff_dist = 1.5
        dc_cable_spec = f"Chicote Solar MC4 {dc_cable_mm2:g} mm² integrado (topologia Microinversor MLPE)"
        dps_voltage_ac = "275V" if nominal_voltage_v <= 220 else "440V"
        dps_spec = f"DPS Classe II CA ({dps_voltage_ac} / 20–40 kA) · Tronco CA c/ proteção MLPE (sem string CC > 120V)"
    else:
        dc_eff_dist = payload.dc_cable_distance_m
        dps_voltage_ac = "275V" if nominal_voltage_v <= 220 else "440V"
        dps_cc_v = f"{DC_PROTECTION_LIMIT_V}V DC" if unit_inv.max_dc_voltage_v >= 800 else f"600V–{DC_PROTECTION_LIMIT_V}V DC"
        dps_spec = f"DPS Classe II CA ({dps_voltage_ac} / 20–40 kA) + DPS Classe II CC ({dps_cc_v})"

    # Mesmo percurso e corrente, a menor tensão de operação dá a pior queda.
    dc_vmpp_string = min_series * mod_vmpp
    if dc_vmpp_string < unit_inv.mppt_min_v or max_series * mod_vmpp > unit_inv.mppt_max_v:
        notes.append("Atenção: Vmp fora da faixa de rastreamento do inversor. Revise as strings.")
    if unit_inv.inverter_type != "micro":
        for section in (4.0, 6.0, 10.0, 16.0):
            if section < dc_cable_mm2:
                continue
            dc_cable_mm2 = section
            if dc_drop_pct(dc_eff_dist * 2, mod_imp, section, dc_vmpp_string) <= 3:
                break
        dc_cable_spec = f"Cabo Solar {dc_cable_mm2:g} mm² 1,8 kV CC (NBR 16612 — Preto/Vermelho + Terra)"
    drop = dc_drop_pct(dc_eff_dist * 2, mod_imp, dc_cable_mm2, dc_vmpp_string)
    if drop > 3 and not for_bom:
        raise HTTPException(422, f"Queda CC de {drop:.2f}% na string mais curta supera 3%. Revise o percurso.")
    dc_dv_pct = round(drop, 2)

    # 6. Indicadores Financeiros (Lei 14.300)
    compensated_kwh = min(est_monthly_gen, max(avg_consumption - availability_cost, 0.0))
    effective_compensation_factor = 0.90
    est_monthly_savings = round(compensated_kwh * payload.tariff_brl_kwh * effective_compensation_factor, 2)
    est_annual_savings = round(est_monthly_savings * 12.0, 2)
    est_25y_savings = round(est_annual_savings * 25.0 * 0.93, 2)

    capex_per_wp = _estimate_capex_brl_per_wp(system_power_kwp, unit_inv.inverter_type)
    est_capex = round(system_power_kwp * 1000.0 * capex_per_wp, 2)
    est_payback = round(est_capex / est_annual_savings, 1) if est_annual_savings > 0 else 0.0
    co2_avoided = round(est_annual_gen * 0.0817, 1)

    notes.append(
        f"Base normativa: NBR 5410 (proteção/cabos CA), NBR 16690 (arranjos FV) e REN 1000/Lei 14.300 "
        f"(taxa de disponibilidade {availability_cost} kWh — {payload.connection_type})."
    )

    verified_inv = selected_inv_doc and verified_catalog_document(selected_inv_doc)
    if not module_spec.get("verified_sheet") or not verified_inv:
        notes.append("Modelo não verificado. Confira as fichas dos modelos exatos e o registro INMETRO do inversor.")
    if module_spec.get("verified_sheet") and not module_spec.get("inmetro_registry"):
        notes.append(module_registry_warning())
    return QuickSizingResponse(
        irradiation_source="Estimativa regional" if daily_hsp else "Referência da concessionária",
        utility_company=payload.utility_company,
        connection_type=payload.connection_type,
        nominal_voltage_v=nominal_voltage_v,
        hsp_kwh_m2_day=hsp,
        performance_ratio=pr,
        availability_cost_kwh=availability_cost,
        average_consumption_kwh=avg_consumption,
        compensable_consumption_kwh=round(compensable_kwh, 1),
        system_power_kwp=system_power_kwp,
        module_power_wp=effective_module_wp,
        module_model=str(module_spec["model"]),
        module_brand=str(module_spec.get("brand") or ""),
        module_technology=str(module_spec.get("technology") or ""),
        module_count=module_count,
        estimated_roof_area_m2=roof_area_m2,
        estimated_monthly_generation_kwh=est_monthly_gen,
        estimated_annual_generation_kwh=est_annual_gen,
        energy_offset_percent=energy_offset_pct,
        selected_module_doc_id=module_spec.get("doc_id"),
        module_voc_v=mod_voc,
        module_vmpp_v=mod_vmpp,
        module_isc_a=mod_isc,
        module_imp_a=mod_imp,
        module_beta_voc=mod_beta_voc,
        module_efficiency_pct=float(module_spec.get("efficiency_pct") or 21.5),
        module_inmetro_registry=str(module_spec.get("inmetro_registry") or ""),
        module_datasheet_url=module_spec.get("datasheet_url"),
        module_inmetro_url=module_spec.get("inmetro_url"),
        selected_inverter_doc_id=selected_inv_doc.id if selected_inv_doc else None,
        inverter_model=inverter_display_model,
        inverter_brand=unit_inv.brand,
        inverter_type=unit_inv.inverter_type,
        inverter_quantity=inv_qty,
        inverter_unit_power_kw=unit_inv.power_kw,
        inverter_power_kw=total_inverter_kw,
        inverter_phase=unit_inv.phase,
        inverter_mppt_count=total_mppt_count,
        inverter_max_dc_v=unit_inv.max_dc_voltage_v,
        dc_voltage_limit_v=dc_limit,
        inverter_mppt_range_v=f"{unit_inv.mppt_min_v}–{unit_inv.mppt_max_v} V",
        inverter_max_input_current_a=unit_inv.max_input_current_a,
        inverter_inmetro_registry=selected_inv_doc.inmetro_registry if verified_inv else "",
        inverter_datasheet_url=selected_inv_doc.datasheet_url if selected_inv_doc else None,
        inverter_inmetro_url=selected_inv_doc.inmetro_url if verified_inv else None,
        fdi_percent=fdi_percent,
        fdi_status=fdi_status,
        string_configuration=string_config,
        voc_max_corrected_v=voc_max_corrected_v,
        voc_within_limit=voc_within_limit,
        mppt_current_compatible=mppt_current_compatible,
        phase_compatible=phase_compatible,
        dc_voltage_drop_percent=dc_dv_pct,
        dc_cable_distance_m=payload.dc_cable_distance_m,
        ac_cable_distance_m=payload.cable_distance_m,
        min_ambient_temp_c=payload.min_ambient_temp_c,
        structure_type=payload.structure_type,
        nominal_ac_current_a=round(nominal_ac_current, 1),
        design_ac_current_a=round(design_ac_current, 1),
        breaker_rating_a=breaker_rating,
        breaker_poles=breaker_poles,
        breaker_specification=breaker_spec,
        ac_cable_section_mm2=ac_cable_mm2,
        ac_cable_specification=ac_cable_spec,
        voltage_drop_percent=voltage_drop_pct,
        dc_cable_section_mm2=dc_cable_mm2,
        dc_cable_specification=dc_cable_spec,
        dps_specification=dps_spec,
        dps_ac_voltage=dps_voltage_ac,
        dps_dc_voltage=dps_cc_v,
        tariff_brl_kwh=round(payload.tariff_brl_kwh, 3),
        estimated_monthly_savings_brl=est_monthly_savings,
        estimated_annual_savings_brl=est_annual_savings,
        estimated_25y_savings_brl=est_25y_savings,
        estimated_capex_brl=est_capex,
        estimated_payback_years=est_payback,
        co2_avoided_kg_year=co2_avoided,
        engineering_notes=notes,
    )


def energisa_entrance_spd(scenario: str | None) -> str:
    """Compatibilidade com consumidores da API anterior."""
    from app.services.utility_modules.energisa import entrance_spd
    return entrance_spd(scenario)
