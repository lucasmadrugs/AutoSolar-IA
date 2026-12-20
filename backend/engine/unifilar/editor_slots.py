"""Pontos de inserção declarados pelos renderizadores, em coordenadas do DXF."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil

from ezdxf.math import Matrix44, Vec3

from app.schemas.diagram_editor import EditorField
from .blocks.microgeracao import CA, EQUIP, FRAME, PROTECTION, label


class InvalidEdit(ValueError):
    pass


@dataclass(frozen=True)
class Option:
    label: str
    code: str
    prompt: str
    capability: str


OPTIONS = {
    "trafo": Option("Trafo", "TR", "Potência e relação de transformação", "permite_trafo"),
    "medicao_indireta_tc_tp": Option("Medição indireta", "TC/TP", "Relação de TC e TP", "permite_medicao_indireta"),
    "chave_seccionadora_ca": Option("Chave seccionadora CA", "DSV", "Polos e corrente nominal", "permite_chave_seccionadora_ca"),
    "dr_idr_ddr": Option("DR / IDR / DDR", "DR", "Tipo, corrente e sensibilidade", "permite_dr"),
    "rele_protecao": Option("Relé de proteção", "RP", "Funções e ajustes", "permite_rele"),
    "zero_grid_smart_meter": Option("Zero grid", "SM", "Medidor e controle de exportação", "permite_zero_grid"),
    "bateria_eps": Option("Bateria / EPS", "BAT", "Tensão e capacidade", "permite_bateria_eps"),
    "string_box_cc": Option("String Box CC", "SB", "", "permite_string_box_cc"),
    "bloco_nota_extra": Option("Nota extra", "", "Texto da nota", "permite_blocos_livres"),
    "croqui_localizacao": Option("Croqui de localização", "", "Via de acesso", "permite_croqui"),
}


class SlotLayout:
    def __init__(self):
        self.available = {}
        self.wires = {}
        self.native = set()
        self.controlled = set()
        self.start = None

    def workspace(self, d, x, y, width, height, croqui):
        self.start = len(d.msp)
        self.area = x, y, width, height
        self.anchor("bloco_nota_extra", d.pt(x + width*.51, y+4), "rodape")
        if croqui:
            self.anchor("croqui_localizacao", d.pt(x + width*.8, y+4), "rodape")

    def wire(self, key, position, entity, at):
        self.wires.setdefault(key, {})[position] = (entity, at)
        self.anchor(key, entity.dxf.start.lerp(entity.dxf.end, at), position)

    def anchor(self, key, point, position):
        self.available.setdefault(key, (Vec3(point), []))[1].append(position)

    def transform(self, matrix):
        self.available = {key: (matrix.transform(p), positions)
                          for key, (p, positions) in self.available.items()}

    def _insert(self, d, key, position):
        """Secciona somente o trecho escolhido. A bateria fica em derivação no lado CC."""
        line, fraction = self.wires[key][position]
        start, end = line.dxf.start, line.dxf.end
        c = start.lerp(end, fraction)
        direction = (end - start).normalize()
        r = min(3.6 * d.s, (end-start).magnitude * min(fraction, 1-fraction) * .8)
        dx = Vec3(r, 0, 0) if direction.x else Vec3(0, r, 0)
        if key == "bateria_eps":
            branch = Vec3(0, -10*d.s, 0) if direction.x else Vec3(10*d.s, 0, 0)
            d.circle(c.x/d.s, c.y/d.s, .65, line.dxf.layer)
            d.msp.add_line(c, c+branch-branch.normalize(r), dxfattribs={"layer": line.dxf.layer})
            c += branch
        else:
            line.dxf.end = c - direction*r
            d.msp.add_line(c + direction*r, end, dxfattribs={"layer": line.dxf.layer})
        first = len(d.msp)
        x, y, a = c.x/d.s, c.y/d.s, r/d.s
        if key == "trafo":
            for sign in (-1, 1):
                p = c + dx * (.4*sign)
                d.circle(p.x/d.s, p.y/d.s, .6*a, EQUIP)
        elif key == "chave_seccionadora_ca":
            for sign in (-1, 1):
                p = c + dx*sign
                d.circle(p.x/d.s, p.y/d.s, .55, PROTECTION)
            d.line((c-dx).x/d.s, (c-dx).y/d.s, (c+dx).x/d.s + (0 if dx.x else a),
                   (c+dx).y/d.s + (a if dx.x else 0), PROTECTION)
        else:
            d.rect(x-a, y-a, 2*a, 2*a, PROTECTION)
            d.text(OPTIONS[key].code, x, y, min(1.65, 2*a/len(OPTIONS[key].code)))
        # O ramal de saída não faz parte da área clicável.
        return list(d.msp[first:])

    def render(self, d, registry):
        for key in (registry.regions.keys() | self.controlled) & self.available.keys():
            del self.available[key]
        active = [k for k in self.available if k in registry.edits and registry.edits[k].ativo is True]
        if not active:
            return
        x, y, width, height = self.area
        columns = min(len(active), max(1, int(width/85)))
        rows = ceil(len(active)/columns)
        pitch = 18 if "croqui_localizacao" in active else 14
        factor = 1 - (pitch*rows+3)/height
        fixed = Vec3(d.pt(x+width/2, y+height))
        # Reserva uma faixa para as especificações sem deformar símbolos ou romper os fios.
        matrix = Matrix44.scale(factor) @ Matrix44.translate(*(fixed*(1-factor)))
        added = {}
        for key in active:
            _, positions = self.available.pop(key)
            edit = registry.edits[key]
            position = edit.values.get("posicao", positions[0])
            if position not in positions:
                raise InvalidEdit("Posição não permitida pelo modelo.")
            entities = self._insert(d, key, position) if key in self.wires else []
            added[key] = (entities, positions, position)
        for entity in d.msp[self.start:]:
            entity.transform(matrix)
        # Pontos de anotação pertencem ao rodapé reservado, não ao circuito.
        for key, (anchor, positions) in self.available.items():
            if key in self.wires or key in self.native:
                self.available[key] = (matrix.transform(anchor), positions)
        cell = width/columns
        for i, key in enumerate(active):
            entities, positions, position = added[key]
            left, bottom = x+(i % columns)*cell, y+(i//columns)*pitch
            option = OPTIONS[key]
            defaults = {"descricao": "A definir pelo RT"}
            if key == "bloco_nota_extra":
                defaults["descricao"] = "Verificar as condições de instalação em campo."
            fields = [EditorField(key="descricao", label=option.prompt)]
            if len(positions) > 1:
                defaults["posicao"] = position
                fields.append(EditorField(key="posicao", label="Posição", type="select", options=positions))
            if key == "croqui_localizacao":
                fields.append(EditorField(key="referencia", label="Referência da unidade"))
                defaults.update(referencia="UC", descricao="Via de acesso a confirmar")
            values = {k: registry.edits[key].values.get(k, v) for k, v in defaults.items()}
            first = len(d.msp)
            d.rect(left, bottom, cell-2, pitch-1, FRAME)
            space = cell-8
            if key == "croqui_localizacao":
                right = left+cell-18
                d.rect(right, bottom+6, 9, 8, EQUIP)
                d.text("UC", right+4.5, bottom+10, 2)
                for offset in (2, 5):
                    d.line(right-4, bottom+offset, right+14, bottom+offset, CA)
                space -= 22
                label(d, left+3, bottom+8, space, values["referencia"], 2.1)
            label(d, left+3, bottom+pitch-4, space, f"{option.code}   {option.label}".strip(), 2.35)
            label(d, left+3, bottom+3.7, space, values["descricao"], 2.15)
            registry.add_optional(key, entities or list(d.msp[first:]), fields, values)
