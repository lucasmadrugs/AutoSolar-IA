"""UC em BT com carga local e inversor, sem controle de exportação ou BESS."""
from ..blocks.microgeracao import (
    CA, CC, FRAME, PROTECTION, breaker, earthing, label, panel, plaque, supply,
)


def render(*, drawer, spec, project, title_block, strings, entry):
    d, s = drawer, project.sizing_details
    reviewed = spec.get("conferencia_rt")
    disposition = spec.get("ordem_disposicao") or "medidor_antes_disjuntor"
    canal = spec.get("ordem_canal") or ""
    data_conf = spec.get("ordem_data") or ""
    if reviewed:
        suffix = f" ({canal}, {data_conf})" if (canal and data_conf) else ""
        if disposition == "disjuntor_antes_medidor":
            first_note = f"DJ antes do medidor conforme DIS-NOR-031 §7.8.3{suffix}."
            second_note = "Divergência registrada com DIS-NOR-030 §6.12.1.1."
        else:
            first_note = f"Medidor antes do DJ conforme DIS-NOR-030 §6.12.1.1{suffix}."
            second_note = "Divergência registrada com DIS-NOR-031 §7.8.3."
        spec = dict(spec, notas=[first_note, second_note, *spec["notas"][2:]])
    panel(d, spec, project, title_block, strings, entry)
    supply(d, 55, 251, s)
    d.zone("padrao_entrada", "Padrão de entrada")
    d.rect(17, 187, 135, 59, FRAME, "DASHED")
    d.line(55, 251, 55, 240, CA)
    meter_first = spec["concessionaria_slug"] == "neoenergia-elektro" and (
        not reviewed or disposition == "medidor_antes_disjuntor"
    )
    if meter_first:
        d.zone("medicao", "Medição bidirecional")
        d.draw_bidirectional_meter(55, 230, 10)
        label(d, 75, 234, 72, "MEDIÇÃO BIDIRECIONAL", 2.9)
        label(d, 75, 227, 72, "Consumo e injeção", 2.3)
        d.line(55, 220, 55, 210, CA)
        d.zone("disjuntor_geral", "Disjuntor geral")
        breaker(d, 55, 202)
        label(d, 75, 206, 73, "DISJUNTOR GERAL   /   BT", 2.9)
        label(d, 75, 199, 73, entry.general, 2.35)
    else:
        d.zone("disjuntor_geral", "Disjuntor geral")
        breaker(d, 55, 232)
        label(d, 75, 236, 73, "DISJUNTOR GERAL   /   BT", 2.9)
        label(d, 75, 229, 73, "Ramal nos bornes superiores")
        label(d, 75, 222, 73, entry.general, 2.35)
        d.line(55, 224, 55, 214, CA)
        d.zone("medicao", "Medição bidirecional")
        d.draw_bidirectional_meter(55, 204, 10)
        label(d, 75, 207, 72, "MEDIÇÃO BIDIRECIONAL", 2.9)
        label(d, 75, 200, 72, "Energia ativa   /   consumo e injeção", 2.3)
        label(d, 75, 193, 72, "Caixa de medição polifásica", 2.35)
    d.zone("padrao_entrada", "Padrão de entrada")
    label(d, 17, 181, 34, "ORDEM CONFERIDA" if reviewed else "ORDEM A VALIDAR", 2.1, (153, 55, 10))
    plaque(d, spec, 194, 224, 60)
    d.zone("cargas", "Cargas da UC")
    d.wire(55, 194, 55, 175, CA, "trafo", "entre_medicao_e_fv")
    d.wire(24, 175, 171, 175, CA, "zero_grid_smart_meter", "barramento_uc", at=0.65)
    d.circle(55, 175, 1, CA)
    for dy in (-2, 2):
        d.line(24, 175, 28, 175+dy, CA)
    label(d, 21, 168, 47, "CARGAS DA UC")
    label(d, 78, 181, 105, "BARRAMENTO DA UNIDADE CONSUMIDORA", 2.35)
    d.line(171, 175, 171, 166, CA)
    d.zone("disjuntor_fv", "Disjuntor FV")
    breaker(d, 171, 158)
    label(d, 80, 161, 82, f"SECCIONAMENTO FV   /   DJ {project.breaker_rating_a}A", 3)
    label(d, 80, 154, 82, "Abrir todos os condutores ativos")
    d.line(171, 150, 171, 144, CA)
    # Bloco funcional conforme a tabela 1. A integração física depende do conversor.
    d.zone("interrupcao", "Interrupção e anti-ilhamento")
    d.rect(162, 130, 18, 14, PROTECTION)
    d.text("INT", 171, 137, 2.6)
    d.line(162, 137, 139, 137, PROTECTION, "DASHED")
    d.rect(77, 129, 62, 16, PROTECTION)
    d.text("PROTEÇÃO", 108, 140, 2.5)
    d.text("Anti-ilhamento / U / f", 108, 134, 2.3)
    label(d, 185, 140, 47, "INTERRUPÇÃO", 2.5)
    label(d, 185, 134, 47, "Relé ou contator", 2.25)
    d.line(171, 130, 171, 115, CA)
    d.line(171, 122, 61, 122, CA)
    d.zone()
    d.line(61, 122, 61, 138, CA)
    d.line(61, 138, 36, 138, CA)
    d.circle(171, 122, .85, CA)
    # DIS-NOR-030 §6.12.16. Caixa própria no ramal FV após medição e proteção.
    d.zone("dps_ca", "DPS CA")
    d.rect(18, 96, 53, 54, FRAME, "DASHED")
    d.text("CAIXA DPS CA", 44, 144, 2.35)
    earthing(d, 36, 138, CA, s["dps_ac_voltage"])
    d.zone("cabo_ca", "Cabeamento CA")
    label(d, 183, 121, 47, f"CA {project.ac_cable_section_mm2:g}mm²")
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(171, 103, 24, ac_top=True)
    label(d, 77, 107, 77, f"INVERSOR   /   {entry.phases}", 3)
    label(d, 77, 100, 77, project.inverter_model, 2.45)
    d.zone()
    d.line(171, 91, 171, 66, CC)
    d.zone("string_box_cc", "String Box CC")
    d.rect(25, 60, 107, 32, FRAME, "DASHED")
    d.line(171, 88, 36, 88, CC)
    d.circle(171, 88, .85, CC)
    earthing(d, 36, 88, CC, s["dps_dc_voltage"])
    label(d, 88, 70, 42, "STRING BOX CC")
    d.zone("cabo_cc", "Cabeamento CC")
    label(d, 183, 81, 45, f"CC {project.dc_cable_section_mm2:g}mm²")
    d.zone("gerador_fv", "Gerador FV")
    d.draw_pv_symbol(171, 58, h=16)
    label(d, 189, 62, 43, "GERADOR FV", 2.6)
    label(d, 189, 55, 43, f"{project.module_count} × {project.module_power_wp} Wp")
