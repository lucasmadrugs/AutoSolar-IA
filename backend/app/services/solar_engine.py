from __future__ import annotations

import math
from dataclasses import dataclass

from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services.concessionarias_rules import get_concessionaria_rule

# Parâmetros regionais médios (CRESESB / Atlas Solarimétrico do Brasil) sincronizados para todas as distribuidoras do Brasil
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
    "Energisa": {"hsp": 5.38, "v_mono": 220, "v_tri": 220, "region": "MG / MT / MS / NE"},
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

# Catálogo de módulos fotovoltaicos referência de mercado no Brasil
MODULE_CATALOG: dict[int, dict[str, float | str]] = {
    550: {"model": "Canadian Solar HiKu6 550W Mono PERC", "area_m2": 2.58, "vmpp": 41.7, "imp": 13.2},
    555: {"model": "Jinko Tiger Neo N-Type 555W TOPCon", "area_m2": 2.58, "vmpp": 42.1, "imp": 13.19},
    585: {"model": "Trina Vertex N 585W N-Type Bifacial", "area_m2": 2.70, "vmpp": 39.9, "imp": 14.66},
    610: {"model": "LONGi Hi-MO 7 610W N-Type Bifacial", "area_m2": 2.70, "vmpp": 44.0, "imp": 13.86},
}


@dataclass(frozen=True)
class InverterSpec:
    brand: str
    model: str
    power_kw: float
    phase: str  # "Monofásico/Bifásico 220V" | "Trifásico 220V" | "Trifásico 380V"
    mppt_count: int
    max_dc_kwp: float


INVERTER_CATALOG_SINGLE_220V: list[InverterSpec] = [
    InverterSpec("Growatt", "Growatt MIN 2500TL-X (2,5 kW)", 2.5, "Monofásico/Bifásico 220V", 2, 3.5),
    InverterSpec("Growatt", "Growatt MIN 3000TL-X (3,0 kW)", 3.0, "Monofásico/Bifásico 220V", 2, 4.2),
    InverterSpec("Sungrow", "Sungrow SG4.0RS (4,0 kW)", 4.0, "Monofásico/Bifásico 220V", 2, 5.4),
    InverterSpec("Growatt", "Growatt MIN 5000TL-X (5,0 kW)", 5.0, "Monofásico/Bifásico 220V", 2, 6.75),
    InverterSpec("Sungrow", "Sungrow SG6.0RS (6,0 kW)", 6.0, "Monofásico/Bifásico 220V", 2, 8.1),
    InverterSpec("Deye", "Deye SUN-8K-G03 (8,0 kW)", 8.0, "Monofásico/Bifásico 220V", 2, 10.4),
    InverterSpec("Deye", "Deye SUN-10K-G03 (10,0 kW)", 10.0, "Monofásico/Bifásico 220V", 2, 13.0),
]

INVERTER_CATALOG_THREE_220V: list[InverterSpec] = [
    InverterSpec("Growatt", "Growatt MOD 6KTL3-X LV (6,0 kW)", 6.0, "Trifásico 220V", 2, 8.1),
    InverterSpec("Growatt", "Growatt MOD 8KTL3-X LV (8,0 kW)", 8.0, "Trifásico 220V", 2, 10.8),
    InverterSpec("Deye", "Deye SUN-10K-G04-LV (10,0 kW)", 10.0, "Trifásico 220V", 2, 13.0),
    InverterSpec("Deye", "Deye SUN-12K-G04-LV (12,0 kW)", 12.0, "Trifásico 220V", 2, 15.6),
    InverterSpec("Sungrow", "Sungrow SG15RT-LV (15,0 kW)", 15.0, "Trifásico 220V", 2, 19.5),
    InverterSpec("Sungrow", "Sungrow SG20RT-LV (20,0 kW)", 20.0, "Trifásico 220V", 2, 26.0),
    InverterSpec("Growatt", "Growatt MAC 25KTL3-XL (25,0 kW)", 25.0, "Trifásico 220V", 3, 32.5),
    InverterSpec("Growatt", "Growatt MAC 30KTL3-XL (30,0 kW)", 30.0, "Trifásico 220V", 3, 39.0),
    InverterSpec("Growatt", "Growatt MAC 50KTL3-XL (50,0 kW)", 50.0, "Trifásico 220V", 3, 65.0),
    InverterSpec("Sungrow", "Sungrow SG75CX-LV (75,0 kW)", 75.0, "Trifásico 220V", 6, 97.5),
]

INVERTER_CATALOG_THREE_380V: list[InverterSpec] = [
    InverterSpec("Sungrow", "Sungrow SG5.0RT (5,0 kW)", 5.0, "Trifásico 380V", 2, 6.75),
    InverterSpec("Sungrow", "Sungrow SG8.0RT (8,0 kW)", 8.0, "Trifásico 380V", 2, 10.8),
    InverterSpec("Sungrow", "Sungrow SG10RT (10,0 kW)", 10.0, "Trifásico 380V", 2, 13.5),
    InverterSpec("Sungrow", "Sungrow SG12RT (12,0 kW)", 12.0, "Trifásico 380V", 2, 16.2),
    InverterSpec("Sungrow", "Sungrow SG15RT (15,0 kW)", 15.0, "Trifásico 380V", 2, 20.25),
    InverterSpec("Sungrow", "Sungrow SG20RT (20,0 kW)", 20.0, "Trifásico 380V", 2, 27.0),
    InverterSpec("Sungrow", "Sungrow SG25CX-P2 (25,0 kW)", 25.0, "Trifásico 380V", 3, 33.75),
    InverterSpec("Sungrow", "Sungrow SG30CX-P2 (30,0 kW)", 30.0, "Trifásico 380V", 3, 40.5),
    InverterSpec("Sungrow", "Sungrow SG50CX-P2 (50,0 kW)", 50.0, "Trifásico 380V", 4, 67.5),
    InverterSpec("Sungrow", "Sungrow SG75CX-P2 (75,0 kW)", 75.0, "Trifásico 380V", 6, 97.5),
]

# Disjuntores termomagnéticos comerciais padrão IEC (Curva C)
STANDARD_BREAKERS_A: list[int] = [10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250]

# Tabela NBR 5410 — Cobre isolação PVC 70°C, método B1 (2 ou 3 condutores carregados)
# Valores de capacidade de condução de corrente Iz (A) já em base conservadora (3 condutores)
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
]

COPPER_RESISTIVITY_OHM_MM2_M = 0.01724
TEMPERATURE_GROUPING_FACTOR = 0.82  # Fator conservador NBR 5410 (35°C / agrupamento em eletroduto)


def _select_module_spec(module_power_wp: int) -> dict[str, float | str]:
    if module_power_wp in MODULE_CATALOG:
        return MODULE_CATALOG[module_power_wp]
    return {
        "model": f"Módulo Monocristalino N-Type {module_power_wp}Wp",
        "area_m2": 2.62,
        "vmpp": 42.0,
        "imp": round(module_power_wp / 42.0, 2),
    }


def _select_inverter(
    system_power_kwp: float,
    connection_type: str,
    nominal_voltage_v: int,
    notes: list[str],
    three_phase_voltage_v: int = 220,
) -> tuple[InverterSpec, int]:
    """Seleciona inversor comercial respeitando fase e FDI (oversizing CC/CA <= 130%)."""
    if connection_type == "Trifásico":
        catalog = INVERTER_CATALOG_THREE_380V if nominal_voltage_v >= 380 else INVERTER_CATALOG_THREE_220V
        effective_voltage = nominal_voltage_v
    else:
        catalog = INVERTER_CATALOG_SINGLE_220V
        effective_voltage = 220

    # Verifica se potência ultrapassa limite típico de ligação monofásica/bifásica
    if connection_type in ("Monofásico", "Bifásico") and system_power_kwp > 12.8:
        use_380 = three_phase_voltage_v >= 380
        notes.append(
            f"A potência estimada ({system_power_kwp:.2f} kWp) excede o limite típico para ligação {connection_type}. "
            f"Inversor trifásico ({'380V' if use_380 else '220V'}) recomendado com solicitação de aumento de carga / troca de padrão junto à concessionária."
        )
        catalog = INVERTER_CATALOG_THREE_380V if use_380 else INVERTER_CATALOG_THREE_220V
        effective_voltage = 380 if use_380 else 220

    # Busca o menor inversor cujo oversizing (P_dc / P_ac) fique <= 1.30
    selected = catalog[-1]
    for inv in catalog:
        if system_power_kwp <= inv.power_kw * 1.30 and system_power_kwp <= inv.max_dc_kwp:
            selected = inv
            break

    fdi = (system_power_kwp / selected.power_kw) * 100.0
    if fdi > 130.0:
        # Sistema de grande porte acima do maior inversor unitário do catálogo
        units = math.ceil(system_power_kwp / (selected.power_kw * 1.25))
        selected = InverterSpec(
            brand=selected.brand,
            model=f"{units}x {selected.model}",
            power_kw=round(selected.power_kw * units, 2),
            phase=selected.phase,
            mppt_count=selected.mppt_count * units,
            max_dc_kwp=round(selected.max_dc_kwp * units, 2),
        )
        notes.append(
            f"Sistema de grande porte dimensionado com associação em paralelo ({selected.model})."
        )

    return selected, effective_voltage


def _select_breaker(design_current_a: float) -> int:
    for rating in STANDARD_BREAKERS_A:
        if rating >= design_current_a:
            return rating
    return STANDARD_BREAKERS_A[-1]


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

        # Queda de tensão percentual: ΔV% = (k * ρ * L * I / S) / V * 100
        delta_v = (phase_factor * COPPER_RESISTIVITY_OHM_MM2_M * distance_m * nominal_current_a) / section_mm2
        delta_v_pct = (delta_v / voltage_v) * 100.0
        if delta_v_pct <= 2.0:
            return section_mm2, round(delta_v_pct, 2)

    # Fallback para maior seção da tabela
    max_section = CABLE_AMPACITY_NBR5410[-1][0]
    delta_v = (phase_factor * COPPER_RESISTIVITY_OHM_MM2_M * distance_m * nominal_current_a) / max_section
    return max_section, round((delta_v / voltage_v) * 100.0, 2)


def _build_string_configuration(module_count: int, mppt_count: int, is_three_phase: bool) -> str:
    # Limites seguros para Voc_max corrigido (5°C) <= 1000V (trifásico) ou <= 600V (monofásico/bifásico) inclusive para módulos 610W
    max_per_string = 17 if is_three_phase else 10
    strings = max(1, math.ceil(module_count / max_per_string))
    if strings < mppt_count and module_count >= mppt_count * 4:
        strings = mppt_count
    base = module_count // strings
    rem = module_count % strings
    if rem == 0:
        return f"{strings} string(s) de {base} módulos ({mppt_count} MPPTs)"
    return f"{rem} string(s) de {base + 1} mód. + {strings - rem} string(s) de {base} mód. ({mppt_count} MPPTs)"


def _estimate_capex_brl_per_wp(system_power_kwp: float) -> float:
    """Referência de mercado brasileiro (chave na mão — equipamentos + instalação + homologação)."""
    if system_power_kwp <= 4.0:
        return 3.35
    if system_power_kwp <= 8.0:
        return 2.95
    if system_power_kwp <= 15.0:
        return 2.65
    if system_power_kwp <= 35.0:
        return 2.40
    return 2.20


def calculate_quick_sizing(payload: QuickSizingRequest) -> QuickSizingResponse:
    """Engine determinística de dimensionamento fotovoltaico rápido (padrão Brasil)."""
    utility = UTILITY_PROFILES.get(payload.utility_company) or _get_utility_profile(payload.utility_company)
    hsp = float(utility["hsp"])
    pr = payload.performance_ratio
    availability_cost = AVAILABILITY_COST_KWH[payload.connection_type]
    notes: list[str] = []

    # Calcula consumo médio mensal a partir do histórico (desprezando zeros apenas se houver meses válidos)
    if payload.consumption_history:
        valid_values = [item.kwh for item in payload.consumption_history if item.kwh > 0]
        if valid_values:
            avg_consumption = sum(valid_values) / len(valid_values)
        else:
            avg_consumption = payload.average_consumption_kwh or 350.0
    else:
        avg_consumption = payload.average_consumption_kwh or 350.0

    avg_consumption = round(max(avg_consumption, 50.0), 1)

    # Consumo compensável considerando taxa mínima de disponibilidade (REN 1000/2021)
    compensable_kwh = max(avg_consumption - availability_cost, 60.0)

    # Geração mensal por kWp instalado
    monthly_kwh_per_kwp = hsp * 30.0 * pr
    required_kwp = compensable_kwh / monthly_kwh_per_kwp

    module_spec = _select_module_spec(payload.module_power_wp)
    module_count = max(math.ceil((required_kwp * 1000.0) / payload.module_power_wp), 2)
    system_power_kwp = round((module_count * payload.module_power_wp) / 1000.0, 2)
    roof_area_m2 = round(module_count * float(module_spec["area_m2"]), 1)

    est_monthly_gen = round(system_power_kwp * monthly_kwh_per_kwp, 1)
    est_annual_gen = round(est_monthly_gen * 12.0, 1)
    energy_offset_pct = round(min((est_monthly_gen / avg_consumption) * 100.0, 100.0), 1)

    # Tensão nominal e inversor
    default_voltage = int(utility["v_tri"]) if payload.connection_type == "Trifásico" else int(utility["v_mono"])
    inverter, nominal_voltage_v = _select_inverter(
        system_power_kwp=system_power_kwp,
        connection_type=payload.connection_type,
        nominal_voltage_v=default_voltage,
        notes=notes,
        three_phase_voltage_v=int(utility["v_tri"]),
    )
    is_three_phase = "Trifásico" in inverter.phase
    fdi_percent = round((system_power_kwp / inverter.power_kw) * 100.0, 1)

    if fdi_percent > 120.0:
        notes.append(
            f"Oversizing CC/CA em {fdi_percent:.0f}% (dentro do limite típico de 130% dos inversores modernos)."
        )

    # Corrente CA nominal e disjuntor de proteção (NBR 5410 / NBR 16690)
    power_factor = 0.99
    if is_three_phase:
        nominal_ac_current = (inverter.power_kw * 1000.0) / (math.sqrt(3) * nominal_voltage_v * power_factor)
        breaker_poles = "Tripolar (3P)"
    elif payload.connection_type == "Bifásico":
        nominal_ac_current = (inverter.power_kw * 1000.0) / (nominal_voltage_v * power_factor)
        breaker_poles = "Bipolar (2P)"
    else:
        nominal_ac_current = (inverter.power_kw * 1000.0) / (nominal_voltage_v * power_factor)
        breaker_poles = "Monopolar/Bipolar (1P/2P)"

    design_ac_current = nominal_ac_current * 1.25
    breaker_rating = _select_breaker(design_ac_current)
    breaker_spec = f"Disjuntor DIN {breaker_rating}A — Curva C — {breaker_poles} (6 kA)"

    # Cabo CA (NBR 5410: ampacidade corrigida + queda de tensão <= 2%)
    ac_cable_mm2, voltage_drop_pct = _select_ac_cable(
        breaker_rating_a=breaker_rating,
        nominal_current_a=nominal_ac_current,
        voltage_v=nominal_voltage_v,
        is_three_phase=is_three_phase,
        distance_m=payload.cable_distance_m,
    )
    conductors_label = "3F + N + T" if is_three_phase else ("2F + T" if payload.connection_type == "Bifásico" else "F + N + T")
    ac_cable_spec = f"Cabo Cobre Flexível {ac_cable_mm2:g} mm² (750V/1kV — {conductors_label})"

    # Cabo CC Solar (NBR 16612) e DPS Classe II
    dc_cable_mm2 = 6.0 if float(module_spec["imp"]) >= 12.5 else 4.0
    dc_cable_spec = f"Cabo Solar {dc_cable_mm2:g} mm² 1,8 kV CC (NBR 16612 — Preto/Vermelho + Terra)"
    dps_voltage_ac = "275V" if nominal_voltage_v <= 220 else "440V"
    dps_spec = f"DPS Classe II CA ({dps_voltage_ac} / 20–40 kA) + DPS Classe II CC (1000V DC)"

    string_config = _build_string_configuration(module_count, inverter.mppt_count, is_three_phase)

    # Indicadores Financeiros (Lei 14.300 — fator efetivo médio de compensação ~90% considerando Fio B)
    compensated_kwh = min(est_monthly_gen, max(avg_consumption - availability_cost, 0.0))
    effective_compensation_factor = 0.90
    est_monthly_savings = round(compensated_kwh * payload.tariff_brl_kwh * effective_compensation_factor, 2)
    est_annual_savings = round(est_monthly_savings * 12.0, 2)
    est_25y_savings = round(est_annual_savings * 25.0 * 0.93, 2)  # degradação média linear de 0,55%/ano

    capex_per_wp = _estimate_capex_brl_per_wp(system_power_kwp)
    est_capex = round(system_power_kwp * 1000.0 * capex_per_wp, 2)
    est_payback = round(est_capex / est_annual_savings, 1) if est_annual_savings > 0 else 0.0
    co2_avoided = round(est_annual_gen * 0.0817, 1)  # Fator SIN Brasil (MCTI)

    notes.append(
        f"Base normativa: NBR 5410 (proteção/cabos CA), NBR 16690 (arranjos FV) e REN 1000/Lei 14.300 "
        f"(taxa de disponibilidade {availability_cost} kWh — {payload.connection_type})."
    )

    return QuickSizingResponse(
        utility_company=payload.utility_company,
        connection_type=payload.connection_type,
        nominal_voltage_v=nominal_voltage_v,
        hsp_kwh_m2_day=hsp,
        performance_ratio=pr,
        availability_cost_kwh=availability_cost,
        average_consumption_kwh=avg_consumption,
        compensable_consumption_kwh=round(compensable_kwh, 1),
        system_power_kwp=system_power_kwp,
        module_power_wp=payload.module_power_wp,
        module_model=str(module_spec["model"]),
        module_count=module_count,
        estimated_roof_area_m2=roof_area_m2,
        estimated_monthly_generation_kwh=est_monthly_gen,
        estimated_annual_generation_kwh=est_annual_gen,
        energy_offset_percent=energy_offset_pct,
        inverter_model=inverter.model,
        inverter_brand=inverter.brand,
        inverter_power_kw=inverter.power_kw,
        inverter_phase=inverter.phase,
        inverter_mppt_count=inverter.mppt_count,
        fdi_percent=fdi_percent,
        string_configuration=string_config,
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
        tariff_brl_kwh=round(payload.tariff_brl_kwh, 3),
        estimated_monthly_savings_brl=est_monthly_savings,
        estimated_annual_savings_brl=est_annual_savings,
        estimated_25y_savings_brl=est_25y_savings,
        estimated_capex_brl=est_capex,
        estimated_payback_years=est_payback,
        co2_avoided_kg_year=co2_avoided,
        engineering_notes=notes,
    )
