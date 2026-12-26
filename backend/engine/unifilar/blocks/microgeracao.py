"""Prancha de estudo AutoSolar. As grandezas vêm do dimensionamento salvo."""
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment

from .symbols import CadDrawer

CA, CC, EQUIP, PROTECTION = "3-CABOS-CA", "2-CABOS-CC", "4-EQUIPAMENTOS", "5-PROTECOES"
FRAME = "1-CARIMBO"
NAVY, SOLAR, MUTED = (15, 23, 42), (245, 158, 11), (71, 85, 105)


def label(d: CadDrawer, x, y, width, value, height=2.6, color=NAVY):
    """Ajusta pela extensão real do texto, inclusive nomes com acentos."""
    d.text(" ".join(str(value).split()), x, y, height, align=TextEntityAlignment.MIDDLE_LEFT,
           color_rgb=color)
    text = d.msp[-1]
    if d.registry:
        d.registry.widths[text] = width * d.s
    extent = bbox.extents([text])
    if extent.has_data and extent.size.x > width * d.s:
        text.dxf.width = width * d.s / extent.size.x


def breaker(d, x, y):
    """Mesmos contatos do disjuntor horizontal, com entrada no topo."""
    d.line(x, y+8, x, y+4, PROTECTION)
    d.line(x, y+4, x+5.5, y-4, PROTECTION)
    d.line(x, y-4, x, y-8, PROTECTION)
    d.line(x-1.3, y+5.3, x+1.3, y+2.7, PROTECTION)
    d.line(x-1.3, y+2.7, x+1.3, y+5.3, PROTECTION)
    d.circle(x, y-4, 0.9, PROTECTION)


def supply(d, x, y, sizing):
    d.zone("rede", "Rede de distribuição")
    d.line(x-16, y, x+16, y, EQUIP)
    d.circle(x, y, 0.9, CA)
    d.text(f"REDE BT   /   {sizing['nominal_voltage_v']} V no inversor", x, y+6, 2.6)


def earthing(d, x, y, layer, voltage, *, left_width=None):
    caption = f"DPS {'CA' if layer == CA else 'CC'}  {voltage}"
    d.draw_spd_symbol(x, y, y-28, caption if left_width is None else "", layer)
    if left_width is not None:
        label(d, x-6-left_width, y-10, left_width, caption, 1.75)
    d.draw_earth_symbol(x, y-33)
    d.text("PE", x+9, y-34, 2.1)


def panel(d, spec, project, title, strings, entry, *, stamp=None, string_row=None,
          heading="DIAGRAMA UNIFILAR   /   MICROGERAÇÃO FOTOVOLTAICA"):
    s = project.sizing_details
    d.rect(8, 8, 404, 281, "0-BORDA")
    d.line(8, 266, 412, 266, FRAME)
    d.line(8, 46, 412, 46, FRAME)
    d.line(238, 46, 238, 289, FRAME)
    d.zone("cabecalho", "Cabeçalho", group="prancha")
    d.line(13, 270, 13, 285, FRAME, color_rgb=SOLAR)
    label(d, 18, 281, 210, heading, 4.1)
    label(d, 18, 272, 210, spec["nome_oficial"], 3)
    label(d, 244, 281, 162, title.system_power_label, 4.1)
    label(d, 244, 272, 162, title.norm_code, 2.7)
    d.zone("quadro_dimensionamento", group="quadros")
    label(d, 244, 258, 160, "01    DIMENSIONAMENTO DO CIRCUITO FV", 3.1)
    rows = [
        ("Módulos", f"{project.module_count} × {project.module_power_wp} Wp   /   {s['module_model']}"),
        ("Inversor", f"{s['inverter_quantity']} × {project.inverter_model}"),
        ("Ligação", f"{project.connection_type} / Rede {entry.grid} / Inversor {entry.phases}"),
        ("Corrente CA", f"Projeto {s['design_ac_current_a']:g} A    /    {entry.comparison}"),
        ("Disjuntor FV", entry.breaker_spec),
        ("Cabos CA", s["ac_cable_specification"]),
        ("Cabos CC", s["dc_cable_specification"]),
        ("Queda de tensão", f"CA   ΔV = {s['voltage_drop_percent']:.2f}%     /     CC   ΔV = {s['dc_voltage_drop_percent']:.2f}%"),
        ("Surtos", s["dps_specification"]),
    ]
    if s.get("bom"):
        from app.services.bom_documents import protection

        dc, ac, earth = protection(s["bom"]["values"])
        rows.extend([("Proteção CC", dc), ("Proteção CA", ac), ("PE do circuito FV" if spec.get("sigla_ndu") else "Aterramento", earth)])
    spacing = 72 / (len(rows) - 1)
    for i, (key, value) in enumerate(rows):
        y = 248 - i * spacing
        d.line(243, y+spacing/2, 407, y+spacing/2, FRAME, color_rgb=(183, 193, 209))
        label(d, 244, y, 33, key, 2.4, MUTED)
        d.field(False)
        label(d, 279, y, 127, value, 2.45)
        d.field(key)
    d.line(238, 169, 412, 169, FRAME)
    d.zone("quadro_strings", group="quadros")
    label(d, 244, 161, 161, "02    ARRANJO CC   /   VALORES STC", 3.1)
    for i, string in enumerate(strings):
        if string_row:
            string_row(d, project, string, 151-7*i)
            continue
        label(d, 244, 151-7*i, 161,
              f"S{string.string_index}    MPPT {string.mppt_index}    /    {string.modules_in_series} em série"
              f"    /    Vmpp {string.estimated_vmpp_v:g} V    /    Voc {string.estimated_voc_v:g} V"
              f"    /    Imp {string.estimated_imp_a:g} A", 2.55)
    d.line(238, 124, 412, 124, FRAME)
    d.zone("quadro_notas", group="quadros", locked=True)
    label(d, 244, 116, 161, "03    VERIFICAÇÕES ANTES DO PROTOCOLO", 3.1)
    label(d, 244, 109, 161, f"Proteção geral   /   {entry.general}", 2.6)
    for i, note in enumerate(spec["notas"]):
        label(d, 244, 102-6.7*i, 161, note, 2.45)
    d.zone()  # O diagnóstico da engine permanece inalterável.
    d.line(243, 60, 407, 60, FRAME, color_rgb=SOLAR)
    category = (project.homologation_config or {}).get("reference_category")
    if entry.errors:
        notice = "BLOQUEADO / " + " ".join(entry.errors)
    elif category and project.status == "modelo":
        notice = f"SIMULAÇÃO / Entrada {category} / Dados de ensaio. Não usar para protocolo."
    elif spec.get("conferencia_rt"):
        notice = "CONFERÊNCIA INTERNA / Versão " + spec["conferencia_rt"][:16] + " / Ver manifesto do dossiê."
    elif entry.warnings:
        notice = "ESTUDO / " + entry.warnings[0]
    else:
        notice = "ESTUDO / Validar categoria, proteção, dados da UC e vigência com o RT."
    label(d, 244, 53, 161, notice, 2.35, (153, 55, 10))

    d.zone("carimbo", f"Carimbo · {title.stamp_layout}", group="prancha")
    if stamp is not None:
        stamp(d, project, title)
        d.workspace(12, 49, 222, 214)
        return

    # Selo próprio, sem atribuir exigência de campos ou posição à distribuidora.
    art = project.art_config or {}
    d.line(191, 8, 191, 46, FRAME)
    d.line(326, 8, 326, 46, FRAME)
    for x, width, lines in [
        (14, 171, [("CLIENTE", title.client_name), ("UC", title.uc_number or "Conferir cadastro"),
                   ("LOCAL", title.installation_address), ("DOCUMENTO", title.client_document)]),
        (197, 123, [("EMPRESA", title.company_name), ("RT", title.engineer_name),
                    ("REGISTRO", title.registration_number),
                    (art.get("document_type") or "ART / TRT", art.get("protocol_number") or "Conferir emissão")]),
        (332, 74, [("PROJETO", title.project_code), ("DATA", title.issue_date_br),
                   ("PRANCHA", f"{title.sheet_format}   /   {title.board_number}"), ("ESCALA", title.scale_label)]),
    ]:
        for i, (key, value) in enumerate(lines):
            label(d, x, 39-8*i, 25, key, 2.05, MUTED)
            d.field(False)
            label(d, x+27, 39-8*i, width-27, value, 2.45)
            d.field(key)
    d.workspace(12, 49, 222, 214)


def plaque(d, spec, x, y, width, *, address=None):
    """Detalhe indicativo da placa, com proporção e dimensões da figura consultada."""
    d.zone("placa", "Placa de advertência", locked=True)
    plate = spec["topologia"]["placa_gd"]
    w, h = plate["dimensoes_cm"]
    height = width*h/w
    black = (1, 1, 1)
    yellow = (255, 204, 36) if w == h else (255, 239, 0)
    for cx, cy, a, b, color in [(x, y, width, height, yellow), (x, y+.31*height, width*.80, 9, black)]:
        solid = d.msp.add_solid([d.pt(cx+dx*a/2, cy+dy*b/2)
                                 for dy in (-1, 1) for dx in (-1, 1)], dxfattribs={"layer": PROTECTION})
        solid.rgb = color
    d.rect(x-width/2, y-height/2, width, height, PROTECTION, color_rgb=black)
    addressed = plate.get("endereco_obrigatorio")
    positions = (.31, .07, -.05, -.21) if addressed else (.31, .06, -.10, -.32)
    if addressed:
        label(d, x-width/2+3, y-.375*height, width-6, address or "ENDEREÇO PENDENTE", 2.1, black)
    for line, dy, size in zip(plate["linhas"], positions, (3.4, 2.35, 2.35, 2.6)):
        d.text(line, x, y+dy*height, size, color_rgb=yellow if dy > .3 else black)
    d.text(f"{w} × {h} cm   /   {plate['referencia']}", x, y-height/2-5, 2.15)
    d.zone()
