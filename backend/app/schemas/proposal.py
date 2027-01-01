from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field
from app.schemas.contract import ContractTerms

ProposalDesignTemplate = Literal[
    "solar_tech",
    "executive_clean",
    "bold_energy",
    "technical_classic",
]

ProposalDetailMode = Literal["simple", "detailed"]

HEX_COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"


class ProposalBrandingConfig(BaseModel):
    """Identidade visual e formato da Proposta Comercial personalizáveis pelo integrador."""

    proposal_type: ProposalDetailMode = Field(
        default="detailed",
        description="Tipo de proposta: 'simple' (5 páginas) ou 'detailed' (6 páginas com fluxo estimado)",
    )
    design_template: ProposalDesignTemplate = Field(
        default="solar_tech",
        description="Identificador legado, preservado para leitura de perfis salvos. O PDF usa papel claro.",
    )
    primary_color: str = Field(
        default="#11182B",
        pattern=HEX_COLOR_PATTERN,
        description="Cor principal dos títulos e do nome da integradora.",
    )
    accent_color: str = Field(
        default="#F5A114",
        pattern=HEX_COLOR_PATTERN,
        description="Cor de destaque (faixas, badges, barras de geração e bordas)",
    )
    highlight_color: str = Field(
        default="#10B981",
        pattern=HEX_COLOR_PATTERN,
        description="Cor dos destaques gráficos.",
    )
    show_company_logo: bool = Field(
        default=True,
        description="Exibir logotipo da integradora na capa/cabeçalho da proposta",
    )


class CompanyProposalTerms(BaseModel):
    """Apenas condições declaradas pela empresa. A ausência de oferta não implica venda à vista."""

    sales_consultant: str = Field(default="", max_length=90)
    included_services: str = Field(default="", max_length=280)
    exclusions: str = Field(default="", max_length=220)
    price_adjustment: str = Field(default="", max_length=140)
    installation_days: int | None = Field(default=None, ge=1, le=730)
    workmanship_months: int | None = Field(default=None, ge=1, le=600)
    offer_cash: bool = False
    finance_months: Literal[36, 48, 60, 72] | None = None
    card_terms: str = Field(default="", max_length=100)


class ProfileProposalBranding(ProposalBrandingConfig):
    default_terms: CompanyProposalTerms | None = None


class ProposalTerms(CompanyProposalTerms):
    contract: ContractTerms = Field(default_factory=ContractTerms)
    downside_pct: int | None = Field(default=None, ge=1, le=50)


class ProposalConfigInput(ProposalTerms):
    """Parâmetros comerciais, premissas financeiras e personalização visual editáveis pelo integrador."""

    base_cost_brl: float | None = Field(default=None, ge=0, le=50_000_000)
    margin_percent: float = Field(default=28.0, ge=0.0, le=200.0)
    final_price_brl: float | None = Field(default=None, ge=0, le=50_000_000)
    cash_discount_percent: float = Field(default=0.0, ge=0.0, le=30.0)
    validity_days: int = Field(default=15, ge=1, le=90)
    cip_monthly_brl: float = Field(default=28.5, ge=0.0, le=2000.0, description="Iluminação Pública (CIP/COSIP)")
    energy_inflation_annual_pct: float = Field(default=8.0, ge=0.0, le=25.0)
    discount_rate_annual_pct: float = Field(default=10.0, ge=1.0, le=30.0, description="TMA anual para VPL/Payback Descontado")
    simultaneity_pct: float = Field(default=30.0, ge=5.0, le=85.0, description="Autoconsumo instantâneo (%)")
    system_losses_pct: float = Field(default=19.0, ge=12.0, le=35.0, description="Perdas técnicas globais (~18% a 20%)")
    financing_monthly_rate_pct: float = Field(default=1.49, ge=0.2, le=5.0)
    proposal_title: str | None = Field(default=None, max_length=180)
    commercial_notes: str | None = Field(default=None, max_length=1500)

    # Personalização visual e formato (opcional — herda padrão do Perfil Técnico quando omitido)
    proposal_type: ProposalDetailMode | None = Field(default=None)
    design_template: ProposalDesignTemplate | None = Field(default=None)
    primary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    accent_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    highlight_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    show_company_logo: bool | None = Field(default=None)
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)
    draft_mode: bool = False


class MonthlyEnergyComparison(BaseModel):
    month: str
    consumption_kwh: float
    generation_kwh: float
    bill_without_solar_brl: float
    bill_with_solar_brl: float
    monthly_savings_brl: float


class CashFlowYearRow(BaseModel):
    year_index: int
    calendar_year: int
    fio_b_transition_pct: float
    generation_kwh: float
    tariff_brl_kwh: float
    annual_savings_brl: float
    om_cost_brl: float
    net_cash_flow_brl: float
    cumulative_simple_brl: float
    cumulative_discounted_brl: float


class FinancingOption(BaseModel):
    months: int
    monthly_rate_pct: float
    installment_brl: float
    total_paid_brl: float
    monthly_net_delta_brl: float  # economia mensal ano 1 - parcela


class EquipmentScopeItem(BaseModel):
    category: str
    brand: str
    model: str
    quantity: str
    warranty: str


class ProposalAnalysisResponse(ProposalTerms):
    price_entered: bool = False
    export_issues: list[str] = Field(default_factory=list)
    export_warnings: list[str] = Field(default_factory=list)
    degradation_pct: float
    maintenance_pct: float
    maintenance_adjustment_pct: float
    project_id: str
    project_versao: int = 1
    project_code: str
    proposal_title: str
    generated_at_br: str
    valid_until_br: str

    # Localização e Irradiação Solar
    detected_location: str
    detected_state: str
    hsp_annual_avg: float
    irradiation_detail: str | None = None
    irradiation_source: str
    partial_budget: bool
    zero_export: bool
    system_losses_pct: float
    performance_ratio: float

    # Parâmetros Comerciais Efetivos
    base_cost_brl: float
    margin_percent: float
    final_price_brl: float
    price_per_wp_brl: float
    cash_discount_percent: float
    cash_price_brl: float
    validity_days: int

    # Premissas Lei 14.300 & Fatura
    base_year: int
    fio_b_share_pct: float
    fio_b_year1_transition_pct: float
    simultaneity_pct: float
    availability_cost_kwh: int
    cip_monthly_brl: float
    energy_inflation_annual_pct: float
    discount_rate_annual_pct: float

    # Indicadores Executivos e Financeiros
    avg_monthly_consumption_kwh: float
    avg_monthly_generation_kwh: float
    annual_generation_year1_kwh: float
    avg_bill_without_solar_brl: float
    avg_bill_with_solar_brl: float
    bill_reduction_pct: float
    avg_monthly_savings_brl: float
    annual_savings_year1_brl: float
    total_25y_savings_brl: float
    net_profit_25y_brl: float | None

    simple_payback_years: float | None
    simple_payback_label: str
    discounted_payback_years: float | None
    discounted_payback_label: str
    irr_annual_pct: float | None
    npv_brl: float | None
    co2_avoided_25y_tons: float
    trees_equivalent_25y: int

    # Séries e Tabelas
    monthly_comparison: list[MonthlyEnergyComparison]
    cash_flow_25y: list[CashFlowYearRow]
    equipment_scope: list[EquipmentScopeItem]
    financing_options: list[FinancingOption]
    commercial_notes: str

    # Personalização Visual & Fundamentação Legal/Normativa (Brasil)
    branding: ProposalBrandingConfig = Field(default_factory=ProposalBrandingConfig)
    legal_references: list[str] = Field(default_factory=list)
