from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

UtilityCompany = Literal[
    "CPFL",
    "Enel",
    "Cemig",
    "Energisa",
    "Neoenergia",
    "Copel",
    "Celesc",
    "Equatorial",
]

ConnectionType = Literal["Monofásico", "Bifásico", "Trifásico"]


class MonthlyConsumptionItem(BaseModel):
    month: str = Field(..., min_length=2, max_length=20, description="Mês/Ano ex: JAN/26")
    kwh: float = Field(..., ge=0, le=500000, description="Consumo mensal em kWh")


class QuickSizingRequest(BaseModel):
    utility_company: UtilityCompany = "CPFL"
    connection_type: ConnectionType = "Bifásico"
    tariff_brl_kwh: float = Field(default=0.92, gt=0.1, le=5.0)
    consumption_history: list[MonthlyConsumptionItem] = Field(default_factory=list)
    average_consumption_kwh: float | None = Field(default=None, ge=0, le=500000)
    module_power_wp: int = Field(default=555, ge=330, le=750)
    performance_ratio: float = Field(default=0.78, ge=0.65, le=0.88)
    cable_distance_m: float = Field(default=15.0, ge=3.0, le=150.0)


class QuickSizingResponse(BaseModel):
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
    module_count: int
    estimated_roof_area_m2: float
    estimated_monthly_generation_kwh: float
    estimated_annual_generation_kwh: float
    energy_offset_percent: float

    # Inversor e Arranjo CC
    inverter_model: str
    inverter_brand: str
    inverter_power_kw: float
    inverter_phase: str
    inverter_mppt_count: int
    fdi_percent: float
    string_configuration: str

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

    # Indicadores Financeiros (Lei 14.300)
    tariff_brl_kwh: float
    estimated_monthly_savings_brl: float
    estimated_annual_savings_brl: float
    estimated_25y_savings_brl: float
    estimated_capex_brl: float
    estimated_payback_years: float
    co2_avoided_kg_year: float

    # Alertas de engenharia / conformidade
    engineering_notes: list[str] = Field(default_factory=list)
