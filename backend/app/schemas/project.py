from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.location import DraftSiteUpdate, SiteUpdate
from app.schemas.bom import Configuration, Key, Strict
from app.schemas.field_provenance import FieldProvenance
from app.schemas.extraction import UploadedFileRef
from app.schemas.sizing import ConnectionType, MonthlyConsumptionItem, UtilityCompany


class ProjectAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    integrador_id: str | None = None
    category: str
    original_filename: str
    stored_filename: str
    content_type: str
    file_size: int
    storage_provider: str = "local_private"
    storage_key: str = ""
    file_url: str
    created_at: datetime


class KitSelection(Strict):
    id: Key
    versao: int = Field(ge=1)
    precos: Literal["kit", "catalogo"] = "kit"


class ProjectSite(BaseModel):
    installation_address: str = Field(..., min_length=5, max_length=500)
    utility_company: UtilityCompany
    connection_type: ConnectionType = "Bifásico"
    tariff_brl_kwh: float = Field(default=0.92, gt=0.1, le=5.0)
    consumption_history: list[MonthlyConsumptionItem] = Field(..., min_length=1, max_length=12)
    module_power_wp: int = Field(default=555, ge=330, le=750)


class KitPreview(ProjectSite):
    kit: KitSelection


class ReviewedKit(KitSelection):
    revisao: str = Field(pattern=r"^[a-f0-9]{64}$")


class ProjectCreate(ProjectSite):
    location: SiteUpdate | None = None
    kit: ReviewedKit | None = None
    client_name: str = Field(..., min_length=2, max_length=200)
    client_document: str = Field(default="", max_length=24)
    client_phone: str = Field(default="", max_length=40)
    client_email: str = Field(default="", max_length=160)
    uc_number: str | None = Field(default=None, max_length=40)
    consumer_class: str | None = Field(default=None, max_length=80)
    subgroup: str | None = Field(default=None, max_length=60)
    grid_voltage: Literal["", "127/220", "220/380", "127/254", "120/240", "115/230", "220/440"] | None = None
    reference_month: str | None = Field(default=None, max_length=20)
    mailing_address: str | None = Field(default=None, max_length=500)
    installation_address_structured: dict[str, Any] | None = None
    mailing_address_structured: dict[str, Any] | None = None
    invoice_acceptances: list[str] = Field(default_factory=list, max_length=20)
    field_provenance: dict[str, FieldProvenance] | None = None

    @field_validator("field_provenance")
    @classmethod
    def reject_client_confirmation(cls, fields):
        if any(p.estado == "confirmado" or p.confirmado_por or p.confirmado_em for p in (fields or {}).values()):
            raise ValueError("A confirmação exige uma decisão registrada no projeto.")
        return fields

    module_doc_id: str | None = Field(default=None, max_length=36)
    inverter_doc_id: str | None = Field(default=None, max_length=36)
    module_count_override: int | None = Field(default=None, ge=1, le=2000)
    inverter_quantity: int | None = Field(default=None, ge=1, le=200)
    performance_ratio: float = Field(default=0.78, ge=0.65, le=0.88)
    cable_distance_m: float = Field(default=15.0, ge=2.0, le=150.0)
    dc_cable_distance_m: float = Field(default=12.0, ge=2.0, le=150.0)
    min_ambient_temp_c: float = Field(default=5.0, ge=-10.0, le=25.0)
    structure_type: str = Field(default="Telhado Cerâmico", max_length=80)
    notes: str | None = Field(default=None, max_length=2000)
    attachments: list[UploadedFileRef] = Field(default_factory=list)


class SolarChoice(Strict):
    source: Literal["regional", "nasa"]
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")


class ProjectDuplicate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mode: Literal["project", "client"]
    client_name: str = Field(min_length=2, max_length=200)
    average_consumption_kwh: float | None = Field(default=None, gt=0, le=500000)


class ProjectUpdate(BaseModel):
    irradiation: SolarChoice | None = None
    location: DraftSiteUpdate | None = None
    invoice: UploadedFileRef | None = None
    bom: Configuration | None = None
    client_name: str | None = Field(default=None, max_length=200)
    client_document: str | None = Field(default=None, max_length=24)
    client_phone: str | None = Field(default=None, max_length=40)
    client_email: str | None = Field(default=None, max_length=160)
    uc_number: str | None = Field(default=None, max_length=40)
    consumer_class: str | None = Field(default=None, max_length=80)
    subgroup: str | None = Field(default=None, max_length=60)
    grid_voltage: Literal["", "127/220", "220/380", "127/254", "120/240", "115/230", "220/440"] | None = None
    installation_address: str | None = Field(default=None, max_length=500)
    utility_company: UtilityCompany | None = None
    connection_type: ConnectionType | None = None
    tariff_brl_kwh: float | None = Field(default=None, gt=0.1, le=5.0)
    consumption_history: list[MonthlyConsumptionItem] | None = Field(None, min_length=1, max_length=12)
    module_power_wp: int | None = Field(default=None, ge=330, le=750)
    module_doc_id: str | None = Field(default=None, max_length=36)
    inverter_doc_id: str | None = Field(default=None, max_length=36)
    module_count_override: int | None = Field(default=None, ge=1, le=2000)
    inverter_quantity: int | None = Field(default=None, ge=1, le=200)
    performance_ratio: float | None = Field(default=None, ge=0.65, le=0.88)
    cable_distance_m: float | None = Field(default=None, ge=2.0, le=150.0)
    dc_cable_distance_m: float | None = Field(default=None, ge=2.0, le=150.0)
    min_ambient_temp_c: float | None = Field(default=None, ge=-10.0, le=25.0)
    structure_type: str | None = Field(default=None, max_length=80)
    status: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=2000)
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)
    draft_mode: bool = False

    @model_validator(mode="after")
    def validate_required_lengths_outside_draft(self) -> "ProjectUpdate":
        if self.draft_mode:
            return self
        if self.client_name is not None and len(self.client_name.strip()) < 2:
            raise ValueError("Nome do cliente deve ter pelo menos 2 caracteres.")
        if self.installation_address is not None and len(self.installation_address.strip()) < 5:
            raise ValueError("Endereço da instalação deve ter pelo menos 5 caracteres.")
        if (
            self.location is not None
            and self.location.mailing is not None
            and len(self.location.mailing.strip()) < 5
        ):
            raise ValueError("Endereço de correspondência deve ter pelo menos 5 caracteres.")
        return self


class CrmDates(BaseModel):
    data_contato: date | None = None
    data_aceite: date | None = None
    data_contrato: date | None = None
    data_pagamento: date | None = None
    data_instalacao: date | None = None
    data_concluido: date | None = None
    instalado: bool = False


class CrmTableRow(CrmDates):
    id: str
    code: str
    client_name: str


class CrmUpdate(CrmDates):
    model_config = ConfigDict(extra="forbid")

    aceite: bool = False
    contrato: bool = False
    pagamento: bool = False
    concluido: bool = False
    observacoes: str | None = Field(default=None, max_length=500)


class CrmResponse(CrmUpdate):
    model_config = ConfigDict(from_attributes=True)

    id: str | None = None
    projeto_id: str
    project_versao: int = 1
    tenant_id: str
    etapa_atual: str = "Dimensionado"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProjectCard(BaseModel):
    status: str
    id: str
    code: str
    crm_etapa: str = "Dimensionado"
    data_instalacao: date | None = None
    client_name: str
    client_document: str
    installation_address: str
    utility_company: str
    connection_type: str
    module_power_wp: int
    system_power_kwp: float
    module_count: int
    inverter_model: str
    inverter_power_kw: float
    estimated_monthly_savings_brl: float
    project_price_brl: float
    project_price_is_estimate: bool
    created_at: datetime


class ProjectListItem(ProjectCard):
    attachment_count: int


class ProjectResponse(ProjectCard):
    location: dict[str, Any] = Field(default_factory=dict)
    model_config = ConfigDict(from_attributes=True)

    integrador_id: str
    cliente_id: str | None = None
    anonimizado_lgpd: bool = False
    versao: int = 1
    updated_by: str | None = None
    updated_by_name: str | None = None
    last_saved_section: str | None = None
    draft_etapa: str | None = None
    draft_subetapa: str | None = None
    technical_profile_id: str | None
    client_phone: str = ""
    client_email: str = ""
    revisao_distribuidora_pendente: bool = False
    tariff_brl_kwh: float
    consumption_history: list[dict[str, Any]]
    average_consumption_kwh: float
    breaker_rating_a: int
    ac_cable_section_mm2: float
    dc_cable_section_mm2: float
    estimated_monthly_generation_kwh: float
    estimated_annual_savings_brl: float
    sizing_details: dict[str, Any]
    proposal_config: dict[str, Any] = Field(default_factory=dict)
    art_config: dict[str, Any] = Field(default_factory=dict)
    homologation_config: dict[str, Any] = Field(default_factory=dict)
    notes: str | None
    attachments: list[ProjectAttachmentResponse] = Field(default_factory=list)
    updated_at: datetime


class MonthlyFinancialSummary(BaseModel):
    month: date
    revenue_brl: float
    gross_profit_brl: float
    paid_projects: int
    estimated_projects: int


class DashboardSummaryResponse(BaseModel):
    total_projects: int
    total_power_kwp: float
    total_modules: int
    total_monthly_savings_brl: float
    total_annual_savings_brl: float
    average_system_kwp: float
    profile_complete: bool
    profile_company_name: str | None
    profile_engineer_name: str | None
    recent_projects: list[ProjectResponse]
    monthly_financials: list[MonthlyFinancialSummary]
