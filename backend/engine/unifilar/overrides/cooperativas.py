"""Estudos de BT para a Biblioteca. Fontes e versões nos cadernos do lote 6."""
from ..blocks.microgeracao import CA, CC, FRAME, MUTED, PROTECTION, breaker, earthing, label, panel, plaque, supply


def _loads(d, x, y):
    d.line(x, y, x, y-17, CA)
    for dx in (-2, 2):
        d.line(x, y-17, x+dx, y-13, CA)
    d.text("CARGAS", x, y-22, 2.5)


def _protection(d, x, y, terminal_x, functions):
    """Indicações funcionais do inversor, sem parametrizar relés ou correntes."""
    last = y-13*(len(functions)-1)
    bus = x+13
    d.line(bus, last, bus, y, PROTECTION)
    d.line(bus, (last+y)/2, terminal_x, (last+y)/2, PROTECTION, "DASHED")
    for j, code in enumerate(functions):
        cy = y-13*j
        d.circle(x, cy, 5.5, PROTECTION)
        d.text(code, x, cy, 2.05)
        d.line(x+5.5, cy, bus, cy, PROTECTION)


def inversor_bt(*, drawer, spec, project, title_block, strings, entry):
    """A figura 3 da CERBRANORTE e a figura 1 da CERIM têm a mesma topologia."""
    d, s = drawer, project.sizing_details
    panel(d, spec, project, title_block, strings, entry)
    supply(d, 110, 251, s)
    d.zone("padrao_entrada", "Padrão de entrada")
    d.rect(54, 164, 122, 81, FRAME, "DASHED")
    label(d, 59, 238, 38, "PADRÃO DE ENTRADA")
    d.line(110, 251, 110, 240, CA)
    d.zone("medicao", "Medição bidirecional")
    d.draw_bidirectional_meter(110, 231, 9)
    label(d, 126, 231, 46, "M / BIDIRECIONAL")
    d.line(110, 222, 110, 220, CA)
    d.zone("disjuntor_geral", "Disjuntor geral")
    breaker(d, 110, 212)
    label(d, 58, 215, 45, spec["topologia"]["identificacao_geral"] + " / GERAL", 2.8)
    label(d, 58, 207, 45, entry.general, 2.3)
    d.zone()
    d.wire(110, 204, 110, 162, CA, "dr_idr_ddr", "entrada", at=0.6)
    d.line(110, 203, 136, 203, CA)
    d.circle(110, 203, .85, CA)
    d.zone("dps_entrada", "DPS de entrada")
    earthing(d, 136, 203, CA, "entrada / validar")
    d.zone("cargas", "Cargas da UC")
    d.line(96, 162, 194, 162, CA)
    d.circle(110, 162, .85, CA)
    _loads(d, 194, 162)
    d.zone()
    d.line(96, 162, 96, 156, CA)
    d.circle(96, 162, .85, CA)
    d.zone("disjuntor_fv", "Disjuntor FV")
    breaker(d, 96, 148)
    label(d, 113, 148, 70, f"DJ FV {project.breaker_rating_a} A")
    d.zone()
    d.line(96, 140, 96, 127, CA)
    d.line(96, 135, 190, 135, CA)
    d.circle(96, 135, .85, CA)
    d.zone("dps_ca", "DPS CA")
    earthing(d, 190, 135, CA, s["dps_ac_voltage"])
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(96, 115, 24, ac_top=True)
    label(d, 113, 124, 70, "INVERSOR / " + entry.phases, 2.85)
    label(d, 113, 115, 70, project.inverter_model, 2.35)
    label(d, 113, 107, 70, s["ac_cable_specification"], 2.15)
    d.zone("interrupcao", "Interrupção e anti-ilhamento")
    d.rect(17, 67, 52, 95, FRAME, "DASHED")
    label(d, 20, 157, 46, "PROTEÇÕES / 9.2.1")
    _protection(d, 39, 147.5, 84, ("81 O/U", "59", "27", "25", "50/51", "78"))
    label(d, 20, 73, 46, "Anti-ilhamento / 2 s", 2.25)
    d.zone()
    d.line(96, 103, 96, 67, CC)
    d.line(96, 94, 151, 94, CC)
    d.circle(96, 94, .85, CC)
    d.zone("dps_cc", "DPS CC")
    earthing(d, 151, 94, CC, s["dps_dc_voltage"])
    d.zone("gerador_fv", "Gerador FV")
    label(d, 109, 83, 39, "ARRANJO CC")
    label(d, 109, 76, 39, f"{project.module_count} × {project.module_power_wp} Wp")
    d.draw_pv_symbol(96, 59, h=16)
    d.zone("cabo_cc", "Cabeamento CC")
    label(d, 13, 54, 67, s["dc_cable_specification"], 2.05)
    plaque(d, spec, 206, 219, 49)
    d.zone("notas_modelo", group="quadros", locked=True)
    label(d, 181, 177, 52, "Fixação com rebites" if spec["concessionaria_slug"] == "cerim"
          else "PVC mínimo 1 mm", 2.3)


def _otd_stamp(d, project, title):
    """Adaptação do selo do anexo XVII, com campos complementares à esquerda."""
    d.line(191, 8, 191, 46, FRAME)
    d.line(326, 8, 326, 46, FRAME)
    for y in (38, 23, 16):
        d.line(191, y, 412, y, FRAME)
    label(d, 195, 42, 127, "PROJETO DE MICROGERAÇÃO", 2.65)
    label(d, 330, 42, 78, title.system_power_label, 2.45)
    label(d, 195, 34, 127, "Proprietário / " + title.client_name)
    label(d, 195, 27, 127, "CPF ou CNPJ / " + title.client_document)
    label(d, 330, 34, 78, "RT / " + title.engineer_name)
    label(d, 330, 27, 78, "CREA ou CFT / " + title.registration_number)
    label(d, 195, 19.5, 127, "Endereço / " + title.installation_address, 2.4)
    label(d, 330, 19.5, 78, "UC / " + (title.uc_number or "Conferir cadastro"), 2.4)
    label(d, 195, 12, 127, "Descrição / Unifilar FV e entrada de energia", 2.4)
    label(d, 330, 12, 78, f"Escala / {title.scale_label}    Prancha / {title.board_number}", 2.35)
    art = project.art_config or {}
    for j, (key, value) in enumerate([
        ("COOPERATIVA", title.utility_label), ("EMPRESA", title.company_name),
        (art.get("document_type") or "ART / TRT", art.get("protocol_number") or "Conferir emissão"),
        ("PROJETO", f"{title.project_code}   /   {title.issue_date_br}"),
    ]):
        label(d, 13, 39-8*j, 28, key, 2.15, MUTED)
        label(d, 45, 39-8*j, 140, value, 2.45)


def otd(*, drawer, spec, project, title_block, strings, entry):
    """OTD 035.01.08, anexos V e XVII. UC individual com inversor FV."""
    d, s = drawer, project.sizing_details
    panel(d, spec, project, title_block, strings, entry, stamp=_otd_stamp)
    d.zone("rede", "Rede de distribuição")
    d.line(20, 212, 20, 255, CA)
    d.line(20, 231, 75, 231, CA)
    d.circle(20, 231, .85, CA)
    label(d, 25, 249, 40, "REDE BT", 3)
    label(d, 25, 241, 40, entry.grid)
    label(d, 25, 219, 40, "RAMAIS / validar")
    d.zone("medicao", "Medição bidirecional")
    d.rect(69, 186, 90, 67, FRAME, "DASHED")
    label(d, 74, 247, 69, "MEDIÇÃO DIRETA / GRUPO B", 2.55)
    d.draw_bidirectional_meter(84, 231, 9)
    d.line(93, 231, 108, 231, CA)
    d.zone("disjuntor_geral", "Disjuntor geral")
    d.draw_breaker_symbol(116, 231, "DJ GERAL")
    d.line(124, 231, 167, 231, CA)
    label(d, 73, 211, 36, entry.general, 2.2)
    d.zone("dps_entrada", "DPS de entrada")
    earthing(d, 127, 231, CA, "entrada")
    d.zone("cargas", "Cargas da UC")
    d.line(167, 231, 167, 190, CA)
    d.line(167, 209, 213, 209, CA)
    d.circle(167, 209, .85, CA)
    _loads(d, 213, 209)
    d.zone("disjuntor_fv", "Disjuntor FV")
    breaker(d, 167, 182)
    label(d, 178, 181, 50, f"DJ FV {project.breaker_rating_a} A")
    d.zone()
    d.wire(167, 174, 167, 151, CA, "dr_idr_ddr", "ramal_fv", at=0.7)
    d.line(167, 165, 194, 165, CA)
    d.circle(167, 165, .85, CA)
    d.zone("dps_ca", "DPS CA")
    earthing(d, 194, 165, CA, s["dps_ac_voltage"])
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(167, 139, 24, ac_top=True)
    label(d, 104, 174, 52, "INVERSOR / " + entry.phases)
    label(d, 104, 166, 52, project.inverter_model, 2.2)
    label(d, 104, 158, 52, s["ac_cable_specification"], 2.1)
    d.zone("interrupcao", "Interrupção e anti-ilhamento")
    _protection(d, 87, 165, 155, ("27", "59", "81 O/U", "25", "62"))
    label(d, 75, 103, 79, "Anti-ilhamento / sem salto de vetor", 2.45)
    label(d, 75, 95, 79, "Validar 50/50N e 51/51N com o RT", 2.4)
    d.zone("disjuntor_cc", "Disjuntor CC")
    d.line(167, 127, 167, 116, CC)
    breaker(d, 167, 108)
    label(d, 179, 108, 53, "DJ CC / dimensionar", 2.3)
    d.line(167, 100, 167, 67, CC)
    d.line(167, 94, 186, 94, CC)
    d.circle(167, 94, .85, CC)
    d.zone("dps_cc", "DPS CC")
    earthing(d, 186, 94, CC, s["dps_dc_voltage"])
    d.zone("gerador_fv", "Gerador FV")
    d.draw_pv_symbol(167, 59, h=16)
    label(d, 75, 81, 76, s["dc_cable_specification"], 2.05)
    label(d, 75, 68, 76, f"{project.module_count} × {project.module_power_wp} Wp")
    label(d, 75, 58, 76, f"Cobertura estimada / {s['estimated_roof_area_m2']:g} m²", 2.35)
    plaque(d, spec, 42, 151, 49)
    d.zone("anexos", group="quadros")
    d.rect(16, 53, 52, 55, FRAME)
    label(d, 19, 101, 46, "ANEXOS DA UC", 2.6)
    for j, field in enumerate(("Planta de situação", "Foto da entrada", "Foto do DJ geral", "Local da placa")):
        label(d, 19, 92-j*8, 46, field, 2.35)
    label(d, 19, 59, 46, "A coletar em campo", 2.15, MUTED)
