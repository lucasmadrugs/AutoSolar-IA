from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

UtilityCompany = Annotated[str, Field(min_length=2, max_length=120)]

ConnectionType = Literal["Monofásico", "Bifásico", "Trifásico"]


class MonthlyConsumptionItem(BaseModel):
    month: str = Field(..., min_length=2, max_length=20, description="Mês/Ano ex: JAN/26")
    kwh: float = Field(..., ge=0, le=500000, description="Consumo mensal em kWh")
    origin: Literal["lido", "estimado", "ausente"] = "lido"


class QuickSizingRequest(BaseModel):
    installation_address: str = Field(default="", max_length=500)
    utility_company: UtilityCompany | Literal[""] = ""  # Simulação sem distribuidora não escolhe um módulo.
    connection_type: ConnectionType = "Bifásico"
    tariff_brl_kwh: float = Field(default=0.92, gt=0.1, le=5.0)
    consumption_history: list[MonthlyConsumptionItem] = Field(default_factory=list)
    average_consumption_kwh: float | None = Field(default=None, ge=0, le=500000)
    module_power_wp: int = Field(default=555, ge=330, le=750)
    performance_ratio: float = Field(default=0.78, ge=0.65, le=0.88)
    cable_distance_m: float = Field(default=15.0, ge=2.0, le=150.0)
    # Campos do Dimensionamento Completo (seleção explícita de equipamentos da biblioteca)
    module_doc_id: str | None = Field(default=None, max_length=36)
    inverter_doc_id: str | None = Field(default=None, max_length=36)
    module_count_override: int | None = Field(default=None, ge=1, le=2000)
    inverter_quantity: int | None = Field(default=None, ge=1, le=200)
    dc_cable_distance_m: float = Field(default=12.0, ge=2.0, le=150.0)
    min_ambient_temp_c: float = Field(default=5.0, ge=-10.0, le=25.0)
    structure_type: str = Field(default="Telhado Cerâmico", max_length=80)


class QuickSizingResponse(BaseModel):
    irradiation_detail: str | None = None
    irradiation_source: str = "Referência da concessionária"
    # Parâmetros de base
    utility_company: str
    connection_type: str
    nominal_voltage_v: int
    hsp_kwh_m2_day: float
    performance_ratio: float
    availability_cost_kwh: int
    average_consumption_kwh: float
    compensable_consumption_kwh: float

    # Dimensionamento FV
    system_power_kwp: float
    module_power_wp: int
    module_model: str
    module_brand: str = ""
    module_technology: str = ""
    module_count: int
    estimated_roof_area_m2: float
    estimated_monthly_generation_kwh: float
    estimated_annual_generation_kwh: float
    energy_offset_percent: float

    # Dados elétricos reais do módulo selecionado (Datasheet)
    selected_module_doc_id: str | None = None
    module_voc_v: float = 50.1
    module_vmpp_v: float = 42.1
    module_isc_a: float = 13.98
    module_imp_a: float = 13.19
    module_beta_voc: float = -0.25
    module_efficiency_pct: float = 21.5
    module_inmetro_registry: str = ""
    module_datasheet_url: str | None = None
    module_inmetro_url: str | None = None

    # Inversor e Arranjo CC
    selected_inverter_doc_id: str | None = None
    inverter_model: str
    inverter_brand: str
    inverter_type: str = "string"  # "string" | "micro" | "hybrid"
    inverter_quantity: int = 1
    inverter_unit_power_kw: float = 0.0
    inverter_power_kw: float
    inverter_phase: str
    inverter_mppt_count: int
    inverter_max_dc_v: int = 600
    inverter_mppt_range_v: str = "80–550 V"
    inverter_max_input_current_a: float = 16.0
    inverter_inmetro_registry: str = ""
    inverter_datasheet_url: str | None = None
    inverter_inmetro_url: str | None = None
    fdi_percent: float
    fdi_status: Literal["ok", "warning", "error"] = "ok"
    string_configuration: str

    # Verificações técnicas NBR 16690 / NBR 5410
    voc_max_corrected_v: float = 0.0
    dc_voltage_limit_v: int
    voc_within_limit: bool = True
    mppt_current_compatible: bool = True
    phase_compatible: bool = True
    dc_voltage_drop_percent: float = 0.8
    dc_cable_distance_m: float = 12.0
    ac_cable_distance_m: float = 15.0
    min_ambient_temp_c: float = 5.0
    structure_type: str = "Telhado Cerâmico"

    # Proteção e Cabeamento (NBR 5410 / NBR 16690)
    nominal_ac_current_a: float
    design_ac_current_a: float
    breaker_rating_a: int
    breaker_poles: str
    breaker_specification: str
    ac_cable_section_mm2: float
    ac_cable_specification: str
    voltage_drop_percent: float
    dc_cable_section_mm2: float
    dc_cable_specification: str
    dps_specification: str
    dps_ac_voltage: str = ""
    dps_dc_voltage: str = ""

    # Indicadores Financeiros (Lei 14.300)
    tariff_brl_kwh: float
    estimated_monthly_savings_brl: float
    estimated_annual_savings_brl: float
    estimated_25y_savings_brl: float
    estimated_capex_brl: float
    estimated_payback_years: float | None
    co2_avoided_kg_year: float

    # Alertas de engenharia / conformidade
    engineering_notes: list[str] = Field(default_factory=list)
