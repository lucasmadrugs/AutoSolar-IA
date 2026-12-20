"""GRI-EDBR-CNC-GRI-0005, desenho 01, forma 1. Estudo em BT com inversor."""
from ..blocks.microgeracao import CA, CC, FRAME, earthing, label, panel, plaque


def render(*, drawer, spec, project, title_block, strings, entry):
    d, s = drawer, project.sizing_details
    panel(d, spec, project, title_block, strings, entry)
    d.zone("titulo_modelo", group="prancha")
    label(d, 16, 256, 210, "CONEXÃO EM BT   /   DESENHO 01   /   FORMA 1", 3.2)
    d.zone("padrao_entrada", "Padrão de entrada")
    d.line(32, 182, 32, 248, FRAME, "DASHED")
    d.zone("rede", "Rede de distribuição")
    d.text("ENEL", 22, 244, 2.5)
    d.zone("padrao_entrada")
    label(d, 37, 244, 65, "PADRÃO DE ENTRADA")
    d.rect(38, 198, 60, 41, FRAME, "DASHED")
    d.zone("rede", "Rede de distribuição")
    d.line(17, 209, 17, 231, CA)
    d.line(17, 220, 45, 220, CA)
    d.zone("medicao", "Medição bidirecional")
    d.draw_bidirectional_meter(55, 220, 10)
    d.line(65, 220, 75, 220, CA)
    d.zone("disjuntor_geral", "Disjuntor geral")
    d.draw_breaker_symbol(83, 220, "DJ GERAL")
    label(d, 42, 203, 52, entry.general, 2.35)
    d.zone()
    d.wire(91, 220, 122, 220, CA, "dr_idr_ddr", "ramal_fv", at=0.72)
    d.zone("dps_ca", "DPS CA")
    earthing(d, 104, 220, CA, s["dps_ac_voltage"])
    d.zone("disjuntor_fv", "Disjuntor FV")
    d.draw_breaker_symbol(130, 220, f"DJ FV  {project.breaker_rating_a} A")
    d.zone("cargas", "Cargas da UC")
    d.wire(138, 220, 157, 220, CA, "chave_seccionadora_ca", "saida_inversor", at=0.73)
    d.circle(146, 220, .9, CA)
    d.line(146, 220, 146, 188, CA)
    for dx in (-2, 2):
        d.line(146, 188, 146+dx, 192, CA)
    d.text("CARGAS DA UC", 146, 182, 2.45)
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(169, 220, 24, ac_top=True)
    d.text("INVERSOR", 169, 238, 2.6)
    d.zone("dps_cc", "DPS CC")
    d.line(181, 220, 205, 220, CC)
    d.circle(190, 220, .85, CC)
    d.line(190, 220, 190, 204, CC)
    earthing(d, 190, 204, CC, s["dps_dc_voltage"])
    d.zone("gerador_fv", "Gerador FV")
    d.draw_pv_symbol(216, 220)
    d.text("GERADOR FV", 216, 238, 2.6)
    d.zone()
    d.line(16, 163, 230, 163, FRAME)
    d.zone("quadro_protecoes", group="quadros")
    label(d, 16, 155, 210, "MEDIÇÃO BIDIRECIONAL E PROTEÇÕES", 3.1)
    for j, (key, value) in enumerate((
        ("Rede da UC", entry.grid),
        ("Inversor", project.inverter_model),
        ("Fases", entry.phases),
        ("Proteção", "Anti-ilhamento e DPS na instalação interna"),
        ("Circuito CA", s["ac_cable_specification"]),
        ("Circuito CC", s["dc_cable_specification"]),
    )):
        label(d, 16, 144-12*j, 29, key, 2.4)
        label(d, 49, 144-12*j, 94, value)
    plaque(d, spec, 190, 118, 68)
    d.zone("notas_modelo", group="quadros", locked=True)
    label(d, 16, 65, 210, "Sinalização indicativa. Priorizar etiqueta no interior da caixa de medição.", 2.65)
    label(d, 16, 56, 210, "Confirmar alternativa de instalação e dimensões com a distribuidora antes de fabricar.", 2.45)
