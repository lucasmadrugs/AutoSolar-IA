from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer
from app.services.utility_modules.energisa_anexos.inputs import OfficialForms
from app.services.utility_modules.energisa_anexos.survey import Survey

ENERGISA_ONLY_ENTRY_FIELDS = (
    "ac_spd_side",
    "mono_fv_single_pole",
    "entrance_environment",
    "generation_installed",
)
ENERGISA_ONLY_CONFIG_KEYS = (
    "official_forms",
    "official_forms_draft",
    "site_survey",
    "include_trifilar",
    *ENERGISA_ONLY_ENTRY_FIELDS,
)


class CreditAllocationItem(BaseModel):
    document: str = Field(default="", max_length=20)
    uc_number: str = Field(..., min_length=2, max_length=40)
    holder_name: str = Field(..., min_length=2, max_length=160)
    address: str = Field(default="", max_length=260)
    percentage: float = Field(..., gt=0.0, le=100.0)


class EntryData(BaseModel):
    inverter_phases: Literal["L1", "L2", "L3", "L1-L2", "L1-L3", "L2-L3", "L1-L2-L3"] | None = None
    ac_spd_side: Literal["rede", "inversor"] | None = None
    include_trifilar: bool = False
    site_survey: Survey | None = None
    existing_generation: bool = False
    zero_grid: bool = False
    bess: bool = False
    power_reduction: bool = False
    emuc: bool = False
    multiple_units: bool = False
    coupling_transformer: bool = False
    indirect_metering: bool = False
    scrpi: bool = False
    off_grid: bool = False
    grid_voltage: Literal["127/220", "220/380", "127/254", "120/240", "115/230", "220/440"] | None = None
    mono_fv_single_pole: bool = False
    entrance_environment: Literal["urbano_sem_pda", "urbano_com_pda", "rural"] | None = None
    generation_installed: bool | None = None


class HomologationConfigInput(EntryData):
    official_forms_draft: OfficialForms | None = None
    official_forms: OfficialForms | None = None
    uc_number: str = Field(default="", max_length=40)
    consumer_class: str = Field(default="", max_length=80)
    subgroup: str = Field(default="", max_length=60)
    entrance_breaker_a: int | None = Field(default=None, ge=10, le=400)
    dc_cable_distance_m: float = Field(default=12.0, ge=0.05, le=10000.0)
    ac_cable_distance_m: float = Field(default=15.0, ge=0.1, le=20000.0)
    min_ambient_temp_c: float = Field(default=5.0, ge=-10.0, le=25.0)
    remote_self_consumption: bool = False
    credit_allocations: list[CreditAllocationItem] = Field(default_factory=list)
    entrance_photo_url: str | None = Field(default=None, max_length=500)
    breaker_photo_url: str | None = Field(default=None, max_length=500)
    module_doc_id: str | None = Field(default=None, max_length=36)
    inverter_doc_id: str | None = Field(default=None, max_length=36)
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)
    draft_mode: bool = False


class EquipmentDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    integrador_id: str | None = None
    category: Literal["module", "inverter"]
    brand: str
    model_name: str
    power_label: str
    inmetro_registry: str
    datasheet_filename: str | None
    datasheet_url: str | None
    inmetro_filename: str | None
    inmetro_url: str | None
    specs_json: dict = Field(default_factory=dict)
    suppliers_json: list[str] = Field(default_factory=list)
    is_popular: bool = False
    popularity_rank: int = 999
    datasheet_source_type: str = "reference"
    official_source_url: str | None = None
    created_at: datetime


class SupplierInfoResponse(BaseModel):
    id: str
    name: str
    segment: str
    top_brands: list[str] = Field(default_factory=list)
    website: str


class EquipmentSyncResponse(BaseModel):
    total_synced: int
    total_modules: int
    total_inverters: int
    official_datasheets_count: int
    newly_added: int
    updated: int
    suppliers_count: int
    suppliers: list[SupplierInfoResponse] = Field(default_factory=list)


class ComplianceCheckItem(BaseModel):
    code: str
    title: str
    status: Literal["ok", "warning", "error"]
    bucket: Literal["bloqueia_exportacao", "bloqueia_protocolo", "confirmacao_rt", "informacao"]
    detail: str
    recommendation: str | None = None
    action_label: str | None = None
    target_etapa: str | None = None
    target_subetapa: str | None = None
    target_field: str | None = None


class EngineeringCalculationSummary(BaseModel):
    # Padrão de entrada e potência disponibilizada
    nominal_voltage_v: int
    voltage_label: str
    entrance_breaker_a: int
    available_power_kw: float
    inverter_power_kw: float
    power_within_limit: bool
    recommended_min_breaker_a: int

    # Arranjo FV e correção térmica Voc_max (NBR 16690)
    module_model: str
    module_power_wp: int
    module_count: int
    system_power_kwp: float
    module_voc_stc_v: float
    module_vmpp_stc_v: float
    module_isc_stc_a: float
    module_imp_stc_a: float
    beta_voc_pct_c: float
    min_ambient_temp_c: float
    max_modules_in_series: int
    voc_max_corrected_v: float
    inverter_max_dc_v: int
    dc_voltage_limit_v: int
    voc_within_limit: bool
    dc_design_current_a: float

    # Condutores CC (Ampacidade + Queda de Tensão)
    dc_cable_section_mm2: float
    dc_cable_distance_m: float
    dc_ampacity_corrected_a: float
    dc_voltage_drop_v: float
    dc_voltage_drop_pct: float
    dc_formula_text: str

    # Condutores CA (Ampacidade + Queda de Tensão)
    ac_cable_section_mm2: float
    ac_cable_distance_m: float
    ac_nominal_current_a: float
    ac_design_current_a: float
    ac_breaker_rating_a: int
    ac_breaker_specification: str
    ac_ampacity_base_a: float
    ac_correction_factor: float
    ac_ampacity_corrected_a: float
    ac_voltage_drop_v: float
    ac_voltage_drop_pct: float
    ac_formula_text: str

    # Proteções e geração
    dps_specification: str
    grounding_specification: str
    hsp_annual_avg: float
    irradiation_detail: str | None = None
    irradiation_source: str
    detected_location: str
    annual_generation_kwh: float
    avg_monthly_generation_kwh: float


class DossierPackageFileItem(BaseModel):
    filename: str
    title: str
    file_type: Literal["PDF", "DXF", "XLSX", "XLSM", "DOCX"]
    status: Literal["ready", "warning"]
    note: str


class HomologationDossierResponse(EntryData):
    avisos_equipamentos: list[str] = Field(default_factory=list)
    art_review: dict = Field(default_factory=dict)
    art_differences: list[str] = Field(default_factory=list)
    official_forms: OfficialForms | None = None
    official_forms_draft: OfficialForms | None = None
    form_options: dict | None = None
    revisao_distribuidora_pendente: bool = False
    neo_pending: list[str] = Field(default_factory=list)
    neo_review: dict | None = None
    apto_para_protocolo: bool = False
    status_desenho: str
    status_assinatura: str | None = None
    modulo_normativo: str | None = None
    sigla_distribuidora: str | None = None
    redes_disponiveis: list[str] = Field(default_factory=list)
    bloqueios_exportacao: list[str] = Field(default_factory=list)
    alertas_normativos: list[str] = Field(default_factory=list)
    entregaveis: dict[str, str] = Field(default_factory=dict)
    generation_centroid: dict[str, str] | None = None
    utm: dict[str, float | str | int] | None = None
    declared_entrance_breaker_a: int | None = None
    project_id: str
    project_versao: int = 1
    project_code: str
    utility_company: str
    utility_display_name: str
    norm_code: str
    uc_number: str
    consumer_class: str
    subgroup: str
    latitude: str
    longitude: str
    remote_self_consumption: bool
    credit_allocations: list[CreditAllocationItem]
    credit_allocation_sum_pct: float
    entrance_photo_url: str | None
    breaker_photo_url: str | None

    linked_module_doc: EquipmentDocumentResponse | None
    linked_inverter_doc: EquipmentDocumentResponse | None

    calculations: EngineeringCalculationSummary
    checklist: list[ComplianceCheckItem]
    checklist_passed: int
    checklist_total: int
    has_blocking_errors: bool
    package_files: list[DossierPackageFileItem]
    applicable_norms: list[str]
    entry_summary: dict = Field(default_factory=dict)
    available_modalities: list[dict] = Field(default_factory=list)
    honest_status: dict = Field(default_factory=dict)
    portal_gd_url: str | None = None
    preview_watermark_applied: bool = False

    @model_serializer(mode="wrap")
    def _serialize_module_fields(self, handler):
        data = handler(self)
        if not isinstance(data, dict):
            return data
        is_energisa = (
            str(self.modulo_normativo or "").lower().startswith("energisa")
            or "energisa" in str(self.utility_company or "").lower()
        )
        if not is_energisa:
            for field in ENERGISA_ONLY_ENTRY_FIELDS:
                data.pop(field, None)
        return data
