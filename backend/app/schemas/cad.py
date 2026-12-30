from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.sizing import UtilityCompany
from engine.unifilar import Evidence

UnifilarMode = Literal["simplified", "complete", "multifilar"]
SheetFormat = Literal["A1", "A2", "A3", "A4"]


class UnifilarRequest(BaseModel):
    orientacao: Literal["paisagem", "retrato"] = "paisagem"
    mode: UnifilarMode = "complete"
    sheet_format: SheetFormat = "A3"
    utility_override: UtilityCompany | None = None
    include_string_box: bool = True
    force_visible_ac_disconnect: bool | None = None


class UnifilarStringDetail(BaseModel):
    string_index: int
    mppt_index: int
    modules_in_series: int
    estimated_vmpp_v: float
    estimated_voc_v: float
    estimated_imp_a: float
    dc_cable_spec: str
    fuse_spec: str


class UnifilarLayerInfo(BaseModel):
    name: str
    color_hex: str
    aci_color: int
    description: str


class UnifilarTitleBlockData(BaseModel):
    stamp_header: str
    stamp_layout: str
    company_name: str
    company_cnpj: str
    engineer_name: str
    professional_title: str
    registration_number: str
    rnp: str
    client_name: str
    client_document: str
    uc_number: str = ""
    installation_address: str
    system_power_label: str
    utility_label: str
    norm_code: str
    scale_label: str
    sheet_format: SheetFormat
    board_number: str
    project_code: str
    issue_date_br: str


class UnifilarPreviewResponse(BaseModel):
    personalizado: bool = False
    campos_carimbo: list[tuple[str, str]] = Field(default_factory=list)
    revisao: int = 0
    project_id: str
    project_code: str
    mode: UnifilarMode
    mode_label: str
    sheet_format: SheetFormat
    dxf_version: str
    concessionaria_slug: str
    tipo_evidencia: Evidence
    usa_base_universal: bool
    motivo_base_universal: str | None = None
    status_desenho: str = "validação pendente"
    bloqueios_exportacao: list[str] = Field(default_factory=list)
    pendencias_entrada: list[str] = Field(default_factory=list)
    utility_company: str
    utility_display_name: str
    utility_group: str = ""
    utility_states: list[str] = Field(default_factory=list)
    norm_code: str
    diagram_model_id: str = ""
    diagram_model_title: str = ""
    abnt_norms: list[str] = Field(default_factory=list)
    requires_visible_ac_disconnect: bool
    warning_plaque_text: str
    mandatory_notes: list[str]
    strings: list[UnifilarStringDetail]
    layers: list[UnifilarLayerInfo]
    title_block: UnifilarTitleBlockData
    svg_preview: str
    preview_watermark_applied: bool = False
    dxf_entity_count: int
    dxf_filename: str
