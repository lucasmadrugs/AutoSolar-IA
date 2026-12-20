from __future__ import annotations

import textwrap

from ezdxf.enums import TextEntityAlignment

from app.schemas.cad import UnifilarTitleBlockData
from app.services.concessionarias_rules import ConcessionariaCadRule, extract_primary_norm_code
from .symbols import CadDrawer


def draw_sheet_frame_and_title_block(
    d: CadDrawer,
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
    d.zone("cabecalho", "Cabeçalho", group="prancha")
    header_title = f"{mode_label.upper()} — {rule.short_name.upper()}"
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
        f"REFERÊNCIA CADASTRADA: {primary_norm}  |  PROJETO: {title_block.project_code}",
        405,
        280.5,
        height=2.2,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_RIGHT,
        color_rgb=(217, 119, 6),
    )

    # ===== QUADRO DE NOTAS OBRIGATÓRIAS DA CONCESSIONÁRIA (x: 25..226, y: 10..84) =====
    d.zone("quadro_notas", group="quadros", locked=True)
    d.rect(25, 10, 201, 74, layer="1-CARIMBO")
    d.line(25, 76, 226, 76, layer="1-CARIMBO")
    d.text(
        f"NOTAS NÃO VALIDADAS — {rule.short_name.upper()} ({rule.norm_code})",
        28,
        80,
        height=2.3,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(15, 23, 42),
    )

    # Banner de placa de advertência dentro do quadro de notas
    d.zone("placa", "Placa de advertência", locked=True)
    d.rect(28, 66.5, 195, 7.2, layer="5-PROTECOES")
    plaque_wrapped = textwrap.wrap(rule.warning_plaque_text, width=105)
    d.multiline_text(
        plaque_wrapped,
        125.5,
        70.1 + 1.45 * (len(plaque_wrapped) - 1),
        height=1.65,
        line_gap=2.9,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_CENTER,
        color_rgb=(180, 83, 9),
    )

    # Linhas de notas técnicas com quebra limpa
    d.zone("quadro_notas")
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
    d.zone("carimbo", f"Carimbo · {title_block.stamp_layout}", group="prancha")
    cx, cy, cw, ch = 230.0, 10.0, 180.0, 74.0
    d.rect(cx, cy, cw, ch, layer="1-CARIMBO")

    # Divisórias horizontais do carimbo
    # Faixa 1 (y: 74..84): Selo / Identificação Concessionária + Empresa
    d.line(cx, 74, cx + cw, 74, layer="1-CARIMBO")
    d.text(
        f"BASE UNIVERSAL · REVISAR ANTES DO PROTOCOLO  ·  {rule.short_name.upper()}",
        cx + 3,
        79.0,
        height=2.3,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(15, 23, 42),
    )

    d.field(False)

    # Faixa 2 (y: 62..74): Cliente + CPF/CNPJ
    d.line(cx, 62, cx + cw, 62, layer="1-CARIMBO")
    d.line(cx + 122, 62, cx + 122, 74, layer="1-CARIMBO")
    d.text(f"CLIENTE / TITULAR DA UC {title_block.uc_number}:", cx + 2.5, 71.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("Identificação da UC")
    d.text(title_block.client_name[:42], cx + 2.5, 66.2, height=2.3, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("Cliente")
    d.text("CPF / CNPJ:", cx + 124.5, 71.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(title_block.client_document[:20], cx + 124.5, 66.2, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("CPF / CNPJ")

    # Faixa 3 (y: 50..62): Endereço da Obra
    d.line(cx, 50, cx + cw, 50, layer="1-CARIMBO")
    d.text("ENDEREÇO DA OBRA / INSTALAÇÃO:", cx + 2.5, 59.5, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(title_block.installation_address[:78], cx + 2.5, 54.2, height=2.05, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("Endereço da obra")

    # Faixa 4 (y: 36..50): Potência do Sistema | Concessionária & Tensão
    d.line(cx, 36, cx + cw, 36, layer="1-CARIMBO")
    d.line(cx + 98, 36, cx + 98, 50, layer="1-CARIMBO")
    d.text("POTÊNCIA DO SISTEMA (CC / CA):", cx + 2.5, 47.2, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(
        title_block.system_power_label,
        cx + 2.5,
        41.0,
        height=2.35,
        layer="5-PROTECOES",
        align=TextEntityAlignment.MIDDLE_LEFT,
        color_rgb=(180, 83, 9),
    )
    d.field("Potência do sistema")
    d.text("CONCESSIONÁRIA / PADRÃO:", cx + 100.5, 47.2, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(title_block.utility_label, cx + 100.5, 41.0, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("Concessionária e padrão")

    # Faixa 5 (y: 22..36): Responsável Técnico + CREA/CFT + Empresa CNPJ
    d.line(cx, 22, cx + cw, 22, layer="1-CARIMBO")
    d.line(cx + 112, 22, cx + 112, 36, layer="1-CARIMBO")
    d.text("RESPONSÁVEL TÉCNICO:", cx + 2.5, 33.4, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(
        f"{title_block.engineer_name[:32]} ({title_block.professional_title[:22]})",
        cx + 2.5,
        28.8,
        height=2.0,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
    )
    d.field("Responsável técnico")
    d.text(
        f"REGISTRO: {title_block.registration_number}" + (f" · RNP {title_block.rnp}" if title_block.rnp else ""),
        cx + 2.5,
        24.6,
        height=1.85,
        layer="6-TEXTOS",
        align=TextEntityAlignment.MIDDLE_LEFT,
    )
    d.field("Registro profissional")
    d.text("EMPRESA INTEGRADORA:", cx + 114.5, 33.4, height=1.55, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field(False)
    d.text(title_block.company_name[:34], cx + 114.5, 28.8, height=1.75, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
    d.field("Empresa integradora")
    d.text(f"CNPJ: {title_block.company_cnpj}", cx + 114.5, 24.6, height=1.8, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)

    d.field("CNPJ")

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
        d.field(False)
        d.text(val, cx + c_start + 2.2, 14.0, height=2.15, layer="6-TEXTOS", align=TextEntityAlignment.MIDDLE_LEFT)
        d.field(lbl.rstrip(":"))
