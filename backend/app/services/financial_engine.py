from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.project import MonthlyFinancialSummary
from app.schemas.proposal import (
    CashFlowYearRow,
    EquipmentScopeItem,
    FinancingOption,
    MonthlyEnergyComparison,
    ProposalAnalysisResponse,
    ProposalBrandingConfig,
    ProposalConfigInput,
)
from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.solar_engine import AVAILABILITY_COST_KWH

# Irradiação solar média diária (HSP — kWh/m²·dia) por UF brasileira (Atlas Brasileiro de Energia Solar / CRESESB)
STATE_SOLAR_DATA: dict[str, dict[str, Any]] = {
    "AC": {"name": "Acre", "hsp": 4.78, "region": "N"},
    "AL": {"name": "Alagoas", "hsp": 5.56, "region": "NE"},
    "AP": {"name": "Amapá", "hsp": 4.98, "region": "N"},
    "AM": {"name": "Amazonas", "hsp": 4.68, "region": "N"},
    "BA": {"name": "Bahia", "hsp": 5.72, "region": "NE"},
    "CE": {"name": "Ceará", "hsp": 5.76, "region": "NE"},
    "DF": {"name": "Distrito Federal", "hsp": 5.42, "region": "CO"},
    "ES": {"name": "Espírito Santo", "hsp": 5.18, "region": "SE"},
    "GO": {"name": "Goiás", "hsp": 5.46, "region": "CO"},
    "MA": {"name": "Maranhão", "hsp": 5.48, "region": "NE"},
    "MT": {"name": "Mato Grosso", "hsp": 5.38, "region": "CO"},
    "MS": {"name": "Mato Grosso do Sul", "hsp": 5.32, "region": "CO"},
    "MG": {"name": "Minas Gerais", "hsp": 5.36, "region": "SE"},
    "PA": {"name": "Pará", "hsp": 4.96, "region": "N"},
    "PB": {"name": "Paraíba", "hsp": 5.78, "region": "NE"},
    "PR": {"name": "Paraná", "hsp": 4.72, "region": "S"},
    "PE": {"name": "Pernambuco", "hsp": 5.68, "region": "NE"},
    "PI": {"name": "Piauí", "hsp": 5.82, "region": "NE"},
    "RJ": {"name": "Rio de Janeiro", "hsp": 4.92, "region": "SE"},
    "RN": {"name": "Rio Grande do Norte", "hsp": 5.84, "region": "NE"},
    "RS": {"name": "Rio Grande do Sul", "hsp": 4.62, "region": "S"},
    "RO": {"name": "Rondônia", "hsp": 4.92, "region": "N"},
    "RR": {"name": "Roraima", "hsp": 5.16, "region": "N"},
    "SC": {"name": "Santa Catarina", "hsp": 4.55, "region": "S"},
    "SP": {"name": "São Paulo", "hsp": 4.96, "region": "SE"},
    "SE": {"name": "Sergipe", "hsp": 5.58, "region": "NE"},
    "TO": {"name": "Tocantins", "hsp": 5.44, "region": "N"},
}

# Refinamento de HSP por cidades de destaque no mercado solar brasileiro
CITY_SOLAR_OVERRIDES: dict[str, tuple[str, str, float]] = {
    "campinas": ("Campinas", "SP", 5.04),
    "sao paulo": ("São Paulo", "SP", 4.62),
    "ribeirao preto": ("Ribeirão Preto", "SP", 5.32),
    "sorocaba": ("Sorocaba", "SP", 4.95),
    "sao jose dos campos": ("São José dos Campos", "SP", 4.86),
    "santos": ("Santos", "SP", 4.58),
    "bauru": ("Bauru", "SP", 5.18),
    "belo horizonte": ("Belo Horizonte", "MG", 5.34),
    "uberlandia": ("Uberlândia", "MG", 5.46),
    "montes claros": ("Montes Claros", "MG", 5.68),
    "juiz de fora": ("Juiz de Fora", "MG", 4.98),
    "rio de janeiro": ("Rio de Janeiro", "RJ", 4.94),
    "niteroi": ("Niterói", "RJ", 4.92),
    "curitiba": ("Curitiba", "PR", 4.46),
    "londrina": ("Londrina", "PR", 5.02),
    "maringa": ("Maringá", "PR", 5.08),
    "florianopolis": ("Florianópolis", "SC", 4.58),
    "joinville": ("Joinville", "SC", 4.38),
    "porto alegre": ("Porto Alegre", "RS", 4.66),
    "salvador": ("Salvador", "BA", 5.54),
    "recife": ("Recife", "PE", 5.56),
    "fortaleza": ("Fortaleza", "CE", 5.74),
    "natal": ("Natal", "RN", 5.82),
    "goiania": ("Goiânia", "GO", 5.48),
    "brasilia": ("Brasília", "DF", 5.44),
    "cuiaba": ("Cuiabá", "MT", 5.36),
    "campo grande": ("Campo Grande", "MS", 5.34),
    "vitoria": ("Vitória", "ES", 5.16),
    "belem": ("Belém", "PA", 4.92),
    "manaus": ("Manaus", "AM", 4.66),
}

UTILITY_FALLBACK_STATE: dict[str, str] = {
    "CPFL": "SP",
    "Enel": "SP",
    "Cemig": "MG",
    "Energisa": "MT",
    "Neoenergia": "BA",
    "Copel": "PR",
    "Celesc": "SC",
    "Equatorial": "GO",
}

# Participação aproximada da componente TUSD Fio B na tarifa total (B1) por concessionária
UTILITY_FIO_B_SHARE: dict[str, float] = {
    "CPFL": 0.28,
    "Enel": 0.29,
    "Cemig": 0.31,
    "Energisa": 0.32,
    "Neoenergia": 0.30,
    "Copel": 0.27,
    "Celesc": 0.26,
    "Equatorial": 0.33,
}

# Fatores sazonais mensais (JAN..DEZ) normalizados com média 1.00 por região climática
REGIONAL_SEASONALITY: dict[str, list[float]] = {
    "S":  [1.22, 1.16, 1.06, 0.90, 0.76, 0.69, 0.73, 0.87, 0.98, 1.12, 1.24, 1.27],
    "SE": [1.10, 1.12, 1.04, 0.96, 0.87, 0.82, 0.86, 0.96, 1.02, 1.07, 1.08, 1.10],
    "CO": [0.98, 1.00, 0.98, 0.98, 0.95, 0.94, 0.98, 1.08, 1.10, 1.06, 0.99, 0.96],
    "NE": [1.04, 1.02, 0.97, 0.91, 0.87, 0.85, 0.89, 1.01, 1.10, 1.13, 1.12, 1.09],
    "N":  [0.92, 0.90, 0.91, 0.93, 0.97, 1.02, 1.07, 1.12, 1.11, 1.08, 1.02, 0.95],
}

MONTH_INDEX_MAP: dict[str, int] = {
    "JAN": 0, "FEV": 1, "MAR": 2, "ABR": 3, "MAI": 4, "JUN": 5,
    "JUL": 6, "AGO": 7, "SET": 8, "OUT": 9, "NOV": 10, "DEZ": 11,
}
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# Transição gradual da cobrança do Fio B — Art. 27 da Lei 14.300/2022 (GD II)
LEI_14300_FIO_B_TRANSITION: dict[int, float] = {
    2023: 0.15,
    2024: 0.30,
    2025: 0.45,
    2026: 0.60,
    2027: 0.75,
    2028: 0.90,
}


def _normalize_ascii(text: str) -> str:
    replacements = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ",
        "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC",
    )
    return text.translate(replacements).lower()


def detect_solar_location(address: str, utility_company: str) -> tuple[str, str, float, str]:
    """Identifica cidade, UF, HSP médio (kWh/m²·dia) e região climática a partir do endereço."""
    norm = _normalize_ascii(address or "")

    for city_key, (city_name, uf, hsp) in CITY_SOLAR_OVERRIDES.items():
        if re.search(rf"\b{re.escape(city_key)}\b", norm):
            region = str(STATE_SOLAR_DATA[uf]["region"])
            return f"{city_name} - {uf}", uf, hsp, region

    # Busca UF explícita no endereço (ex: "- SP", "/MG", ", PR")
    uf_match = re.search(
        r"(?:[-/,]\s*|\b)(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)\b",
        (address or "").upper(),
    )
    if uf_match:
        uf = uf_match.group(1)
        state = STATE_SOLAR_DATA[uf]
        # Tenta extrair nome da cidade antes da UF
        city_match = re.search(rf"([A-Za-zÀ-ú\s]{{3,35}})\s*[-/,]\s*{uf}\b", address or "")
        city_label = city_match.group(1).strip(" ,-/") if city_match else str(state["name"])
        return f"{city_label} - {uf}", uf, float(state["hsp"]), str(state["region"])

    rule = get_concessionaria_rule(utility_company)
    fallback_uf = UTILITY_FALLBACK_STATE.get(utility_company) or (rule.states[0] if rule.states else "SP")
    state = STATE_SOLAR_DATA[fallback_uf]
    return f"{state['name']} - {fallback_uf} (Ref. {utility_company})", fallback_uf, float(state["hsp"]), str(state["region"])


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
        return "> 25 anos"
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
    module_model = str(sizing.get("module_model") or f"Módulo Monocristalino N-Type {project.module_power_wp}Wp")
    module_brand = str(sizing.get("module_brand") or (module_model.split(" ")[0] if module_model else "Tier 1"))
    inverter_brand = str(sizing.get("inverter_brand") or project.inverter_model.split(" ")[0] or "Inversor On-Grid")
    inv_qty = int(sizing.get("inverter_quantity") or 1)
    inv_type = str(sizing.get("inverter_type") or "string")
    inv_category = (
        "Microinversor MLPE"
        if inv_type == "micro"
        else ("Inversor Híbrido" if inv_type == "hybrid" else "Inversor On-Grid")
    )
    structure_type = str(sizing.get("structure_type") or "Telhado Cerâmico")
    breaker_spec = str(sizing.get("breaker_specification") or f"Disjuntor DIN {project.breaker_rating_a}A Curva C")
    ac_cable_spec = str(sizing.get("ac_cable_specification") or f"Cabo Cobre {project.ac_cable_section_mm2:g} mm²")
    dc_cable_spec = str(sizing.get("dc_cable_specification") or f"Cabo Solar {project.dc_cable_section_mm2:g} mm² 1,8 kV")
    dps_spec = str(sizing.get("dps_specification") or "DPS Classe II CA/CC")

    return [
        EquipmentScopeItem(
            category="Módulos Fotovoltaicos",
            brand=module_brand,
            model=module_model,
            quantity=f"{project.module_count} un.",
            warranty="12 anos produto / 25–30 anos geração linear",
        ),
        EquipmentScopeItem(
            category=inv_category,
            brand=inverter_brand,
            model=project.inverter_model,
            quantity=f"{inv_qty} un.",
            warranty="12–15 anos (Micro)" if inv_type == "micro" else "10 anos contra defeitos de fabricação",
        ),
        EquipmentScopeItem(
            category="Estrutura de Fixação",
            brand=structure_type,
            model=f"Estrutura em alumínio anodizado 6005-T5 p/ {structure_type} com grampos e vedação EPDM",
            quantity=f"Kit p/ {project.module_count} mód.",
            warranty="12 anos contra corrosão estrutural",
        ),
        EquipmentScopeItem(
            category="Proteções & Cabeamento",
            brand="NBR 5410 / NBR 16690",
            model=f"{breaker_spec}; {dps_spec}; {ac_cable_spec}; {dc_cable_spec}",
            quantity="1 kit completo",
            warranty="5 anos componentes elétricos",
        ),
        EquipmentScopeItem(
            category="Engenharia & Homologação",
            brand="Chave na Mão",
            model=f"Projeto elétrico, ART/TRT, homologação na {project.utility_company}, instalação e comissionamento",
            quantity="1 serviço",
            warranty="1 ano garantia de instalação",
        ),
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
    return [
        f"CDC — Lei Federal nº 8.078/1990 (Arts. 6º III, 30, 31, 40, 50 e 52): transparência de preços, condições de pagamento, validade ({validity_days} dias) e garantias legais/contratuais.",
        "Marco Legal GD — Lei Federal nº 14.300/2022 (Arts. 16, 17 e 27): Sistema de Compensação de Energia Elétrica (SCEE — GD II), escalonamento da TUSD Fio B e custo de disponibilidade.",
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
) -> ProposalAnalysisResponse:
    """
    Motor Financeiro Solar Determinístico (Brasil — Lei 14.300/2022, REN 1000, CIP,
    inflação energética, Payback Simples/Descontado, TIR, VPL e Fluxo de Caixa 25 anos).
    """
    saved_cfg = project.proposal_config or {}
    merged_dict = {**saved_cfg}
    if config_override is not None:
        override_data = config_override.model_dump(exclude_unset=True)
        merged_dict.update(override_data)

    bom = (project.sizing_details or {}).get("bom")
    if bom:
        merged_dict.update(system_losses_pct=100-bom["values"]["pr"], simultaneity_pct=bom["values"]["simultaneity"])
    cfg = ProposalConfigInput(**merged_dict)
    branding = _resolve_proposal_branding(project=project, profile=profile, config_override=config_override)

    # Localização solar e sazonalidade mensal
    detected_location, detected_state, hsp_annual, region = detect_solar_location(
        project.installation_address, project.utility_company
    )
    seasonality = REGIONAL_SEASONALITY[region]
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

    # Normaliza histórico de 12 meses de consumo
    raw_history = project.consumption_history or []
    month_slots: list[tuple[str, int, float]] = []
    if len(raw_history) >= 12:
        for idx, item in enumerate(raw_history[:12]):
            label = str(item.get("month", f"M{idx + 1}"))
            prefix = label.split("/")[0].upper()[:3]
            m_idx = MONTH_INDEX_MAP.get(prefix, idx % 12)
            kwh = max(float(item.get("kwh", 0.0)), 0.0)
            month_slots.append((label, m_idx, kwh))
    else:
        avg_fallback = max(project.average_consumption_kwh, 350.0)
        labels = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
        for m_idx, lbl in enumerate(labels):
            month_slots.append((lbl, m_idx, avg_fallback))

    # Premissas tarifárias e Lei 14.300
    availability_kwh = AVAILABILITY_COST_KWH.get(project.connection_type, 50)
    rule_fin = get_concessionaria_rule(project.utility_company)
    fio_b_share = UTILITY_FIO_B_SHARE.get(project.utility_company, rule_fin.fio_b_share)
    simultaneity = cfg.simultaneity_pct / 100.0
    energy_inflation = cfg.energy_inflation_annual_pct / 100.0
    cip_inflation = 0.045
    discount_rate = cfg.discount_rate_annual_pct / 100.0
    degradation_rate = 0.0055
    om_annual_rate = 0.004  # 0,4% ao ano de manutenção preventiva/limpeza

    now = datetime.now(timezone.utc)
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
        fio_b_transition = get_fio_b_transition_factor(cal_year)
        degradation_factor = (1.0 - degradation_rate) ** (year_idx - 1)
        tariff_t = project.tariff_brl_kwh * ((1.0 + energy_inflation) ** (year_idx - 1))
        cip_t = cfg.cip_monthly_brl * ((1.0 + cip_inflation) ** (year_idx - 1))

        annual_gen_kwh = 0.0
        annual_savings_brl = 0.0

        for label, m_idx, cons_kwh in month_slots:
            gen_kwh = (
                project.system_power_kwp
                * hsp_annual
                * seasonality[m_idx]
                * DAYS_IN_MONTH[m_idx]
                * performance_ratio
                * (bom["values"]["yield_factor"] if bom else 1)
                * degradation_factor
            )
            annual_gen_kwh += gen_kwh

            # Fatura sem energia solar
            bill_without = max(cons_kwh, availability_kwh) * tariff_t + cip_t

            # Regras Lei 14.300 (GD II): autoconsumo instantâneo isento de Fio B + injeção com Fio B escalonado
            instant_self_cons = min(cons_kwh, gen_kwh * simultaneity)
            injected_kwh = max(gen_kwh - instant_self_cons, 0.0)
            grid_consumption_kwh = max(cons_kwh - instant_self_cons, 0.0)

            available_credits = injected_kwh + credit_bank_kwh
            compensated_kwh = min(grid_consumption_kwh, available_credits)
            credit_bank_kwh = max(available_credits - compensated_kwh, 0.0)
            # Limite prudente de acúmulo no banco de créditos (12 meses de consumo)
            credit_bank_kwh = min(credit_bank_kwh, max(project.average_consumption_kwh * 6.0, 1000.0))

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
    simple_payback_final = simple_payback_years if simple_payback_years is not None else 25.0

    # Opções de financiamento solar (36x, 48x, 60x, 72x — Tabela Price)
    monthly_rate = cfg.financing_monthly_rate_pct / 100.0
    financing_options: list[FinancingOption] = []
    for months in (36, 48, 60, 72):
        installment = _price_installment(final_price_brl, monthly_rate, months)
        financing_options.append(
            FinancingOption(
                months=months,
                monthly_rate_pct=round(cfg.financing_monthly_rate_pct, 2),
                installment_brl=installment,
                total_paid_brl=round(installment * months, 2),
                monthly_net_delta_brl=round(avg_monthly_savings - installment, 2),
            )
        )

    # Impacto ambiental 25 anos (Fator SIN MCTI: 0,0817 kg CO2/kWh)
    co2_25y_tons = round((total_25y_gen_kwh * 0.0817) / 1000.0, 1)
    trees_25y = max(1, round(co2_25y_tons * 7.2))

    valid_until = now + timedelta(days=cfg.validity_days)
    kwp_br = f"{project.system_power_kwp:.2f}".replace(".", ",")
    proposal_title = (
        cfg.proposal_title.strip()
        if cfg.proposal_title and cfg.proposal_title.strip()
        else f"Sistema Fotovoltaico Conectado à Rede — {kwp_br} kWp"
    )
    commercial_notes = (
        cfg.commercial_notes.strip()
        if cfg.commercial_notes and cfg.commercial_notes.strip()
        else (
            "Proposta chave na mão incluindo fornecimento completo dos equipamentos, projeto elétrico "
            f"assinado por profissional habilitado, ART/TRT, homologação junto à {project.utility_company}, "
            "instalação e comissionamento. Valores sujeitos à vistoria técnica do telhado e do padrão de entrada."
        )
    )

    return ProposalAnalysisResponse(
        project_id=project.id,
        project_code=project.code,
        proposal_title=proposal_title,
        generated_at_br=now.strftime("%d/%m/%Y"),
        valid_until_br=valid_until.strftime("%d/%m/%Y"),
        detected_location=detected_location,
        detected_state=detected_state,
        hsp_annual_avg=hsp_annual,
        system_losses_pct=round(cfg.system_losses_pct, 1),
        performance_ratio=performance_ratio,
        base_cost_brl=base_cost_brl,
        margin_percent=margin_percent,
        final_price_brl=final_price_brl,
        price_per_wp_brl=price_per_wp_brl,
        cash_discount_percent=round(cfg.cash_discount_percent, 1),
        cash_price_brl=cash_price_brl,
        validity_days=cfg.validity_days,
        base_year=base_year,
        fio_b_share_pct=round(fio_b_share * 100.0, 0),
        fio_b_year1_transition_pct=round(get_fio_b_transition_factor(base_year) * 100.0, 0),
        simultaneity_pct=round(cfg.simultaneity_pct, 0),
        availability_cost_kwh=availability_kwh,
        cip_monthly_brl=round(cfg.cip_monthly_brl, 2),
        energy_inflation_annual_pct=round(cfg.energy_inflation_annual_pct, 1),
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
        net_profit_25y_brl=round(cum_simple, 2),
        simple_payback_years=simple_payback_final,
        simple_payback_label=_format_years_months(simple_payback_years),
        discounted_payback_years=discounted_payback_years,
        discounted_payback_label=_format_years_months(discounted_payback_years),
        irr_annual_pct=irr_annual_pct,
        npv_brl=npv_brl,
        co2_avoided_25y_tons=co2_25y_tons,
        trees_equivalent_25y=trees_25y,
        monthly_comparison=year1_monthly_rows,
        cash_flow_25y=cash_flow_rows,
        equipment_scope=_build_equipment_scope(project),
        financing_options=financing_options,
        commercial_notes=commercial_notes,
        branding=branding,
        legal_references=_build_proposal_legal_references(project, cfg.validity_days),
    )
