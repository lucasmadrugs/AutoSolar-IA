"""Adaptação do arranjo superior da NDU 013.01 e do fluxo da 013.09, sem SAE."""
from ..blocks.microgeracao import (
    CA, CC, EQUIP, FRAME, PROTECTION, earthing, label, panel, plaque,
)


def _string_row(d, project, string, y):
    """Detalhe por MPPT no quadro de strings. Um INSERT por módulo ligado em série."""
    n = string.modules_in_series
    name = "ENERGISA_MODULO_FV"
    if name not in d.doc.blocks:
        block = d.doc.blocks.new(name)
        block.add_lwpolyline([(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)],close=True)
        block.add_line((-.5,-.5),(.5,.5))
    label(d,244,y,88,
          f"S{string.string_index}  MPPT {string.mppt_index}  /  {n} em série  /  {n*project.module_power_wp} Wp"
          f"  /  Vmpp {string.estimated_vmpp_v:g} V  /  Voc {string.estimated_voc_v:g} V  /  Imp {string.estimated_imp_a:g} A",2.3)
    pitch = min(7,62/n)
    width = .74*pitch
    d.text("+",336,y,2.5,layer=CC)
    for index in range(n):
        x = 339+index*pitch
        d.line(x,y,x+(pitch-width)/2,y,CC)
        d.msp.add_blockref(name,d.pt(x+pitch/2,y),dxfattribs={"layer":EQUIP,"xscale":width*d.s,"yscale":4*d.s})
        d.line(x+(pitch+width)/2,y,x+pitch,y,CC)
    d.text("−",342+n*pitch,y,2.5,layer=CC)


def _details(d, project, spec):
    bom = ((project.sizing_details or {}).get("bom") or {}).get("values",{})
    if bom:
        d.zone("protecao_detalhes","Especificação de DPS",group="quadros")
        for side,y,voltage in (("ac",106,"uc"),("dc",101,"ucpv")):
            text = "DPS "+("CA" if side=="ac" else "CC")+"  /  "+str(bom[side+"_class"])
            text += f"  /  {bom[voltage]:g} V"
            for key,title in (("_in_ka","In"),("_max","Imax")):
                if bom.get(side+key):
                    text+=f"  /  {title} {bom[side+key]:g} kA"
            label(d,153,y,80,text,2.1)
    forms=spec.get("official_forms") or {}
    rows=forms.get("loads")
    if rows and all(all(isinstance(row.get(key),(int,float)) for key in ("quantity","watts","factor")) for row in rows):
        d.zone("cargas","Cargas da UC")
        installed=sum(r["quantity"]*r["watts"] for r in rows)/1000
        demand=sum(r["quantity"]*r["watts"]*r["factor"] for r in rows)/1000
        label(d,114,204,52,f"Carga {installed:g} kW / Demanda {demand:g} kW",2.05)
        if forms.get("service") in ("AÉREO","SUBTERRÂNEO"):
            label(d,114,197,52,"Ramal "+forms["service"],2)
    d.zone()


def render(*, drawer, spec, project, title_block, strings, entry):
    d, s = drawer, project.sizing_details
    protection = (s.get("bom") or {}).get("values", {})
    panel(d, spec, project, title_block, strings, entry, string_row=_string_row)
    d.zone("titulo_modelo", group="prancha")
    label(d, 15, 258, 210, "01    NDU 013.01   /   BT SEM TRANSFORMADOR DE ACOPLAMENTO", 3)
    # Entrada, ramal de saída e quadro de cargas conforme a ordem do desenho da p. 72.
    d.zone("rede", "Rede de distribuição")
    d.line(15, 224, 15, 244, CA)
    d.line(15, 234, 34, 234, CA)
    d.text(spec["sigla_ndu"], 21, 241, 2.25)
    d.zone("padrao_entrada", "Padrão de entrada")
    d.rect(28, 193, 65, 53, FRAME, "DASHED")
    d.text("PADRÃO DE ENTRADA", 60, 250, 2.45)
    d.zone("medicao", "Medição bidirecional")
    d.draw_bidirectional_meter(43, 234, 9)
    d.line(52, 234, 59, 234, CA)
    d.zone("disjuntor_geral", "Disjuntor geral")
    d.draw_breaker_symbol(67, 234, "DG")
    d.zone()
    d.line(75, 234, 98, 234, CA)
    d.zone("medicao", "Medição bidirecional")
    label(d, 31, 216, 37, "MEDIÇÃO BIDIRECIONAL", 2.0)
    label(d, 31, 209, 37, entry.grid, 2.1)
    d.zone("disjuntor_geral", "Disjuntor geral")
    label(d, 31, 202, 37, entry.general, 2.0)
    d.zone("dps_entrada", "DPS de entrada")
    d.draw_spd_symbol(76, 234, 206, "DPS", CA)
    d.draw_earth_symbol(76, 201)
    label(d, 15, 188, 96, entry.entrance_spd, 2.15)
    d.zone("qgbt", "Quadro geral")
    d.draw_breaker_symbol(106, 234, "QGBT")
    d.line(114, 234, 121, 234, CA)
    d.line(121, 216, 121, 242, CA)
    d.circle(121, 234, .9, CA)
    d.zone("cargas", "Cargas da UC")
    d.line(121, 216, 127, 216, CA)
    d.draw_breaker_symbol(135, 216, "")
    d.line(143, 216, 149, 216, CA)
    d.rect(149, 210, 19, 12, EQUIP)
    d.text("CARGAS", 158.5, 216, 2.1)
    d.zone("saida_fv", "Saída FV")
    d.line(121, 242, 127, 242, CA)
    d.draw_breaker_symbol(135, 242, "SAÍDA FV")
    after = spec.get("ac_spd_side") == "inversor"
    dj, spd = (181, 194) if after else (199, 178)
    d.line(143, 242, dj-8, 242, CA)
    d.zone("protecao_ca", "Proteção CA")
    d.rect(170, 200, 48, 53, FRAME, "DASHED")
    d.text("PROTEÇÃO CA", 194, 257, 2.35)
    earthing(d, spd, 242, CA, s["dps_ac_voltage"])
    label(d, 173, 203, 41, "DPS CA • lado " + ("inversor" if after else "rede"), 1.95)
    d.zone("disjuntor_fv", "Disjuntor FV")
    breaker_name = "DDR" if protection.get("dr") == "DDR" else "DJ FV"
    d.draw_breaker_symbol(dj, 242, f"{breaker_name} {project.breaker_rating_a} A")
    d.zone()
    d.line(dj+8, 242, 225, 242, CA)
    if protection.get("dr") == "IDR":
        d.zone("dr_idr_ddr", "IDR", locked=True)
        d.line(225, 242, 225, 223, CA)
        d.rect(220, 209, 10, 14, PROTECTION)
        d.text("IDR", 225, 216, 2.05)
        d.line(225, 209, 225, 181, CA)
        d.zone()
    else:
        d.wire(225, 242, 225, 181, CA, "dr_idr_ddr", "ramal_fv")
    d.wire(225, 181, 24, 181, CA, "rele_protecao", "antes_da_seccionadora", at=0.7)
    d.zone("cabo_ca", "Cabeamento CA")
    d.draw_conductor_ticks(120, 181, {"Monofásico": 1, "Bifásico": 2, "Trifásico": 3}[project.connection_type])
    label(d, 137, 188, 83, f"CA   /   {entry.phases}   /   {project.ac_cable_section_mm2:g} mm²")
    # Tabela 11 trata da função de desconexão. Só desenhar a chave externa quando selecionada.
    if spec.get("incluir_dsv"):
        d.zone("chave_seccionadora_ca", "Chave seccionadora CA")
        d.draw_disconnect_switch(24, 162, "DSV")
        d.line(24, 181, 16.5, 181, CA)
        d.line(16.5, 181, 16.5, 162, CA)
        d.line(31.5, 162, 31.5, 141, CA)
        d.line(31.5, 141, 46, 141, CA)
    else:
        d.line(24, 181, 24, 141, CA)
        d.line(24, 141, 46, 141, CA)
    d.zone("inversor", "Inversor")
    d.rect(46, 129, 24, 24, EQUIP)
    d.line(46, 129, 70, 153, EQUIP)
    d.text("CA", 52, 147, 2.8)
    d.text("CC", 64, 135, 2.8)
    label(d, 41, 171, 47, "INVERSOR", 2.6)
    label(d, 41, 164, 47, project.inverter_model, 2.3)
    d.zone("interrupcao", "Interrupção e anti-ilhamento")
    d.line(58, 129, 58, 122, PROTECTION, "DASHED")
    d.rect(16, 107, 69, 15, PROTECTION)
    d.text("INTERRUPÇÃO   /   ANTI-ILHAMENTO", 50.5, 117.5, 2.1)
    d.text("Sub e sobretensão / frequência / sincronismo", 50.5, 111, 1.95)
    d.zone("string_box_cc", "String Box CC")
    d.line(70, 141, 91, 141, CC)
    d.rect(89, 102, 61, 59, FRAME, "DASHED")
    d.text("PROTEÇÃO CC", 117, 167, 2.6)
    if protection.get("dc_breaker"):
        d.draw_breaker_symbol(99, 141, f"DJ CC {protection['dc_breaker']:g} A")
    else:
        d.line(91, 141, 107, 141, CC)
    d.line(107, 141, 111.5, 141, CC)
    d.draw_disconnect_switch(119, 141, "SECC. CC")
    d.line(126.5, 141, 183, 141, CC)
    earthing(d, 129, 141, CC, s["dps_dc_voltage"], left_width=31)
    d.draw_conductor_ticks(159, 141, 2, CC)
    label(d, 152, 148, 29, f"CC {project.dc_cable_section_mm2:g} mm²", 2.3)
    d.zone("gerador_fv", "Gerador FV")
    d.draw_pv_symbol(194, 141)
    label(d, 171, 170, 59, "GERADOR FOTOVOLTAICO", 2.5)
    label(d, 171, 163, 58, f"{project.module_count} × {project.module_power_wp} Wp", 2.4)
    label(d, 171, 159, 58, s["module_model"], 2.25)
    d.line(194, 132, 194, 118, CA, "DASHED")
    d.draw_earth_symbol(194, 113)
    d.text("PE", 204, 114, 2.3)
    d.zone()
    _details(d, project, spec)
    d.line(8, 98, 238, 98, FRAME)
    d.zone("quadro_blocos", group="quadros")
    label(d, 15, 91, 142, "02    BLOCOS   /   NDU 013.09", 2.75)
    for i, txt in enumerate(("REDE BT", "MEDIDOR", "QGBT", "INVERSOR", "MÓDULOS")):
        x = 15 + i*29
        d.rect(x, 71, 24, 12, EQUIP)
        d.text(txt, x+12, 77, 2.05)
        if i:
            d.line(x-5, 77, x, 77, CC if i == 4 else CA)
    label(d, 15, 63, 142, f"{entry.grid}  /  {project.inverter_power_kw:g} kW CA  /  {len(strings)} string(s)  /  {project.system_power_kwp:g} kWp", 2.35)
    label(d, 15, 54, 142, f"Geração já instalada? {entry.installed}   /   Confirmar carga, ramais e proteções do QGBT.", 2.15)
    plaque(d, spec, 195, 74, 50)
