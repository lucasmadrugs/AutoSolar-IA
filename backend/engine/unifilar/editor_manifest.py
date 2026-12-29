"""Metadados por geração. Todas as coordenadas nascem no modelspace do desenho."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import pi
from xml.etree import ElementTree

from ezdxf import bbox
from ezdxf.math import Matrix44, Vec3

from app.schemas.diagram_editor import (
    Canvas, EditorField, EditorManifest, EditorRequest, Image, InsertSlot, Zone, ZoneEdit,
)
from .editor_slots import OPTIONS, InvalidEdit, SlotLayout


class RevisionConflict(ValueError):
    pass


@dataclass
class Region:
    key: str
    label: str
    group: str
    locked: bool
    entities: list = field(default_factory=list)
    fields: list[EditorField] = field(default_factory=list)
    values: dict = field(default_factory=dict)
    removable: bool = False
    kind: str = ""


class ZoneRegistry:
    result: EditorManifest

    def __init__(self, request: EditorRequest | None = None, *, replay: bool = False):
        self.request = request
        self.replay = replay
        self.variant = ""
        self.revision = 0
        self.edits: dict[str, ZoneEdit] = {}
        self.regions: dict[str, Region] = {}
        self.slots = SlotLayout()
        self.current = None
        self.start = 0
        self.names = {}
        self.widths = {}
        self.alerts = []

    def load(self, variant, saved):
        self.variant = variant
        if saved:
            self.revision = saved.revisao
            self.edits = {k: ZoneEdit.model_validate(v) for k, v in saved.overrides.items()}
        if self.request:
            if self.request.variante != variant:
                raise RevisionConflict("A prancha mudou. Reabra o editor para carregar a revisão atual.")
            if self.replay:
                self.revision = self.request.revisao + 1
                self.edits = self.request.overrides_ativos
            else:
                if self.request.revisao != self.revision:
                    raise RevisionConflict("A prancha mudou. Reabra o editor para carregar a revisão atual.")
                self.edits = self.request.overrides_ativos

    def mark(self, d, key, label, group, locked, kind):
        end = len(d.msp)
        if self.current:
            self.current.entities.extend(d.msp[self.start:end])
        self.start = end
        self.current = self.regions.setdefault(key, Region(key, label, group, locked, kind=kind)) if key else None

    def option(self, key, default, allowed=True):
        if allowed:
            self.slots.native.add(key)
            if key in self.edits and self.edits[key].ativo is not None:
                return self.edits[key].ativo
        return default

    def _fields(self, region):
        """Campos vinculados aos TEXT reais, inclusive carimbos e legendas locais."""
        edit = self.edits.get(region.key, ZoneEdit())
        if not region.label:
            title = next((e.dxf.text for e in region.entities if e.dxftype() == "TEXT"), region.key)
            region.label = " ".join(title.split())
        if region.locked and region.key in self.edits:
            if not edit.desbloqueado:
                raise InvalidEdit(f"Confirme a alteração de conteúdo normativo em {region.label}.")
            self.alerts.append(f"{region.label} alterado manualmente. Conferir o texto exigido pela norma.")
        for entity in region.entities:
            if entity.dxftype() != "TEXT":
                continue
            original = entity.dxf.text
            if not self.names.get(entity) and original in ("+", "-", "~", "kWh", "PE", "CC", "CA", "gPV"):
                continue
            name = self.names.get(entity)
            if name is False:
                continue
            key = f"texto_{len(region.fields) + 1}"
            label = name or (f"Linha {len(region.fields) + 1}" if region.fields else "Identificação")
            region.fields.append(EditorField(key=key, label=label or "Texto"))
            region.values[key] = edit.values.get(key, original)
            if key in edit.values:
                # Conservar o espaço reservado pelo modelo, sem alterar o alinhamento.
                limit = self.widths.get(entity)
                if limit is None:
                    limit = max(bbox.extents([entity]).size.x, entity.dxf.height * 6)
                else:
                    entity.dxf.width = 1.0
                entity.dxf.text = edit.values[key]
                width = bbox.extents([entity]).size.x
                if width > limit:
                    entity.dxf.width = entity.dxf.width * limit / width

    def finish(self, d, portrait=False):
        d.zone()
        for region in self.regions.values():
            self._fields(region)
            region.removable = region.key in self.slots.native
        if self.edits:
            self.alerts.append("Personalização manual. Verifique o dimensionamento e os requisitos da distribuidora com o RT.")
        self.slots.render(d, self)
        for key, edit in self.edits.items():
            region = self.regions.get(key)
            if not region:
                if key in self.slots.native and edit.ativo is False and not edit.values:
                    continue
                raise InvalidEdit(f"Bloco indisponível neste modelo: {key}.")
            if edit.ativo is not None and not region.removable:
                raise InvalidEdit(f"Bloco obrigatório: {region.label}.")
            if edit.values.keys() - region.values.keys():
                raise InvalidEdit(f"Campo desconhecido em {region.label}.")
        if portrait:
            # O modelo conserva sua orientação relativa ao carimbo ao girar a folha.
            rotation = Matrix44.z_rotate(pi / 2) @ Matrix44.translate(297*d.s, 0, 0)
            for entity in d.msp:
                entity.transform(rotation)
            self.slots.transform(rotation)

    def add_optional(self, key, entities, fields, values):
        self.regions[key] = Region(key, OPTIONS[key].label, "opcionais", False, entities, fields, values, True)

    def manifest(self, preview, matrix, width, height):
        # A matriz do SVGBackend inclui ajuste ao conteúdo, margens, escala e inversão Y.
        view = ElementTree.fromstring(preview.svg_preview).attrib["viewBox"]
        x0, y0, vw, vh = map(float, view.split())

        def point(p):
            v = matrix.transform(Vec3(p))
            return dict(x=max(0, min(1, (v.x-x0)/vw)), y=max(0, min(1, (v.y-y0)/vh)))

        zones = []
        for region in self.regions.values():
            extent = bbox.extents(region.entities)
            if not extent.has_data:
                continue
            a, b = point(extent.extmin), point(extent.extmax)
            box = dict(x=min(a["x"], b["x"]), y=min(a["y"], b["y"]),
                       w=abs(a["x"]-b["x"]), h=abs(a["y"]-b["y"]))
            zones.append(Zone(zone_id=region.key, zone_type=region.kind or region.key, label=region.label,
                              group=region.group, bbox=box, removable=region.removable, locked_by_norm=region.locked,
                              required_fields=list(region.values), fields_schema=region.fields, values=region.values))
        for rank, zone in enumerate(sorted(zones, key=lambda z: z.bbox.w*z.bbox.h, reverse=True), 1):
            zone.z_index = rank
        slots = [
            InsertSlot(slot_id=f"slot_{key}", zone_type=key, label="+ " + OPTIONS[key].label,
                       anchor=point(anchor), default_position_option=positions[0], allowed_positions=positions)
            for key, (anchor, positions) in self.slots.available.items()
        ]
        supported = self.slots.available.keys() | self.regions.keys()
        return EditorManifest(
            projeto_id=preview.project_id, concessionaria_slug=preview.concessionaria_slug,
            modelo_id=preview.diagram_model_id, variante=self.variant, revisao=self.revision,
            origem_layout="universal_fallback" if preview.usa_base_universal else preview.tipo_evidencia,
            personalizado=bool(self.edits),
            canvas=Canvas(formato=preview.sheet_format, orientacao="paisagem" if width >= height else "retrato",
                          width_mm=width, height_mm=height, aspect_ratio=width/height,
                          dxf_version=preview.dxf_version.split()[0], entity_count=preview.dxf_entity_count),
            capabilities={option.capability: key in supported for key, option in OPTIONS.items()},
            zones=zones, insert_slots=slots, preview=Image(data=preview.svg_preview),
            alertas_normativos=[*preview.pendencias_entrada, *self.alerts], overrides_ativos=self.edits,
        )
