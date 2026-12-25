"""Verificações de projeto preliminar. Nunca inferir certificação ou dados de curto-circuito."""

from collections import Counter
from math import ceil, floor, sqrt

from app.schemas.bom import FIELDS
from app.services.solar_engine import (
    STANDARD_BREAKERS_A,
    dc_drop_pct,
    corrected_module_voc,
    inverter_phase_current,
)

BREAKERS = STANDARD_BREAKERS_A
SECTIONS = FIELDS["ac_section"]["options"]
# NBR 5410, tabela 36, cobre PVC, três condutores carregados (conservador para dois).
PVC = {
    "A1": [18, 24, 31, 42, 56, 73, 89, 108, 136, 164, 188, 216, 245, 286],
    "A2": [17.5, 23, 29, 39, 52, 68, 83, 99, 125, 150, 172, 196, 223, 261],
    "B1": [21, 28, 36, 50, 68, 89, 110, 134, 171, 207, 239, 275, 314, 370],
    "B2": [20, 27, 34, 46, 62, 80, 99, 118, 149, 179, 206, 236, 268, 313],
    "C": [24, 32, 41, 57, 76, 96, 119, 144, 184, 223, 259, 299, 341, 403],
    "D": [24, 31, 39, 52, 67, 86, 103, 122, 151, 179, 203, 230, 258, 297],
}
# Circuitos em feixe (tabela 42). Para intervalos usar a faixa seguinte.
GROUP = {1: 1, 2: 0.8, 3: 0.7, 4: 0.65, 5: 0.6, 6: 0.57, 7: 0.54, 8: 0.52, 9: 0.5, 12: 0.45, 16: 0.41, 20: 0.38}


def factor(temp, limit, count, buried=False):
    group = next(v for n, v in GROUP.items() if n >= count)
    reference = 20 if buried else 30
    # Derating térmico, sem crédito de aumento em ambientes frios.
    return group * min(1, sqrt(max(0, limit - temp) / (limit - reference)))


def layout(n, spec, units, m, cold, offset, error, warn):
    """Atribui cada MPPT a um inversor. Paralelos de um mesmo MPPT têm séries iguais."""
    micro = spec["architecture"] == "Microinversor"
    vmax = spec["max_dc_voltage_v"]
    max_s = floor(min(vmax / cold, spec["mppt_max_v"] / m["vmpp"]))
    min_s = max(1, ceil(spec["mppt_min_v"] / m["vmpp"]))
    if micro:
        max_s = min(max_s, 2 if vmax >= 100 else 1)
    count = units * spec["mppt_count"]
    parallel = spec.get("parallel")
    count = min(count, max(1, n // (min_s * (parallel or 1))))
    # Distribuição equilibrada e busca de divisor para evitar paralelos desiguais.
    plan = []
    left = n
    for i in range(count):
        if left <= 0:
            break
        slots = count - i
        target = ceil(left / slots)
        if not parallel and target < min_s:
            slots = max(1, left // min_s)
            target = ceil(left / slots)
        p = parallel or max(1, ceil(target / max(1, max_s)))
        if not parallel and target % p:
            p = next(
                (
                    j
                    for j in range(p, min(target, spec["strings_per_mppt"]) + 1)
                    if target % j == 0 and target // j >= min_s
                ),
                p,
            )
        series, remainder = divmod(target, p)
        if remainder or not series:
            error("unequal", "Paralelos exigem séries iguais no mesmo MPPT. Ajuste módulos ou strings.")
        channel = offset + (i % units) * spec["mppt_count"] + i // units + 1
        plan.extend([[series + int(j < remainder), channel] for j in range(min(p, target))])
        left -= target
        if p > spec["strings_per_mppt"]:
            error("inputs", "O paralelismo excede as entradas por MPPT da ficha.")
        if series < min_s or (series + bool(remainder)) * m["vmpp"] > spec["mppt_max_v"]:
            error("mppt_voltage", "Vmp da série fora da faixa de rastreamento do MPPT em STC.")
        if (series + bool(remainder)) * cold > vmax:
            error("voc", "Voc corrigida supera a tensão admissível do inversor.")
        if m["imp"] * p > spec["max_input_current_a"]:
            error("imp", "Corrente de operação das strings supera o limite do MPPT.")
        if spec.get("max_isc") and m["isc"] * p > spec["max_isc"]:
            error("isc", "Isc em paralelo excede a corrente de curto-circuito do MPPT.")
    if not spec.get("max_isc"):
        warn("isc_unknown", "Confira Isc máxima por MPPT na ficha do inversor.")
    if len({(mppt - offset - 1) // spec["mppt_count"] for _, mppt in plan}) < units:
        error("idle", "Há inversores sem módulos conectados.")
    return plan


def electrical(s, v, fleets, requires_switch, error, warn, *, ess=False):
    cold = corrected_module_voc(v["voc"], v["beta_voc"], v["min_temp"])
    gain = 1 + v["gain"] / 100
    module = dict(v, isc=v["isc"] * gain, imp=v["imp"] * gain)
    plan, offset = [], 0
    for spec, units, n in fleets:
        local = layout(n, spec, units, module, cold, offset, error, warn)
        plan.extend(local)
        per_inverter = Counter()
        for length, channel in local:
            per_inverter[(channel - offset - 1) // spec["mppt_count"]] += length
        offset += units * spec["mppt_count"]
        if (
            spec.get("max_dc_kwp")
            and max(per_inverter.values()) * s["module_power_wp"] > spec["max_dc_kwp"] * 1000
        ):
            error("oversize", "Potência do arranjo excede o máximo CC da ficha.")
    series = [n for n, _ in plan]
    parallel = max(Counter(mppt for _, mppt in plan).values())
    channels = len({mppt for _, mppt in plan})
    voc = cold * max(series)
    isc = module["isc"]
    v["max_parallel"] = parallel
    if "parallel" not in v or v["parallel"] is None:
        v["parallel"] = parallel
    summary = " + ".join(f"{qty} × {length} mód." for length, qty in Counter(series).items())
    s.update(
        string_configuration=f"{summary} · {channels}/{offset} MPPTs",
        inverter_mppt_count=offset,
        voc_max_corrected_v=round(voc, 2),
        dc_voltage_limit_v=min(spec["max_dc_voltage_v"] for spec, _, _ in fleets),
    )
    micro = all(spec["architecture"] == "Microinversor" for spec, _, _ in fleets)
    exposed = v["spda"] and not v["separated"]
    v["topology"] = v["topology"] or ("Sem string box" if micro else "String Box CC externa")
    integrated = v["topology"] == "Proteção integrada"
    if v["topology"] == "Sem string box" and not micro:
        error("box", "Sem string box é exclusivo de microinversores. Selecione proteção externa ou integrada.")
    if integrated and (not v["switch_in"] or v["dc_in"] == "Não"):
        error("integrated", "Confirme seccionadora e DPS CC integrados na ficha do inversor.")
    for spec, _, _ in fleets[1:]:
        if integrated and (not spec.get("switch_in") or spec.get("dc_in") != v["dc_in"]):
            error(
                "mixed_cc",
                "Confirme seccionadora e classe de DPS CC em todos os inversores ou use proteção externa.",
            )
        if v["ac_in"] != "Não" and spec.get("ac_in") != v["ac_in"]:
            error("mixed_ac", "Não há confirmação de DPS CA integrado equivalente em todos os inversores.")
        for key in ("afci_in", "rsd_in"):
            v[key] = bool(v[key] and spec.get(key))
    v["inputs"] = v["inputs"] or len(plan)
    v["outputs"] = v["outputs"] or channels
    v["boxes_dc"] = max(ceil(len(plan) / v["inputs"]), ceil(channels / v["outputs"]))
    if v["outputs"] > v["inputs"] or v["boxes_dc"] > len(plan):
        error("ports", "Verifique entradas e saídas da string box.")
    v["fuse"] = v["fuse"] or ("Ambos os polos" if parallel >= 3 else "Sem fusível")
    if parallel >= 3 and v["fuse"] != "Ambos os polos":
        error("gpv", "NBR 16690 · Com 3 ou mais strings em paralelo no MPPT use gPV nos dois polos.")
    v["fuse_a"] = v["fuse_a"] or next(
        (a for a in [10, 12, 15, 16, 20, 25, 30, 32, 35, 40, 50, 63] if a >= 1.4 * isc), 63
    )
    v["dc_v"] = v["dc_v"] or (1000 if voc <= 1000 else 1500)
    v["switch_a"] = v["switch_a"] or next((a for a in BREAKERS if a >= 1.25 * isc * parallel), 630)
    if v["fuse"] != "Sem fusível":
        if not v["max_fuse"]:
            error("fuse_missing", "Informe I MOD MAX FUSE da ficha para validar o gPV.")
        if ess:
            # ESS-1: a sugestão de integradores não é um fator normativo da NDU.
            if v["fuse_a"] > 2.4 * isc + 1e-6:
                error("ess_gpv", "gPV acima do teto de segurança de 2,4 × Isc. Redimensione a proteção.")
            elif v["fuse_a"] < 1.5 * isc - 1e-6:
                warn("ess_gpv", "gPV abaixo da recomendação de 1,5 × Isc. Confira a coordenação com o RT.")
        if v["fuse_a"] < 1.4 * isc or (v["max_fuse"] and v["fuse_a"] > v["max_fuse"]):
            error("fuse_range", f"gPV exige In ≥ {1.4 * isc:.2f} A e ≤ I MOD MAX FUSE.")
    if not micro and (v["dc_v"] < voc or v["dc_poles"] < 2 or v["switch_a"] < 1.25 * isc * parallel):
        error("dc_switch", "Tensão, polos ou corrente insuficientes para seccionamento CC sob carga.")
    if v["dc_breaker"] and (
        not v["polarized"] or v["dc_breaker_v"] < voc or v["dc_breaker"] < 1.25 * isc * parallel
    ):
        error("dc_breaker", "Confira polaridade, tensão e corrente do disjuntor CC.")
    for side in ("dc", "ac"):
        built = v[side + "_in"]
        use_builtin = built != "Não" and (side == "ac" or integrated)
        key = side + "_class"
        v[key] = v[key] or (built if use_builtin else "I+II" if exposed else "II")
        if use_builtin and built != v[key]:
            error("class_" + side, "Classe do DPS selecionado diverge da proteção integrada.")
    v["ucpv"] = v["ucpv"] or next((a for a in [600, 1000, 1500] if a >= 1.1 * voc), 1500)
    if (not micro or v["topology"] != "Sem string box") and (v["dc_class"] == "DPS CA" or v["ucpv"] < 1.1 * voc):
        error("ucpv", f"Use DPS fotovoltaico CC em Y com Ucpv ≥ 1,1 × Voc corrigida ({1.1 * voc:.2f} V).")
    if v["dc_max"] and v["dc_in_ka"] and v["dc_max"] < v["dc_in_ka"]:
        error("dps_dc", "DPS CC com Imax menor que In.")
    if exposed and ("II" == v["ac_class"] or (not micro and v["dc_class"] == "II")):
        warn("spda", "SPDA sem separação · use DPS Classe I+II e confira Iimp com o projeto de descargas.")
    if not micro and (
        not v["up"] or not v["dc_in_ka"] or not v["dc_max"] or (v["dc_class"] == "I+II" and not v["iimp"])
    ):
        warn("surge", "Conferir In, Imax, Up e, para classe I+II, Iimp do DPS CC.")
    three = "Trifásico" in s["inverter_phase"]
    phases = 3 if three else 2 if s["connection_type"] == "Bifásico" else 1
    voltage = v["voltage"]
    ac = inverter_phase_current(s["inverter_power_kw"], voltage, three)
    design = ac * 1.25
    # Cada inversor tem seu próprio ramal até o quadro de paralelismo.
    # No alimentador comum dimensionamos pelo somatório das correntes.
    v["branches"] = []
    if s["inverter_quantity"] > 1:
        for idx, (spec, units, _) in enumerate(fleets):
            power = spec["power_kw"] if idx else s["inverter_unit_power_kw"]
            current = ac * power / s["inverter_power_kw"]
            rating = next((a for a in BREAKERS if a >= current * 1.25), 630)
            v["branches"].append(
                {"units": units, "power_kw": power, "current": round(current, 3), "rating": rating}
            )
        warn(
            "branches",
            "Verifique coordenação das proteções individuais com o disjuntor geral e os limites do fabricante.",
        )

    breaker = v["breaker"] = v["breaker"] or next((a for a in BREAKERS if a >= design), 630)
    if breaker not in BREAKERS:
        warn("rating", "In fora da série de referência. Confira o calibre comercial do disjuntor.")
    if breaker > 125 and v["breaker_type"] == "DIN":
        warn(
            "din", "Verifique disponibilidade e coordenação do disjuntor DIN acima de 125 A ou use caixa moldada."
        )
    v["poles"] = v["poles"] or phases
    if v["poles"] < phases or v["poles"] > phases + (phases != 2):
        error("poles", "Número de polos incompatível com as fases do circuito.")
    if not v["curve_note"] and v["curve"] != "C":
        warn("curve", "Justifique a curva selecionada e confira a atuação com o fabricante.")
    if v["fault"] and v["icu"] < v["fault"]:
        error("icu", "Icu inferior à corrente de curto presumida.")
    if not v["fault"]:
        warn("fault", "Confirme Icu no ponto de instalação com o curto-circuito presumido.")
    v["dr_a"] = v["dr_a"] or breaker
    if v["dr"] == "Sem DR":
        if not v["dr_note"]:
            error("dr_note", "Justifique a ausência de DR.")
    else:
        if v["dr_a"] < breaker or (v["dr"] == "DDR" and v["dr_a"] != breaker):
            error("dr_a", "In do IDR deve cobrir o disjuntor associado. No DDR use o mesmo In da proteção.")
        if v["required_dr"] in ("A", "B") and v["dr_type"] not in (v["required_dr"], "B"):
            warn(
                "dr", f"DR tipo {v['dr_type']} incompatível com exigência de tipo {v['required_dr']} do inversor."
            )
    v["uc"] = v["uc"] or next((a for a in [175, 275, 385, 440] if a >= voltage), 440)
    v["arrangement"] = v["arrangement"] or {1: "F+N+PE", 2: "2F+PE", 3: "3F+N+PE"}[phases]
    if v["uc"] < voltage / (sqrt(3) if three and "N" in v["arrangement"] else 1) or v["ac_max"] < v["ac_in_ka"]:
        error("dps_ac", "Uc ou Imax incompatível com o circuito CA.")
    if v["arrangement"][0] != {1: "F", 2: "2", 3: "3"}[phases]:
        error("dps_poles", "Arranjo do DPS CA incompatível com as fases.")
    v["disconnect"] = v["disconnect"] or ("Sim" if requires_switch else "Não")
    if requires_switch and v["disconnect"] != "Sim":
        error(
            "disconnect", f"{s['utility_company']} · regra cadastrada exige seccionamento CA visível com bloqueio."
        )
    if (s["inverter_power_kw"] > 75 or "MT" in v["entrance"]) and not v["relay"]:
        warn("relay", "Verifique proteção de interface e relé com a concessionária para MT ou minigeração.")
    s.update(
        nominal_voltage_v=voltage,
        nominal_ac_current_a=round(ac, 2),
        design_ac_current_a=round(design, 2),
        breaker_rating_a=breaker,
        breaker_poles=f"{v['poles']}P",
        breaker_specification=f"{'DDR' if v['dr'] == 'DDR' else 'Disjuntor'} {v['breaker_type']} {breaker}A {v['poles']}P curva {v['curve']} · Icu {v['icu']:g} kA",
        dps_ac_voltage=f"{v['uc']:g}V",
        dps_dc_voltage=f"{v['ucpv']:g}V DC" if not micro else "",
        dps_specification=f"DPS CA {v['ac_class']} {v['uc']:g}V"
        + ("" if micro else f" · DPS CC {v['dc_class']} {v['ucpv']:g}V"),
    )
    cables(s, v, min(series), module, ac, design, three, error, warn)
    if v["branches"]:
        s["breaker_specification"] += " · ramais " + ", ".join(
            f"{b['units']}× {b['rating']}A" for b in v["branches"]
        )
    return plan


def cables(s, v, shortest, module, ac, design, three, error, warn):
    temp = v["temperature"]
    if v["dc_insulation"] != "Solar 1,8 kV":
        error("pvc", "PVC comum proibido no lado CC. Selecione cabo solar NBR 16612 · 1,8 kV.")
    if v["dc_material"] == "TCCA" and not (v["dc_iz"] and v["dc_r"] and v["dc_section"]):
        error(
            "tcca", "TCCA · informe seção, resistência de serviço e Iz da ficha. Confira conformidade NBR 16612."
        )
    if not v["male"] or not v["female"]:
        warn("connectors", "Confirme o mesmo fabricante e família para os conectores FV.")
    elif v["male"].casefold() != v["female"].casefold():
        warn("mixed", "NBR 16690 · risco de intermutabilidade entre conectores de fabricantes diferentes.")
    if v["dc_material"] == "TCCA":
        warn(
            "tcca_ref",
            "Verifique a certificação do cabo. A indicação TCCA por si só não comprova atendimento à NBR 16612.",
        )
    if v["y"] and v["max_parallel"] < 2:
        warn("y", "Conectores Y sem paralelismo no arranjo.")
    slack = 1 + v["slack"] / 100
    mult = v["max_parallel"] if v["y"] else 1
    dc_factor = factor(temp, 90, v["dc_group"])
    # Dimensionamento CC preliminar pelo limite conservador do cobre B1 PVC
    # na ausência de ficha (sem aproveitar o ganho térmico da isolação solar).
    if not v["dc_iz"]:
        dc_factor = factor(temp, 70, v["dc_group"])
    required_dc = max(1.25 * module["isc"] * mult, v["fuse_a"] if v["fuse"] != "Sem fusível" else 0)
    for mm in [v["dc_section"]] if v["dc_section"] else [4, 6, 10, 16]:
        dc_iz = (v["dc_iz"] or PVC["B1"][SECTIONS.index(mm)]) * dc_factor
        voltage = shortest * v["vmpp"]
        drop = dc_drop_pct(v["dc_distance"] * slack, module["imp"] * mult, mm, voltage, v["dc_r"])
        dv = voltage * drop / 100
        if drop <= 3 and dc_iz >= required_dc:
            break
    v.update(
        dc_section=mm,
        dc_corrected=round(dc_iz, 2),
        dc_drop_v=round(dv, 3),
        dc_design=round(1.25 * module["isc"] * mult, 2),
    )
    if drop > 3:
        error("dc_drop", f"Queda CC de {drop:.2f}% acima de 3%. Aumente a seção ou reduza o percurso.")
    if dc_iz < required_dc:
        error("dc_iz", "Ampacidade CC corrigida inferior à corrente de projeto ou ao gPV.")
    s.update(
        dc_voltage_drop_percent=round(drop, 3),
        dc_cable_section_mm2=mm,
        dc_cable_distance_m=v["dc_distance"] / 2,
        dc_cable_specification=f"{mm:g} mm² {v['dc_material']} · {v['dc_insulation']} · {v['colors']}",
    )
    copper = v["ac_material"] == "Cobre"
    buried = v["method"] == "D"
    rated = 70 if v["ac_insulation"] == "PVC 70°C" else 90
    runs = v["runs"]
    correction = factor(v["soil"] if buried else temp, rated, max(v["ac_group"], runs), buried)
    table = PVC.get(v["method"])
    if (
        not copper or not table or v["ac_insulation"] == "Multiplexado" or buried and max(v["ac_group"], runs) > 1
    ) and not (v["ac_iz"] and v["ac_section"]):
        error(
            "manual_iz",
            "Para este método ou material informe seção CA e Iz de referência aplicável da tabela ou ficha.",
        )
    if (v["ac_iz"] and not v["ac_section"]) or ((v["dc_iz"] or v["dc_r"]) and not v["dc_section"]):
        error("manual_section", "Vincule a capacidade ou resistência informada à bitola manual correspondente.")
    if not v["dc_iz"] or (rated == 90 and not v["ac_iz"]):
        warn(
            "iz_ref",
            "Pré-dimensionamento conservador com tabela de cobre PVC 70 °C. Confira Iz do cabo solar e de isolação 90 °C pela ficha.",
        )
    if rated == 90 and not v["ac_iz"]:
        correction = factor(v["soil"] if buried else temp, 70, max(v["ac_group"], runs), buried)
    rho = (0.01724 if copper else 0.02826) * (1 + (0.00393 if copper else 0.00403) * (rated - 20))
    for section in [v["ac_section"]] if v["ac_section"] else SECTIONS:
        base = v["ac_iz"] or (table[SECTIONS.index(section)] if table and copper else 0)
        iz = base * correction * runs
        per_m = (sqrt(3) if three else 2) * rho * slack * ac / (runs * section)
        branch_fraction = (
            max((b["power_kw"] for b in v["branches"]), default=s["inverter_power_kw"]) / s["inverter_power_kw"]
        )
        dv1 = 100 * per_m * branch_fraction * v["ac_distance"] / v["voltage"]
        dv2 = 100 * per_m * v["feed_distance"] / v["voltage"]
        if iz >= v["breaker"] and dv1 + dv2 <= 2:
            break
    if not copper and section < 16:
        error("al", "Seção de alumínio abaixo de 16 mm². Verifique também as restrições de uso da NBR 5410.")
    if not design <= v["breaker"] <= iz:
        error(
            "breaker",
            f"Disjuntor incompatível. Exige-se {design:.2f} A de projeto ≤ In ≤ Iz corrigida de {iz:.2f} A.",
        )
    if dv1 + dv2 > 2:
        warn("ac_drop", f"Queda CA de {dv1 + dv2:.2f}% acima da meta de 2% do ramal FV. Confira o limite global.")
    v.update(
        ac_section=section,
        ac_base=base,
        ac_corrected=round(iz, 2),
        correction=round(correction, 4),
        drop_ac=round(dv1, 3),
        drop_feed=round(dv2, 3),
    )
    s.update(
        ac_cable_section_mm2=section,
        voltage_drop_percent=round(dv1 + dv2, 3),
        ac_cable_distance_m=v["ac_distance"] + v["feed_distance"],
        ac_cable_specification=f"{runs} × {section:g} mm² {v['ac_material']} {v['ac_insulation']} · método {v['method']}",
    )
