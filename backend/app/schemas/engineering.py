"""Schemas versionados do EngineeringResult único (fonte única técnica entre sizing, memorial, XLSM, CAD, ART e proposta)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ENGINEERING_SCHEMA_VERSION = "engineering_result_v1"
ENGINEERING_RULES_VERSION = "eng-bt-v1.1"

SeverityKind = Literal["hard_blocker", "pronto_blocker", "warning", "info"]


class EngineeringFinding(BaseModel):
    code: str
    title: str
    detail: str
    norm_ref: str
    severity: SeverityKind
    source_rule: str = ""
    uncertainty: str | None = None


class EngineeringStringItem(BaseModel):
    string_index: int
    mppt_index: int
    modules_in_series: int
    parallel_in_mppt: int = 1
    vmpp_stc_v: float
    vmpp_hot_v: float
    voc_stc_v: float
    voc_cold_v: float
    imp_a: float
    isc_a: float
    dc_cable_section_mm2: float
    dc_cable_spec: str
    fuse_spec: str


class EngineeringEquipment(BaseModel):
    module_model: str
    module_power_wp: int
    module_count: int
    module_voc_v: float
    module_vmpp_v: float
    module_isc_a: float
    module_imp_a: float
    module_beta_voc: float
    module_beta_vmp: float
    module_beta_vmp_is_default: bool = False
    module_doc_id: str | None = None
    module_inmetro_registry: str = ""
    module_inmetro_status: str = ""
    module_has_datasheet: bool = False
    module_has_inmetro: bool = False
    module_doc_model: str = ""
    module_max_fuse_a: float | None = None
    inverter_model: str
    inverter_power_kw: float
    inverter_quantity: int = 1
    inverter_type: str = "string"
    inverter_phase: str = ""
    inverter_mppt_count: int = 1
    inverter_strings_per_mppt: int | None = None
    inverter_max_dc_v: int = 600
    inverter_mppt_min_v: float | None = None
    inverter_mppt_max_v: float | None = None
    inverter_max_input_current_a: float | None = None
    inverter_max_isc_a: float | None = None
    inverter_doc_id: str | None = None
    inverter_inmetro_registry: str = ""
    inverter_inmetro_status: str = ""
    inverter_has_datasheet: bool = False
    inverter_has_inmetro: bool = False
    inverter_doc_model: str = ""


class EngineeringDcCircuit(BaseModel):
    max_series_modules: int
    min_series_modules: int
    voc_max_corrected_v: float
    voc_within_limit: bool = True
    vmpp_min_hot_v: float
    vmpp_max_cold_v: float
    dc_voltage_limit_v: int
    dc_design_current_a: float
    dc_cable_section_mm2: float
    dc_cable_distance_m: float
    dc_voltage_drop_v: float
    dc_voltage_drop_percent: float
    dc_ampacity_corrected_a: float | None = None
    dc_formula_text: str = ""
    dc_spd_spec: str = ""
    dc_spd_ucpv_v: float | None = None
    dc_spd_in_ka: float | None = None
    dc_spd_imax_ka: float | None = None
    dc_breaker_a: float | None = None
    gpv_fuse_required: bool = False
    gpv_fuse_min_a: float | None = None


class EngineeringAcCircuit(BaseModel):
    nominal_voltage_v: int
    entrance_voltage_v: int
    entrance_breaker_a: int | None = None
    entrance_breaker_is_declared: bool = False
    available_power_kw: float | None = None
    power_within_limit: bool = True
    recommended_min_breaker_a: int = 0
    nominal_ac_current_a: float
    design_ac_current_a: float
    ac_breaker_rating_a: int
    ac_breaker_spec: str
    ac_cable_section_mm2: float
    ac_cable_distance_m: float
    ac_ampacity_base_a: float = 0.0
    ac_correction_factor: float = 0.80
    ac_ampacity_corrected_a: float
    ac_voltage_drop_v: float
    ac_voltage_drop_percent: float
    ac_formula_text: str = ""
    ac_spd_spec: str = ""
    ac_spd_uc_v: float | None = None
    ac_spd_in_ka: float | None = None
    ac_spd_imax_ka: float | None = None
    short_circuit_icu_ka: float | None = None
    presumed_fault_ka: float | None = None
    power_factor: float = 0.99


class EngineeringCommercialSummary(BaseModel):
    estimated_monthly_generation_kwh: float
    estimated_annual_generation_kwh: float
    estimated_monthly_savings_brl: float
    estimated_annual_savings_brl: float
    contract_value_brl: float | None = None
    contract_value_source: Literal["bom", "proposta", "art_manual", "estimado_sizing", "ausente"] = "ausente"


class EngineeringResult(BaseModel):
    """Snapshot versionado e auditável de engenharia consumido por memorial, XLSM, CAD, ART e proposta."""

    schema_version: str = ENGINEERING_SCHEMA_VERSION
    rules_version: str = ENGINEERING_RULES_VERSION
    input_fingerprint: str
    computed_at: str
    utility_company: str
    norm_ref: str
    frozen_inputs: dict[str, Any] = Field(default_factory=dict)
    premises: dict[str, Any] = Field(default_factory=dict)
    equipment: EngineeringEquipment
    strings: list[EngineeringStringItem] = Field(default_factory=list)
    dc_circuit: EngineeringDcCircuit
    ac_circuit: EngineeringAcCircuit
    commercial: EngineeringCommercialSummary
    system_power_kwp: float
    inverter_power_kw: float
    grounding_specification: str = ""
    grounding_measured_ohm: float | None = None
    alerts: list[EngineeringFinding] = Field(default_factory=list)
    blockers: list[EngineeringFinding] = Field(default_factory=list)
    pronto_blockers: list[EngineeringFinding] = Field(default_factory=list)
    value_origins: dict[str, str] = Field(default_factory=dict)
