from __future__ import annotations

import ezdxf
from ezdxf.enums import TextEntityAlignment


class CadDrawer:
    """Auxiliar paramétrico de desenho vetorial em coordenadas A3 (420x297 mm) escaláveis para A4."""

    def __init__(self, doc: ezdxf.document.Drawing, scale: float = 1.0, registry=None):
        self.doc = doc
        self.msp = doc.modelspace()
        self.s = scale
        self.registry = registry

    def zone(self, key=None, label="", *, group="eletrico", locked=False, kind=""):
        """Inicia um trecho do desenho. Reabrir uma zona agrega as entidades do trecho."""
        if self.registry:
            self.registry.mark(self, key, label, group, locked, kind)

    def field(self, label):
        if self.registry:
            self.registry.names[self.msp[-1]] = label

    def workspace(self, x, y, width, height, *, croqui=False):
        if self.registry:
            self.registry.slots.workspace(self, x, y, width, height, croqui)

    def slot(self, key, x, y, position):
        if self.registry and key in self.registry.slots.native:
            self.registry.slots.anchor(key, self.pt(x, y), position)

    def wire(self, x1, y1, x2, y2, layer, key, position, *, at=0.5):
        """O próprio condutor determina o eixo, o sentido e a âncora do bloco."""
        self.line(x1, y1, x2, y2, layer)
        if self.registry:
            self.registry.slots.wire(key, position, self.msp[-1], at)

    def pt(self, x: float, y: float) -> tuple[float, float]:
        return (round(x * self.s, 3), round(y * self.s, 3))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        layer: str,
        linetype: str | None = None,
        color_rgb: tuple[int, int, int] | None = None,
    ) -> None:
        dxfattribs: dict[str, object] = {"layer": layer}
        if linetype:
            dxfattribs["linetype"] = linetype
        entity = self.msp.add_line(self.pt(x1, y1), self.pt(x2, y2), dxfattribs=dxfattribs)
        if color_rgb:
            entity.rgb = color_rgb

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        layer: str,
        linetype: str | None = None,
        color_rgb: tuple[int, int, int] | None = None,
    ) -> None:
        pts = [
            self.pt(x, y),
            self.pt(x + w, y),
            self.pt(x + w, y + h),
            self.pt(x, y + h),
            self.pt(x, y),
        ]
        dxfattribs: dict[str, object] = {"layer": layer}
        if linetype:
            dxfattribs["linetype"] = linetype
        entity = self.msp.add_lwpolyline(pts, dxfattribs=dxfattribs)
        if color_rgb:
            entity.rgb = color_rgb

    def circle(self, cx: float, cy: float, r: float, layer: str, color_rgb: tuple[int, int, int] | None = None) -> None:
        entity = self.msp.add_circle(self.pt(cx, cy), round(r * self.s, 3), dxfattribs={"layer": layer})
        if color_rgb:
            entity.rgb = color_rgb

    def text(
        self,
        content: str,
        x: float,
        y: float,
        height: float = 2.6,
        layer: str = "6-TEXTOS",
        align: TextEntityAlignment = TextEntityAlignment.MIDDLE_CENTER,
        color_rgb: tuple[int, int, int] | None = None,
    ) -> None:
        entity = self.msp.add_text(
            content,
            dxfattribs={
                "layer": layer,
                "height": round(height * self.s, 3),
                "style": "AUTOSOLAR",
            },
        )
        entity.set_placement(self.pt(x, y), align=align)
        if color_rgb:
            entity.rgb = color_rgb

    def multiline_text(
        self,
        lines: list[str],
        x: float,
        y_top: float,
        height: float = 2.2,
        line_gap: float = 3.4,
        layer: str = "6-TEXTOS",
        align: TextEntityAlignment = TextEntityAlignment.MIDDLE_LEFT,
        color_rgb: tuple[int, int, int] | None = None,
    ) -> None:
        for i, ln in enumerate(lines):
            self.text(ln, x, y_top - i * line_gap, height=height, layer=layer, align=align, color_rgb=color_rgb)

    # ===== SÍMBOLOS ELÉTRICOS NORMATIVOS (IEC 60617 / ABNT NBR 5444 / NBR 16690) =====

    def draw_pv_symbol(self, cx: float, cy: float, w: float = 22.0, h: float = 18.0) -> None:
        x0, y0 = cx - w / 2, cy - h / 2
        self.rect(x0, y0, w, h, layer="4-EQUIPAMENTOS")
        # Grade de células fotovoltaicas
        self.line(x0 + w * 0.33, y0, x0 + w * 0.33, y0 + h, layer="4-EQUIPAMENTOS")
        self.line(x0 + w * 0.66, y0, x0 + w * 0.66, y0 + h, layer="4-EQUIPAMENTOS")
        self.line(x0, y0 + h * 0.5, x0 + w, y0 + h * 0.5, layer="4-EQUIPAMENTOS")
        # Setas de radiação solar incidentes no canto superior esquerdo
        self.line(x0 - 4.5, y0 + h + 4.0, x0 + 1.5, y0 + h + 0.5, layer="5-PROTECOES")
        self.line(x0 - 1.5, y0 + h + 5.5, x0 + 4.5, y0 + h + 2.0, layer="5-PROTECOES")
        # Polaridades CC
        self.text("+", x0 + w + 2.2, cy + 3.5, height=2.4, layer="2-CABOS-CC", color_rgb=(220, 38, 38))
        self.text("-", x0 + w + 2.2, cy - 3.5, height=2.6, layer="2-CABOS-CC", color_rgb=(220, 38, 38))

    def draw_inverter_symbol(self, cx: float, cy: float, size: float = 30.0, *, ac_top: bool = False) -> None:
        x0, y0 = cx - size / 2, cy - size / 2
        self.rect(x0, y0, size, size, layer="4-EQUIPAMENTOS")
        # Diagonal IEC 60617 (CC -> CA)
        self.line(x0, y0, x0 + size, y0 + size, layer="4-EQUIPAMENTOS")
        if ac_top:
            # Rede no topo e gerador embaixo na leitura vertical.
            for dy, linetype in ((6, None), (8.5, "DASHED")):
                self.line(x0+size-12, y0+dy, x0+size-4, y0+dy, "2-CABOS-CC", linetype)
            self.text("~", x0+7.5, y0+size-7.5, height=6.5, layer="3-CABOS-CA", color_rgb=(37, 99, 235))
            return
        # Símbolo CC (=) no triângulo superior esquerdo
        self.line(x0 + 4.0, y0 + size - 6.0, x0 + 12.0, y0 + size - 6.0, layer="2-CABOS-CC")
        self.line(x0 + 4.0, y0 + size - 8.5, x0 + 12.0, y0 + size - 8.5, layer="2-CABOS-CC", linetype="DASHED")
        # Símbolo CA (~) no triângulo inferior direito
        self.text("~", x0 + size - 7.5, y0 + 7.5, height=6.5, layer="3-CABOS-CA", color_rgb=(37, 99, 235))

    def draw_breaker_symbol(self, cx: float, cy: float, label_top: str, label_bottom: str = "", *, label_height: float = 2.2) -> None:
        # Contato de disjuntor termomagnético IEC (abertura + X)
        self.line(cx - 8.0, cy, cx - 4.0, cy, layer="5-PROTECOES")
        self.line(cx - 4.0, cy, cx + 4.0, cy + 5.5, layer="5-PROTECOES")
        self.line(cx + 4.0, cy, cx + 8.0, cy, layer="5-PROTECOES")
        # Pequeno X no ponto fixo esquerdo (identificação de disjuntor automático)
        self.line(cx - 5.2, cy - 1.2, cx - 2.8, cy + 1.2, layer="5-PROTECOES")
        self.line(cx - 5.2, cy + 1.2, cx - 2.8, cy - 1.2, layer="5-PROTECOES")
        # Arco térmico/magnético discreto
        self.circle(cx + 4.0, cy, 0.9, layer="5-PROTECOES")
        if label_top:
            self.text(label_top, cx, cy + 9.2, height=label_height, layer="6-TEXTOS")
        if label_bottom:
            self.text(label_bottom, cx, cy - 5.2, height=min(label_height, 2.0), layer="6-TEXTOS")

    def draw_disconnect_switch(self, cx: float, cy: float, label_top: str) -> None:
        # Chave seccionadora visível (faca aberta sem X de disparo automático)
        self.line(cx - 7.5, cy, cx - 3.5, cy, layer="5-PROTECOES")
        self.line(cx - 3.5, cy, cx + 3.5, cy + 5.0, layer="5-PROTECOES")
        self.line(cx + 3.5, cy, cx + 7.5, cy, layer="5-PROTECOES")
        self.circle(cx - 3.5, cy, 0.9, layer="5-PROTECOES")
        self.circle(cx + 3.5, cy, 0.9, layer="5-PROTECOES")
        self.text(label_top, cx, cy + 9.0, height=2.0, layer="6-TEXTOS")

    def draw_spd_symbol(self, cx: float, cy_bus: float, cy_pe: float, label: str, cable_layer: str) -> None:
        # Derivação vertical do barramento até DPS Classe II e aterramento PE
        mid_y = (cy_bus + cy_pe) / 2 + 4.0
        self.circle(cx, cy_bus, 0.8, layer=cable_layer)
        self.line(cx, cy_bus, cx, mid_y + 5.5, layer="5-PROTECOES")
        self.rect(cx - 4.0, mid_y - 5.5, 8.0, 11.0, layer="5-PROTECOES")
        # Seta interna de descarga de surto
        self.line(cx, mid_y + 3.5, cx, mid_y - 3.5, layer="5-PROTECOES")
        self.line(cx - 1.8, mid_y - 1.2, cx, mid_y - 3.5, layer="5-PROTECOES")
        self.line(cx + 1.8, mid_y - 1.2, cx, mid_y - 3.5, layer="5-PROTECOES")
        self.line(cx, mid_y - 5.5, cx, cy_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=(16, 185, 129))
        if not label:
            return
        self.text(
            label,
            cx + 5.8,
            mid_y,
            height=1.75,
            layer="6-TEXTOS",
            align=TextEntityAlignment.MIDDLE_LEFT,
        )

    def draw_qgbt_symbol(self, cx: float, cy: float, w: float = 24.0, h: float = 16.0) -> None:
        x0, y0 = cx - w / 2, cy - h / 2
        self.rect(x0, y0, w, h, layer="4-EQUIPAMENTOS")
        # Diagonal padrão ABNT NBR 5444 (Quadro Geral)
        self.line(x0, y0, x0 + w, y0 + h, layer="4-EQUIPAMENTOS")
        # Hachura sólida no triângulo inferior direito
        hatch = self.msp.add_hatch(color=7, dxfattribs={"layer": "4-EQUIPAMENTOS"})
        hatch.rgb = (15, 23, 42)
        hatch.paths.add_polyline_path(
            [self.pt(x0, y0), self.pt(x0 + w, y0), self.pt(x0 + w, y0 + h)],
            is_closed=True,
        )

    def draw_bidirectional_meter(self, cx: float, cy: float, r: float = 11.5) -> None:
        self.circle(cx, cy, r, layer="4-EQUIPAMENTOS")
        self.text("kWh", cx, cy + 2.2, height=3.0, layer="4-EQUIPAMENTOS")
        self.field("Identificação do medidor")
        # Setas bidirecionais (<- ->)
        self.line(cx - 6.0, cy - 3.2, cx + 6.0, cy - 3.2, layer="5-PROTECOES")
        self.line(cx - 6.0, cy - 3.2, cx - 3.8, cy - 1.8, layer="5-PROTECOES")
        self.line(cx - 6.0, cy - 3.2, cx - 3.8, cy - 4.6, layer="5-PROTECOES")
        self.line(cx + 6.0, cy - 3.2, cx + 3.8, cy - 1.8, layer="5-PROTECOES")
        self.line(cx + 6.0, cy - 3.2, cx + 3.8, cy - 4.6, layer="5-PROTECOES")

    def draw_grid_symbol(self, cx: float, cy: float) -> None:
        # Barramento vertical + 3 condutores horizontais representando rede BT da concessionária
        self.line(cx, cy - 13.0, cx, cy + 13.0, layer="4-EQUIPAMENTOS")
        for dy in (-7.0, 0.0, 7.0):
            self.line(cx, cy + dy, cx + 8.0, cy + dy, layer="3-CABOS-CA")
            self.circle(cx + 8.0, cy + dy, 0.8, layer="3-CABOS-CA")

    def draw_earth_symbol(self, cx: float, cy: float) -> None:
        green = (16, 185, 129)
        self.line(cx, cy + 5.0, cx, cy, layer="3-CABOS-CA", color_rgb=green)
        self.line(cx - 5.5, cy, cx + 5.5, cy, layer="3-CABOS-CA", color_rgb=green)
        self.line(cx - 3.6, cy - 2.2, cx + 3.6, cy - 2.2, layer="3-CABOS-CA", color_rgb=green)
        self.line(cx - 1.8, cy - 4.4, cx + 1.8, cy - 4.4, layer="3-CABOS-CA", color_rgb=green)

    def draw_conductor_ticks(self, cx: float, cy: float, count: int, layer: str = "3-CABOS-CA") -> None:
        spacing = 2.0
        start_x = cx - ((count - 1) * spacing) / 2
        for i in range(count):
            tx = start_x + i * spacing
            self.line(tx - 1.2, cy - 2.6, tx + 1.2, cy + 2.6, layer=layer)
