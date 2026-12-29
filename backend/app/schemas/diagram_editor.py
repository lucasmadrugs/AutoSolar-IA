from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.cad import SheetFormat, UnifilarMode, UnifilarPreviewResponse, UnifilarRequest

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240,
                                        pattern=r"^[^\x00-\x1f\x7f]+$")]
Unit = Annotated[float, Field(ge=0, le=1)]


class ZoneEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ativo: bool | None = Field(None, strict=True)
    desbloqueado: bool = Field(False, strict=True)
    values: dict[Key, Text] = Field(default_factory=dict, max_length=60)


class EditorRequest(UnifilarRequest):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    revisao: int = Field(ge=0)
    variante: str = Field(max_length=360)
    overrides_ativos: dict[Key, ZoneEdit] = Field(max_length=80)


class Point(BaseModel):
    x: Unit
    y: Unit


class Box(Point):
    w: Unit
    h: Unit


class EditorField(BaseModel):
    key: str
    label: str
    type: Literal["text", "select"] = "text"
    options: list[str] = Field(default_factory=list)
    max_length: int = 240


class Zone(BaseModel):
    zone_id: str
    zone_type: str
    label: str
    group: str
    bbox: Box
    z_index: int = 0
    state: Literal["ativo", "opcional_oculto", "slot_insercao"] = "ativo"
    removable: bool
    locked_by_norm: bool
    required_fields: list[str]
    values: dict[str, str]
    fields_schema: list[EditorField]


class InsertSlot(BaseModel):
    slot_id: str
    zone_type: str
    label: str
    anchor: Point
    default_position_option: str
    allowed_positions: list[str]


class Canvas(BaseModel):
    formato: SheetFormat
    orientacao: Literal["paisagem", "retrato"]
    width_mm: float
    height_mm: float
    aspect_ratio: float
    dxf_version: str
    entity_count: int


class Image(BaseModel):
    format: Literal["svg"] = "svg"
    data: str


class EditorManifest(BaseModel):
    schema_version: Literal[1] = 1
    projeto_id: str
    project_versao: int = 1
    concessionaria_slug: str
    modelo_id: str
    variante: str
    revisao: int
    origem_layout: Literal["modelo_oficial_reproduzido", "conforme_texto_norma", "universal_fallback"]
    personalizado: bool
    canvas: Canvas
    capabilities: dict[str, bool]
    zones: list[Zone]
    insert_slots: list[InsertSlot]
    preview: Image
    preview_watermark_applied: bool = False
    alertas_normativos: list[str]
    overrides_ativos: dict[str, ZoneEdit]


class PreviewZone(BaseModel):
    zone_id: str
    label: str
    bbox: Box
    z_index: int
    state: Literal["ativo", "opcional_oculto", "slot_insercao"]


class PreviewMap(BaseModel):
    """Geometria do próprio SVG, sem valores de edição, histórico ou segunda cópia da imagem."""
    projeto_id: str
    concessionaria_slug: str
    modelo_id: str
    variante: str
    revisao: int
    canvas: Canvas
    mode: UnifilarMode
    zones: list[PreviewZone]


class InteractivePreview(UnifilarPreviewResponse):
    manifest: PreviewMap
