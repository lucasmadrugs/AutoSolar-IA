"""Derivação para cargas antes do DJ da geração. Light fig. 3 e EDP desenho 002."""
from ..blocks.microgeracao import (
    CA, CC, FRAME, PROTECTION, breaker, earthing, label, panel, plaque, supply,
)


def render(*, drawer, spec, project, title_block, strings, entry):
    d, s = drawer, project.sizing_details
    light = spec["concessionaria_slug"] == "light"
    panel(d, spec, project, title_block, strings, entry)
    supply(d, 56, 251, s)
    d.line(56, 251, 56, 240, CA)
    d.rect(26, 191, 123, 54, FRAME, "DASHED")
    if light:
        d.line(26, 216, 149, 216, FRAME, "DASHED")
    d.draw_bidirectional_meter(56, 230, 10)
    label(d, 75, 233, 69, "MF   /   MEDIÇÃO" if light else "CAIXA DE MEDIÇÃO", 2.9)
    label(d, 75, 225, 69, "Bidirecional   /   consumo e injeção", 2.3)
    d.line(56, 220, 56, 211, CA)
    breaker(d, 56, 203)
    label(d, 75, 207, 70, "CDI ou CPG   /   DJ CARGA" if light else "DISJUNTOR DE ENTRADA")
    label(d, 75, 199, 70, entry.general, 2.45)
    plaque(d, spec, 193, 222, 65, address=project.installation_address)
    d.line(56, 195, 56, 166, CA)
    d.circle(56, 179, .85, CA)
    d.line(56, 179, 170, 179, CA)
    for dy in (-2, 2):
        d.line(170, 179, 166, 179+dy, CA)
    label(d, 175, 179, 55, "CARGAS DA UC", 2.8)
    breaker(d, 56, 158)
    label(d, 75, 161, 144, f"DISJUNTOR FV   /   {project.breaker_rating_a} A", 2.9)
    label(d, 75, 153, 144, s["ac_cable_specification"], 2.4)
    d.line(56, 150, 56, 144, CA)
    d.line(56, 147, 16, 147, CA)
    d.circle(56, 147, .85, CA)
    earthing(d, 16, 147, CA, s["dps_ac_voltage"])
    if light:
        d.rect(42, 95, 120, 50, FRAME, "DASHED")
        d.rect(47, 130, 18, 14, PROTECTION)
        d.text("INT", 56, 137, 2.6)
        label(d, 75, 137, 84, "Dispositivo de interrupção")
        d.line(56, 130, 56, 123, CA)
    else:
        d.line(56, 144, 56, 123, CA)
        label(d, 75, 137, 145, "Conferir atuação automática e anti-ilhamento em até 2 s")
    d.draw_inverter_symbol(56, 111, 24, ac_top=True)
    label(d, 75, 116, 83, f"INVERSOR   /   {entry.phases}", 3)
    label(d, 75, 106, 83, project.inverter_model)
    d.line(56, 99, 56, 66, CC)
    d.line(56, 90, 16, 90, CC)
    d.circle(56, 90, .85, CC)
    earthing(d, 16, 90, CC, s["dps_dc_voltage"])
    label(d, 75, 84, 150, s["dc_cable_specification"], 2.4)
    d.draw_pv_symbol(56, 58, h=16)
    label(d, 75, 63, 140, "GERADOR FOTOVOLTAICO", 2.9)
    label(d, 75, 55, 140, f"{project.module_count} × {project.module_power_wp} Wp")
