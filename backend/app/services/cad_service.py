from __future__ import annotations

import io
import math
import re
import textwrap
from datetime import datetime, timezone

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.layout import Margins, Page, Units
from ezdxf.addons.drawing.svg import SVGBackend
from ezdxf.enums import TextEntityAlignment

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import (
    UnifilarLayerInfo,
    UnifilarPreviewResponse,
    UnifilarRequest,
    UnifilarStringDetail,
    UnifilarTitleBlockData,
)
from app.services.concessionarias_rules import (
    ConcessionariaCadRule,
    extract_primary_norm_code,
    get_concessionaria_rule,
    get_utility_diagram_models,
)
from app.services.pdf_service import _fmt_num

# Definição oficial dos 7 layers CAD exigidos
CAD_LAYERS: list[tuple[str, int, tuple[int, int, int], int, str, str]] = [
    ("0-BORDA", 7, (15, 23, 42), 50, "CONTINUOUS", "Margem ABNT, borda da folha e grade de referência"),
    ("1-CARIMBO", 7, (15, 23, 42), 35, "CONTINUOUS", "Carimbo / selo técnico e quadro de notas obrigatórias"),
    ("2-CABOS-CC", 1, (220, 38, 38), 35, "CONTINUOUS", "Condutores e barramentos de Corrente Contínua (CC)"),
    ("3-CABOS-CA", 5, (37, 99, 235), 35, "CONTINUOUS", "Condutores de Corrente Alternada (CA) e aterramento PE"),
    ("4-EQUIPAMENTOS", 4, (15, 23, 42), 40, "CONTINUOUS", "Módulos FV, Inversor, QGBT, Medidor Bidirecional e Rede"),
    ("5-PROTECOES", 30, (217, 119, 6), 35, "CONTINUOUS", "Disjuntores, DPS Classe II CC/CA, String Box e Seccionadoras"),
    ("6-TEXTOS", 7, (30, 41, 59), 18, "CONTINUOUS", "Textos técnicos, especificações, strings e notas normativas"),
]

SHEET_DIMENSIONS_MM: dict[str, tuple[float, float]] = {
    "A3": (420.0, 297.0),
    "A4": (297.0, 210.0),
}


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


_MODULE_STC_CAD: dict[int, tuple[float, float, float]] = {
    # wp: (vmpp_v, voc_v, imp_a) — sincronizado com homologation_service.MODULE_ELECTRICAL_STC
    550: (41.7, 49.6, 13.20),
    555: (42.1, 50.1, 13.19),
    585: (39.9, 47.8, 14.66),
    610: (44.0, 52.3, 13.86),
}


def _compute_strings(project: Project) -> list[UnifilarStringDetail]:
    """Divide os módulos deterministicamente em strings por MPPT respeitando limites CC reais (NBR 16690)."""
    sizing = project.sizing_details or {}
    mppt_count = max(1, int(sizing.get("inverter_mppt_count") or 2))
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    inv_type = str(sizing.get("inverter_type") or "string")
    max_dc_v = int(sizing.get("inverter_max_dc_v") or (1000 if is_three_phase else 600))
    dc_mm2 = project.dc_cable_section_mm2 or 6.0

    if sizing.get("module_vmpp_v") and sizing.get("module_voc_v") and sizing.get("module_imp_a"):
        vmpp_mod = float(sizing["module_vmpp_v"])
        voc_mod = float(sizing["module_voc_v"])
        imp_mod = float(sizing["module_imp_a"])
    elif project.module_power_wp in _MODULE_STC_CAD:
        vmpp_mod, voc_mod, imp_mod = _MODULE_STC_CAD[project.module_power_wp]
    else:
        vmpp_mod = 42.0
        voc_mod = 50.0
        imp_mod = round(project.module_power_wp / vmpp_mod, 2)

    total_modules = max(1, int(project.module_count or 10))

    if inv_type == "micro":
        # Topologia MLPE: 1 módulo por canal MPPT (ou 2 em série para DS3D >=100V)
        mods_per_channel = 2 if max_dc_v >= 100 and total_modules >= 2 else 1
        channels = max(1, math.ceil(total_modules / mods_per_channel))
        base = total_modules // channels
        rem = total_modules % channels
        details: list[UnifilarStringDetail] = []
        for idx in range(channels):
            mods = base + (1 if idx < rem else 0)
            details.append(
                UnifilarStringDetail(
                    string_index=idx + 1,
                    mppt_index=(idx % mppt_count) + 1,
                    modules_in_series=mods,
                    estimated_vmpp_v=round(mods * vmpp_mod, 1),
                    estimated_voc_v=round(mods * voc_mod, 1),
                    estimated_imp_a=imp_mod,
                    dc_cable_spec=f"MC4 Solar {dc_mm2:g}mm² (MLPE)",
                    fuse_spec="Entrada independente Microinversor (MLPE)",
                )
            )
        return details

    beta_voc = float(sizing.get("module_beta_voc") or -0.25)
    min_temp = float(sizing.get("min_ambient_temp_c") or 5.0)
    voc_cold = voc_mod * (1.0 + (beta_voc / 100.0) * (min_temp - 25.0))
    max_per_string = max(1, math.floor(max_dc_v / max(voc_cold, 1.0)))

    strings_count = max(1, math.ceil(total_modules / max_per_string))
    if strings_count < mppt_count and total_modules >= mppt_count * 3:
        strings_count = mppt_count

    base = total_modules // strings_count
    rem = total_modules % strings_count
    needs_fuse = strings_count > mppt_count

    details = []
    for idx in range(strings_count):
        mods = base + (1 if idx < rem else 0)
        mppt = (idx % mppt_count) + 1
        details.append(
            UnifilarStringDetail(
                string_index=idx + 1,
                mppt_index=mppt,
                modules_in_series=mods,
                estimated_vmpp_v=round(mods * vmpp_mod, 1),
                estimated_voc_v=round(mods * voc_mod, 1),
                estimated_imp_a=imp_mod,
                dc_cable_spec=f"2x(1x{dc_mm2:g}mm²) Solar 1,8kV CC",
                fuse_spec="Fusível gPV 20A/1000V" if needs_fuse else "Proteção integrada MPPT (1 string/MPPT)",
            )
        )
    return details


def _conduit_diameter_mm(ac_cable_mm2: float, is_three_phase: bool) -> int:
    conductors = 5 if is_three_phase else 3
    if ac_cable_mm2 <= 4.0:
        return 20 if conductors <= 3 else 25
    if ac_cable_mm2 <= 10.0:
        return 25 if conductors <= 3 else 32
    if ac_cable_mm2 <= 25.0:
        return 32 if conductors <= 3 else 40
    return 50


def _build_title_block_data(
    project: Project,
    profile: TechnicalProfile | None,
    rule: ConcessionariaCadRule,
    req: UnifilarRequest,
) -> UnifilarTitleBlockData:
    sizing = project.sizing_details or {}
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_label = "220/380V" if nominal_v >= 380 else "127/220V"
    now = datetime.now(timezone.utc)

    return UnifilarTitleBlockData(
        stamp_header=rule.stamp_header,
        stamp_layout=rule.stamp_layout,
        company_name=(profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia"),
        company_cnpj=(profile.cnpj if profile and profile.cnpj else "CNPJ não informado"),
        engineer_name=(profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico"),
        professional_title=(profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista"),
        registration_number=(profile.registration_number if profile and profile.registration_number else "CREA / CFT"),
        rnp=(profile.rnp if profile and profile.rnp else ""),
        client_name=project.client_name or "Não informado",
        client_document=project.client_document or "Não informado",
        installation_address=project.installation_address or "Endereço não informado",
        system_power_label=f"{_fmt_num(project.system_power_kwp, 2)} kWp (CC) / {_fmt_num(project.inverter_power_kw, 2)} kW (CA)",
        utility_label=f"{rule.utility_key} · {project.connection_type} · {voltage_label}",
        norm_code=rule.norm_code,
        scale_label="S/ ESCALA",
        sheet_format=req.sheet_format,
        board_number="01/01",
        project_code=project.code or "",
        issue_date_br=now.strftime("%d/%m/%Y"),
    )


class _CadDrawer:
    """Auxiliar paramétrico de desenho vetorial em coordenadas A3 (420x297 mm) escaláveis para A4."""

    def __init__(self, doc: ezdxf.document.Drawing, scale: float = 1.0):
        self.doc = doc
        self.msp = doc.modelspace()
        self.s = scale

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

    def draw_inverter_symbol(self, cx: float, cy: float, size: float = 30.0) -> None:
        x0, y0 = cx - size / 2, cy - size / 2
        self.rect(x0, y0, size, size, layer="4-EQUIPAMENTOS")
        # Diagonal IEC 60617 (CC -> CA)
        self.line(x0, y0, x0 + size, y0 + size, layer="4-EQUIPAMENTOS")
        # Símbolo CC (=) no triângulo superior esquerdo
        self.line(x0 + 4.0, y0 + size - 6.0, x0 + 12.0, y0 + size - 6.0, layer="2-CABOS-CC")
        self.line(x0 + 4.0, y0 + size - 8.5, x0 + 12.0, y0 + size - 8.5, layer="2-CABOS-CC", linetype="DASHED")
        # Símbolo CA (~) no triângulo inferior direito
        self.text("~", x0 + size - 7.5, y0 + 7.5, height=6.5, layer="3-CABOS-CA", color_rgb=(37, 99, 235))

    def draw_breaker_symbol(self, cx: float, cy: float, label_top: str, label_bottom: str = "") -> None:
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
            self.text(label_top, cx, cy + 9.2, height=2.2, layer="6-TEXTOS")
        if label_bottom:
            self.text(label_bottom, cx, cy - 5.2, height=2.0, layer="6-TEXTOS")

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


def _draw_sheet_frame_and_title_block(
    d: _CadDrawer,
    title_block: UnifilarTitleBlockData,
    rule: ConcessionariaCadRule,
    mode_label: str,
) -> None:
    """Desenha borda ABNT (0-BORDA), notas obrigatórias da concessionária e carimbo (1-CARIMBO)."""
    # Folha externa A3 (420x297) e margem ABNT (25mm esquerda, 10mm demais)
    d.rect(0, 0, 420, 297, layer="0-BORDA")
    d.rect(25, 10, 385, 277, layer="0-BORDA")

    # Faixa de cabeçalho superior da prancha (y: 274..287)
    d.line(25, 274, 410, 274, layer="0-BORDA")
    header_title = f"{title_block.stamp_header} — {mode_label.upper()}"
    if len(header_title) > 78:
        header_title = f"{header_title[:75]}..."
    primary_norm = extract_primary_norm_code(rule.norm_code)
    d.text(
        header_title,
        30,
        280.5,
        height=2.65,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(15, 23, 42),
    )
    d.text(
        f"NORMA: {primary_norm}  |  PROJETO: {title_block.project_code}",
        405,
        280.5,
        height=2.2,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_RIGHT,
        color_rgb=(217, 119, 6),
    )

    # ===== QUADRO DE NOTAS OBRIGATÓRIAS DA CONCESSIONÁRIA (x: 25..226, y: 10..84) =====
    d.rect(25, 10, 201, 74, layer="1-CARIMBO")
    d.line(25, 76, 226, 76, layer="1-CARIMBO")
    d.text(
        f"NOTAS TÉCNICAS OBRIGATÓRIAS — {rule.display_name.upper()} ({rule.norm_code})",
        28,
        80,
        height=2.3,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(15, 23, 42),
    )

    # Banner de placa de advertência dentro do quadro de notas
    d.rect(28, 66.5, 195, 7.2, layer="5-PROTECOES")
    plaque_wrapped = textwrap.wrap(rule.warning_plaque_text, width=96)[:1]
    d.text(
        plaque_wrapped[0] if plaque_wrapped else rule.warning_plaque_text[:96],
        125.5,
        70.1,
        height=1.9,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(180, 83, 9),
    )

    # Linhas de notas técnicas com quebra limpa
    note_y = 62.5
    for note in rule.mandatory_notes:
        wrapped = textwrap.wrap(note, width=98)
        for line_txt in wrapped[:3]:
            if note_y < 13.0:
                break
            d.text(
                line_txt,
                28.5,
                note_y,
                height=1.85,
                layer="6-TEXTOS",
                align=TextEntityAlignment.MIDDLE_LEFT,
            )
            note_y -= 3.2
        note_y -= 1.2

    # ===== CARIMBO / SELO TÉCNICO AUTOPREENCHIDO (x: 230..410, y: 10..84) =====
    cx, cy, cw, ch = 230.0, 10.0, 180.0, 74.0
    d.rect(cx, cy, cw, ch, layer="1-CARIMBO")

    # Divisórias horizontais do carimbo
    # Faixa 1 (y: 74..84): Selo / Identificação Concessionária + Empresa
    d.line(cx, 74, cx + cw, 74, layer="1-CARIMBO")
    d.text(
        f"SELO {title_block.stamp_layout.replace('_', ' ')}  ·  {title_block.company_name[:34].upper()}",
        cx + 3,
        79.0,
        height=2.3,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(15, 23, 42),
    )

    # Faixa 2 (y: 62..74): Cliente + CPF/CNPJ
    d.line(cx, 62, cx + cw, 62, layer="1-CARIMBO")
    d.line(cx + 122, 62, cx + 122, 74, layer="1-CARIMBO")
    d.text("CLIENTE / TITULAR DA UC:", cx + 2.5, 71.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(title_block.client_name[:42], cx + 2.5, 66.2, height=2.3, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text("CPF / CNPJ:", cx + 124.5, 71.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(title_block.client_document[:20], cx + 124.5, 66.2, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)

    # Faixa 3 (y: 50..62): Endereço da Obra
    d.line(cx, 50, cx + cw, 50, layer="1-CARIMBO")
    d.text("ENDEREÇO DA OBRA / INSTALAÇÃO:", cx + 2.5, 59.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(title_block.installation_address[:78], cx + 2.5, 54.2, height=2.05, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)

    # Faixa 4 (y: 36..50): Potência do Sistema | Concessionária & Tensão
    d.line(cx, 36, cx + cw, 36, layer="1-CARIMBO")
    d.line(cx + 98, 36, cx + 98, 50, layer="1-CARIMBO")
    d.text("POTÊNCIA DO SISTEMA (CC / CA):", cx + 2.5, 47.2, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(
        title_block.system_power_label,
        cx + 2.5,
        41.0,
        height=2.35,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(180, 83, 9),
    )
    d.text("CONCESSIONÁRIA / PADRÃO:", cx + 100.5, 47.2, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(title_block.utility_label, cx + 100.5, 41.0, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)

    # Faixa 5 (y: 22..36): Responsável Técnico + CREA/CFT + Empresa CNPJ
    d.line(cx, 22, cx + cw, 22, layer="1-CARIMBO")
    d.line(cx + 112, 22, cx + 112, 36, layer="1-CARIMBO")
    d.text("RESPONSÁVEL TÉCNICO:", cx + 2.5, 33.4, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(
        f"{title_block.engineer_name[:32]} ({title_block.professional_title[:22]})",
        cx + 2.5,
        28.8,
        height=2.0,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
    )
    d.text(
        f"REGISTRO: {title_block.registration_number}" + (f" · RNP {title_block.rnp}" if title_block.rnp else ""),
        cx + 2.5,
        24.6,
        height=1.85,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
    )
    d.text("EMPRESA INTEGRADORA:", cx + 114.5, 33.4, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(title_block.company_name[:34], cx + 114.5, 28.8, height=1.75, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.text(f"CNPJ: {title_block.company_cnpj}", cx + 114.5, 24.6, height=1.8, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)

    # Faixa 6 (y: 10..22): Escala | Folha | Data | Prancha | Código
    cols = [
        (0, 36, "ESCALA:", title_block.scale_label),
        (36, 66, "FOLHA:", title_block.sheet_format),
        (66, 108, "DATA:", title_block.issue_date_br),
        (108, 138, "PRANCHA:", title_block.board_number),
        (138, 180, "PROJETO:", title_block.project_code),
    ]
    for c_start, c_end, lbl, val in cols:
        if c_start > 0:
            d.line(cx + c_start, 10, cx + c_start, 22, layer="1-CARIMBO")
        d.text(lbl, cx + c_start + 2.2, 19.3, height=1.5, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
        d.text(val, cx + c_start + 2.2, 14.0, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)


def _draw_simplified_unifilar(
    d: _CadDrawer,
    project: Project,
    rule: ConcessionariaCadRule,
    visible_disconnect: bool,
) -> None:
    """Modo 1 — Unifilar Simplificado (fluxo principal para solicitação de acesso)."""
    sizing = project.sizing_details or {}
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    cond_count = 5 if is_three_phase else 3
    cond_label = "3F+N+T" if is_three_phase else ("2F+T" if project.connection_type == "Bifásico" else "F+N+T")
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"

    y_bus = 192.0
    y_pe = 148.0

    # 1. Arranjo Fotovoltaico (x = 62)
    d.draw_pv_symbol(62, y_bus, w=28, h=22)
    d.multiline_text(
        [
            "ARRANJO FOTOVOLTAICO",
            f"{_fmt_num(project.system_power_kwp, 2)} kWp ({project.module_count}x {project.module_power_wp} Wp)",
            str(sizing.get("module_model") or f"Módulo {project.module_power_wp}Wp")[:32],
        ],
        62,
        y_bus + 27,
        height=2.2,
        line_gap=3.6,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # Cabo CC (Arranjo -> Inversor)
    d.line(76, y_bus, 124, y_bus, layer="2-CABOS-CC")
    d.text(
        f"CC {project.dc_cable_section_mm2:g}mm² 1,8kV",
        100,
        y_bus + 4.5,
        height=2.0,
        layer="2-CABOS-CC",
        color_rgb=(220, 38, 38),
    )

    # 2. Inversor Interativo (x = 140)
    d.draw_inverter_symbol(140, y_bus, size=32)
    d.multiline_text(
        [
            "INVERSOR INTERATIVO (ON-GRID)",
            project.inverter_model[:30],
            f"Pot. CA: {_fmt_num(project.inverter_power_kw, 2)} kW | {voltage_str} | 60 Hz",
        ],
        140,
        y_bus + 29,
        height=2.15,
        line_gap=3.5,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    d.text("ANTI-ILHAMENTO NBR IEC 62116", 140, y_bus - 21, height=1.85, layer="6-TEXTOS")

    # Cabo CA (Inversor -> Disjuntor CA)
    d.line(156, y_bus, 190, y_bus, layer="3-CABOS-CA")
    d.draw_conductor_ticks(173, y_bus, cond_count)
    d.text(
        f"CA {project.ac_cable_section_mm2:g}mm² ({cond_label})",
        173,
        y_bus - 6.0,
        height=1.95,
        layer="3-CABOS-CA",
        color_rgb=(37, 99, 235),
    )

    # 3. Proteção CA — Disjuntor (x = 198)
    poles = "3P" if is_three_phase else ("2P" if project.connection_type == "Bifásico" else "1P/2P")
    d.draw_breaker_symbol(
        198,
        y_bus,
        label_top=f"DISJ. CA {project.breaker_rating_a}A",
        label_bottom=f"Curva C {poles} 6kA",
    )

    # Cabo CA (Disjuntor -> QGBT)
    d.line(206, y_bus, 240, y_bus, layer="3-CABOS-CA")

    # 4. Quadro Geral / QGBT (x = 252)
    d.draw_qgbt_symbol(252, y_bus, w=24, h=18)
    d.multiline_text(
        [
            "QUADRO GERAL (QGBT)",
            "PADRÃO DE ENTRADA",
            rule.main_breaker_label.replace("\n", " "),
        ],
        252,
        y_bus + 24,
        height=2.05,
        line_gap=3.4,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # Conexão QGBT -> Medidor Bidirecional (com Seccionadora Visível se exigido, ex: Enel)
    if visible_disconnect:
        d.line(264, y_bus, 282, y_bus, layer="3-CABOS-CA")
        d.draw_disconnect_switch(290, y_bus, label_top="SECC. VISÍVEL CA")
        d.text("(BLOQUEIO LOTO)", 290, y_bus - 5.2, height=1.75, layer="5-PROTECOES")
        d.line(298, y_bus, 319, y_bus, layer="3-CABOS-CA")
    else:
        d.line(264, y_bus, 319, y_bus, layer="3-CABOS-CA")
        d.draw_conductor_ticks(292, y_bus, cond_count)

    # 5. Medidor Bidirecional (x = 332)
    d.draw_bidirectional_meter(332, y_bus, r=13)
    d.multiline_text(
        rule.meter_label.split("\n"),
        332,
        y_bus + 22,
        height=2.05,
        line_gap=3.4,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    d.text("PLACA ADVERTÊNCIA", 332, y_bus - 18.5, height=1.85, layer="5-PROTECOES", color_rgb=(180, 83, 9))

    # 6. Rede da Concessionária (x = 384)
    d.line(345, y_bus, 384, y_bus, layer="3-CABOS-CA")
    d.draw_grid_symbol(384, y_bus)
    d.multiline_text(
        [
            f"REDE BT {rule.utility_key.upper()}",
            f"{voltage_str} · 60 Hz",
            project.connection_type.upper(),
        ],
        388,
        y_bus + 22,
        height=2.05,
        line_gap=3.4,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # Linha de Aterramento (PE) ligando Inversor e QGBT à terra
    green = (16, 185, 129)
    d.line(140, y_bus - 16, 140, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(252, y_bus - 9, 252, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(140, y_pe, 252, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.draw_earth_symbol(196, y_pe - 5)
    d.text("ATERRAMENTO PE (NBR 5410)", 196, y_pe - 13, height=1.9, layer="6-TEXTOS")

    # Quadro Resumo Simplificado na base do canvas (y: 96..126)
    d.rect(32, 96, 370, 26, layer="1-CARIMBO")
    d.line(32, 114, 402, 114, layer="1-CARIMBO")
    d.text(
        "QUADRO RESUMO — SOLICITAÇÃO DE ACESSO (UNIFILAR SIMPLIFICADO)",
        36,
        118,
        height=2.15,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
    )
    summary_cols = [
        (32, 108, "ARRANJO FV", f"{_fmt_num(project.system_power_kwp, 2)} kWp ({project.module_count}x {project.module_power_wp}W)"),
        (108, 198, "INVERSOR", f"{project.inverter_model[:26]}"),
        (198, 276, "PROTEÇÃO CA", f"Disj. {project.breaker_rating_a}A {poles} Curva C"),
        (276, 344, "CABOS CA / CC", f"CA {project.ac_cable_section_mm2:g}mm² / CC {project.dc_cable_section_mm2:g}mm²"),
        (344, 402, "PADRÃO", f"{project.connection_type} {voltage_str}"),
    ]
    for c0, c1, title, val in summary_cols:
        if c0 > 32:
            d.line(c0, 96, c0, 114, layer="1-CARIMBO")
        d.text(title, c0 + 2.5, 109.5, height=1.7, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
        d.text(val, c0 + 2.5, 101.8, height=2.0, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)


def _draw_complete_unifilar(
    d: _CadDrawer,
    project: Project,
    rule: ConcessionariaCadRule,
    strings: list[UnifilarStringDetail],
    include_string_box: bool,
    visible_disconnect: bool,
) -> None:
    """Modo 2 — Unifilar Completo conforme ABNT NBR 16690 (Strings, String Box CC, Proteções CA, Condutores e Aterramento)."""
    sizing = project.sizing_details or {}
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    cond_count = 5 if is_three_phase else 3
    cond_label = "3F+N+T" if is_three_phase else ("2F+T" if project.connection_type == "Bifásico" else "F+N+T")
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"
    conduit_ac = _conduit_diameter_mm(project.ac_cable_section_mm2, is_three_phase)
    voltage_drop = float(sizing.get("voltage_drop_percent") or 0.9)
    fdi_pct = float(sizing.get("fdi_percent") or 110.0)
    poles = "3P" if is_three_phase else ("2P" if project.connection_type == "Bifásico" else "1P/2P")
    dps_ac_v = "440V" if nominal_v >= 380 else "275V"
    green = (16, 185, 129)

    y_bus = 200.0
    y_pe = 114.0

    # ===== 1. STRINGS FOTOVOLTAICAS INDIVIDUAIS (x = 50) =====
    visible_strings = strings[:4]
    extra_strings = len(strings) - len(visible_strings)
    n_str = len(visible_strings)
    if n_str == 1:
        str_ys = [y_bus]
    elif n_str == 2:
        str_ys = [228.0, 172.0]
    elif n_str == 3:
        str_ys = [242.0, 200.0, 158.0]
    else:
        str_ys = [248.0, 216.0, 184.0, 152.0]

    for s_detail, sy in zip(visible_strings, str_ys):
        d.draw_pv_symbol(48, sy, w=18, h=14)
        d.multiline_text(
            [
                f"STR {s_detail.string_index} (MPPT {s_detail.mppt_index}): {s_detail.modules_in_series} mód.",
                f"Vmpp {s_detail.estimated_vmpp_v:.0f}V | Voc {s_detail.estimated_voc_v:.0f}V | {s_detail.estimated_imp_a:.1f}A",
            ],
            48,
            sy + 17.8,
            height=1.7,
            line_gap=2.8,
            align=TextEntityAlignment.MIDDLE_CENTER,
        )
        # Linha CC vermelha da String até a String Box CC ou Inversor
        target_x = 95.0 if include_string_box else 156.0
        d.line(57, sy, target_x, sy, layer="2-CABOS-CC")

    if extra_strings > 0:
        d.text(
            f"+ {extra_strings} string(s) paralela(s) (Total: {len(strings)} strings / {project.module_count} mód.)",
            68,
            min(str_ys) - 10.5,
            height=1.65,
            layer="5-PROTECOES",
            color_rgb=(180, 83, 9),
        )

    # Anotação do cabo CC e eletroduto
    d.multiline_text(
        [
            f"CABO SOLAR {project.dc_cable_section_mm2:g}mm² 1,8kV",
            "NBR 16612 · ELETROD. Ø20mm",
        ],
        75,
        min(str_ys) - (20 if extra_strings > 0 else 16),
        height=1.7,
        line_gap=2.8,
        layer="2-CABOS-CC",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(220, 38, 38),
    )

    # ===== 2. STRING BOX CC (x: 95..144) =====
    if include_string_box:
        sb_y_min = min(str_ys) - 16
        sb_y_max = max(str_ys) + 18
        d.rect(95, sb_y_min, 49, sb_y_max - sb_y_min, layer="5-PROTECOES", linetype="DASHED")
        d.text("STRING BOX CC (IP65)", 119.5, sb_y_max + 3.5, height=2.0, layer="5-PROTECOES", color_rgb=(180, 83, 9))

        for s_detail, sy in zip(visible_strings, str_ys):
            # Seccionadora CC + Fusível gPV (se houver mais strings que MPPTs)
            d.draw_disconnect_switch(107, sy, label_top="SECC. CC")
            if "Fusível" in s_detail.fuse_spec:
                d.rect(118, sy - 2.2, 8.0, 4.4, layer="5-PROTECOES")
                d.line(114.5, sy, 128.5, sy, layer="2-CABOS-CC")
                d.text("gPV", 122, sy + 4.8, height=1.55, layer="6-TEXTOS")
                d.line(128.5, sy, 156.0, sy, layer="2-CABOS-CC")
            else:
                d.line(114.5, sy, 156.0, sy, layer="2-CABOS-CC")

        # DPS Classe II CC no barramento inferior da String Box -> aterramento PE
        d.draw_spd_symbol(114, min(str_ys), y_pe, "DPS CC 1000V", cable_layer="2-CABOS-CC")

    # Barramento coletor CC na entrada do Inversor
    if len(str_ys) > 1:
        d.line(156, min(str_ys), 156, max(str_ys), layer="2-CABOS-CC")
    d.line(156, y_bus, 163, y_bus, layer="2-CABOS-CC")

    # ===== 3. INVERSOR INTERATIVO COMPLETO (x = 180) =====
    d.draw_inverter_symbol(180, y_bus, size=34)
    d.multiline_text(
        [
            "INVERSOR ON-GRID",
            project.inverter_model[:28],
            f"{_fmt_num(project.inverter_power_kw, 2)} kW CA · {voltage_str} · 60 Hz",
            f"FDI {fdi_pct:.0f}% · NBR IEC 62116",
        ],
        180,
        y_bus + 35,
        height=1.8,
        line_gap=3.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    # Aterramento da carcaça do inversor
    d.line(180, y_bus - 17, 180, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)

    # Saída CA do Inversor -> Quadro de Proteção CA
    d.line(197, y_bus, 212, y_bus, layer="3-CABOS-CA")

    # ===== 4. PROTEÇÕES CA (QUADRO CA — x: 212..266) =====
    qca_w = 55.0 if visible_disconnect else 46.0
    d.rect(212, 158, qca_w, 66, layer="5-PROTECOES", linetype="DASHED")
    d.text("PROTEÇÃO CA (STRING BOX CA)", 212 + qca_w / 2, 227.5, height=1.9, layer="5-PROTECOES", color_rgb=(180, 83, 9))

    d.draw_breaker_symbol(
        226,
        y_bus,
        label_top=f"DJ {project.breaker_rating_a}A {poles}",
        label_bottom="Curva C 6kA",
    )
    d.line(212, y_bus, 218, y_bus, layer="3-CABOS-CA")

    if visible_disconnect:
        d.line(234, y_bus, 245, y_bus, layer="3-CABOS-CA")
        d.draw_disconnect_switch(253, y_bus, label_top="SECC. CA")
        d.text("LOTO", 253, y_bus - 4.8, height=1.6, layer="5-PROTECOES")
        d.line(260.5, y_bus, 267, y_bus, layer="3-CABOS-CA")
        dps_ca_x = 232.0
        qca_right = 267.0
    else:
        d.line(234, y_bus, 258, y_bus, layer="3-CABOS-CA")
        dps_ca_x = 236.0
        qca_right = 258.0

    # DPS Classe II CA derivado para PE
    d.draw_spd_symbol(dps_ca_x, y_bus, y_pe, f"DPS CA {dps_ac_v}", cable_layer="3-CABOS-CA")

    # ===== 5. CONDUTORES CA + ELETRODUTO (QCA -> QGBT) =====
    qgbt_x = 304.0
    d.line(qca_right, y_bus, qgbt_x - 12, y_bus, layer="3-CABOS-CA")
    mid_ca_x = (qca_right + (qgbt_x - 12)) / 2
    d.draw_conductor_ticks(mid_ca_x, y_bus, cond_count)
    d.multiline_text(
        [
            f"CA {project.ac_cable_section_mm2:g}mm² ({cond_label})",
            f"PVC 750V · Ø{conduit_ac}mm",
            f"ΔV = {voltage_drop:.2f}% (<=2%)",
        ],
        mid_ca_x,
        y_bus - 11.5,
        height=1.65,
        line_gap=2.7,
        layer="3-CABOS-CA",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(37, 99, 235),
    )

    # ===== 6. QGBT + CARGAS DA UC (x = 304) =====
    d.draw_qgbt_symbol(qgbt_x, y_bus, w=22, h=16)
    d.text("QGBT", qgbt_x - 10.5, y_bus + 11.8, height=2.1, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    # Derivação para cargas internas
    d.line(qgbt_x, y_bus + 8, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.line(qgbt_x - 2.0, y_bus + 25.5, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.line(qgbt_x + 2.0, y_bus + 25.5, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.text("CARGAS DA UC", qgbt_x, y_bus + 33, height=1.9, layer="6-TEXTOS")
    # Aterramento do QGBT ao barramento PE
    d.line(qgbt_x, y_bus - 8, qgbt_x, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)

    # ===== 7. PADRÃO DE ENTRADA / DPG (x = 337) =====
    d.line(qgbt_x + 11, y_bus, 329, y_bus, layer="3-CABOS-CA")
    d.draw_breaker_symbol(
        337,
        y_bus,
        label_top=rule.main_breaker_label.split("\n")[0],
        label_bottom=rule.main_breaker_label.split("\n")[-1] if "\n" in rule.main_breaker_label else "Padrão BT",
    )

    # ===== 8. MEDIDOR BIDIRECIONAL (x = 366) =====
    d.line(345, y_bus, 355.0, y_bus, layer="3-CABOS-CA")
    d.draw_bidirectional_meter(366, y_bus, r=11.0)
    d.multiline_text(
        rule.meter_label.split("\n"),
        366,
        y_bus + 21,
        height=1.85,
        line_gap=3.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    # Placa de advertência destacada no padrão de medição
    d.rect(347, y_bus - 26, 38, 9.5, layer="5-PROTECOES")
    d.multiline_text(
        ["PLACA ADVERTÊNCIA", "GERAÇÃO PRÓPRIA"],
        366,
        y_bus - 19.6,
        height=1.6,
        line_gap=2.6,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(180, 83, 9),
    )

    # ===== 9. REDE BT CONCESSIONÁRIA (x = 395) =====
    d.line(377.0, y_bus, 395, y_bus, layer="3-CABOS-CA")
    d.draw_grid_symbol(395, y_bus)
    d.multiline_text(
        [
            f"REDE BT {rule.utility_key.upper()}",
            f"{voltage_str} · 60Hz",
        ],
        396,
        y_bus + 20,
        height=1.8,
        line_gap=3.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # ===== 10. MALHA DE ATERRAMENTO & BEP (y = 114) =====
    # Equipotencialização da estrutura metálica dos módulos até o BEP
    d.line(48, min(str_ys) - 7, 48, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(48, y_pe, qgbt_x - 5, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.rect(qgbt_x - 5, y_pe - 3, 10, 6, layer="3-CABOS-CA", color_rgb=green)
    d.text("BEP", qgbt_x + 7.5, y_pe, height=1.8, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.line(qgbt_x, y_pe - 3, qgbt_x, y_pe - 10, layer="3-CABOS-CA", color_rgb=green)
    d.draw_earth_symbol(qgbt_x, y_pe - 15)
    d.text(
        "MALHA DE ATERRAMENTO PE — CABO COBRE 10mm² VERDE/NU · HASTE 5/8\" x 2,4m (R <= 10 Ohms · NBR 5410 / NBR 16690)",
        172,
        y_pe - 6.5,
        height=1.85,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )


def _draw_multifilar_diagram(
    d: _CadDrawer,
    project: Project,
    rule: ConcessionariaCadRule,
    strings: list[UnifilarStringDetail],
    include_string_box: bool,
    visible_disconnect: bool,
) -> None:
    """
    Modo 3 — Diagrama Multifilar Completo (ABNT NBR 5410 / ABNT NBR 16690 / IEC 60617).
    Representa individualmente cada condutor CC (+CC, -CC, PE) e CA (L1, L2, L3, N, PE),
    polos acoplados dos disjuntores, DPS em topologia real, barramentos do QGBT e medidor multi-terminal.
    """
    sizing = project.sizing_details or {}
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    is_two_phase = (not is_three_phase) and project.connection_type == "Bifásico"
    nominal_v = int(sizing.get("nominal_voltage_v") or (rule.v_tri if is_three_phase else rule.v_mono))
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"
    dc_mm2 = project.dc_cable_section_mm2 or 6.0
    ac_mm2 = project.ac_cable_section_mm2 or 6.0
    conduit_ac = _conduit_diameter_mm(ac_mm2, is_three_phase)
    voltage_drop = float(sizing.get("voltage_drop_percent") or 1.2)
    dps_ac_v = "275V"
    poles_label = "3P" if is_three_phase else ("2P" if is_two_phase else "1P")
    needs_fuse = len(strings) > max(1, int(sizing.get("inverter_mppt_count") or 2))

    red_cc = (220, 38, 38)       # +CC Vermelho (NBR 16690)
    dark_cc = (30, 41, 59)       # -CC Preto (NBR 16690)
    l1_col = (15, 23, 42)        # L1 Preto (NBR 5410)
    l2_col = (146, 64, 14)       # L2 Marrom (NBR 5410)
    l3_col = (109, 40, 217)      # L3 Roxo/Cinza (NBR 5410)
    neutral_col = (2, 132, 199)  # Neutro Azul Claro (NBR 5410)
    green_pe = (16, 185, 129)    # PE Verde (NBR 5410)
    amber_prot = (180, 83, 9)    # Proteções

    # ===== 0. LEGENDA DE CONDUTORES MULTIFILAR (ABNT NBR 5410 / NBR 16690) =====
    d.rect(28, 260, 379, 11, layer="1-CARIMBO")
    d.text(
        "LEGENDA MULTIFILAR (NBR 5410 / NBR 16690):",
        31,
        265.5,
        height=1.75,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=l1_col,
    )
    legend_items: list[tuple[str, tuple[int, int, int], str | None, str]] = [
        ("+CC (Vermelho)", red_cc, None, "2-CABOS-CC"),
        ("-CC (Preto)", dark_cc, None, "2-CABOS-CC"),
        ("L1/L2/L3 (Fases CA)", l2_col, None, "3-CABOS-CA"),
        ("N (Neutro Azul)", neutral_col, None, "3-CABOS-CA"),
        ("PE / Terra (Verde)", green_pe, "DASHED", "3-CABOS-CA"),
    ]
    lx = 128.0
    for lbl, col, ltype, lay in legend_items:
        d.line(lx, 265.5, lx + 10.0, 265.5, layer=lay, linetype=ltype, color_rgb=col)
        d.text(lbl, lx + 12.0, 265.5, height=1.65, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
        lx += 55.0

    # ===== 1. ARRANJO FOTOVOLTAICO — STRINGS COM POLOS +CC E -CC INDIVIDUAIS =====
    y_pe = 104.0
    visible_strings = strings[:4]
    extra_strings = len(strings) - len(visible_strings)
    n_str = len(visible_strings)
    if n_str == 1:
        str_ys = [204.0]
    elif n_str == 2:
        str_ys = [226.0, 180.0]
    elif n_str == 3:
        str_ys = [236.0, 202.0, 168.0]
    else:
        str_ys = [242.0, 217.0, 192.0, 167.0]

    # Envoltório do Arranjo FV
    d.rect(30, min(str_ys) - 18, 52, (max(str_ys) - min(str_ys)) + 34, layer="4-EQUIPAMENTOS", linetype="DASHED")
    d.text(
        f"ARRANJO FV · {_fmt_num(project.system_power_kwp, 2)} kWp",
        56,
        max(str_ys) + 12.2,
        height=1.75,
        layer="6-TEXTOS",
        color_rgb=l1_col,
    )

    str_box_left = 92.0
    str_box_right = 152.0
    inv_left = 164.0
    inv_right = 204.0

    for st, sy in zip(visible_strings, str_ys):
        y_pos = sy + 3.4
        y_neg = sy - 3.4
        # Bloco da String FV
        d.rect(34, sy - 7.0, 24, 14.0, layer="4-EQUIPAMENTOS")
        d.line(42, sy - 7.0, 42, sy + 7.0, layer="4-EQUIPAMENTOS")
        d.line(50, sy - 7.0, 50, sy + 7.0, layer="4-EQUIPAMENTOS")
        d.line(34, sy, 58, sy, layer="4-EQUIPAMENTOS")
        d.text(f"STR {st.string_index}", 46, sy + 9.2, height=1.65, layer="6-TEXTOS")
        d.text(
            f"{st.modules_in_series}x{project.module_power_wp}W | Voc {st.estimated_voc_v:.0f}V",
            46,
            sy - 9.8,
            height=1.35,
            layer="6-TEXTOS",
        )
        # Terminais +CC e -CC saindo da String
        d.text("+", 60.5, y_pos + 2.0, height=1.8, layer="2-CABOS-CC", color_rgb=red_cc)
        d.text("-", 60.5, y_neg - 2.2, height=1.9, layer="2-CABOS-CC", color_rgb=dark_cc)
        # Condutores +CC (vermelho) e -CC (preto) até String Box / Inversor
        target_x = str_box_left if include_string_box else inv_left
        d.line(58, y_pos, target_x, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
        d.line(58, y_neg, target_x, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)

    if extra_strings > 0:
        d.text(
            f"+{extra_strings} str. paral. (Total: {len(strings)} str. / {project.module_count} mód.)",
            56,
            min(str_ys) - 14.6,
            height=1.35,
            layer="5-PROTECOES",
            color_rgb=amber_prot,
        )

    # Etiqueta do cabeamento CC
    d.multiline_text(
        [
            f"CABO SOLAR {dc_mm2:g}mm²",
            "+CC Verm. / -CC Preto",
            "NBR 16612 · 1,8kV",
        ],
        74,
        min(str_ys) - 24,
        height=1.45,
        line_gap=2.4,
        layer="2-CABOS-CC",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=red_cc,
    )

    # ===== 2. STRING BOX CC MULTIFILAR (x: 92..152) =====
    if include_string_box:
        sb_bottom = min(str_ys) - 26
        sb_top = max(str_ys) + 16
        d.rect(str_box_left, sb_bottom, str_box_right - str_box_left, sb_top - sb_bottom, layer="5-PROTECOES", linetype="DASHED")
        d.text(
            "STRING BOX CC MULTIFILAR",
            (str_box_left + str_box_right) / 2,
            sb_top - 3.6,
            height=1.65,
            layer="5-PROTECOES",
            color_rgb=amber_prot,
        )
        for st, sy in zip(visible_strings, str_ys):
            y_pos = sy + 3.4
            y_neg = sy - 3.4
            # Entrada na String Box
            if needs_fuse:
                d.line(str_box_left, y_pos, 98, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
                d.line(str_box_left, y_neg, 98, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)
                # Fusíveis gPV individuais (+ e -)
                d.rect(98, y_pos - 1.5, 7, 3.0, layer="5-PROTECOES")
                d.line(98, y_pos, 105, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
                d.rect(98, y_neg - 1.5, 7, 3.0, layer="5-PROTECOES")
                d.line(98, y_neg, 105, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)
                d.line(105, y_pos, 114, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
                d.line(105, y_neg, 114, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)
            else:
                d.line(str_box_left, y_pos, 114, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
                d.line(str_box_left, y_neg, 114, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)

            # Chave Seccionadora CC 2P (polos + e - com acoplamento mecânico tracejado)
            d.circle(114, y_pos, 0.7, layer="5-PROTECOES")
            d.line(114, y_pos, 121, y_pos + 3.0, layer="5-PROTECOES")
            d.circle(122, y_pos, 0.7, layer="5-PROTECOES")

            d.circle(114, y_neg, 0.7, layer="5-PROTECOES")
            d.line(114, y_neg, 121, y_neg + 3.0, layer="5-PROTECOES")
            d.circle(122, y_neg, 0.7, layer="5-PROTECOES")

            # Acoplamento mecânico dos polos CC
            d.line(117.5, y_pos + 1.5, 117.5, y_neg + 1.5, layer="5-PROTECOES", linetype="DASHED")

            # Saída até o inversor
            d.line(122, y_pos, inv_left, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
            d.line(122, y_neg, inv_left, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)

        # DPS Classe II CC em Topologia Y (+ e - derivados ao DPS CC -> PE)
        ref_sy = min(str_ys)
        dps_cc_x_pos = 136.0
        dps_cc_x_neg = 144.0
        dps_cc_top = ref_sy - 13.0
        d.circle(dps_cc_x_pos, ref_sy + 3.4, 0.75, layer="2-CABOS-CC", color_rgb=red_cc)
        d.line(dps_cc_x_pos, ref_sy + 3.4, dps_cc_x_pos, dps_cc_top, layer="2-CABOS-CC", color_rgb=red_cc)
        d.circle(dps_cc_x_neg, ref_sy - 3.4, 0.75, layer="2-CABOS-CC", color_rgb=dark_cc)
        d.line(dps_cc_x_neg, ref_sy - 3.4, dps_cc_x_neg, dps_cc_top, layer="2-CABOS-CC", color_rgb=dark_cc)

        d.rect(132.5, dps_cc_top - 9.0, 15.0, 9.0, layer="5-PROTECOES")
        d.text("DPS CC", 140.0, dps_cc_top - 3.0, height=1.45, layer="5-PROTECOES", color_rgb=amber_prot)
        d.text("II 1000V", 140.0, dps_cc_top - 6.2, height=1.35, layer="5-PROTECOES", color_rgb=amber_prot)
        # Descarga do DPS CC para barramento PE
        d.line(140.0, dps_cc_top - 9.0, 140.0, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
        d.text("SECC. CC 2P", 118, sb_bottom + 3.0, height=1.4, layer="6-TEXTOS")
    else:
        d.multiline_text(
            ["PROTEÇÃO CC", "INTEGRADA", "NO INVERSOR"],
            122,
            204,
            height=1.6,
            line_gap=2.8,
            layer="5-PROTECOES",
            align=TextEntityAlignment.MIDDLE_CENTER,
            color_rgb=amber_prot,
        )

    # ===== 3. INVERSOR INTERATIVO MULTIFILAR (x: 164..204, y: 158..248) =====
    inv_top = max(max(str_ys) + 12, 240.0)
    inv_bottom = min(min(str_ys) - 14, 160.0)
    inv_cy = (inv_top + inv_bottom) / 2
    d.rect(inv_left, inv_bottom, inv_right - inv_left, inv_top - inv_bottom, layer="4-EQUIPAMENTOS")
    # Mini símbolo IEC CC/CA no interior
    d.draw_inverter_symbol(184.0, inv_cy + 8.0, size=22.0)
    d.multiline_text(
        [
            "INVERSOR ON-GRID",
            project.inverter_model[:20],
            f"{_fmt_num(project.inverter_power_kw, 1)} kW · {voltage_str}",
            "ANSI 27/59/81O/81U",
            "ANTI-ILH. INMETRO",
        ],
        184.0,
        inv_cy - 8.5,
        height=1.45,
        line_gap=2.6,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    # Rótulos dos bornes CC à esquerda do inversor
    for st, sy in zip(visible_strings, str_ys):
        d.text(f"M{st.mppt_index}+", inv_left + 1.5, sy + 3.4, height=1.25, layer="2-CABOS-CC", align=TextEntityAlignment.MIDDLE_LEFT, color_rgb=red_cc)
        d.text(f"M{st.mppt_index}-", inv_left + 1.5, sy - 3.4, height=1.25, layer="2-CABOS-CC", align=TextEntityAlignment.MIDDLE_LEFT, color_rgb=dark_cc)

    # Aterramento da carcaça do inversor
    d.line(184.0, inv_bottom, 184.0, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)

    # ===== 4. DEFINIÇÃO DOS CONDUTORES CA INDIVIDUAIS CONFORME TIPO DE LIGAÇÃO =====
    if is_three_phase:
        ac_conductors: list[tuple[str, float, tuple[int, int, int], bool]] = [
            ("L1", 232.0, l1_col, True),
            ("L2", 218.0, l2_col, True),
            ("L3", 204.0, l3_col, True),
            ("N", 186.0, neutral_col, False),
        ]
    elif is_two_phase:
        ac_conductors = [
            ("L1", 226.0, l1_col, True),
            ("L2", 208.0, l2_col, True),
            ("N", 186.0, neutral_col, False),
        ]
    else:
        ac_conductors = [
            ("L1", 220.0, l1_col, True),
            ("N", 192.0, neutral_col, False),
        ]

    phase_ys = [y for _, y, _, is_p in ac_conductors if is_p]

    # Rótulos dos bornes CA à direita do inversor
    for cname, cy_wire, col, _ in ac_conductors:
        d.text(cname, inv_right - 1.5, cy_wire, height=1.45, layer="3-CABOS-CA", align=TextEntityAlignment.MIDDLE_RIGHT, color_rgb=col)

    # ===== 5. QUADRO DE PROTEÇÃO CA — QCA MULTIFILAR (x: 214..280) =====
    qca_left = 214.0
    qca_right = 280.0 if visible_disconnect else 268.0
    d.rect(qca_left, 146, qca_right - qca_left, 104, layer="5-PROTECOES", linetype="DASHED")
    d.text(
        "QCA MULTIFILAR (NBR 5410)",
        (qca_left + qca_right) / 2,
        246.2,
        height=1.65,
        layer="5-PROTECOES",
        color_rgb=amber_prot,
    )

    brk_x = 228.0
    dps_x_start = 244.0
    dsv_x = 268.0
    qgbt_left = 290.0
    qgbt_right = 338.0
    dpg_x = 326.0
    meter_left = 352.0
    meter_right = 380.0
    grid_x = 398.0

    # Traça cada condutor CA individual do Inversor até QGBT / Medidor / Rede
    for idx, (cname, cy_wire, col, is_phase) in enumerate(ac_conductors):
        if is_phase:
            # Inversor -> Disjuntor CA (polo individual)
            d.line(inv_right, cy_wire, brk_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)
            # Contato do polo do disjuntor CA
            d.line(brk_x - 5.5, cy_wire, brk_x - 3.0, cy_wire, layer="5-PROTECOES")
            d.line(brk_x - 4.0, cy_wire - 1.0, brk_x - 2.0, cy_wire + 1.0, layer="5-PROTECOES")
            d.line(brk_x - 4.0, cy_wire + 1.0, brk_x - 2.0, cy_wire - 1.0, layer="5-PROTECOES")
            d.line(brk_x - 3.0, cy_wire, brk_x + 3.0, cy_wire + 3.8, layer="5-PROTECOES")
            d.circle(brk_x + 3.0, cy_wire, 0.7, layer="5-PROTECOES")
            d.line(brk_x + 3.0, cy_wire, brk_x + 5.5, cy_wire, layer="5-PROTECOES")

            if visible_disconnect:
                d.line(brk_x + 5.5, cy_wire, dsv_x - 5.0, cy_wire, layer="3-CABOS-CA", color_rgb=col)
                # Polo da Seccionadora Visível CA (LOTO)
                d.circle(dsv_x - 3.0, cy_wire, 0.65, layer="5-PROTECOES")
                d.line(dsv_x - 3.0, cy_wire, dsv_x + 2.8, cy_wire + 3.4, layer="5-PROTECOES")
                d.circle(dsv_x + 3.0, cy_wire, 0.65, layer="5-PROTECOES")
                d.line(dsv_x + 3.0, cy_wire, dpg_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)
            else:
                d.line(brk_x + 5.5, cy_wire, dpg_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)

            # Polo do Disjuntor Geral de Entrada (DPG) dentro do Padrão/QGBT
            d.line(dpg_x - 5.5, cy_wire, dpg_x - 3.0, cy_wire, layer="5-PROTECOES")
            d.line(dpg_x - 4.0, cy_wire - 1.0, dpg_x - 2.0, cy_wire + 1.0, layer="5-PROTECOES")
            d.line(dpg_x - 4.0, cy_wire + 1.0, dpg_x - 2.0, cy_wire - 1.0, layer="5-PROTECOES")
            d.line(dpg_x - 3.0, cy_wire, dpg_x + 3.0, cy_wire + 3.8, layer="5-PROTECOES")
            d.circle(dpg_x + 3.0, cy_wire, 0.7, layer="5-PROTECOES")
            d.line(dpg_x + 3.0, cy_wire, meter_left, cy_wire, layer="3-CABOS-CA", color_rgb=col)
        else:
            # Neutro passa contínuo sem interrupção de disjuntor monopolar/bipolar/tripolar
            d.line(inv_right, cy_wire, meter_left, cy_wire, layer="3-CABOS-CA", color_rgb=col)

        # Saída do medidor até a Rede BT da Concessionária
        d.line(meter_right, cy_wire, grid_x, cy_wire, layer="3-CABOS-CA", color_rgb=col)
        d.circle(grid_x, cy_wire, 0.9, layer="3-CABOS-CA", color_rgb=col)
        d.text(cname, grid_x + 2.2, cy_wire, height=1.55, layer="3-CABOS-CA", align=TextEntityAlignment.MIDDLE_LEFT, color_rgb=col)

        # Derivação individual para DPS Classe II CA (cada fase + neutro -> DPS -> PE)
        tap_x = dps_x_start + idx * 4.5
        d.circle(tap_x, cy_wire, 0.65, layer="3-CABOS-CA", color_rgb=col)
        d.line(tap_x, cy_wire, tap_x, 166.0, layer="3-CABOS-CA", color_rgb=col)

    # Acoplamento mecânico dos polos do Disjuntor CA no QCA
    if len(phase_ys) > 1:
        d.line(brk_x, max(phase_ys) + 1.9, brk_x, min(phase_ys) + 1.9, layer="5-PROTECOES", linetype="DASHED")
        d.line(dpg_x, max(phase_ys) + 1.9, dpg_x, min(phase_ys) + 1.9, layer="5-PROTECOES", linetype="DASHED")
        if visible_disconnect:
            d.line(dsv_x, max(phase_ys) + 1.7, dsv_x, min(phase_ys) + 1.7, layer="5-PROTECOES", linetype="DASHED")

    d.multiline_text(
        [f"DJ CA {poles_label}", f"{project.breaker_rating_a}A · Curva C"],
        brk_x,
        175.0,
        height=1.45,
        line_gap=2.4,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=amber_prot,
    )
    if visible_disconnect:
        d.multiline_text(
            ["DSV CA", "LOTO"],
            dsv_x,
            175.0,
            height=1.45,
            line_gap=2.3,
            layer="5-PROTECOES",
            align=TextEntityAlignment.MIDDLE_CENTER,
            color_rgb=amber_prot,
        )

    # Bloco modular DPS Classe II CA (conectado a todos os condutores + descarga ao PE)
    dps_w = max(14.0, len(ac_conductors) * 4.5 + 3.0)
    dps_mid_x = dps_x_start + (len(ac_conductors) - 1) * 2.25
    d.rect(dps_x_start - 2.5, 155.0, dps_w, 11.0, layer="5-PROTECOES")
    d.text("DPS CA II", dps_mid_x, 162.5, height=1.45, layer="5-PROTECOES", color_rgb=amber_prot)
    d.text(f"{len(ac_conductors)}P {dps_ac_v}", dps_mid_x, 158.2, height=1.35, layer="5-PROTECOES", color_rgb=amber_prot)
    d.line(dps_mid_x, 155.0, dps_mid_x, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)

    # Rótulo dos condutores CA entre QCA e QGBT
    d.multiline_text(
        [
            f"CA {ac_mm2:g}mm² ({len(ac_conductors)}+PE)",
            f"PVC 750V · Ø{conduit_ac}mm · ΔV {voltage_drop:.2f}%",
        ],
        (qca_right + qgbt_left) / 2,
        138.0,
        height=1.45,
        line_gap=2.4,
        layer="3-CABOS-CA",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(37, 99, 235),
    )

    # ===== 6. QGBT MULTIFILAR + CARGAS DA UC + DPG (x: 290..338) =====
    d.rect(qgbt_left, 152, qgbt_right - qgbt_left, 94, layer="4-EQUIPAMENTOS")
    d.text("QGBT / PADRÃO", 314, 242.5, height=1.65, layer="6-TEXTOS", color_rgb=l1_col)
    # Derivação multifilar para cargas internas da UC
    for idx, (cname, cy_wire, col, _) in enumerate(ac_conductors):
        tap_cx = 296.0 + idx * 4.2
        d.circle(tap_cx, cy_wire, 0.7, layer="3-CABOS-CA", color_rgb=col)
        d.line(tap_cx, cy_wire, tap_cx, 251.5, layer="3-CABOS-CA", color_rgb=col)
    d.text("↑ CARGAS INTERNAS UC", 304, 255.0, height=1.6, layer="6-TEXTOS")
    # Barramento Neutro (N) destacado no QGBT
    d.rect(294, 183.5, 16, 5.0, layer="3-CABOS-CA", color_rgb=neutral_col)
    d.text("BARR. N", 302, 179.5, height=1.35, layer="3-CABOS-CA", color_rgb=neutral_col)
    # Rótulo DPG
    d.multiline_text(
        [
            rule.main_breaker_label.split("\n")[0][:18],
            f"{poles_label} Padrão {rule.short_name[:12]}",
        ],
        dpg_x,
        173.0,
        height=1.35,
        line_gap=2.3,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # ===== 7. MEDIDOR BIDIRECIONAL MULTI-TERMINAL (x: 352..380) =====
    d.rect(meter_left, 174, meter_right - meter_left, 68, layer="4-EQUIPAMENTOS")
    d.draw_bidirectional_meter(366, 208, r=10.0)
    # Bornes de entrada/saída no medidor
    for _, cy_wire, col, _ in ac_conductors:
        d.circle(meter_left, cy_wire, 0.85, layer="4-EQUIPAMENTOS", color_rgb=col)
        d.circle(meter_right, cy_wire, 0.85, layer="4-EQUIPAMENTOS", color_rgb=col)
    d.multiline_text(
        rule.meter_label.split("\n"),
        366,
        248.5,
        height=1.55,
        line_gap=2.6,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    # Placa de advertência no padrão de medição
    d.rect(348, 152, 36, 10.5, layer="5-PROTECOES")
    d.multiline_text(
        ["PLACA ADVERTÊNCIA", "GERAÇÃO PRÓPRIA"],
        366,
        159.0,
        height=1.45,
        line_gap=2.5,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=amber_prot,
    )
    # Etiqueta Rede BT Concessionária
    d.multiline_text(
        [f"REDE BT", rule.short_name.upper()[:16], f"{voltage_str} · 60Hz"],
        396,
        173.0,
        height=1.45,
        line_gap=2.5,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # ===== 8. BARRAMENTO EQUIPOTENCIAL PRINCIPAL (BEP) & MALHA DE ATERRAMENTO PE =====
    d.line(46, min(str_ys) - 7, 46, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
    d.line(46, y_pe, 366, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
    # Ligação do QGBT e Medidor ao PE
    d.line(302, 152, 302, y_pe + 3.0, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
    d.line(366, 174, 366, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
    # Caixa BEP
    d.rect(296, y_pe - 3.0, 12, 6.0, layer="3-CABOS-CA", color_rgb=green_pe)
    d.text("BEP", 302, y_pe, height=1.6, layer="6-TEXTOS", color_rgb=l1_col)
    d.line(302, y_pe - 3.0, 302, y_pe - 8.5, layer="3-CABOS-CA", color_rgb=green_pe)
    d.draw_earth_symbol(302, y_pe - 13.5)
    d.text(
        "BARRAMENTO PE / BEP — CABO COBRE 10mm² VERDE/NU · HASTE 5/8\" x 2,4m (R <= 10 Ohms · ABNT NBR 5410 / NBR 16690)",
        172,
        y_pe - 6.8,
        height=1.7,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )


def generate_unifilar_bundle(
    project: Project,
    profile: TechnicalProfile | None,
    req: UnifilarRequest,
) -> tuple[bytes, UnifilarPreviewResponse]:
    """
    Gera o arquivo DXF nativo (`ezdxf`) com 7 layers organizados (Unifilar Simplificado,
    Unifilar Completo NBR 16690 ou Multifilar Completo NBR 5410/16690) e pré-visualização SVG.
    """
    utility_key = req.utility_override or project.utility_company
    rule = get_concessionaria_rule(utility_key)
    strings = _compute_strings(project)
    title_block = _build_title_block_data(project=project, profile=profile, rule=rule, req=req)

    visible_disconnect = (
        req.force_visible_ac_disconnect
        if req.force_visible_ac_disconnect is not None
        else rule.requires_visible_ac_disconnect
    )
    if req.mode == "simplified":
        mode_label = "Unifilar Simplificado"
    elif req.mode == "multifilar":
        mode_label = "Multifilar Completo (NBR 5410 / NBR 16690)"
    else:
        mode_label = "Unifilar Completo (NBR 16690)"

    models = get_utility_diagram_models(rule)
    active_model = next((m for m in models if m.diagram_type == req.mode), models[0])

    # Cria documento DXF R2010 (100% compatível AutoCAD / ZWCAD / LibreCAD)
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4  # Milímetros
    doc.header["$MEASUREMENT"] = 1  # Métrico

    # Estilo de texto limpo e legível
    if "AUTOSOLAR" not in doc.styles:
        doc.styles.add("AUTOSOLAR", font="LiberationSans-Regular.ttf")

    # Cria exatamente os 7 layers normativos solicitados
    layers_info: list[UnifilarLayerInfo] = []
    for name, aci, rgb, lw, ltype, desc in CAD_LAYERS:
        layer = doc.layers.add(name, color=aci, linetype=ltype)
        layer.rgb = rgb
        layer.dxf.lineweight = lw
        layers_info.append(
            UnifilarLayerInfo(
                name=name,
                color_hex=_rgb_to_hex(rgb),
                aci_color=aci,
                description=desc,
            )
        )

    sheet_w, sheet_h = SHEET_DIMENSIONS_MM[req.sheet_format]
    scale = sheet_w / 420.0
    drawer = _CadDrawer(doc=doc, scale=scale)

    _draw_sheet_frame_and_title_block(drawer, title_block, rule, mode_label)

    if req.mode == "simplified":
        _draw_simplified_unifilar(drawer, project, rule, visible_disconnect=visible_disconnect)
    elif req.mode == "multifilar":
        _draw_multifilar_diagram(
            drawer,
            project,
            rule,
            strings=strings,
            include_string_box=req.include_string_box,
            visible_disconnect=visible_disconnect,
        )
    else:
        _draw_complete_unifilar(
            drawer,
            project,
            rule,
            strings=strings,
            include_string_box=req.include_string_box,
            visible_disconnect=visible_disconnect,
        )

    # Exporta DXF em memória (UTF-8 / ASCII compatível R2010)
    dxf_stream = io.StringIO()
    doc.write(dxf_stream)
    dxf_bytes = dxf_stream.getvalue().encode("utf-8")

    # Renderiza SVG de alta resolução diretamente das entidades DXF geradas
    context = RenderContext(doc)
    backend = SVGBackend()
    cfg = Configuration(
        background_policy=BackgroundPolicy.CUSTOM,
        custom_bg_color="#FFFFFF",
        color_policy=ColorPolicy.COLOR,
        min_lineweight=0.18,
    )
    frontend = Frontend(context, backend, config=cfg)
    frontend.draw_layout(doc.modelspace(), finalize=True)
    page = Page(sheet_w, sheet_h, Units.mm, margins=Margins.all(2))
    svg_preview = backend.get_string(page)

    safe_code = project.code.replace("/", "-")
    safe_util = re.sub(r"[^A-Za-z0-9_-]+", "_", rule.utility_key).strip("_")
    if req.mode == "simplified":
        mode_prefix, mode_slug = "Unifilar", "Simplificado"
    elif req.mode == "multifilar":
        mode_prefix, mode_slug = "Multifilar", "Completo"
    else:
        mode_prefix, mode_slug = "Unifilar", "Completo"
    dxf_filename = f"{mode_prefix}_{mode_slug}_{safe_util}_{safe_code}.dxf"

    preview_payload = UnifilarPreviewResponse(
        project_id=project.id,
        project_code=project.code,
        mode=req.mode,
        mode_label=mode_label,
        sheet_format=req.sheet_format,
        dxf_version="AC1024 (AutoCAD 2010 DXF)",
        utility_company=rule.utility_key,
        utility_display_name=rule.display_name,
        utility_group=rule.group_name,
        utility_states=list(rule.states),
        norm_code=rule.norm_code,
        diagram_model_id=active_model.model_id,
        diagram_model_title=active_model.title,
        abnt_norms=active_model.abnt_norms,
        requires_visible_ac_disconnect=visible_disconnect,
        warning_plaque_text=rule.warning_plaque_text,
        mandatory_notes=list(rule.mandatory_notes),
        strings=strings,
        layers=layers_info,
        title_block=title_block,
        svg_preview=svg_preview,
        dxf_entity_count=len(doc.modelspace()),
        dxf_filename=dxf_filename,
    )
    return dxf_bytes, preview_payload
