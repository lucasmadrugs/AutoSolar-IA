"""Espelho de leitura e declaração de conferência do PDF externo."""

from typing import Any, Literal

from pydantic import BaseModel, Field

Attestation = Literal["document_type", "identifier", "client_name", "engineer_name", "system_power_kwp"]


class ArtConfigInput(BaseModel):
    activity_description: str | None = Field(default=None, max_length=3000)
    attested_items: list[Attestation] = Field(default_factory=list, max_length=5)
    protocol_number: str = Field(default="", max_length=60)
    validation_code: str = Field(default="", max_length=100)
    confirm_review: bool = False
    review_sha256: str = Field(default="", max_length=64)
    review_fingerprint: str = Field(default="", max_length=64)
    # Compatibilidade com a edição de coordenadas em projetos antigos.
    latitude: str | None = Field(default=None, max_length=32)
    longitude: str | None = Field(default=None, max_length=32)
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)
    draft_mode: bool = False


class ArtResponsibleParty(BaseModel):
    engineer_name: str
    professional_title: str
    registration_number: str
    state: str
    rnp: str


class ArtClientSite(BaseModel):
    client_name: str
    client_document: str
    uc_number: str
    installation_address: str
    city: str
    detected_state: str
    postal_code: str
    utility_company: str
    latitude: str
    longitude: str
    coordinates_source: Literal["manual", "estimada_cidade", "confirmada"]


class ArtTechnicalQuantification(BaseModel):
    system_power_kwp: float
    inverter_power_kw: float
    module_count: int
    module_power_wp: int
    module_model: str
    inverter_model: str
    inverter_quantity: int
    voltage_level: str
    connection_type: str
    breaker_rating_a: float | None
    strings: int


class ArtDraftResponse(BaseModel):
    project_id: str
    project_versao: int = 1
    document_type: Literal["ART", "TRT", ""]
    council_name: str
    protocol_number: str
    validation_code: str
    contract_value_brl: float | None
    scheduled_installation: str
    start_date: str
    expected_end_date: str
    responsible: ArtResponsibleParty
    client_site: ArtClientSite
    quantification: ArtTechnicalQuantification
    activity_description: str | None = None
    technical_observations: str
    structured_json: dict[str, Any]
    review: dict[str, Any]
    preview_watermark_applied: bool = False
