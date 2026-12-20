"""NT.00020.EQTL rev. 07, figura 5 e desenho 2. Rede radial e um inversor."""
from ..blocks.microgeracao import CA, CC, EQUIP, FRAME, PROTECTION, label, panel, plaque


def _device(d, x, y, tag):
    # Os retângulos identificados por D e D1–D5 seguem a legenda da figura 5.
    d.rect(x-5, y-4, 10, 8, PROTECTION)
    d.text(tag, x, y, 2.55)


def _surge(d, x, y, layer, caption):
    """Derivação horizontal para terra. O arranjo interno CC depende do detalhe 1."""
    d.circle(x, y, .75, layer)
    d.line(x, y, x-20, y, layer)
    d.rect(x-31, y-3, 11, 6, PROTECTION)
    d.line(x-22, y, x-29, y, PROTECTION)
    for dy in (-1.4, 1.4):
        d.line(x-29, y, x-27, y+dy, PROTECTION)
    d.line(x-31, y, x-36, y, PROTECTION)
    for i in range(3):
        d.line(x-36-1.5*i, y-3+i, x-36-1.5*i, y+3-i, PROTECTION)
    label(d, x-39, y+5.3, 33, caption, 1.95)


def _dc_detail(d):
    """Detalhe 1 da figura 5. Três elementos em Y, sem atribuir valores nominais."""
    d.text("DETALHE 1   /   CC", 29, 107, 2)
    for y, sign, x in ((103, "-", 36), (100, "+", 24)):
        d.line(16, y, 40, y, CC)
        d.circle(x, y, .6, CC)
        d.line(x, y, x, 98, PROTECTION)
        d.text(sign, 42, y, 2)
    for x, y, index in ((24, 96, "1"), (36, 96, "2"), (30, 88, "3")):
        d.rect(x-1.4, y-2, 2.8, 4, PROTECTION)
        d.line(x-2, y+2, x-2, y+.7, PROTECTION)
        d.line(x-2, y+.7, x+2, y-.7, PROTECTION)
        d.line(x+2, y-.7, x+2, y-2, PROTECTION)
        d.text(index, x+4, y, 1.8)
    for x in (24, 36):
        d.line(x, 94, x, 92, PROTECTION)
    d.line(24, 92, 36, 92, PROTECTION)
    d.circle(30, 92, .6, PROTECTION)
    d.line(30, 92, 30, 90, PROTECTION)
    d.line(30, 86, 30, 84, PROTECTION)
    d.line(17, 84, 42, 84, CA, color_rgb=(16, 185, 129))
    d.text("PE", 44.5, 84, 1.85)


def _blocks(d):
    # Desenho 2 (sem limitação nem armazenamento) e derivação das cargas, §5.14.2.e.
    label(d, 14, 64, 80, "BLOCOS   /   DESENHO 2", 2.25)
    for i, name in enumerate(("GERAÇÃO", "PROTEÇÃO CC", "INVERSOR", "PROTEÇÃO CA", "MEDIÇÃO", "REDE BT")):
        x = 14 + 37*i
        d.rect(x, 50, 30, 9, EQUIP)
        d.text(name, x+15, 54.5, 2.05)
        if i:
            d.line(x-7, 54.5, x, 54.5, CC if i < 3 else CA)
    d.circle(158.5, 54.5, .65, CA)
    d.line(158.5, 54.5, 158.5, 63, CA)
    d.line(158.5, 63, 165, 63, CA)
    label(d, 167, 63, 50, "QD   /   CARGAS", 2.05)


def render(*, drawer, spec, project, title_block, strings, entry):
    d, s = drawer, project.sizing_details
    panel(d, spec, project, title_block, strings, entry)
    d.zone("rede", "Rede de distribuição")
    d.line(30, 254, 78, 254, CA)
    d.text("REDE DE BAIXA TENSÃO", 54, 260, 2.6)
    d.line(14, 247, 139, 247, FRAME, "DASHED")
    label(d, 83, 251, 55, "PONTO DE ENTREGA", 2.1)
    d.zone("padrao_entrada", "Padrão de entrada")
    d.rect(14, 213, 125, 30, FRAME, "DASHED")
    d.line(54, 254, 54, 226, CA)
    d.line(54, 236, 63, 236, CA)
    d.zone("medicao", "Medição bidirecional")
    d.rect(63, 231, 23, 10, EQUIP)
    d.text("MEDIDOR", 74.5, 236, 2.2)
    label(d, 89, 236, 47, "BIDIRECIONAL   /   BT", 2.25)
    d.zone("padrao_entrada", "Padrão de entrada")
    label(d, 18, 236, 32, "ENTRADA", 2.45)
    label(d, 18, 228, 32, entry.grid, 2.25)
    label(d, 18, 220, 32, "N contínuo", 2.25)
    d.zone("disjuntor_geral", "Disjuntor geral")
    _device(d, 54, 222, "D1")
    label(d, 64, 222, 68, entry.general, 2.4)
    d.zone()
    d.line(54, 218, 54, 204, CA)
    d.line(139, 217, 144, 217, FRAME)
    d.draw_earth_symbol(144, 212)
    d.zone("qgbt", "Quadro geral")
    d.rect(14, 164, 125, 44, FRAME, "DASHED")
    _device(d, 54, 200, "D2")
    label(d, 64, 201, 72, "QUADRO DE DISTRIBUIÇÃO", 2.5)
    label(d, 64, 194, 72, "D2   /   Geral do quadro a definir", 2.15)
    d.line(54, 196, 54, 187, CA)
    d.zone("dps_entrada", "DPS de entrada")
    _surge(d, 54, 191, CA, "DPS CA   /   QD")
    d.zone("cargas", "Cargas da UC")
    d.line(20, 187, 103, 187, CA)
    for x in (20, 32, 44):
        d.line(x, 187, x, 181, CA)
        _device(d, x, 177, "D")
        d.line(x, 173, x, 161, CA)
        for dx in (-1.3, 1.3):
            d.line(x, 161, x+dx, 164, CA)
    label(d, 15, 155, 32, "CARGAS DA UC", 2.45)
    label(d, 15, 148, 32, "Levantar kW, V, A", 2.1)
    label(d, 15, 141, 32, "e proteções D", 2.1)
    d.zone()
    d.line(139, 169, 144, 169, FRAME)
    d.draw_earth_symbol(144, 164)
    d.line(90, 187, 90, 178, CA)
    d.zone("alimentador", "Alimentador FV")
    _device(d, 90, 174, "D3")
    label(d, 99, 177, 37, "Alimentador FV", 2.2)
    label(d, 99, 170, 37, "D3 a definir", 2.15)
    d.wire(90, 170, 90, 147, CA, "dr_idr_ddr", "ramal_fv", at=0.32)
    d.zone("protecao_ca", "Proteção CA")
    d.rect(48, 136, 91, 26, FRAME, "DASHED")
    _surge(d, 90, 154, CA, f"DPS CA   /   {s['dps_ac_voltage']}")
    d.zone("disjuntor_fv", "Disjuntor FV")
    _device(d, 90, 143, "D4")
    label(d, 99, 154, 37, "PROTEÇÃO CA", 2.25)
    label(d, 99, 148, 37, f"{project.ac_cable_section_mm2:g} mm²", 2.1)
    label(d, 99, 141, 37, f"DJ FV {project.breaker_rating_a} A", 2.3)
    d.line(90, 139, 90, 134, CA)
    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(90, 123, 22, ac_top=True)
    label(d, 15, 129, 59, f"INVERSOR   /   {project.inverter_power_kw:g} kW", 2.65)
    label(d, 15, 122, 59, f"CA   {s['nominal_voltage_v']} V   /   {s['nominal_ac_current_a']:g} A", 2.3)
    label(d, 15, 115, 59, "CC   /   Ver quadro de MPPT", 2.2)
    d.zone("string_box_cc", "String Box CC")
    d.line(90, 112, 90, 102, CC)
    d.rect(48, 83, 91, 25, FRAME, "DASHED")
    _device(d, 90, 98, "D5")
    d.line(90, 94, 90, 81, CC)
    _surge(d, 90, 88, CC, f"DPS CC   /   {s['dps_dc_voltage']}")
    label(d, 51, 102, 31, "DETALHE 1", 2)
    label(d, 99, 103, 37, "PROTEÇÃO CC", 2.25)
    label(d, 99, 96, 37, "D5 a definir", 2.15)
    label(d, 99, 89, 37, f"{project.dc_cable_section_mm2:g} mm²", 2.1)
    d.zone("gerador_fv", "Gerador FV")
    d.rect(83, 71, 14, 10, EQUIP)
    d.text("G", 90, 76, 2.9)
    d.line(83, 76, 73, 76, EQUIP)
    d.draw_earth_symbol(73, 71)
    label(d, 15, 79, 50, f"{project.module_count} × {project.module_power_wp} Wp", 2.5)
    label(d, 15, 72, 50, f"Total   {project.system_power_kwp:g} kWp", 2.35)
    label(d, 102, 79, 43, "GERADOR FV", 2.4)
    if s.get("module_vmpp_v") and s.get("module_imp_a"):
        label(d, 102, 72, 51, f"Módulo   {s['module_vmpp_v']:g} V / {s['module_imp_a']:g} A", 2.15)
    d.zone("funcoes", "Funções de proteção", locked=True)
    label(d, 149, 259, 82, "FIGURA 5   /   SEM TRANSFORMADOR", 2.75)
    label(d, 149, 251, 82, "Funções a verificar no projeto e no inversor", 2.25)
    for i, (code, description) in enumerate((
        ("25", "Sincronismo"), ("27", "Subtensão"), ("59", "Sobretensão"),
        ("81 U/O", "Sub e sobrefrequência"), ("62", "Tempo de reconexão"),
    )):
        y = 241-13*i
        d.circle(163, y, 5.5, PROTECTION)
        d.text(code, 163, y, 1.75 if i == 3 else 2.35)
        d.line(152, y, 157.5, y, PROTECTION)
        label(d, 172, y, 60, description, 2.3)
    d.line(152, 241, 152, 123, PROTECTION)
    d.line(152, 123, 101, 123, PROTECTION)
    for dy in (-1.5, 1.5):
        d.line(101, 123, 105, 123+dy, PROTECTION)
    d.line(152, 175, 158, 175, PROTECTION)
    d.rect(158, 170, 72, 10, PROTECTION)
    d.text("ANTI-ILHAMENTO", 194, 175, 2.6)
    for i, line in enumerate((
        "Tabela 8   /   Verificar 46, 47, 50/51, 50N/51N",
        "e aplicação de 32 conforme §6.1.7.2.",
        "Interrupção automática por relé ou contator.",
        "Confirmar funções internas e externas com RT.",
        "Conferir In e Imáx dos DPS e equipotencialização.",
    )):
        label(d, 157, 162-i*7, 75, line, 2.1)
    plaque(d, spec, 193, 98, 63)
    d.zone("detalhe_cc", group="quadros")
    _dc_detail(d)
    d.zone("quadro_blocos", group="quadros")
    _blocks(d)
