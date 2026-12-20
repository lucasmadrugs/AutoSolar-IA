"""Estudos do lote 5. As figuras integrais e seus limites estão nos cadernos."""
from ..blocks.microgeracao import CA, CC, FRAME, breaker, earthing, label, panel, plaque, supply


def _cargas(d, x, y):
    d.circle(x, y, .85, CA)
    d.line(x, y, x, y-16, CA)
    for dx in (-2, 2):
        d.line(x, y-16, x+dx, y-12, CA)
    d.text("CARGAS", x, y-21, 2.5)


def _geracao_vertical(d, x, p, *, elemento_conexao=False, legenda_esquerda=False):
    """Da entrada do DJ FV em y=162 ao gerador em y=59."""
    s = p.sizing_details
    breaker(d, x, 154)
    label(d, x-31 if legenda_esquerda else x+15, 154, 28, f"DJ FV {p.breaker_rating_a} A")
    if elemento_conexao:
        d.line(x, 146, x, 141, CA)
        d.rect(x-6, 131, 12, 10, FRAME)
        d.text("EC", x, 136, 2.5)
        d.line(x, 131, x, 125, CA)
    else:
        d.line(x, 146, x, 125, CA)
    label(d, x+15, 137, 76, s["ac_cable_specification"], 2.25)
    d.draw_inverter_symbol(x, 113, 24, ac_top=True)
    label(d, x+15, 117, 73, "INVERSOR", 2.8)
    label(d, x+15, 109, 73, p.inverter_model, 2.25)
    d.line(x, 101, x, 67, CC)
    d.line(x, 89, x-31, 89, CC)
    d.circle(x, 89, .85, CC)
    # Conter a faixa de tensão do DPS dentro da derivação, sem cruzar o cabo CC.
    d.draw_spd_symbol(x-31, 89, 61, "", CC)
    label(d, x-25, 79, 23, f"DPS CC  {s['dps_dc_voltage']}", 1.75)
    d.draw_earth_symbol(x-31, 56)
    d.text("PE", x-22, 55, 2.1)
    label(d, x+15, 86, 73, s["dc_cable_specification"], 2.25)
    d.draw_pv_symbol(x, 59, h=16)
    label(d, x+15, 59, 76, f"{p.module_count} × {p.module_power_wp} Wp")


def elfsm(*, drawer, spec, project, title_block, strings, entry):
    """NT-ENG-003, fig. 03. Dois ramais convergem no quadro à direita."""
    d, s = drawer, project.sizing_details
    panel(d, spec, project, title_block, strings, entry)
    d.rect(136, 83, 94, 169, FRAME, "DASHED")
    label(d, 141, 244, 85, "QDC   /   BARRAMENTO E CARGAS", 2.9)
    d.line(192, 125, 192, 232, CA)
    d.draw_pv_symbol(29, 220)
    d.line(40, 220, 91, 220, CC)
    d.draw_inverter_symbol(103, 220, 24)
    label(d, 17, 240, 46, f"{project.module_count} × {project.module_power_wp} Wp")
    label(d, 67, 240, 64, project.inverter_model, 2.35)
    earthing(d, 49, 220, CC, s["dps_dc_voltage"])
    d.line(115, 220, 153, 220, CA)
    d.draw_breaker_symbol(161, 220, f"DJ FV {project.breaker_rating_a} A")
    d.line(169, 220, 192, 220, CA)
    d.circle(192, 220, .85, CA)
    earthing(d, 144, 220, CA, s["dps_ac_voltage"])
    label(d, 72, 197, 58, entry.phases)
    label(d, 72, 189, 58, s["ac_cable_specification"], 2.1)
    d.line(192, 174, 215, 174, CA)
    d.circle(192, 174, .85, CA)
    _cargas(d, 215, 174)
    d.rect(37, 98, 93, 61, FRAME, "DASHED")
    label(d, 41, 151, 83, "MEDIÇÃO DIRETA   /   FIGURA 03", 2.7)
    label(d, 13, 136, 23, "REDE BT")
    d.line(17, 125, 49, 125, CA)
    d.draw_bidirectional_meter(59, 125, 10)
    d.line(69, 125, 92, 125, CA)
    d.draw_breaker_symbol(100, 125, "DJ GERAL")
    label(d, 42, 106, 82, entry.general)
    d.line(108, 125, 192, 125, CA)
    d.circle(192, 125, .9, CA)
    earthing(d, 150, 125, CA, s["dps_ac_voltage"])
    plaque(d, spec, 67, 76, 55)
    label(d, 106, 71, 119, "CONFIRMAR POSIÇÃO DO DJ GERAL", 3)
    label(d, 106, 62, 119, "Item 9.6 e figura 03 indicam ordens distintas.")


def hidropan(*, drawer, spec, project, title_block, strings, entry):
    """Anexo IV. Apenas a alternativa com inversor, sem ramo síncrono."""
    d = drawer
    panel(d, spec, project, title_block, strings, entry)
    supply(d, 37, 250, project.sizing_details)
    d.rect(15, 198, 150, 45, FRAME, "DASHED")
    d.line(37, 250, 37, 231, CA)
    d.draw_bidirectional_meter(37, 221, 10)
    d.line(47, 221, 75, 221, CA)
    d.draw_breaker_symbol(83, 221, "DJ GERAL")
    d.line(91, 221, 123.5, 221, CA)
    d.draw_disconnect_switch(131, 221, "DSV   /   CR30")
    d.line(138.5, 221, 153, 221, CA)
    d.line(153, 221, 153, 186, CA)
    label(d, 25, 204, 120, entry.general)
    plaque(d, spec, 201, 224, 54)
    d.line(153, 186, 38, 186, CA)
    d.line(38, 186, 38, 169, CA)
    d.rect(27, 157, 22, 12, FRAME)
    d.text("QDP", 38, 163, 2.8)
    _cargas(d, 38, 157)
    d.line(49, 163, 99, 163, CA)
    d.rect(99, 157, 22, 12, FRAME)
    d.text("QDG", 110, 163, 2.8)
    d.line(121, 163, 144, 163, CA)
    d.line(144, 163, 144, 162, CA)
    earthing(d, 68, 163, CA, project.sizing_details["dps_ac_voltage"])
    _geracao_vertical(d, 144, project, elemento_conexao=True)
    label(d, 17, 111, 84, "ANEXO IV   /   FOTOVOLTAICO", 3)
    label(d, 17, 101, 86, "Até 15 kW e até 40 A por fase")
    label(d, 17, 91, 86, "Proteções integradas ao inversor")
    label(d, 17, 81, 86, "Conferir anti-ilhamento e sincronismo")


def dcelt(*, drawer, spec, project, title_block, strings, entry):
    """Anexo 07, diagrama 1. Rede à direita, DPS derivado após o DSV."""
    d = drawer
    panel(d, spec, project, title_block, strings, entry)
    d.rect(133, 191, 81, 54, FRAME, "DASHED")
    d.rect(64, 146, 62, 99, FRAME, "DASHED")
    label(d, 139, 238, 66, "PADRÃO DE ENTRADA")
    label(d, 69, 238, 52, "SECCIONAMENTO")
    d.line(224, 200, 224, 233, CA)
    label(d, 216, 243, 19, "REDE BT", 2.15)
    d.line(224, 214, 198, 214, CA)
    d.draw_bidirectional_meter(188, 214, 10)
    d.line(178, 214, 159, 214, CA)
    d.draw_breaker_symbol(151, 214, "DJ GERAL")
    label(d, 139, 197, 70, entry.general, 2.3)
    d.line(143, 214, 111.5, 214, CA)
    d.draw_disconnect_switch(104, 214, "DSV")
    d.line(96.5, 214, 46, 214, CA)
    d.circle(78, 214, .85, CA)
    d.line(78, 214, 78, 207, CA)
    breaker(d, 78, 199)
    label(d, 88, 199, 34, "DJ do DPS", 2.3)
    label(d, 88, 192, 34, "Validar com RT", 2.1)
    d.line(78, 191, 78, 187, CA)
    earthing(d, 78, 187, CA, project.sizing_details["dps_ac_voltage"])
    d.line(46, 214, 46, 162, CA)
    d.line(46, 194, 24, 194, CA)
    d.circle(46, 194, .85, CA)
    _cargas(d, 24, 194)
    _geracao_vertical(d, 46, project, legenda_esquerda=True)
    plaque(d, spec, 182, 152, 64)
    label(d, 140, 107, 91, "DIAGRAMA 1   /   ANEXO 07", 3)
    label(d, 140, 96, 91, "Medição em 4 quadrantes")
    label(d, 140, 86, 91, "Conferir aplicação da caixa com a DCELT")
    label(d, 140, 76, 91, "A figura de origem cita Iguaçu Energia.")


def nova_palma(*, drawer, spec, project, title_block, strings, entry):
    """Síntese própria dos itens 10 e 12, com blocos funcionais complementares."""
    d = drawer
    panel(d, spec, project, title_block, strings, entry)
    supply(d, 52, 251, project.sizing_details)
    d.line(52, 251, 52, 242, CA)
    d.draw_bidirectional_meter(52, 232, 10)
    label(d, 71, 236, 65, "RAMAL E MEDIÇÃO")
    label(d, 71, 227, 65, "Bidirecional")
    d.line(52, 222, 52, 219, CA)
    breaker(d, 52, 211)
    label(d, 71, 211, 70, entry.general)
    d.line(52, 203, 52, 199, CA)
    d.circle(52, 199, .9, CA)
    d.line(52, 199, 58, 190, CA)
    d.circle(52, 190, .9, CA)
    label(d, 71, 195, 67, "CHAVE MANUAL   /   ITEM 12")
    d.line(52, 190, 52, 162, CA)
    d.line(52, 177, 20, 177, CA)
    d.circle(52, 177, .85, CA)
    _cargas(d, 20, 177)
    d.line(52, 143, 21, 143, CA)
    d.circle(52, 143, .85, CA)
    earthing(d, 21, 143, CA, project.sizing_details["dps_ac_voltage"])
    _geracao_vertical(d, 52, project)
    label(d, 146, 252, 82, "BLOCOS   /   TRAÇADO AUTOSOLAR", 2.9)
    for i, text in enumerate(("Medição e rede", "DJ geral e chave manual", "Barra da UC e cargas",
                              "Proteção e sincronismo", "Inversor e arranjo FV")):
        y = 239 - i*22
        d.rect(148, y-7, 77, 14, FRAME)
        d.text(text, 186.5, y, 2.55)
        if i:
            d.line(186.5, y+7, 186.5, y+15, FRAME)
    label(d, 146, 124, 82, "FUNÇÕES A CONFERIR", 3)
    label(d, 151, 113, 82, "Tensão   /   27 e 59")
    label(d, 151, 103, 82, "Frequência   /   81 O e 81 U")
    label(d, 151, 93, 82, "Sincronismo   /   25")
    label(d, 151, 83, 82, "Anti-ilhamento")
    label(d, 146, 63, 82, "Sem desenho padrão na versão 03.", 2.35)
