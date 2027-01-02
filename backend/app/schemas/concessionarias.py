from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

DiagramModelType = Literal["simplified", "complete", "multifilar"]
OfficialDiagramDocType = Literal[
    "diagram_template",
    "norm_with_diagrams",
    "project_model",
    "technical_guide",
]
OfficialDiagramFileFormat = Literal["PDF", "PNG", "XLSM", "DWG/PDF", "PORTAL"]
DeliveryRequirementLevel = Literal["obrigatorio", "condicional", "recomendado"]
DeliveryCategory = Literal[
    "projeto_cad",
    "documentacao_tecnica",
    "registro_profissional",
    "campo_vistoria",
    "documentos_cliente",
    "protocolo",
]
DeliveryActionTab = Literal["tecnico", "proposta", "art", "cad", "homologacao", "perfil"]


class OfficialDiagramDocumentInfo(BaseModel):
    doc_id: str
    title: str
    doc_type: OfficialDiagramDocType
    doc_type_label: str
    norm_ref: str
    file_format: OfficialDiagramFileFormat
    url: str
    includes_drawings: str
    verified_year: str


class DiagramModelTemplateInfo(BaseModel):
    model_id: str
    utility_key: str
    utility_name: str
    diagram_type: DiagramModelType
    diagram_type_label: str
    title: str
    norm_reference: str
    abnt_norms: list[str]
    sheet_format: Literal["A1", "A3", "A4"]
    stamp_layout: str
    recommended_for: str
    requires_visible_ac_disconnect: bool
    required_elements: list[str]
    utility_specific_notes: str


class UtilityDeliveryRequirementInfo(BaseModel):
    code: str
    title: str
    category: DeliveryCategory
    requirement_level: DeliveryRequirementLevel
    norm_ref: str
    description: str
    action_tab: DeliveryActionTab | None = None
    auto_check_source: str = "manual_only"


class ModeloNorma(BaseModel):
    filename: str = Field(pattern=r"^modelo_diagrama_norma_[a-z0-9_]+\.pdf$")
    pages: int
    sources: list[str]
    table: int | None = None
    description: str


class ConcessionariaSummaryResponse(BaseModel):
    enabled: bool = True
    sigla: str | None = None
    modelo_norma: ModeloNorma | None = None
    utility_key: str
    short_name: str
    display_name: str
    group_name: str
    states: list[str]
    region: str
    aneel_type: Literal["Concessionária", "Permissionária"]
    norm_code: str
    norm_title: str
    stamp_layout: str
    default_sheet: Literal["A1", "A3", "A4"]
    hsp: float
    v_mono: int
    v_tri: int
    default_tariff_brl_kwh: float
    fio_b_share: float
    requires_visible_ac_disconnect: bool
    portal_name: str
    portal_url: str
    budget_deadline_days: int
    inspection_deadline_days: int
    diagram_models_count: int
    mandatory_deliverables_count: int
    total_deliverables_count: int
    official_documents: list[OfficialDiagramDocumentInfo] = Field(default_factory=list)


class ConcessionariaDetailResponse(ConcessionariaSummaryResponse):
    meter_label: str
    main_breaker_label: str
    entrance_pattern_label: str
    visible_disconnect_label: str
    warning_plaque_text: str
    mandatory_notes: list[str]
    diagram_models: list[DiagramModelTemplateInfo]
    delivery_requirements: list[UtilityDeliveryRequirementInfo]


class ConcessionariasListResponse(BaseModel):
    total: int
    states_covered: int
    groups: list[str]
    states: list[str]
    items: list[ConcessionariaSummaryResponse]


class DiagramLibraryResponse(BaseModel):
    total_utilities: int
    total_models: int
    official_documents_count: int = 0
    utilities_with_official_docs: int = 0
    abnt_reference_standards: list[dict[str, str]]
    universal_models: list[DiagramModelTemplateInfo] = Field(default_factory=list)
    models: list[DiagramModelTemplateInfo]


class ProjectDeliveryChecklistItem(BaseModel):
    code: str
    title: str
    category: DeliveryCategory
    requirement_level: DeliveryRequirementLevel
    norm_ref: str
    description: str
    action_tab: DeliveryActionTab | None = None
    auto_check_source: str
    is_auto_verified: bool
    auto_status: Literal["ok", "warning", "pending"]
    auto_detail: str
    manual_checked: bool
    completed: bool


class ProjectDeliveryChecklistResponse(BaseModel):
    project_id: str
    project_code: str
    utility_key: str
    utility_display_name: str
    utility_group: str
    states: list[str]
    norm_code: str
    norm_title: str
    portal_name: str
    portal_url: str
    budget_deadline_days: int
    inspection_deadline_days: int
    requires_visible_ac_disconnect: bool
    mandatory_completed: int
    mandatory_total: int
    total_completed: int
    total_items: int
    progress_percent: int
    protocol_number: str = ""
    items: list[ProjectDeliveryChecklistItem]


class ProjectDeliveryChecklistUpdate(BaseModel):
    manual_checked_codes: list[str] | None = Field(default=None)
    toggle_code: str | None = Field(default=None, max_length=64)
    checked: bool | None = Field(default=None)
    protocol_number: str | None = Field(default=None, max_length=80)


class ExigenciasCatalogItem(BaseModel):
    utility_key: str
    code: str
    display_name: str
    norma_principal: str
    escopo_validado: str
    total_itens: int


class ExigenciasCatalogResponse(BaseModel):
    itens: list[ExigenciasCatalogItem]
    envio_email_disponivel: bool = False
    envio_email_status: Literal["pendente", "disponivel"] = "pendente"
    envio_email_motivo: str
