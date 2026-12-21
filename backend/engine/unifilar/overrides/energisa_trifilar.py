"""Estudo de circuitos da NDU 013.04 v9, p. 75. Sem transformador ou armazenamento."""

from ..blocks.microgeracao import (
    CA,
    CC,
    EQUIP,
    FRAME,
    PROTECTION,
    breaker,
    label,
    panel,
)
from .energisa import _string_row

GREEN = (4, 140, 87)


def _pe(d, x, y, x1, y1):
    d.line(x, y, x1, y1, CA, color_rgb=GREEN)


def _tap(d, x, y):
    d.circle(x, y, 0.72, CA, color_rgb=GREEN)


def _surge(d, x, y, pe, layer):
    """Derivação no condutor indicado pelo nó. Cruzamentos sem nó são isolados."""
    d.circle(x, y, 0.72, layer)
    d.line(x, y, x, pe + 12, layer)
    d.rect(x - 1.8, pe + 4, 3.6, 8, PROTECTION)
    d.line(x - 1.3, pe + 10, x + 1.3, pe + 6, PROTECTION)
    d.line(x + 1.3, pe + 6, x + 1.3, pe + 8, PROTECTION)
    _pe(d, x, pe + 4, x, pe)
    _tap(d, x, pe)


def _ac(d, project, entry, side):
    # Todos os contatos de um mesmo disjuntor operam solidariamente. N contínuo.
    d.zone("ramal_ca", "Entrada e circuito CA trifásico", locked=True)
    d.rect(23, 198, 14, 37, EQUIP)
    d.text("kWh", 30, 220, 2.35)
    d.text("↔", 30, 211, 3)
    d.rect(86, 241, 28, 9, EQUIP)
    d.text("CARGAS", 100, 245.5, 2.2)
    dj, spd = (146, 161) if side == "inversor" else (167, 140)
    groups = ((46, "DG"), (78, "QGBT"), (124, "SAÍDA FV"), (dj, "DJ FV"))
    for x, title in groups:
        d.text(title, x, 241, 2.2)
        d.line(x, 214, x, 232, PROTECTION, "DASHED")
    v = (project.sizing_details.get("bom") or {}).get("values", {})
    if v.get("dr") == "IDR":
        d.rect(177, 198, 12, 37, PROTECTION)
        d.text("IDR", 183, 241, 2.2)
        label(d, 162, 246, 43, f"{v['dr_a']:g} A   /   {v['dr_ma']:g} mA   /   {v['dr_type']}", 2)
    for i, phase in enumerate(("L1", "L2", "L3", "N")):
        y = 229 - 9 * i
        d.text(phase, 15, y, 2.3)
        d.line(18, y, 23, y, CA)
        x = 37
        if i < 3:
            for pos, _ in groups:
                d.line(x, y, pos - 8, y, CA)
                d.draw_breaker_symbol(pos, y, "")
                x = pos + 8
            for bank in (56, spd):
                _surge(d, bank + 5 * i, y, 186, CA)
        load = 90 + i * 5
        d.line(load, y, load, 241, CA)
        d.circle(load, y, 0.8, CA)
        terminal = 218 - i * 8
        d.line(x, y, terminal, y, CA)
        d.line(terminal, y, terminal, 179, CA)
        d.text(phase, terminal, 175, 2)
    _pe(d, 18, 186, 183, 186)
    _pe(d, 110, 186, 110, 241)
    _tap(d, 110, 186)
    _pe(d, 183, 186, 183, 179)
    d.text("PE", 183, 175, 2, color_rgb=GREEN)
    _pe(d, 18, 186, 18, 65)
    _pe(d, 18, 65, 18, 60)
    d.draw_earth_symbol(18, 55)
    label(d, 21, 182, 12, "BEP", 2.1, GREEN)
    label(d, 13, 241, 24, "MEDIÇÃO", 2.1)
    label(d, 15, 252, 66, f"Rede BT   /   {entry.grid}   /   {entry.general}", 2.2)
    label(
        d,
        119,
        252,
        111,
        f"DJ FV 3P {project.breaker_rating_a} A   /   CA {project.ac_cable_section_mm2:g} mm²   /   {entry.phases}",
        2.35,
    )
    label(d, 38, 182, 82, entry.entrance_spd, 2.1)
    label(d, 126, 182, 50, f"DPS CA • lado {side} / {project.sizing_details['dps_ac_voltage']}", 2.15)


def _dc(d, project, strings):
    s = project.sizing_details
    v = (s.get("bom") or {}).get("values", {})
    d.zone("inversor", "Inversor e terminais", locked=True)
    d.rect(26, 162, 201, 17, EQUIP)
    label(
        d,
        30,
        173,
        140,
        f"INVERSOR   /   {project.inverter_model}   /   {project.inverter_power_kw:g} kW   /   {s['nominal_voltage_v']} V",
        2.6,
    )
    label(
        d,
        30,
        166,
        190,
        "Anti-ilhamento   /   sub e sobretensão   /   frequência   /   sincronismo   /   conferir funções com o RT",
        2.12,
    )
    d.zone("ramal_cc", "Pares CC independentes por MPPT", locked=True)
    centers = [126 + (i - (len(strings) - 1) / 2) * 51 for i in range(len(strings))]
    _pe(d, 18, 65, centers[-1] + 21, 65)
    for x, row in zip(centers, strings):
        d.rect(x - 24, 67, 48, 85, FRAME, "DASHED")
        label(d, x - 6.4, 157, 12.8, f"M{row.mppt_index} / S{row.string_index}", 2.1)
        d.rect(x - 15, 79, 30, 12, EQUIP)
        d.text(f"{row.modules_in_series} × {project.module_power_wp} Wp", x, 85, 2.3)
        _pe(d, x, 79, x, 65)
        _tap(d, x, 65)
        for sign in (-1, 1):
            wire = x + sign * 8
            d.text("+" if sign < 0 else "−", wire + sign * 3.5, 148, 2.7)
            d.line(wire, 162, wire, 139, CC)
            switch = wire + sign * 3
            if v.get("dc_breaker"):
                breaker(d, wire, 131)
            else:
                d.line(wire, 139, wire, 123, CC)
            d.line(wire, 123, wire, 119, CC)
            d.circle(wire, 119, 0.7, PROTECTION)
            d.line(wire, 111, switch, 119, PROTECTION)
            d.line(wire, 111, wire, 91, CC)
            branch = x + sign * 21
            d.line(wire, 109, branch, 109, CC)
            d.circle(wire, 109, 0.72, CC)
            _surge(d, branch, 109, 65, CC)
        if v.get("dc_breaker"):
            label(d, x - 5.5, 144, 11, f"DJ {v['dc_breaker']:g} A", 1.85)
        d.text("SECC.", x, 115, 1.85)
        d.text("DPS", x, 101, 1.85)
    d.zone()
    label(
        d,
        22,
        60,
        205,
        f"PE comum   /   DPS CC {s['dps_dc_voltage']}   /   CC {project.dc_cable_section_mm2:g} mm²   /   Cruzamento sem ponto indica condutores isolados.",
        2.25,
    )
    label(
        d,
        22,
        52,
        205,
        "Conferir proteção dos circuitos de carga, coordenação do QGBT e aterramento com o RT. Ver unifilar e memorial.",
        2.1,
    )


def render(*, drawer, spec, project, title_block, strings, entry):
    d = drawer
    panel(
        d,
        spec,
        project,
        title_block,
        strings,
        entry,
        string_row=_string_row,
        heading="DIAGRAMA TRIFILAR   /   MICROGERAÇÃO FOTOVOLTAICA",
    )
    label(
        d,
        15,
        260,
        215,
        f"NDU 013.04   /   BT SEM TRANSFORMADOR   /   ESTUDO   /   Geração instalada   {entry.installed}",
        2.65,
    )
    _ac(d, project, entry, spec["ac_spd_side"])
    _dc(d, project, strings)
