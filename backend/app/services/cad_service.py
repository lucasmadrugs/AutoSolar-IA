from __future__ import annotations

from app.services.utility_modules import code_for
from app.services.bom_documents import protection

import io
import math
import re
from dataclasses import replace
from datetime import datetime, timezone

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.layout import Margins, Page, Units
from ezdxf.addons.drawing.svg import SVGBackend
from ezdxf.enums import TextEntityAlignment

from app.models.diagram_revision import DiagramRevision
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import (
    UnifilarLayerInfo,
    UnifilarPreviewResponse,
    UnifilarRequest,
    UnifilarStringDetail,
    UnifilarTitleBlockData,
)
from app.services.bt_entry import review_entry
from app.services.utility_modules import BY_SLUG
from app.services.utility_modules.protocol import cad_errors
from app.services.concessionarias_rules import (
    ConcessionariaCadRule,
    get_concessionaria_rule,
    get_utility_diagram_models,
)
from app.services.pdf_service import _fmt_num
from app.services.normas_seed import utility_key_to_slug
from app.services.solar_engine import _select_module_spec, corrected_module_voc, plan_dc_strings
from engine.unifilar import EQUATORIAL_BT, FECOERGS_BT, REGIONAIS_BT, Layout, select_layout
from engine.unifilar.editor_manifest import ZoneRegistry
from engine.unifilar.blocks import CadDrawer, draw_sheet_frame_and_title_block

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
    "A1": (841.0, 594.0),
    "A2": (594.0, 420.0),
    "A3": (420.0, 297.0),
    "A4": (297.0, 210.0),
}


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _compute_strings(project: Project) -> list[UnifilarStringDetail]:
    """Lê as strings a partir do EngineeringResult único (sem recálculo divergente)."""
    sizing = project.sizing_details or {}
    dc_mm2 = project.dc_cable_section_mm2
    if dc_mm2 is None:
        dc_mm2 = sizing.get("dc_cable_section_mm2")
    if dc_mm2 is None or dc_mm2 <= 0:
        raise ValueError("Projeto sem dimensionamento do cabo CC")

    total_modules = int(project.module_count)
    if total_modules <= 0:
        raise ValueError("Projeto sem dimensionamento dos módulos")

    from app.services.engineering_engine import compute_engineering_result

    # Recalcular evita reutilizar strings sem validar as fichas vinculadas.
    from sqlalchemy.orm import object_session
    db = object_session(project) if isinstance(project, Project) else None
    eng = compute_engineering_result(project, db=db)
    return [
        UnifilarStringDetail(
            string_index=s.string_index,
            mppt_index=s.mppt_index,
            modules_in_series=s.modules_in_series,
            estimated_vmpp_v=s.vmpp_stc_v,
            estimated_voc_v=s.voc_stc_v,
            estimated_imp_a=s.imp_a,
            dc_cable_spec=s.dc_cable_spec,
            fuse_spec=s.fuse_spec,
        )
        for s in eng.strings
    ]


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
    config: dict,
) -> UnifilarTitleBlockData:
    sizing = project.sizing_details or {}
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_label = "220/380V" if nominal_v >= 380 else "127/220V"
    now = datetime.now(timezone.utc)

    return UnifilarTitleBlockData(
        stamp_header=rule.stamp_header,
        stamp_layout=rule.stamp_layout,
        company_name=(profile.company_name if profile and profile.company_name else "Empresa não informada"),
        company_cnpj=(profile.cnpj if profile and profile.cnpj else "Não informado"),
        engineer_name=(profile.engineer_name if profile and profile.engineer_name else "RT não informado"),
        professional_title=(profile.professional_title if profile and profile.professional_title else "Titulação não informada"),
        registration_number=(profile.registration_number if profile and profile.registration_number else "Não informado"),
        rnp=(profile.rnp if profile and profile.rnp else ""),
        uc_number=config.get("uc_number") or "",
        client_name=project.client_name or "Não informado",
        client_document=project.client_document or "Não informado",
        installation_address=project.installation_address or "Endereço não informado",
        system_power_label=(
            f"Inst. {_fmt_num(min(float(project.system_power_kwp or 0.0), float(project.inverter_power_kw or 0.0)), 2)} kW ({_fmt_num(project.system_power_kwp, 2)} kWp / {_fmt_num(project.inverter_power_kw, 2)} kW)"
            if rule.utility_key in ("CPFL Paulista", "CPFL Piratininga", "CPFL Santa Cruz", "RGE Sul")
            else f"{_fmt_num(project.system_power_kwp, 2)} kWp (CC) / {_fmt_num(project.inverter_power_kw, 2)} kW (CA)"
        ),
        utility_label=f"{rule.utility_key} · {project.connection_type} · {voltage_label}",
        norm_code=rule.norm_code,
        scale_label="S/ ESCALA",
        sheet_format=req.sheet_format,
        board_number="01/01",
        project_code=project.code or "",
        issue_date_br=now.strftime("%d/%m/%Y"),
    )


def _draw_simplified_unifilar(
    d: CadDrawer,
    project: Project,
    rule: ConcessionariaCadRule,
    visible_disconnect: bool,
) -> None:
    """Modo 1 — Unifilar Simplificado (fluxo principal para solicitação de acesso)."""
    sizing = project.sizing_details or {}
    v = sizing.get("bom", {}).get("values", {})
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    cond_count = 5 if is_three_phase else 3
    cond_label = "3F+N+T" if is_three_phase else ("2F+T" if project.connection_type == "Bifásico" else "F+N+T")
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"

    y_bus = 192.0
    y_pe = 148.0

    # 1. Arranjo Fotovoltaico (x = 62)
    d.zone("gerador_fv", "Gerador FV")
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

    d.zone("cabo_cc", "Cabeamento CC")
    # Cabo CC (Arranjo -> Inversor)
    d.wire(76, y_bus, 124, y_bus, "2-CABOS-CC", "bateria_eps", "entrada_cc")
    d.text(
        f"CC {project.dc_cable_section_mm2:g}mm² 1,8kV",
        100,
        y_bus + 4.5,
        height=2.0,
        layer="2-CABOS-CC",
        color_rgb=(220, 38, 38),
    )

    # 2. Inversor Interativo (x = 140)
    d.zone("inversor", "Inversor")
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

    d.zone("cabo_ca", "Cabeamento CA")
    # Cabo CA (Inversor -> Disjuntor CA)
    d.wire(156, y_bus, 190, y_bus, "3-CABOS-CA", "dr_idr_ddr", "saida_inversor", at=0.78)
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
    poles = sizing["breaker_poles"] if v else "3P" if is_three_phase else ("2P" if project.connection_type == "Bifásico" else "1P/2P")
    d.zone("disjuntor_fv", "Disjuntor FV")
    d.draw_breaker_symbol(
        198,
        y_bus,
        label_top=f"DISJ. CA {project.breaker_rating_a}A",
        label_bottom=f"Curva {v['curve']} {poles} {v['icu']:g}kA" if v else f"Curva C {poles} 6kA",
    )

    d.zone()
    # Cabo CA (Disjuntor -> QGBT)
    d.wire(206, y_bus, 240, y_bus, "3-CABOS-CA", "trafo", "antes_qgbt")

    # 4. Quadro Geral / QGBT (x = 252)
    d.zone("qgbt", "Quadro geral")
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
    d.zone()
    d.slot("chave_seccionadora_ca", 290, y_bus, "saida_qgbt")
    if visible_disconnect:
        d.line(264, y_bus, 282, y_bus, layer="3-CABOS-CA")
        d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
        d.draw_disconnect_switch(290, y_bus, label_top="SECC. VISÍVEL CA")
        d.text("(BLOQUEIO LOTO)", 290, y_bus - 5.2, height=1.75, layer="5-PROTECOES")
        d.zone()
        d.wire(298, y_bus, 319, y_bus, "3-CABOS-CA", "zero_grid_smart_meter", "saida_qgbt")
    else:
        d.wire(264, y_bus, 319, y_bus, "3-CABOS-CA", "zero_grid_smart_meter", "saida_qgbt", at=0.32)
        d.draw_conductor_ticks(292, y_bus, cond_count)

    d.zone("medicao", "Medição bidirecional")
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

    d.zone("rede", "Rede de distribuição")
    # 6. Rede da Concessionária (x = 384)
    d.wire(345, y_bus, 384, y_bus, "3-CABOS-CA", "medicao_indireta_tc_tp", "ramal_entrada")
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

    d.zone("aterramento", "Aterramento")
    # Linha de Aterramento (PE) ligando Inversor e QGBT à terra
    green = (16, 185, 129)
    d.line(140, y_bus - 16, 140, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(252, y_bus - 9, 252, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(140, y_pe, 252, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.draw_earth_symbol(196, y_pe - 5)
    d.text("ATERRAMENTO PE (NBR 5410)", 196, y_pe - 13, height=1.9, layer="6-TEXTOS")

    # Quadro Resumo Simplificado na base do canvas (y: 96..126)
    d.zone("quadro_resumo", group="quadros")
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
        (198, 276, "PROTEÇÃO CA", f"Disj. {project.breaker_rating_a}A {poles} Curva {v.get('curve','C')}"),
        (276, 344, "CABOS CA / CC", f"CA {project.ac_cable_section_mm2:g}mm² / CC {project.dc_cable_section_mm2:g}mm²"),
        (344, 402, "PADRÃO", f"{project.connection_type} {voltage_str}"),
    ]
    for c0, c1, title, val in summary_cols:
        if c0 > 32:
            d.line(c0, 96, c0, 114, layer="1-CARIMBO")
        d.text(title, c0 + 2.5, 109.5, height=1.7, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
        d.text(val, c0 + 2.5, 101.8, height=2.0, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)


def _voltage_drop_label(sizing: dict) -> str:
    drop = sizing.get("voltage_drop_percent")
    return f"ΔV = {drop:.2f}%" if drop is not None else "ΔV não informada"


def _dps_voltages(sizing: dict) -> tuple[str, str]:
    # Projetos anteriores aos campos estruturados mantêm o texto calculado pela engine.
    source = sizing.get("dps_specification") or ""
    ac = re.search(r"CA \(([^ /)]+)", source)
    dc = re.search(r"CC \(([^)]+)", source)
    return (sizing.get("dps_ac_voltage", ac[1] if ac else ""),
            sizing.get("dps_dc_voltage", dc[1] if dc else "").removesuffix(" DC"))


def _draw_complete_unifilar(
    d: CadDrawer,
    project: Project,
    rule: ConcessionariaCadRule,
    strings: list[UnifilarStringDetail],
    include_string_box: bool,
    visible_disconnect: bool,
) -> None:
    """Modo 2 — Unifilar Completo conforme ABNT NBR 16690 (Strings, String Box CC, Proteções CA, Condutores e Aterramento)."""
    sizing = project.sizing_details or {}
    v = sizing.get("bom", {}).get("values", {})
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    cond_count = 5 if is_three_phase else 3
    cond_label = "3F+N+T" if is_three_phase else ("2F+T" if project.connection_type == "Bifásico" else "F+N+T")
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"
    conduit_ac = _conduit_diameter_mm(project.ac_cable_section_mm2, is_three_phase)
    voltage_drop = _voltage_drop_label(sizing)
    fdi = sizing.get("fdi_percent")
    poles = sizing["breaker_poles"] if v else "3P" if is_three_phase else ("2P" if project.connection_type == "Bifásico" else "1P/2P")
    dps_ac_v, dps_dc_v = _dps_voltages(sizing)
    green = (16, 185, 129)

    y_bus = 200.0
    y_pe = 114.0

    # Resumo elétrico da engine, sem valores nominais definidos no desenho.
    d.zone("quadro_dimensionamento", "Resumo elétrico", group="quadros")
    ac_current = sizing.get("nominal_ac_current_a")
    summary = [f"{project.module_count} × {project.module_power_wp} Wp",
               sizing.get("module_model"), sizing.get("breaker_specification")]
    if ac_current is not None:
        summary.append(f"Corrente CA {ac_current:g} A")
    d.text("   |   ".join(value for value in summary if value), 30, 268.5, height=1.9,
           align=TextEntityAlignment.MIDDLE_LEFT)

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
        d.zone(f"string_{s_detail.string_index}", f"String {s_detail.string_index} · MPPT {s_detail.mppt_index}", kind="string_fv")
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
        d.zone()
        target_x = 99.5 if include_string_box else 156.0
        d.line(57, sy, target_x, sy, layer="2-CABOS-CC")

    d.zone("cabo_cc", "Cabeamento CC")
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
    d.slot("string_box_cc", 119.5, sum(str_ys)/len(str_ys), "entrada_cc")
    if include_string_box:
        d.zone("string_box_cc", "String Box CC")
        sb_y_min = min(str_ys) - 16
        sb_y_max = max(str_ys) + 18
        d.rect(95, sb_y_min, 49, sb_y_max - sb_y_min, layer="5-PROTECOES", linetype="DASHED")
        d.text(f"STRING BOX CC {v['inputs']}E/{v['outputs']}S" if v else "STRING BOX CC (IP65)", 119.5, sb_y_max + 3.5, height=2.0, layer="5-PROTECOES", color_rgb=(180, 83, 9))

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
        d.draw_spd_symbol(115, min(str_ys), y_pe, f"DPS CC {dps_dc_v}", cable_layer="2-CABOS-CC")

    d.zone()
    # Barramento coletor CC na entrada do Inversor
    if len(str_ys) > 1:
        d.line(156, min(str_ys), 156, max(str_ys), layer="2-CABOS-CC")
    d.wire(156, y_bus, 163, y_bus, "2-CABOS-CC", "bateria_eps", "entrada_cc")

    # ===== 3. INVERSOR INTERATIVO COMPLETO (x = 180) =====
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(180, y_bus, size=34)
    d.multiline_text(
        [
            "INVERSOR ON-GRID",
            project.inverter_model,
            f"{_fmt_num(project.inverter_power_kw, 2)} kW CA · {voltage_str} · 60 Hz",
            f"FDI {fdi:.0f}% · NBR IEC 62116" if fdi is not None else "NBR IEC 62116",
        ],
        180,
        y_bus + 35,
        height=min(1.8, 65 / max(1, len(project.inverter_model))),
        line_gap=3.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    d.zone()
    # Aterramento da carcaça do inversor
    d.line(180, y_bus - 17, 180, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)

    # Saída CA do Inversor -> Quadro de Proteção CA
    d.wire(197, y_bus, 212, y_bus, "3-CABOS-CA", "trafo", "saida_inversor")

    # ===== 4. PROTEÇÕES CA (QUADRO CA — x: 212..266) =====
    d.zone("protecao_ca", "Proteção CA")
    qca_w = 55.0 if visible_disconnect else 46.0
    d.rect(212, 152, qca_w, 72, layer="5-PROTECOES", linetype="DASHED")
    d.text(v.get("board", "PROTEÇÃO CA (STRING BOX CA)"), 212 + qca_w / 2, 227.5, height=1.9, layer="5-PROTECOES", color_rgb=(180, 83, 9))

    d.zone("disjuntor_fv", "Disjuntor FV")
    d.draw_breaker_symbol(
        226,
        y_bus,
        label_top=f"DJ {project.breaker_rating_a}A {poles}",
        label_bottom=f"Curva {v['curve']} {v['icu']:g}kA" if v else "",
    )
    d.line(212, y_bus, 218, y_bus, layer="3-CABOS-CA")

    d.zone()
    d.slot("chave_seccionadora_ca", 253, y_bus, "quadro_ca")
    if visible_disconnect:
        d.wire(234, y_bus, 245.5, y_bus, "3-CABOS-CA", "rele_protecao", "quadro_ca")
        d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
        d.draw_disconnect_switch(253, y_bus, label_top="SECC. CA")
        d.text("LOTO", 253, y_bus - 4.8, height=1.6, layer="5-PROTECOES")
        d.line(260.5, y_bus, 267, y_bus, layer="3-CABOS-CA")
        dps_ca_x = 232.0
        qca_right = 267.0
    else:
        d.wire(234, y_bus, 258, y_bus, "3-CABOS-CA", "rele_protecao", "quadro_ca", at=.34)
        dps_ca_x = 235.0
        qca_right = 258.0

    d.zone("dps_ca", "DPS CA")
    # DPS Classe II CA derivado para PE
    if v and v["ac_in"] != "Não":
        d.text(f"DPS CA {v['ac_in']} integrado", 180, 166, height=1.6, layer="5-PROTECOES")
    else:
        d.draw_spd_symbol(dps_ca_x, y_bus, y_pe, f"DPS CA {dps_ac_v}", cable_layer="3-CABOS-CA")
    if v and v["dr"]!="Sem DR":
        d.zone("dr_idr_ddr", "Proteção diferencial")
        d.text(f"{v['dr']} {v['dr_type']} {v['dr_ma']} mA", 236, 215, height=1.65, layer="5-PROTECOES")

    # ===== 5. CONDUTORES CA + ELETRODUTO (QCA -> QGBT) =====
    qgbt_x = 304.0
    d.zone("cabo_ca", "Cabeamento CA")
    d.wire(qca_right, y_bus, qgbt_x - 11, y_bus, "3-CABOS-CA", "dr_idr_ddr", "antes_qgbt", at=0.24)
    mid_ca_x = (qca_right + (qgbt_x - 11)) / 2
    d.draw_conductor_ticks(mid_ca_x, y_bus, cond_count)
    d.multiline_text(
        [
            f"CA {project.ac_cable_section_mm2:g}mm² ({cond_label})",
            v["ac_insulation"] if v else f"PVC 750V · Ø{conduit_ac}mm",
            voltage_drop,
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
    d.zone("qgbt", "Quadro geral")
    d.draw_qgbt_symbol(qgbt_x, y_bus, w=22, h=16)
    d.text("QGBT", qgbt_x - 10.5, y_bus + 11.8, height=2.1, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    # Derivação para cargas internas
    d.zone("cargas", "Cargas da UC")
    d.line(qgbt_x, y_bus + 8, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.line(qgbt_x - 2.0, y_bus + 25.5, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.line(qgbt_x + 2.0, y_bus + 25.5, qgbt_x, y_bus + 29, layer="3-CABOS-CA")
    d.text("CARGAS DA UC", qgbt_x, y_bus + 33, height=1.9, layer="6-TEXTOS")
    d.zone()
    # Aterramento do QGBT ao barramento PE
    d.line(qgbt_x, y_bus - 8, qgbt_x, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)

    # ===== 7. PADRÃO DE ENTRADA / DPG (x = 337) =====
    d.wire(qgbt_x + 11, y_bus, 329, y_bus, "3-CABOS-CA", "zero_grid_smart_meter", "saida_qgbt")
    d.zone("disjuntor_geral", "Disjuntor geral")
    d.draw_breaker_symbol(
        337,
        y_bus,
        label_height=1.65,
        label_top=rule.main_breaker_label.split("\n")[0],
        label_bottom=rule.main_breaker_label.split("\n")[-1] if "\n" in rule.main_breaker_label else "Padrão BT",
    )

    d.zone("medicao", "Medição bidirecional")
    # ===== 8. MEDIDOR BIDIRECIONAL (x = 366) =====
    d.wire(345, y_bus, 355.0, y_bus, "3-CABOS-CA", "medicao_indireta_tc_tp", "entrada_medicao")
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
    d.zone("placa_medidor", "Placa de medição", kind="placa", locked=True)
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

    d.zone("rede", "Rede de distribuição")
    # ===== 9. REDE BT CONCESSIONÁRIA (x = 395) =====
    d.wire(377.0, y_bus, 395, y_bus, "3-CABOS-CA", "trafo", "ramal_entrada")
    d.draw_grid_symbol(395, y_bus)
    d.multiline_text(
        [
            f"REDE BT {rule.utility_key.upper()}",
            f"{voltage_str} · 60Hz",
        ],
        406,
        y_bus + 38,
        height=1.8,
        line_gap=3.0,
        align=TextEntityAlignment.MIDDLE_RIGHT,
    )

    d.zone("aterramento", "Aterramento")
    # ===== 10. MALHA DE ATERRAMENTO & BEP (y = 114) =====
    # Equipotencialização da estrutura metálica dos módulos até o BEP
    d.line(48, min(str_ys) - 7, 48, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.line(48, y_pe, qgbt_x - 5, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green)
    d.rect(qgbt_x - 5, y_pe - 3, 10, 6, layer="3-CABOS-CA", color_rgb=green)
    d.text("BEP", qgbt_x + 7.5, y_pe, height=1.8, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.line(qgbt_x, y_pe - 3, qgbt_x, y_pe - 10, layer="3-CABOS-CA", color_rgb=green)
    d.draw_earth_symbol(qgbt_x, y_pe - 15)
    d.text(
        protection(v)[2] if v else "MALHA DE ATERRAMENTO PE — VERIFICAR PROJETO DE ATERRAMENTO",
        172,
        y_pe - 6.5,
        height=1.85,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )


def _draw_multifilar_diagram(
    d: CadDrawer,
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
    v = sizing.get("bom", {}).get("values", {})
    is_three_phase = "Trifásico" in str(sizing.get("inverter_phase") or project.connection_type)
    is_two_phase = (not is_three_phase) and project.connection_type == "Bifásico"
    nominal_v = int(sizing.get("nominal_voltage_v") or (rule.v_tri if is_three_phase else rule.v_mono))
    voltage_str = "220/380V" if nominal_v >= 380 else "127/220V"
    dc_mm2 = project.dc_cable_section_mm2
    ac_mm2 = project.ac_cable_section_mm2
    conduit_ac = _conduit_diameter_mm(ac_mm2, is_three_phase)
    voltage_drop = _voltage_drop_label(sizing)
    dps_ac_v, dps_dc_v = _dps_voltages(sizing)
    poles_label = sizing["breaker_poles"] if v else "3P" if is_three_phase else ("2P" if is_two_phase else "1P")
    needs_fuse = v["fuse"] != "Sem fusível" if v else len(strings) > max(1, int(sizing.get("inverter_mppt_count") or 2))

    red_cc = (220, 38, 38)       # +CC Vermelho (NBR 16690)
    dark_cc = (30, 41, 59)       # -CC Preto (NBR 16690)
    l1_col = (15, 23, 42)        # L1 Preto (NBR 5410)
    l2_col = (146, 64, 14)       # L2 Marrom (NBR 5410)
    l3_col = (109, 40, 217)      # L3 Roxo/Cinza (NBR 5410)
    neutral_col = (2, 132, 199)  # Neutro Azul Claro (NBR 5410)
    green_pe = (16, 185, 129)    # PE Verde (NBR 5410)
    amber_prot = (180, 83, 9)    # Proteções

    # ===== 0. LEGENDA DE CONDUTORES MULTIFILAR (ABNT NBR 5410 / NBR 16690) =====
    d.zone("legenda", "Legenda de condutores", group="quadros")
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
    d.zone("gerador_fv", "Gerador FV")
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
        d.zone(f"string_{st.string_index}", f"String {st.string_index} · MPPT {st.mppt_index}", kind="string_fv")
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
        d.zone()
        target_x = str_box_left if include_string_box else inv_left
        d.line(58, y_pos, target_x, y_pos, layer="2-CABOS-CC", color_rgb=red_cc)
        d.line(58, y_neg, target_x, y_neg, layer="2-CABOS-CC", color_rgb=dark_cc)

    d.zone("cabo_cc", "Cabeamento CC")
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
    d.slot("string_box_cc", (str_box_left+str_box_right)/2, sum(str_ys)/len(str_ys), "entrada_cc")
    if include_string_box:
        d.zone("string_box_cc", "String Box CC")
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
        d.text(dps_dc_v or "II", 140.0, dps_cc_top - 6.2, height=1.15, layer="5-PROTECOES", color_rgb=amber_prot)
        # Descarga do DPS CC para barramento PE
        d.line(140.0, dps_cc_top - 9.0, 140.0, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)
        d.text("SECC. CC 2P", 118, sb_bottom + 3.0, height=1.4, layer="6-TEXTOS")
    else:
        d.zone("protecao_integrada", "Proteção integrada")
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
    d.zone("inversor", "Inversor")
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

    if v and is_two_phase:
        ac_conductors = [wire for wire in ac_conductors if wire[0] != "N"]
    if v and v["poles"] == len(ac_conductors):
        ac_conductors = [(name,y,col,True) for name,y,col,_ in ac_conductors]
    phase_ys = [y for _, y, _, is_p in ac_conductors if is_p]

    # Rótulos dos bornes CA à direita do inversor
    for cname, cy_wire, col, _ in ac_conductors:
        d.text(cname, inv_right - 1.5, cy_wire, height=1.45, layer="3-CABOS-CA", align=TextEntityAlignment.MIDDLE_RIGHT, color_rgb=col)

    # ===== 5. QUADRO DE PROTEÇÃO CA — QCA MULTIFILAR (x: 214..280) =====
    qca_left = 214.0
    qca_right = 280.0 if visible_disconnect else 268.0
    d.zone("protecao_ca", "Proteção CA")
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
    d.slot("chave_seccionadora_ca", dsv_x, sum(phase_ys)/len(phase_ys), "quadro_ca")

    d.zone()
    # Traça cada condutor CA individual do Inversor até QGBT / Medidor / Rede
    for idx, (cname, cy_wire, col, is_phase) in enumerate(ac_conductors):
        if is_phase:
            # Inversor -> Disjuntor CA (polo individual)
            d.line(inv_right, cy_wire, brk_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)
            # Contato do polo do disjuntor CA
            d.zone("disjuntor_fv", "Disjuntor FV")
            d.line(brk_x - 5.5, cy_wire, brk_x - 3.0, cy_wire, layer="5-PROTECOES")
            d.line(brk_x - 4.0, cy_wire - 1.0, brk_x - 2.0, cy_wire + 1.0, layer="5-PROTECOES")
            d.line(brk_x - 4.0, cy_wire + 1.0, brk_x - 2.0, cy_wire - 1.0, layer="5-PROTECOES")
            d.line(brk_x - 3.0, cy_wire, brk_x + 3.0, cy_wire + 3.8, layer="5-PROTECOES")
            d.circle(brk_x + 3.0, cy_wire, 0.7, layer="5-PROTECOES")
            d.line(brk_x + 3.0, cy_wire, brk_x + 5.5, cy_wire, layer="5-PROTECOES")

            d.zone()
            if visible_disconnect:
                d.line(brk_x + 5.5, cy_wire, dsv_x - 5.0, cy_wire, layer="3-CABOS-CA", color_rgb=col)
                # Polo da Seccionadora Visível CA (LOTO)
                d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
                d.circle(dsv_x - 3.0, cy_wire, 0.65, layer="5-PROTECOES")
                d.line(dsv_x - 3.0, cy_wire, dsv_x + 2.8, cy_wire + 3.4, layer="5-PROTECOES")
                d.circle(dsv_x + 3.0, cy_wire, 0.65, layer="5-PROTECOES")
                d.zone()
                d.line(dsv_x + 3.0, cy_wire, dpg_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)
            else:
                d.line(brk_x + 5.5, cy_wire, dpg_x - 5.5, cy_wire, layer="3-CABOS-CA", color_rgb=col)

            # Polo do Disjuntor Geral de Entrada (DPG) dentro do Padrão/QGBT
            d.zone("disjuntor_geral", "Disjuntor geral")
            d.line(dpg_x - 5.5, cy_wire, dpg_x - 3.0, cy_wire, layer="5-PROTECOES")
            d.line(dpg_x - 4.0, cy_wire - 1.0, dpg_x - 2.0, cy_wire + 1.0, layer="5-PROTECOES")
            d.line(dpg_x - 4.0, cy_wire + 1.0, dpg_x - 2.0, cy_wire - 1.0, layer="5-PROTECOES")
            d.line(dpg_x - 3.0, cy_wire, dpg_x + 3.0, cy_wire + 3.8, layer="5-PROTECOES")
            d.circle(dpg_x + 3.0, cy_wire, 0.7, layer="5-PROTECOES")
            d.zone()
            d.line(dpg_x + 3.0, cy_wire, meter_left, cy_wire, layer="3-CABOS-CA", color_rgb=col)
        else:
            # Neutro passa contínuo sem interrupção de disjuntor monopolar/bipolar/tripolar
            d.line(inv_right, cy_wire, meter_left, cy_wire, layer="3-CABOS-CA", color_rgb=col)

        # Saída do medidor até a Rede BT da Concessionária
        d.zone("rede", "Rede de distribuição")
        d.line(meter_right, cy_wire, grid_x, cy_wire, layer="3-CABOS-CA", color_rgb=col)
        d.circle(grid_x, cy_wire, 0.9, layer="3-CABOS-CA", color_rgb=col)
        d.text(cname, grid_x + 2.2, cy_wire, height=1.55, layer="3-CABOS-CA", align=TextEntityAlignment.MIDDLE_LEFT, color_rgb=col)

        d.zone()
        # Derivação individual para DPS Classe II CA (cada fase + neutro -> DPS -> PE)
        tap_x = dps_x_start + idx * 4.5
        d.circle(tap_x, cy_wire, 0.65, layer="3-CABOS-CA", color_rgb=col)
        d.line(tap_x, cy_wire, tap_x, 166.0, layer="3-CABOS-CA", color_rgb=col)

    # Acoplamento mecânico dos polos do Disjuntor CA no QCA
    if len(phase_ys) > 1:
        d.zone("disjuntor_fv", "Disjuntor FV")
        d.line(brk_x, max(phase_ys) + 1.9, brk_x, min(phase_ys) + 1.9, layer="5-PROTECOES", linetype="DASHED")
        d.zone("disjuntor_geral", "Disjuntor geral")
        d.line(dpg_x, max(phase_ys) + 1.9, dpg_x, min(phase_ys) + 1.9, layer="5-PROTECOES", linetype="DASHED")
        if visible_disconnect:
            d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
            d.line(dsv_x, max(phase_ys) + 1.7, dsv_x, min(phase_ys) + 1.7, layer="5-PROTECOES", linetype="DASHED")

    d.zone("disjuntor_fv", "Disjuntor FV")
    d.multiline_text(
        [f"DJ CA {poles_label}", f"{project.breaker_rating_a}A · Curva {v.get('curve','C')}"],
        brk_x,
        175.0,
        height=1.45,
        line_gap=2.4,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=amber_prot,
    )
    if visible_disconnect:
        d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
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

    d.zone("dps_ca", "DPS CA")
    # Bloco modular DPS Classe II CA (conectado a todos os condutores + descarga ao PE)
    dps_w = max(14.0, len(ac_conductors) * 4.5 + 3.0)
    dps_mid_x = dps_x_start + (len(ac_conductors) - 1) * 2.25
    d.rect(dps_x_start - 2.5, 155.0, dps_w, 11.0, layer="5-PROTECOES")
    d.text(f"DPS CA {v.get('ac_class','II')}", dps_mid_x, 162.5, height=1.45, layer="5-PROTECOES", color_rgb=amber_prot)
    d.text(f"{len(ac_conductors)}P {dps_ac_v}", dps_mid_x, 158.2, height=1.35, layer="5-PROTECOES", color_rgb=amber_prot)
    d.line(dps_mid_x, 155.0, dps_mid_x, y_pe, layer="3-CABOS-CA", linetype="DASHED", color_rgb=green_pe)

    d.zone("cabo_ca", "Cabeamento CA")
    # Rótulo dos condutores CA entre QCA e QGBT
    d.multiline_text(
        [
            f"CA {ac_mm2:g}mm² ({len(ac_conductors)}+PE)",
            f"{v['ac_insulation']} · {voltage_drop}" if v else f"PVC 750V · Ø{conduit_ac}mm · {voltage_drop}",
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
    d.zone("qgbt", "Quadro geral")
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
    d.zone("disjuntor_geral", "Disjuntor geral")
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

    d.zone("medicao", "Medição bidirecional")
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
    d.zone("placa_medidor", "Placa de medição", kind="placa", locked=True)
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
    d.zone("rede", "Rede de distribuição")
    # Etiqueta Rede BT Concessionária
    d.multiline_text(
        ["REDE BT", rule.short_name.upper()[:16], f"{voltage_str} · 60Hz"],
        396,
        173.0,
        height=1.45,
        line_gap=2.5,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    d.zone("aterramento", "Aterramento")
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
        protection(v)[2] if v else "BARRAMENTO PE / BEP — VERIFICAR PROJETO DE ATERRAMENTO",
        172,
        y_pe - 6.8,
        height=1.7,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )


def _bt_sheet_reasons(project, req, strings, config) -> list[str]:
    """Condições do recorte BT que falharam, nomeadas (fallback nunca silencioso)."""
    s = project.sizing_details or {}
    fields = ("module_model", "inverter_phase", "nominal_voltage_v", "nominal_ac_current_a",
              "design_ac_current_a", "breaker_specification", "ac_cable_specification",
              "dc_cable_specification", "dps_specification", "dps_ac_voltage", "dps_dc_voltage")
    from app.services.canonical_source import is_grupo_b_subgroup

    reasons: list[str] = []
    if not req.include_string_box:
        reasons.append("proteção CC externa (string box) desligada/ausente — a prancha "
                       "registrada desenha String Box CC externa")
    if not is_grupo_b_subgroup(config.get("subgroup")):
        reasons.append(f"subgrupo {config.get('subgroup')!r} fora do recorte Grupo B da prancha")
    for key, label in (("zero_grid", "zero grid/controle de exportação"), ("scrpi", "SCRPI"),
                       ("bess", "BESS/bateria"), ("indirect_metering", "medição indireta")):
        if config.get(key):
            reasons.append(f"{label} presente, fora do recorte da prancha registrada")
    if s.get("inverter_type") != "string":
        reasons.append(f"tipo de inversor {s.get('inverter_type')!r} fora do recorte "
                       "(1 inversor string)")
    if s.get("inverter_quantity") != 1:
        reasons.append(f"quantidade de inversores {s.get('inverter_quantity')!r} fora do "
                       "recorte (1 inversor)")
    if not (0 < (project.inverter_power_kw or 0) <= 75):
        reasons.append(f"potência do inversor {project.inverter_power_kw} kW fora do recorte BT (≤ 75 kW)")
    if not (0 < (project.system_power_kwp or 0) <= 75):
        reasons.append(f"potência do arranjo {project.system_power_kwp} kWp fora do recorte BT (≤ 75 kWp)")
    mppt = s.get("inverter_mppt_count") or 0
    if not (1 <= len(strings) <= min(4, mppt)):
        reasons.append(f"{len(strings)} string(s) para {mppt} MPPT(s) — recorte exige "
                       "1 string por MPPT, no máximo 4")
    if (project.connection_type == "Trifásico") != ("Trifásico" in (s.get("inverter_phase") or "")):
        reasons.append(f"fase do inversor {s.get('inverter_phase')!r} incompatível com "
                       f"ligação {project.connection_type!r}")
    missing = [k for k in fields if not s.get(k)]
    if missing:
        reasons.append("dimensionamento sem " + ", ".join(missing) +
                       " (redimensionar o projeto para preencher)")
    drops = [k for k in ("voltage_drop_percent", "dc_voltage_drop_percent") if s.get(k) is None]
    if drops:
        reasons.append("dimensionamento sem " + ", ".join(drops))
    flags = [k for k in ("phase_compatible", "voc_within_limit", "mppt_current_compatible")
             if s.get(k) is not True]
    if flags:
        reasons.append("verificação(ões) não aprovada(s) no dimensionamento: " + ", ".join(flags))
    return reasons


def _supports_bt_sheet(project, req, strings, config):
    """Recorte validado. Não aplicar a outros modos de geração ou fichas legadas."""
    return not _bt_sheet_reasons(project, req, strings, config)


def _layout_trap_reasons(project, req, strings, config, *, slug, module, layout,
                         visible_disconnect, tri_errors, utility_key) -> list[str]:
    """2ª trava: motivos nomeados para derrubar um renderer já selecionado."""
    reasons: list[str] = list(tri_errors or [])
    reasons.extend(_bt_sheet_reasons(project, req, strings, config))
    if slug in FECOERGS_BT:
        if project.connection_type == "Monofásico" and project.inverter_power_kw > 8:
            reasons.append(f"monofásico com inversor de {project.inverter_power_kw} kW acima "
                           "do recorte FECOERGS (≤ 8 kW)")
        for key in ("off_grid", "coupling_transformer", "multiple_units", "emuc"):
            if config.get(key):
                reasons.append(f"{key} presente, fora do recorte FECOERGS")
    if slug == "cerbranorte":
        if project.inverter_power_kw > 65:
            reasons.append(f"inversor de {project.inverter_power_kw} kW acima do recorte "
                           "Cerbranorte (≤ 65 kW)")
        if config.get("entrance_breaker_a") == 125:
            reasons.append("disjuntor geral de 125 A fora do recorte Cerbranorte")
    if slug == "hidropan" and (
        max(project.system_power_kwp, project.inverter_power_kw) > 15
        or (project.sizing_details or {}).get("nominal_ac_current_a", 0) > 40
    ):
        reasons.append("potência/corrente acima do recorte Hidropan (≤ 15 kW e ≤ 40 A)")
    if slug == "dcelt" and not (
        (project.connection_type == "Monofásico"
         and max(project.system_power_kwp, project.inverter_power_kw) <= 5)
        or (project.connection_type == "Trifásico"
            and min(project.system_power_kwp, project.inverter_power_kw) > 10)
    ):
        reasons.append(f"combinação {project.connection_type} / "
                       f"{project.system_power_kwp} kWp fora do recorte Dcelt estudado")
    spec_disconnect = bool((layout.spec or {}).get("topologia", {}).get("seccionadora_visivel"))
    if (not getattr(module, "HANDLES_OWN_DISCONNECT_LAYOUT", False)
            and visible_disconnect != spec_disconnect):
        reasons.append(
            "seccionadora CA visível "
            + ("presente" if visible_disconnect else "ausente")
            + " diverge da prancha registrada ("
            + ("com" if spec_disconnect else "sem") + " seccionadora visível)"
        )
    if module and (project.status != "modelo"
                   or (slug == "energisa-sul-sudeste" and project.connection_type == "Monofásico")):
        reasons.extend(module.scope_errors(project, code_for(module, slug), config))
    if utility_key == "Equatorial":
        reasons.append("concessionária legada 'Equatorial' sem distribuidora específica "
                       "selecionada")
    if slug in EQUATORIAL_BT:
        if config.get("entrance_environment") == "rural":
            reasons.append("entrada rural fora do recorte Equatorial BT")
        if (config.get("consumer_class") or "").startswith("B2"):
            reasons.append("classe B2 fora do recorte Equatorial BT")
        for key in ("coupling_transformer", "reticulado", "spot", "rural", "off_grid"):
            if config.get(key):
                reasons.append(f"{key} presente, fora do recorte Equatorial BT")
    studied = (layout.spec or {}).get("topologia", {}).get("rede_fn_ff")
    if studied:
        if config.get("grid_voltage") not in (None, "", studied):
            reasons.append(f"rede {config.get('grid_voltage')} V diverge da rede estudada "
                           f"{studied} V")
        nominal = (project.sizing_details or {}).get("nominal_voltage_v")
        expected = int(studied.split("/")[0 if project.connection_type == "Monofásico" else 1])
        if nominal != expected:
            reasons.append(f"tensão nominal do inversor {nominal} V diverge da rede "
                           f"estudada {studied} V (esperado {expected} V)")
    return reasons


def layout_fallback_motivo(project, config: dict | None = None) -> str | None:
    """Motivo do fallback para a Revisão final, sem gerar a prancha.

    Só quando havia prancha específica esperada (ficha conforme_texto_norma);
    distribuidora genérica/pendente já tem pendência própria de escopo.
    """
    try:
        canonical = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
        slug = utility_key_to_slug(canonical.utility_key)
        sheet = canonical.default_sheet
        layout = select_layout(slug, "complete", sheet, project.connection_type)
        if (layout.spec or {}).get("tipo_evidencia") != "conforme_texto_norma":
            return None
        if not layout.render:
            return layout.motivo_fallback
        cfg = {**(project.homologation_config or {}), **(config or {})}
        for key in ("uc_number", "consumer_class", "subgroup", "grid_voltage"):
            if not cfg.get(key) and getattr(project, key, None):
                cfg[key] = getattr(project, key)
        sizing = project.sizing_details or {}
        v = sizing.get("bom", {}).get("values", {})
        include_box = v["topology"] == "String Box CC externa" if v else True
        visible = v["disconnect"] == "Sim" if v else canonical.requires_visible_ac_disconnect
        if v:
            cfg.update(zero_grid=cfg.get("zero_grid") or v["zero"],
                       bess=cfg.get("bess") or v["battery"] == "Sim",
                       indirect_metering=cfg.get("indirect_metering")
                       or v["entrance"] == "Medição indireta TC/TP",
                       coupling_transformer=cfg.get("coupling_transformer")
                       or "Transformador" in v["entrance"])
        req = UnifilarRequest(mode="complete", sheet_format=sheet, include_string_box=include_box)
        reasons = _layout_trap_reasons(
            project, req, _compute_strings(project), cfg, slug=slug,
            module=BY_SLUG.get(slug), layout=layout, visible_disconnect=visible,
            tri_errors=[], utility_key=project.utility_company,
        )
        if slug in REGIONAIS_BT and project.status != "modelo":
            reasons.append("referência regional apenas de estudo, sem prancha de protocolo")
        if not reasons:
            return None
        return f"Prancha específica de {slug} não aplicada: " + "; ".join(reasons) + "."
    except Exception:
        return None


def generate_unifilar_bundle(
    project: Project,
    profile: TechnicalProfile | None,
    req: UnifilarRequest,
    *, config_override: dict | None = None, editor: ZoneRegistry | None = None,
    neo_review_digest: str | None = None,
) -> tuple[bytes, UnifilarPreviewResponse]:
    """
    Gera o arquivo DXF nativo (`ezdxf`) com 7 layers organizados (Unifilar Simplificado,
    Unifilar Completo NBR 16690 ou Multifilar Completo NBR 5410/16690) e pré-visualização SVG.
    """
    utility_key = req.utility_override or project.utility_company
    rule = get_concessionaria_rule(utility_key)
    canonical = get_concessionaria_rule(utility_key, preserve_legacy_key=False)
    slug = utility_key_to_slug(canonical.utility_key)
    if (canonical.default_sheet == "A1"
            and (req.mode == "complete" or (slug in BY_SLUG and req.mode == "multifilar"))):
        # Único formato com renderer registrado (ex.: Energisa NDU 013 em A1):
        # pedir A3 na tela não pode derrubar para a base universal em silêncio.
        req = req.model_copy(update={"sheet_format": "A1"})
    module = BY_SLUG.get(slug)
    layout = select_layout(slug, req.mode, req.sheet_format, project.connection_type)
    pending = (layout.spec or {}).get("pendencia_normativa") if layout.evidence == "pendente_documento" else None
    # Recortes históricos ou com divergências só podem orientar os ensaios da Biblioteca.
    regional = slug in REGIONAIS_BT
    if regional and project.status != "modelo" and layout.render:
        layout = Layout(slug, "base_universal_pendente", layout.spec, motivo_fallback=(
            f"Prancha específica de {slug} não aplicada: referência regional apenas de "
            "estudo, sem prancha de protocolo para este projeto."
        ))
    if regional and not layout.render:
        pending = "Referência regional de estudo. Confirmar norma e padrão antes do protocolo."
    if pending:
        # Preservar os dados originais da regra no cadastro, sem atribuir a norma do grupo à UC.
        universal = get_concessionaria_rule("UNIVERSAL_ABNT")
        rule = replace(rule, norm_code=universal.norm_code, stamp_header=universal.stamp_header,
                       stamp_layout=universal.stamp_layout, mandatory_notes=("Modelo Universal. " + pending,),
                       main_breaker_label=universal.main_breaker_label, meter_label=universal.meter_label,
                       entrance_pattern_label=universal.entrance_pattern_label,
                       warning_plaque_text=universal.warning_plaque_text)
    strings = _compute_strings(project)
    config = {**(project.homologation_config or {}), **(config_override or {})}
    for _key in ("uc_number", "consumer_class", "subgroup", "grid_voltage"):
        if not config.get(_key) and getattr(project, _key, None):
            config[_key] = getattr(project, _key)
    title_block = _build_title_block_data(project=project, profile=profile, rule=rule, req=req, config=config)

    visible_disconnect = (
        req.force_visible_ac_disconnect
        if req.force_visible_ac_disconnect is not None
        else rule.requires_visible_ac_disconnect
    )
    if regional and layout.render and req.force_visible_ac_disconnect is None:
        visible_disconnect = layout.spec["topologia"]["seccionadora_visivel"]
    sizing = project.sizing_details or {}
    v = sizing.get("bom", {}).get("values", {})
    if v:
        visible_disconnect = v["disconnect"] == "Sim"
        req = req.model_copy(update={"include_string_box": v["topology"] == "String Box CC externa"})
        config.update(zero_grid=config.get("zero_grid") or v["zero"],
                      bess=config.get("bess") or v["battery"] == "Sim",
                      indirect_metering=config.get("indirect_metering") or v["entrance"] == "Medição indireta TC/TP",
                      coupling_transformer=config.get("coupling_transformer") or "Transformador" in v["entrance"])
    tri_errors = (module.trifilar_errors(project, strings, visible_disconnect, config.get("ac_spd_side"))
                  if module and hasattr(module, "trifilar_errors") and req.mode == "multifilar" else [])
    if layout.render:
        trap_reasons = _layout_trap_reasons(
            project, req, strings, config, slug=slug, module=module, layout=layout,
            visible_disconnect=visible_disconnect, tri_errors=tri_errors,
            utility_key=utility_key,
        )
        if trap_reasons:
            layout = Layout(slug, "base_universal_pendente", layout.spec, motivo_fallback=(
                f"Prancha específica de {slug} não aplicada: " + "; ".join(trap_reasons) + "."
            ))
    if module and getattr(module, "STRICT_STUDY_BLOCKING", False) and not layout.render:
        pending = module.ID + " · base universal, sem desenho validado para esta combinação."
        universal = get_concessionaria_rule("UNIVERSAL_ABNT")
        rule = replace(universal, mandatory_notes=(pending,))
        title_block = _build_title_block_data(project=project, profile=profile, rule=rule, req=req, config=config)
    if not layout.render and layout.motivo_fallback:
        nota_motivo = "BASE UNIVERSAL DE ESTUDO — " + layout.motivo_fallback
        if nota_motivo not in rule.mandatory_notes:
            rule = replace(rule, mandatory_notes=(nota_motivo, *rule.mandatory_notes))
    if layout.render:
        title_block.stamp_layout = layout.spec["carimbo"]["id"]
        title_block.stamp_header = layout.spec["nome_oficial"]
        title_block.norm_code = layout.spec["referencia_prancha"]
        title_block.utility_label = f"{rule.utility_key} · {project.connection_type} · {project.sizing_details['nominal_voltage_v']} V no inversor"
    if req.mode == "simplified":
        mode_label = "Unifilar Simplificado"
    elif req.mode == "multifilar":
        mode_label = ("Trifilar de estudo · NDU 013.04" if module and layout.render else "Multifilar Completo (NBR 5410 / NBR 16690)")
    else:
        mode_label = "Unifilar Completo (NBR 16690)"

    models = get_utility_diagram_models(rule)
    active_model = next((m for m in models if m.diagram_type == req.mode), models[0])

    # NT.00020 §5.14.1 exige compatibilidade AutoCAD 2007 nos desenhos CAD.
    r2007 = bool(layout.render and slug in EQUATORIAL_BT)
    doc = ezdxf.new("R2007" if r2007 else "R2010", setup=True)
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
    scale = min(sheet_w / 420.0, sheet_h / 297.0)
    # Resolver a variante após as regras de evidência, entrada e BOM. Uma revisão
    # do fallback nunca pode substituir a prancha específica ou outro modo.
    variant = "|".join((
        slug, active_model.model_id, req.sheet_format, req.orientacao, layout.evidence,
        title_block.stamp_layout, project.connection_type, str(min(len(strings), 5)),
        str(int(req.include_string_box)), str(int(visible_disconnect)),
        "bom" if v else "projeto", "dr" if v and v["dr"] != "Sem DR" else "",
    ))
    saved = DiagramRevision.latest(project, variant)
    registry = editor
    if saved or req.orientacao == "retrato":
        registry = registry or ZoneRegistry()
    if registry:
        registry.load(variant, saved)
        if v:
            # Vale igualmente para as chaves declaradas nos ramais específicos.
            registry.slots.controlled.update(("string_box_cc", "chave_seccionadora_ca"))
        if not layout.render:
            if req.mode != "simplified":
                external = registry.option("string_box_cc", req.include_string_box, allowed=not v)
                req = req.model_copy(update={"include_string_box": external})
            visible_disconnect = registry.option("chave_seccionadora_ca", visible_disconnect,
                                                 allowed=not v and not rule.requires_visible_ac_disconnect)
    drawer = CadDrawer(doc=doc, scale=scale, registry=registry)

    metadata = doc.ezdxf_metadata()
    metadata["concessionaria_slug"] = slug
    metadata["tipo_evidencia"] = layout.evidence
    metadata["formato_prancha"] = req.sheet_format
    status_desenho = "validação pendente"
    if module and layout.render:
        status_desenho = ("revisão visual registrada" if layout.spec.get("revisao_visual_humana") is True
                          and not (registry and registry.edits) else "estudo conforme norma")
        metadata["status_desenho"] = status_desenho
        metadata["assinatura"] = module.ICP
        if req.mode == "multifilar":
            metadata["referencia_trifilar"] = "NDU 013.04 v9.0 p. 75"
    entry = None
    if layout.render:
        entry = review_entry(project, slug, config)
        metadata["validacao_entrada"] = ("incompativel" if entry.errors else
                                           "pendente" if entry.warnings else "estudo")
        metadata["fases_inversor"] = entry.phases
        metadata["tensao_rede"] = entry.grid
        metadata["disjuntor_geral"] = entry.general
        if regional:
            metadata["escopo"] = "somente_estudo"
            metadata["vigencia_confirmada"] = "nao"
            metadata["paginas_referencia"] = ",".join(map(str, layout.spec["paginas_anexo_modelo"]))
        metadata["sha256_fonte"] = layout.spec["sha256_fonte"]
        metadata["norma_base"] = layout.spec["norma_base"]
        metadata["revisao"] = layout.spec["revisao"]
        render_spec = layout.spec
        if module:
            # Mesma posição no unifilar e no trifilar. Estudo só com unifilar segue 013.01.
            side = config.get("ac_spd_side") if project.connection_type == "Trifásico" else None
            metadata["lado_dps_ca"] = side or "rede"
            render_spec = dict(render_spec, ac_spd_side=side or "rede",
                               incluir_dsv=visible_disconnect, status_desenho=status_desenho,
                               status_assinatura=module.ICP, official_forms=config.get("official_forms"))
        if slug == "neoenergia-elektro" and neo_review_digest:
            from app.services.utility_modules.neo_gd.validation import fields as neo_fields, meter_breaker_summary

            mb = meter_breaker_summary(neo_fields(project))
            metadata["conferencia_rt"] = neo_review_digest
            metadata["validacao_entrada"] = "conferencia_rt"
            if mb["disposicao"]:
                metadata["ordem_disposicao"] = mb["disposicao"]
            if mb["canal"]:
                metadata["ordem_canal"] = mb["canal"]
            if mb["data"]:
                metadata["ordem_data"] = mb["data"]
            render_spec = dict(
                render_spec,
                conferencia_rt=neo_review_digest,
                ordem_disposicao=mb["disposicao"],
                ordem_canal=mb["canal"],
                ordem_data=mb["data"],
            )
        layout.render(drawer=drawer, spec=render_spec, project=project, title_block=title_block,
                      strings=strings, entry=entry)
    else:
        draw_sheet_frame_and_title_block(drawer, title_block, rule, mode_label)
        drawer.workspace(28, 87, 379, 186, croqui=True)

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

        if v:
            drawer.zone("equipamentos", "Especificações da lista de materiais", group="quadros")
            dc, ac, earth = protection(v)
            drawer.multiline_text(
                [dc + " · " + sizing["dps_specification"], sizing["breaker_specification"] + " · " + ac,
                 sizing["dc_cable_specification"] + " / " + sizing["ac_cable_specification"] + " · " + earth],
                28, 93, height=1.45, line_gap=3, layer="5-PROTECOES",
            )

    if registry:
        registry.finish(drawer, portrait=req.orientacao == "retrato")
        if registry.edits:
            metadata["personalizado"] = "sim"
    if req.orientacao == "retrato":
        sheet_w, sheet_h = sheet_h, sheet_w

    from app.services.location import read_site
    for role, point in read_site(project)["points"].items():
        doc.header.custom_vars.append(f"AUTOSOLAR_SIRGAS2000_{role.upper()}",
            f"EPSG:4674 LAT {point['lat']:.8f} LON {point['lon']:.8f}")

    # DXF ASCII em UTF-8 a partir de R2007.
    dxf_stream = io.StringIO()
    audit = doc.audit()
    if audit.errors:
        raise ValueError(f"Falha na auditoria DXF ({len(audit.errors)} erros). Exportação bloqueada.")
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
    from app.core.svg_sanitizer import sanitize_svg_markup

    page = Page(sheet_w, sheet_h, Units.mm, margins=Margins.all(2))
    svg_preview = sanitize_svg_markup(backend.get_string(page))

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
        personalizado=bool(registry and registry.edits),
        revisao=saved.revisao if saved else 0,
        project_id=project.id,
        project_code=project.code,
        mode=req.mode,
        mode_label=mode_label,
        sheet_format=req.sheet_format,
        dxf_version="AC1021 (AutoCAD 2007 DXF)" if r2007 else "AC1024 (AutoCAD 2010 DXF)",
        utility_company=rule.utility_key,
        concessionaria_slug=slug,
        tipo_evidencia=layout.evidence,
        usa_base_universal=layout.render is None,
        motivo_base_universal=layout.motivo_fallback if layout.render is None else None,
        status_desenho=status_desenho,
        bloqueios_exportacao=tri_errors + cad_errors(project, module, slug, config, layout, entry, req.utility_override),
        pendencias_entrada=[*entry.errors, *entry.warnings] if entry else ([pending] if pending else []),
        utility_display_name=rule.display_name,
        utility_group=rule.group_name,
        utility_states=list(rule.states),
        norm_code=title_block.norm_code,
        diagram_model_id=active_model.model_id,
        diagram_model_title=active_model.title,
        abnt_norms=active_model.abnt_norms,
        requires_visible_ac_disconnect=visible_disconnect,
        warning_plaque_text=(layout.spec["notas_literais"][0] if layout.render and layout.spec["notas_literais"]
                             else rule.warning_plaque_text),
        mandatory_notes=layout.spec["notas"] if layout.render else list(rule.mandatory_notes),
        strings=strings,
        layers=layers_info,
        title_block=title_block,
        svg_preview=svg_preview,
        dxf_entity_count=len(doc.modelspace()),
        dxf_filename=dxf_filename,
    )
    if registry and "carimbo" in registry.edits:
        stamp = registry.regions["carimbo"]
        preview_payload.campos_carimbo = [(f.label, stamp.values[f.key]) for f in stamp.fields]
    if editor is not None:
        editor.result = editor.manifest(preview_payload, backend.transformation_matrix, sheet_w, sheet_h)
    return dxf_bytes, preview_payload
