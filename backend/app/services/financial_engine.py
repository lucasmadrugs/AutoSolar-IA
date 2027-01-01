from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Any

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.project import MonthlyFinancialSummary
from app.schemas.proposal import (
    CashFlowYearRow,
    CompanyProposalTerms,
    EquipmentScopeItem,
    FinancingOption,
    MonthlyEnergyComparison,
    ProposalAnalysisResponse,
    ProposalBrandingConfig,
    ProposalConfigInput,
    ProposalTerms,
)
from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.irradiation import (
    DAYS_IN_MONTH,
    monthly_plane,
    project_profile,
    source_detail,
)
from app.services.irradiation import detect_solar_location as detect_solar_location
from app.services.solar_engine import AVAILABILITY_COST_KWH, calculate_quick_sizing

# Participação aproximada da componente TUSD Fio B na tarifa total (B1) por concessionária
UTILITY_FIO_B_SHARE: dict[str, float] = {
    "CPFL": 0.28,
    "Enel": 0.29,
    "Cemig": 0.31,
    "Neoenergia": 0.30,
    "Copel": 0.27,
    "Celesc": 0.26,
    "Equatorial": 0.33,
}

MONTH_INDEX_MAP: dict[str, int] = {
    "JAN": 0, "FEV": 1, "MAR": 2, "ABR": 3, "MAI": 4, "JUN": 5,
    "JUL": 6, "AGO": 7, "SET": 8, "OUT": 9, "NOV": 10, "DEZ": 11,
}

# Transição gradual da cobrança do Fio B — Art. 27 da Lei 14.300/2022 (GD II)
LEI_14300_FIO_B_TRANSITION: dict[int, float] = {
    2023: 0.15,
    2024: 0.30,
    2025: 0.45,
    2026: 0.60,
    2027: 0.75,
    2028: 0.90,
}


def get_fio_b_transition_factor(calendar_year: int) -> float:
    if calendar_year <= 2022:
        return 0.0
    return LEI_14300_FIO_B_TRANSITION.get(calendar_year, 1.00)


def _estimate_base_cost_brl(system_power_kwp: float) -> float:
    """Custo base estimado (equipamentos + logística + instalação + projeto) antes da margem comercial."""
    if system_power_kwp <= 4.0:
        cost_per_wp = 2.60
    elif system_power_kwp <= 8.0:
        cost_per_wp = 2.28
    elif system_power_kwp <= 15.0:
        cost_per_wp = 2.05
    elif system_power_kwp <= 35.0:
        cost_per_wp = 1.88
    else:
        cost_per_wp = 1.72
    return round(system_power_kwp * 1000.0 * cost_per_wp, 2)


def _price_with_margin(base_cost_brl: float, margin_percent: float) -> float:
    return round(base_cost_brl * (1.0 + margin_percent / 100.0), 2)


def project_base_cost_brl(project: Project) -> float:
    if bom := (project.sizing_details or {}).get("bom"):
        return bom["totals"]["cost"]
    saved = project.proposal_config or {}
    return round(saved.get("base_cost_brl") or _estimate_base_cost_brl(project.system_power_kwp), 2)


def project_price_brl(project: Project) -> float:
    """Investimento total da proposta, sem calcular o fluxo de caixa na listagem."""
    if bom := (project.sizing_details or {}).get("bom"):
        return bom["totals"]["final"]
    saved = project.proposal_config or {}
    if saved.get("final_price_brl"):
        return round(saved["final_price_brl"], 2)
    margin = saved.get("margin_percent", ProposalConfigInput().margin_percent)
    return _price_with_margin(project_base_cost_brl(project), round(margin, 1))


def monthly_financials(projects: list[Project], today: date) -> list[MonthlyFinancialSummary]:
    """Últimos 12 meses, pelo pagamento do CRM. O último mês é o atual."""
    by_month: dict[date, list[Project]] = {}
    month = today.replace(day=1)
    for _ in range(12):
        by_month[month] = []
        month = (month - timedelta(days=1)).replace(day=1)

    for project in projects:
        crm = project.acompanhamento
        if not crm or not crm.pagamento or not crm.data_pagamento or crm.data_pagamento > today:
            continue
        paid_month = crm.data_pagamento.replace(day=1)
        if paid_month in by_month:
            by_month[paid_month].append(project)

    summary = []
    for month, paid in reversed(by_month.items()):
        # Soma em centavos antes de subtrair os custos, inclusive em caso de prejuízo.
        revenue = cost = estimated = 0
        for project in paid:
            revenue += round(project_price_brl(project) * 100)
            cost += round(project_base_cost_brl(project) * 100)
            saved = project.proposal_config or {}
            if (project.sizing_details or {}).get("bom",{}).get("totals",{}).get("unpriced") or not saved.get("final_price_brl") or not saved.get("base_cost_brl"):
                estimated += 1
        summary.append(MonthlyFinancialSummary(
            month=month,
            revenue_brl=revenue / 100,
            gross_profit_brl=(revenue - cost) / 100,
            paid_projects=len(paid),
            estimated_projects=estimated,
        ))
    return summary


def _format_years_months(years_decimal: float | None) -> str:
    if years_decimal is None or not math.isfinite(years_decimal) or years_decimal <= 0:
        return "Não atingido em 25 anos"
    total_months = max(1, round(years_decimal * 12))
    yrs = total_months // 12
    mos = total_months % 12
    if yrs == 0:
        return f"{mos} {'mês' if mos == 1 else 'meses'}"
    if mos == 0:
        return f"{yrs} {'ano' if yrs == 1 else 'anos'}"
    return f"{yrs} {'ano' if yrs == 1 else 'anos'} e {mos} {'mês' if mos == 1 else 'meses'}"


def _compute_irr_annual_pct(cash_flows: list[float]) -> float:
    """Calcula a TIR anual (% a.a.) por bissecção determinística robusta."""
    def npv(rate: float) -> float:
        return sum(cf / ((1.0 + rate) ** t) for t, cf in enumerate(cash_flows))

    low, high = -0.45, 5.0
    npv_low = npv(low)
    npv_high = npv(high)
    if npv_low * npv_high > 0:
        return 0.0

    for _ in range(80):
        mid = (low + high) / 2.0
        val = npv(mid)
        if abs(val) < 1e-4:
            return round(mid * 100.0, 2)
        if npv_low * val < 0:
            high = mid
        else:
            low = mid
            npv_low = val
    return round(((low + high) / 2.0) * 100.0, 2)


def _price_installment(principal: float, monthly_rate: float, months: int) -> float:
    if monthly_rate <= 0:
        return round(principal / months, 2)
    factor = (monthly_rate * ((1.0 + monthly_rate) ** months)) / (((1.0 + monthly_rate) ** months) - 1.0)
    return round(principal * factor, 2)


def _build_equipment_scope(project: Project) -> list[EquipmentScopeItem]:
    sizing = project.sizing_details or {}
    if bom := sizing.get("bom"):
        return [EquipmentScopeItem(category=x["categoria"],brand=x["fabricante"],model=x["modelo"],
                    quantity=f"{x['quantidade']:g} {x['unidade']}", warranty="Conforme ficha")
                for x in bom["items"] if x["incluir_na_proposta"]]
    return [
        EquipmentScopeItem(
            category=label, brand=sizing.get(key + "_brand") or "", model=model or "",
            quantity=f"{quantity} un." if quantity else "", warranty="Verificar ficha do fabricante",
        )
        for key, label, model, quantity in (
            ("module", "Módulos", sizing.get("module_model"), project.module_count),
            ("inverter", "Inversores", project.inverter_model, sizing.get("inverter_quantity")),
        )
    ]


PROFILE_VISUAL_BRANDING_KEYS = (
    "design_template",
    "primary_color",
    "accent_color",
    "highlight_color",
    "show_company_logo",
)


def _resolve_proposal_branding(
    project: Project,
    profile: TechnicalProfile | None,
    config_override: ProposalConfigInput | None,
) -> ProposalBrandingConfig:
    """
    Resolve identidade visual e formato da proposta:
    - Design, paleta de cores e exibição de logotipo têm fonte única no Meu Perfil Técnico.
    - Formato (Simples vs. Detalhada) herda o padrão do Perfil Técnico e pode ser escolhido por proposta.
    """
    resolved: dict[str, Any] = {}
    profile_branding = profile.proposal_branding if (profile and isinstance(profile.proposal_branding, dict)) else {}

    # Identidade visual sempre controlada pelo Perfil Técnico
    for k in PROFILE_VISUAL_BRANDING_KEYS:
        if profile_branding.get(k) is not None:
            resolved[k] = profile_branding[k]

    # Formato da proposta (simple | detailed): padrão do Perfil Técnico, sobrescrito pelo projeto ou requisição
    if profile_branding.get("proposal_type") is not None:
        resolved["proposal_type"] = profile_branding["proposal_type"]

    saved_cfg = project.proposal_config or {}
    if saved_cfg.get("proposal_type") is not None:
        resolved["proposal_type"] = saved_cfg["proposal_type"]

    if config_override is not None:
        override_data = config_override.model_dump(exclude_unset=True)
        if override_data.get("proposal_type") is not None:
            resolved["proposal_type"] = override_data["proposal_type"]

    try:
        return ProposalBrandingConfig(**resolved)
    except Exception:
        return ProposalBrandingConfig()


def _build_proposal_legal_references(project: Project, validity_days: int) -> list[str]:
    """Base legal e normativa brasileira obrigatória para propostas comerciais fotovoltaicas."""
    zero = (project.sizing_details or {}).get("bom", {}).get("values", {}).get("zero")
    return [
        f"CDC — Lei Federal nº 8.078/1990 (Arts. 6º III, 30, 31, 40, 50 e 52): transparência de preços, condições de pagamento, validade ({validity_days} dias) e garantias legais/contratuais.",
        "Grid Zero · sem injeção nem créditos de energia. Conferir os requisitos da distribuidora para geração sem exportação."
        if zero else "Marco Legal GD — Lei Federal nº 14.300/2022 (Arts. 16, 17 e 27): Sistema de Compensação de Energia Elétrica (SCEE — GD II), escalonamento da TUSD Fio B e custo de disponibilidade.",
        f"ANEEL REN nº 1.000/2021 (atualizada pela REN nº 1.059/2023) & PRODIST Módulo 3: conexão sujeita ao Orçamento de Conexão, vistoria e medidor bidirecional da {project.utility_company}.",
        "Portaria INMETRO nº 140/2022 (PBE Fotovoltaico): conferir registros aplicáveis e proteção anti-ilhamento.",
        "ABNT NBR 16690:2019, NBR 5410:2004, NBR 16612 e NBR IEC 62116: segurança de arranjos FV, proteções CC/CA, cabeamento solar e queda de tensão.",
        "Leis Federais nº 5.194/1966 (CONFEA/CREA) e nº 13.639/2018 (CFT/CRT): projeto elétrico e instalação sob responsabilidade técnica formal com emissão de ART/TRT.",
        "LGPD — Lei Federal nº 13.709/2018 (Art. 7º, V): dados pessoais tratados exclusivamente para elaboração desta proposta, contrato e homologação junto à distribuidora.",
    ]


def build_commercial_proposal_analysis(
    project: Project,
    config_override: ProposalConfigInput | None = None,
    profile: TechnicalProfile | None = None,
    *,
    generation_reduction_pct: int = 0,
) -> ProposalAnalysisResponse:
    """
    Motor Financeiro Solar Determinístico (Brasil — Lei 14.300/2022, REN 1000, CIP,
    inflação energética, Payback Simples/Descontado, TIR, VPL e Fluxo de Caixa 25 anos).
    """
    saved_cfg = project.proposal_config or {}
    merged_dict = {**saved_cfg}
    # Só propostas ainda não configuradas herdam as condições. O primeiro
    # salvamento registra inclusive campos vazios e ofertas desmarcadas.
    if not saved_cfg and profile and isinstance(profile.proposal_branding, dict):
        defaults = profile.proposal_branding.get("default_terms")
        if defaults:
            merged_dict.update(CompanyProposalTerms.model_validate(defaults).model_dump())
    if config_override is not None:
        override_data = config_override.model_dump(
            exclude_unset=True,
            exclude={"versao_base", "mutation_id", "draft_mode"},
        )
        merged_dict.update(override_data)

    bom = (project.sizing_details or {}).get("bom")
    if not bom and (project.sizing_details or {}).get("performance_ratio"):
        merged_dict.setdefault("system_losses_pct", round(100 * (1-project.sizing_details["performance_ratio"]), 4))
    if bom:
        merged_dict.update(system_losses_pct=100-bom["values"]["pr"], simultaneity_pct=bom["values"]["simultaneity"])
    # O preço final salvo pode resultar em margem negativa ou superior à faixa
    # do campo editável. Nesse caso ela é derivada novamente de preço e custo.
    if saved_cfg.get("final_price_brl") and not (config_override and "margin_percent" in config_override.model_fields_set):
        merged_dict.pop("margin_percent", None)
    cfg = ProposalConfigInput(**merged_dict)
    branding = _resolve_proposal_branding(project=project, profile=profile, config_override=config_override)

    # Localização solar e sazonalidade mensal
    solar = project_profile(project)
    detected_state = solar["state"]
    detected_location = f"{solar['city']} - {detected_state}"
    hsp_annual = round(solar["hsp"], 4)
    values = bom["values"] if bom else {}
    plane = monthly_plane(solar, values)
    other_yield = (1 + values.get("gain", 0) / 100) * (1 - values.get("shade", 0) / 100)
    other_yield *= 1 - generation_reduction_pct / 100
    zero_export = values.get("zero", False)
    partial = bool(bom and (bom["totals"]["unpriced"] or not bom["totals"]["final"]))
    performance_ratio = round(1.0 - (cfg.system_losses_pct / 100.0), 4)

    # Precificação (custo base, margem comercial e preço final sincronizados)
    default_base_cost = _estimate_base_cost_brl(project.system_power_kwp)
    base_cost_brl = round(cfg.base_cost_brl if cfg.base_cost_brl else default_base_cost, 2)

    if bom:
        base_cost_brl = bom["totals"]["cost"]
        final_price_brl = bom["totals"]["final"]
        margin_percent = bom["values"]["margin"]
    elif config_override is not None and "final_price_brl" in config_override.model_fields_set and cfg.final_price_brl:
        final_price_brl = round(cfg.final_price_brl, 2)
        margin_percent = round(((final_price_brl / base_cost_brl) - 1.0) * 100.0, 1) if base_cost_brl > 0 else 0.0
    elif config_override is not None and "margin_percent" in config_override.model_fields_set:
        margin_percent = round(cfg.margin_percent, 1)
        final_price_brl = _price_with_margin(base_cost_brl, margin_percent)
    elif cfg.final_price_brl:
        final_price_brl = round(cfg.final_price_brl, 2)
        margin_percent = round(((final_price_brl / base_cost_brl) - 1.0) * 100.0, 1) if base_cost_brl > 0 else 0.0
    else:
        margin_percent = round(cfg.margin_percent, 1)
        final_price_brl = _price_with_margin(base_cost_brl, margin_percent)

    price_per_wp_brl = round(final_price_brl / max(project.system_power_kwp * 1000.0, 1.0), 2)
    cash_price_brl = round(final_price_brl * (1.0 - cfg.cash_discount_percent / 100.0), 2)

    # Preenche apenas as lacunas, com a média de todas as leituras (inclusive zero).
    history = (project.consumption_history or [])[:12]
    readings = [max(float(x["kwh"]), 0) for x in history]
    average = sum(readings) / len(readings) if readings else project.average_consumption_kwh
    month_slots = [(label, i, average) for label, i in MONTH_INDEX_MAP.items()]
    occupied = set()
    for idx, (item, kwh) in enumerate(zip(history, readings)):
        label = str(item.get("month", f"M{idx + 1}"))
        m_idx = MONTH_INDEX_MAP.get(label.split("/")[0].upper()[:3], idx)
        if m_idx in occupied:
            m_idx = next(i for i in range(12) if i not in occupied)
        occupied.add(m_idx)
        month_slots[m_idx] = (label, m_idx, kwh)

    # Premissas tarifárias e Lei 14.300
    availability_kwh = AVAILABILITY_COST_KWH.get(project.connection_type, 50)
    rule_fin = get_concessionaria_rule(project.utility_company)
    fio_b_share = 0.0 if zero_export else UTILITY_FIO_B_SHARE.get(project.utility_company, rule_fin.fio_b_share)
    simultaneity = cfg.simultaneity_pct / 100.0
    energy_inflation = cfg.energy_inflation_annual_pct / 100.0
    cip_inflation = 0.045
    discount_rate = cfg.discount_rate_annual_pct / 100.0
    degradation_rate = 0.0055
    om_annual_rate = 0.004  # 0,4% ao ano de manutenção preventiva/limpeza

    now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    base_year = now.year

    # Simulação de 25 anos (Ano 0 = investimento inicial negativo)
    cash_flow_rows: list[CashFlowYearRow] = []
    year1_monthly_rows: list[MonthlyEnergyComparison] = []
    irr_series: list[float] = [-final_price_brl]

    cum_simple = -final_price_brl
    cum_discounted = -final_price_brl
    simple_payback_years: float | None = None
    discounted_payback_years: float | None = None
    total_25y_savings = 0.0
    total_25y_gen_kwh = 0.0
    credit_bank_kwh = 0.0

    for year_idx in range(1, 26):
        cal_year = base_year + (year_idx - 1)
        fio_b_transition = 0.0 if zero_export else get_fio_b_transition_factor(cal_year)
        degradation_factor = (1.0 - degradation_rate) ** (year_idx - 1)
        tariff_t = project.tariff_brl_kwh * ((1.0 + energy_inflation) ** (year_idx - 1))
        cip_t = cfg.cip_monthly_brl * ((1.0 + cip_inflation) ** (year_idx - 1))

        annual_gen_kwh = 0.0
        annual_savings_brl = 0.0

        for label, m_idx, cons_kwh in month_slots:
            gen_kwh = (
                project.system_power_kwp
                * plane[m_idx]
                * DAYS_IN_MONTH[m_idx]
                * performance_ratio
                * other_yield
                * degradation_factor
            )
            instant_self_cons = min(cons_kwh, gen_kwh * simultaneity)
            # Sem curva de carga e despacho do BMS, não atribuir arbitragem à bateria.
            if zero_export:
                gen_kwh = instant_self_cons
            annual_gen_kwh += gen_kwh

            # Fatura sem energia solar
            bill_without = max(cons_kwh, availability_kwh) * tariff_t + cip_t

            # Regras Lei 14.300 (GD II): autoconsumo instantâneo isento de Fio B + injeção com Fio B escalonado
            injected_kwh = max(gen_kwh - instant_self_cons, 0.0)
            grid_consumption_kwh = max(cons_kwh - instant_self_cons, 0.0)

            available_credits = injected_kwh + credit_bank_kwh
            compensated_kwh = min(grid_consumption_kwh, available_credits)
            credit_bank_kwh = max(available_credits - compensated_kwh, 0.0)
            # Limite prudente de acúmulo no banco de créditos (6 meses de consumo ou 1.000 kWh)
            credit_bank_kwh = min(credit_bank_kwh, max(average * 6.0, 1000.0))

            net_billed_kwh = max(grid_consumption_kwh - compensated_kwh, 0.0)
            fio_b_charge_brl = compensated_kwh * (tariff_t * fio_b_share) * fio_b_transition

            # Art. 16 Lei 14.300: cobra o maior entre (consumo líquido + Fio B) e custo de disponibilidade
            energy_and_grid_charge = (net_billed_kwh * tariff_t) + fio_b_charge_brl
            min_availability_brl = availability_kwh * tariff_t
            bill_with = max(energy_and_grid_charge, min_availability_brl) + cip_t

            monthly_savings = max(bill_without - bill_with, 0.0)
            annual_savings_brl += monthly_savings

            if year_idx == 1:
                year1_monthly_rows.append(
                    MonthlyEnergyComparison(
                        month=label,
                        consumption_kwh=round(cons_kwh, 1),
                        generation_kwh=round(gen_kwh, 1),
                        bill_without_solar_brl=round(bill_without, 2),
                        bill_with_solar_brl=round(bill_with, 2),
                        monthly_savings_brl=round(monthly_savings, 2),
                    )
                )

        om_cost_brl = final_price_brl * om_annual_rate * ((1.0 + cip_inflation) ** (year_idx - 1))
        net_cf = annual_savings_brl - om_cost_brl
        discounted_cf = net_cf / ((1.0 + discount_rate) ** year_idx)

        prev_simple = cum_simple
        prev_disc = cum_discounted
        cum_simple += net_cf
        cum_discounted += discounted_cf

        if simple_payback_years is None and cum_simple >= 0 and net_cf > 0:
            fraction = abs(prev_simple) / net_cf
            simple_payback_years = round((year_idx - 1) + fraction, 2)

        if discounted_payback_years is None and cum_discounted >= 0 and discounted_cf > 0:
            fraction = abs(prev_disc) / discounted_cf
            discounted_payback_years = round((year_idx - 1) + fraction, 2)

        irr_series.append(net_cf)
        total_25y_savings += annual_savings_brl
        total_25y_gen_kwh += annual_gen_kwh

        cash_flow_rows.append(
            CashFlowYearRow(
                year_index=year_idx,
                calendar_year=cal_year,
                fio_b_transition_pct=round(fio_b_transition * 100.0, 0),
                generation_kwh=round(annual_gen_kwh, 0),
                tariff_brl_kwh=round(tariff_t, 3),
                annual_savings_brl=round(annual_savings_brl, 2),
                om_cost_brl=round(om_cost_brl, 2),
                net_cash_flow_brl=round(net_cf, 2),
                cumulative_simple_brl=round(cum_simple, 2),
                cumulative_discounted_brl=round(cum_discounted, 2),
            )
        )

    # Indicadores consolidados Ano 1 e 25 anos
    avg_cons_kwh = round(sum(r.consumption_kwh for r in year1_monthly_rows) / 12.0, 1)
    avg_gen_kwh = round(sum(r.generation_kwh for r in year1_monthly_rows) / 12.0, 1)
    annual_gen_y1 = round(sum(r.generation_kwh for r in year1_monthly_rows), 0)
    avg_bill_before = round(sum(r.bill_without_solar_brl for r in year1_monthly_rows) / 12.0, 2)
    avg_bill_after = round(sum(r.bill_with_solar_brl for r in year1_monthly_rows) / 12.0, 2)
    avg_monthly_savings = round(sum(r.monthly_savings_brl for r in year1_monthly_rows) / 12.0, 2)
    annual_savings_y1 = round(sum(r.monthly_savings_brl for r in year1_monthly_rows), 2)
    bill_reduction_pct = round(
        ((avg_bill_before - avg_bill_after) / avg_bill_before) * 100.0 if avg_bill_before > 0 else 0.0,
        1,
    )

    irr_annual_pct = _compute_irr_annual_pct(irr_series)
    npv_brl = round(cum_discounted, 2)

    # Opções de financiamento solar (36x, 48x, 60x, 72x — Tabela Price)
    monthly_rate = cfg.financing_monthly_rate_pct / 100.0
    financing_options: list[FinancingOption] = []
    for months in (36, 48, 60, 72):
        installment = _price_installment(final_price_brl, monthly_rate, months)
        financing_options.append(
            FinancingOption(
                months=months,
                monthly_rate_pct=cfg.financing_monthly_rate_pct,
                installment_brl=installment,
                total_paid_brl=round(installment * months, 2),
                monthly_net_delta_brl=round(avg_monthly_savings - installment, 2),
            )
        )

    # Impacto ambiental 25 anos (Fator SIN MCTI: 0,0817 kg CO2/kWh)
    co2_25y_tons = round((total_25y_gen_kwh * 0.0817) / 1000.0, 1)
    trees_25y = max(1, round(co2_25y_tons * 7.2))

    valid_until = now + timedelta(days=cfg.validity_days)
    proposal_title = (cfg.proposal_title or "").strip()
    # O título automático antigo congelava a potência mesmo depois de trocar o kit.
    if not proposal_title or re.fullmatch(r"Sistema Fotovoltaico Conectado à Rede — \d+,\d{2} kWp", proposal_title):
        proposal_title = "Sistema fotovoltaico conectado à rede"
    commercial_notes = (cfg.commercial_notes or "").strip()
    changed = config_override.model_fields_set if config_override else set()
    if "final_price_brl" in changed or "margin_percent" in changed:
        price_entered = "final_price_brl" in changed and bool(
            cfg.final_price_brl and cfg.final_price_brl == final_price_brl
        )
    else:
        price_entered = saved_cfg.get("price_entered") is True and saved_cfg.get("final_price_brl") == final_price_brl

    return ProposalAnalysisResponse(
        **cfg.model_dump(include=set(ProposalTerms.model_fields)),
        price_entered=price_entered and not bom,
        degradation_pct=degradation_rate * 100,
        maintenance_pct=om_annual_rate * 100,
        maintenance_adjustment_pct=cip_inflation * 100,
        project_id=project.id,
        project_code=project.code,
        proposal_title=proposal_title,
        generated_at_br=now.strftime("%d/%m/%Y"),
        valid_until_br=valid_until.strftime("%d/%m/%Y"),
        detected_location=detected_location,
        detected_state=detected_state,
        hsp_annual_avg=hsp_annual,
        irradiation_detail=source_detail(solar),
        irradiation_source="NASA POWER" if solar["source"] == "nasa" else "Estimativa regional",
        zero_export=zero_export,
        partial_budget=partial,
        system_losses_pct=cfg.system_losses_pct,
        performance_ratio=performance_ratio,
        base_cost_brl=base_cost_brl,
        margin_percent=margin_percent,
        final_price_brl=final_price_brl,
        price_per_wp_brl=price_per_wp_brl,
        cash_discount_percent=cfg.cash_discount_percent,
        cash_price_brl=cash_price_brl,
        validity_days=cfg.validity_days,
        base_year=base_year,
        fio_b_share_pct=round(fio_b_share * 100.0, 0),
        fio_b_year1_transition_pct=0 if zero_export else round(get_fio_b_transition_factor(base_year) * 100.0, 0),
        simultaneity_pct=cfg.simultaneity_pct,
        availability_cost_kwh=availability_kwh,
        cip_monthly_brl=round(cfg.cip_monthly_brl, 2),
        energy_inflation_annual_pct=cfg.energy_inflation_annual_pct,
        discount_rate_annual_pct=round(cfg.discount_rate_annual_pct, 1),
        avg_monthly_consumption_kwh=avg_cons_kwh,
        avg_monthly_generation_kwh=avg_gen_kwh,
        annual_generation_year1_kwh=annual_gen_y1,
        avg_bill_without_solar_brl=avg_bill_before,
        avg_bill_with_solar_brl=avg_bill_after,
        bill_reduction_pct=bill_reduction_pct,
        avg_monthly_savings_brl=avg_monthly_savings,
        annual_savings_year1_brl=annual_savings_y1,
        total_25y_savings_brl=round(total_25y_savings, 2),
        net_profit_25y_brl=None if partial else round(cum_simple, 2),
        simple_payback_years=None if partial else simple_payback_years,
        simple_payback_label="Pendente" if partial else _format_years_months(simple_payback_years),
        discounted_payback_years=None if partial else discounted_payback_years,
        discounted_payback_label="Pendente" if partial else _format_years_months(discounted_payback_years),
        irr_annual_pct=None if partial else irr_annual_pct,
        npv_brl=None if partial else npv_brl,
        co2_avoided_25y_tons=co2_25y_tons,
        trees_equivalent_25y=trees_25y,
        monthly_comparison=year1_monthly_rows,
        cash_flow_25y=[] if partial else cash_flow_rows,
        equipment_scope=_build_equipment_scope(project),
        financing_options=[] if partial else financing_options,
        commercial_notes=commercial_notes,
        branding=branding,
        legal_references=_build_proposal_legal_references(project, cfg.validity_days),
    )

def sync_energy(project, sizing):
    """Prévia e projeto utilizam a mesma simulação da proposta, sem alterar o ORM na prévia."""
    sample = Project(
        id=project.id or "preview", code=project.code or "preview", sizing_details=sizing,
        installation_address=project.installation_address, homologation_config=project.homologation_config or {},
        proposal_config=project.proposal_config or {}, consumption_history=project.consumption_history,
        **{name: sizing[name] if name in sizing else getattr(project, name) for name in (
            "system_power_kwp", "average_consumption_kwh", "module_count", "module_power_wp",
            "inverter_model", "inverter_power_kw", "connection_type", "utility_company", "tariff_brl_kwh",
            "ac_cable_section_mm2", "dc_cable_section_mm2", "breaker_rating_a",
        )},
    )
    analysis = build_commercial_proposal_analysis(sample)
    avg = analysis.avg_monthly_consumption_kwh
    sizing.update(
        hsp_kwh_m2_day=analysis.hsp_annual_avg,
        irradiation_detail=analysis.irradiation_detail,
        irradiation_source=analysis.irradiation_source,
        estimated_monthly_generation_kwh=analysis.avg_monthly_generation_kwh,
        estimated_annual_generation_kwh=analysis.annual_generation_year1_kwh,
        energy_offset_percent=round(min(100, 100 * analysis.avg_monthly_generation_kwh / avg), 1) if avg else 0,
        estimated_monthly_savings_brl=analysis.avg_monthly_savings_brl,
        estimated_annual_savings_brl=analysis.annual_savings_year1_brl,
        estimated_25y_savings_brl=analysis.total_25y_savings_brl,
        co2_avoided_kg_year=round(analysis.annual_generation_year1_kwh * 0.0817, 1),
        estimated_capex_brl=analysis.final_price_brl,
        estimated_payback_years=analysis.simple_payback_years,
    )

def quick_site_preview(payload: QuickSizingRequest, *, db=None, integrador_id=None) -> QuickSizingResponse:
    """Fatura e formulário usam as mesmas premissas do projeto ao informar o endereço."""
    address = payload.installation_address
    result = calculate_quick_sizing(payload, db=db, integrador_id=integrador_id)
    if not address:
        return result
    values = result.model_dump()
    sample = Project(
        installation_address=address,
        consumption_history=[item.model_dump() for item in payload.consumption_history],
    )
    sync_energy(sample, values)
    return QuickSizingResponse.model_validate(values)
