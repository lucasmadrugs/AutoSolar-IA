from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ArtDocumentType = Literal["ART", "TRT"]
ArtServicePresetKey = Literal[
    "projeto_execucao",
    "somente_projeto",
    "somente_execucao",
    "projeto_execucao_laudo",
]
ArtVoltageOption = Literal["127V/220V", "220V/380V"]
ArtSignatureMode = Literal["digitalized", "icp_brasil"]


class ArtConfigInput(BaseModel):
    """Parâmetros editáveis pelo responsável técnico para geração da ART/TRT."""

    document_type: ArtDocumentType | None = None
    council_name: str | None = Field(default=None, max_length=40)
    protocol_number: str = Field(default="", max_length=60)
    service_preset: ArtServicePresetKey = "projeto_execucao"
    voltage_level: ArtVoltageOption | None = None
    contract_value_brl: float | None = Field(default=None, ge=0.0, le=50_000_000.0)
    start_date: str | None = Field(default=None, max_length=20)
    expected_end_date: str | None = Field(default=None, max_length=20)
    latitude: str | None = Field(default=None, max_length=32)
    longitude: str | None = Field(default=None, max_length=32)
    signature_mode: ArtSignatureMode = "digitalized"
    technical_observations: str | None = Field(default=None, max_length=3000)


class ArtServicePresetInfo(BaseModel):
    key: ArtServicePresetKey
    short_label: str
    full_title: str
    activities: list[str]
    tos_reference: str


class ArtResponsibleParty(BaseModel):
    engineer_name: str
    professional_title: str
    registration_number: str
    rnp: str
    company_name: str
    company_cnpj: str
    company_phone: str
    company_address: str
    has_logo: bool
    has_signature: bool
    signature_url: str | None
    profile_complete: bool


class ArtClientSite(BaseModel):
    client_name: str
    client_document: str
    installation_address: str
    detected_location: str
    detected_state: str
    utility_company: str
    latitude: str
    longitude: str
    coordinates_source: Literal["manual", "estimada_cidade", "confirmada"]


class ArtTechnicalQuantification(BaseModel):
    service_preset: ArtServicePresetKey
    service_title: str
    activities: list[str]
    tos_reference: str
    system_power_kwp: float
    inverter_power_kw: float
    module_count: int
    module_power_wp: int
    module_model: str
    inverter_model: str
    voltage_level: ArtVoltageOption
    connection_type: str
    breaker_specification: str
    ac_cable_specification: str
    dc_cable_specification: str


class ArtDraftResponse(BaseModel):
    status_assinatura: str | None = None
    project_id: str
    project_code: str
    document_type: ArtDocumentType
    document_full_name: str
    council_name: str
    protocol_number: str
    contract_value_brl: float
    start_date: str
    expected_end_date: str
    signature_mode: ArtSignatureMode
    generated_at_br: str

    responsible: ArtResponsibleParty
    client_site: ArtClientSite
    quantification: ArtTechnicalQuantification
    technical_observations: str

    available_presets: list[ArtServicePresetInfo]
    structured_text: str
    structured_json: dict[str, Any]
