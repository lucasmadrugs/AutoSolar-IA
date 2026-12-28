"""BT, medição direta. Adaptação funcional do Anexo B.1 (mono/bi/tri), não um fac-símile."""
from app.services.utility_modules.cpfl_gd import installed_power_kw
from app.services.utility_modules.cpfl_gd.categories import (
    CATEGORIES,
    infer_category_from_entry,
    resolve_inverter_connection_kind,
)
from ..blocks.microgeracao import (
    CA, CC, EQUIP, FRAME, breaker, earthing, label, panel, plaque, supply,
)


def _conductor_spec(connection_type: str) -> tuple[str, str, str]:
    if connection_type == "Monofásico":
        return "MONOFÁSICO (2 FIOS: 1F+N+PE)", "1F + N + PE", "1P"
    if connection_type == "Bifásico":
        return "BIFÁSICO (3 FIOS: 2F+N+PE)", "2F + N + PE", "2P"
    return "TRIFÁSICO (4 FIOS: 3F+N+PE)", "3F + N + PE", "3P"


def _icc_label(grid_voltage: str, breaker_a: int | None) -> str:
    if not breaker_a:
        return "Icc GED 13 §6.12.1"
    is_380 = "380" in str(grid_voltage)
    if breaker_a <= 63:
        return "Icc mín. 5 kA (NBR NM 60898)" if is_380 else "Icc mín. 10 kA (NBR NM 60898)"
    if breaker_a <= 100:
        return "Icc mín. 10 kA (NBR IEC 60947)"
    return "Icc mín. 12 kA (NBR IEC 60947 · indireta)"


def _category_for_project(project):
    cfg = project.homologation_config or {}
    gf = cfg.get("guided_flow") or {}
    mf = gf.get("module_fields") or {}
    scoped = mf.get("cpfl/ged-15303-v13") or mf.get("cpfl/ged-15303-v13/rge") or mf
    code = str(scoped.get("cpfl_categoria_ged13") or "").strip().upper() if isinstance(scoped, dict) else ""
    if code in CATEGORIES:
        return CATEGORIES[code]
    return infer_category_from_entry(
        project.connection_type,
        cfg.get("grid_voltage"),
        cfg.get("entrance_breaker_a"),
    )


def _render_body(*, d, spec, project, s, entry, heading_suffix, wire_desc, poles_label, is_mono: bool):
    cfg = project.homologation_config or {}
    grid = str(cfg.get("grid_voltage") or ("220/380" if "380" in entry.grid else "127/220"))
    cat = _category_for_project(project)
    p_inst = installed_power_kw(project)
    dps_label = "Tipo II / 275 V" if "380" in grid else "Tipo II / 275 V (ou 175 V)"
    icc_txt = _icc_label(grid, cfg.get("entrance_breaker_a"))
    inv_kind = resolve_inverter_connection_kind(
        project.connection_type,
        cfg.get("inverter_phases"),
        s.get("inverter_phase"),
    )
    mono_in_tri = project.connection_type == "Trifásico" and inv_kind in ("FN", "FF")

    supply(d, 84, 251, s)
    d.zone("titulo_modelo", group="prancha")
    label(d, 118, 255, 114, f"BT  /  ANEXO B.1  —  {heading_suffix}", 2.65)
    p_inst_br = f"{p_inst:.2f}".replace(".", ",")
    cat_line = (
        f"Cat. {cat.code} (GED 13)   /   Pot. Instalada: {p_inst_br} kW"
        if cat
        else f"Pot. Instalada: {p_inst_br} kW   /   Cat. GED 13 pendente"
    )
    label(d, 118, 249.5, 114, cat_line, 2.2)

    d.zone("padrao_entrada", "Padrão de entrada")
    d.line(14, 246, 231, 246, FRAME, "DASHED")
    d.rect(53, 217, 170, 25, FRAME, "DASHED")
    d.text("PADRÃO", 31, 227)
    d.text("DE ENTRADA", 31, 221)
    d.line(84, 251, 84, 237, CA)
    if is_mono:
        # Marcação explícita de 2 condutores (1F+N) no ramal de entrada monofásico
        label(d, 58, 238.5, 22, "1F + N", 1.95)
    else:
        label(d, 56, 238.5, 24, wire_desc.replace(" + PE", ""), 1.85)
    d.zone("medicao", "Medição bidirecional")
    d.draw_bidirectional_meter(84, 227, 10)
    label(d, 106, 231, 110, "MEDIÇÃO BIDIRECIONAL", 2.95)
    meter_sub = f"Direta ({cat.box_spec})" if (cat and cat.direct_metering) else "Medição direta   /   energia consumida e injetada"
    label(d, 106, 224.5, 110, meter_sub, 2.15)
    if cat:
        label(d, 106, 219.5, 110, f"Ramal GED 13: Cu {cat.cable_cu_mm2} / Al {cat.cable_al_mm2} mm² · Eletrod. {cat.conduit_mm} mm", 1.95)

    d.line(84, 217, 84, 216, CA)
    d.zone("disjuntor_geral", "Disjuntor geral")
    breaker(d, 84, 208)
    label(d, 106, 211.5, 110, f"DISJUNTOR GERAL   /   {poles_label}", 2.85)
    label(d, 106, 205, 110, f"{entry.general}   /   {icc_txt}", 2.05)

    # GED 13 §6.12.2 e desenho 14. Compartimento de proteção separado do medidor.
    d.zone("padrao_entrada", "Padrão de entrada")
    outline = [(53, 217), (14, 217), (14, 159), (70, 159), (70, 196), (223, 196), (223, 217)]
    for start, end in zip(outline, outline[1:]):
        d.line(*start, *end, FRAME, "DASHED")
    label(d, 18, 208, 50, "PROTEÇÃO GERAL", 2.35)
    d.zone()
    d.line(84, 200, 84, 198.5, CA)
    d.wire(84, 198.5, 84, 178, CA, "trafo", "entre_medicao_e_fv", at=0.75)
    d.circle(84, 198.5, .85, CA)
    d.line(84, 198.5, 26, 198.5, CA)
    d.zone("dps_entrada", "DPS de entrada")
    d.draw_spd_symbol(26, 198.5, 170, "DPS DE ENTRADA", CA)
    d.draw_earth_symbol(26, 165)
    label(d, 32, 177, 37, dps_label, 2.0)
    pe_txt = f"BEP / PE {cat.ground_mm2} mm²" if cat else "BEP / PE"
    label(d, 36, 166, 33, pe_txt, 2.05)

    d.zone("cargas", "Cargas da UC")
    d.circle(84, 188, 1, CA)
    d.line(84, 188, 179, 188, CA)
    for dy in (-2, 2):
        d.line(175, 188+dy, 179, 188, CA)
    label(d, 185, 188, 43, "CARGAS DA UC")

    d.zone("disjuntor_fv", "Disjuntor FV")
    breaker(d, 84, 170)
    fv_tag = f"PROTEÇÃO FV   /   DJ {project.breaker_rating_a}A ({poles_label})"
    label(d, 106, 171, 111, fv_tag, 2.75)
    d.zone()
    d.wire(84, 162, 84, 145, CA, "chave_seccionadora_ca", "saida_inversor", at=0.68)
    d.line(84, 156, 35, 156, CA)
    d.circle(84, 156, .85, CA)
    d.zone("dps_ca", "DPS CA")
    earthing(d, 35, 156, CA, s["dps_ac_voltage"])
    d.zone("cabo_ca", "Cabeamento CA")
    label(d, 106, 156, 112, f"CA {project.ac_cable_section_mm2:g}mm² ({wire_desc})", 2.35)

    d.zone("inversor", "Inversor")
    d.draw_inverter_symbol(84, 132, 26, ac_top=True)
    label(d, 106, 137.5, 110, "INVERSOR   /   CC - CA", 2.95)
    label(d, 106, 131, 110, project.inverter_model, 2.35)
    inv_line = f"{entry.phases}   /   Anti-ilhamento + AFCI (Port. 140/515)"
    label(d, 106, 124.5, 110, inv_line, 2.05)
    if mono_in_tri:
        label(d, 106, 118.5, 110, f"ANEXO H: inversor {inv_kind} em UC trifásica", 2.0, (153, 55, 10))

    d.zone()
    d.line(84, 119, 84, 70, CC)
    d.zone("string_box_cc", "String Box CC")
    d.rect(22, 81, 84, 30, EQUIP, "DASHED")
    d.line(84, 105, 35, 105, CC)
    d.circle(84, 105, .85, CC)
    earthing(d, 35, 105, CC, s["dps_dc_voltage"])
    label(d, 112, 103, 50, "STRING BOX CC", 2.55)
    label(d, 112, 96, 50, f"CC {project.dc_cable_section_mm2:g}mm²", 2.35)

    d.zone("aterramento", "Aterramento")
    d.text("MALHA DE ATERRAMENTO PE", 39, 56, 2)
    d.zone("gerador_fv", "Gerador FV")
    d.draw_pv_symbol(84, 61)
    label(d, 106, 65, 57, "GERADOR FV", 2.95)
    label(d, 106, 58, 57, f"{project.module_count} × {project.module_power_wp} Wp", 2.35)
    plaque(d, spec, 197, 83, 50)


def _render_monofasico(*, drawer, spec, project, title_block, strings, entry):
    """Renderer monofásico próprio CPFL (2 fios: 1F+N+PE, disjuntor 1P, placa 13 × 13 cm)."""
    panel(drawer, spec, project, title_block, strings, entry)
    heading_suffix, wire_desc, poles_label = _conductor_spec("Monofásico")
    _render_body(
        d=drawer, spec=spec, project=project, s=project.sizing_details, entry=entry,
        heading_suffix=heading_suffix, wire_desc=wire_desc, poles_label=poles_label, is_mono=True,
    )


def _render_polifasico(*, drawer, spec, project, title_block, strings, entry):
    """Renderer bifásico/trifásico CPFL revisado contra GED 15303 v13.0 e GED 13 v46.0."""
    panel(drawer, spec, project, title_block, strings, entry)
    heading_suffix, wire_desc, poles_label = _conductor_spec(project.connection_type)
    _render_body(
        d=drawer, spec=spec, project=project, s=project.sizing_details, entry=entry,
        heading_suffix=heading_suffix, wire_desc=wire_desc, poles_label=poles_label, is_mono=False,
    )


def render(*, drawer, spec, project, title_block, strings, entry):
    if project.connection_type == "Monofásico":
        return _render_monofasico(
            drawer=drawer, spec=spec, project=project, title_block=title_block, strings=strings, entry=entry
        )
    return _render_polifasico(
        drawer=drawer, spec=spec, project=project, title_block=title_block, strings=strings, entry=entry
    )
