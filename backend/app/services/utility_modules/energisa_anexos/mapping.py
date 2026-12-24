"""Origem e validação dos dados do pacote NDU 013 v9 / 015 v8."""

import re
from decimal import Decimal

from ..coordinates import sirgas_utm
from . import compensation, lists

CLASSES = {
    "B1 — Residencial": 0,
    "B2 — Rural": 3,
    "B3 — Comercial / Serviços": 1,
    "B3 — Industrial BT": 2,
    "B4 — Poder Público": 4,
    "Serviço Público": 5,
}
MODES = {"local": 0, "remoto": 1, "multiplas": 2, "compartilhada": 3}
# Exceções literais da fórmula CONFIG!K20. Excel compara sem distinguir caixa.
PB = {"CAMPINA GRANDE", "LAGOA SECA", "QUEIMADAS", "FAGUNDES", "MASSARANDUBA", "BOA VISTA"}
ESS = {
    "EXTREMA",
    "TOLEDO",
    "CAMBUI",
    "SENADOR AMARAL",
    "CAMANDUCAIA",
    "VILA MONTE VERDE",
    "ITAPEVA",
    "BUENO BRANDAO",
    "MUNHOZ",
    "ESTIVA",
    "PANTANO DAS ROSAS",
    "PONTE SEGURA",
}


def _equipment(category, code, model):
    def key(value):
        return re.sub(r"\s+", "", value).upper()

    matches = [
        (brand, item)
        for brand, items in lists()[category].get(code, {}).items()
        for item in items
        if key(item.split(" - ", 1)[-1]) == key(model or "")
    ]
    return matches[0] if len(matches) == 1 else ("", "")


def map_inputs(project, cfg, code):
    """Apenas monta o plano. Chamador deve bloquear a escrita se houver erros."""
    f = cfg.official_forms
    data = lists()
    src = data["SOLICITACAO"]
    md = data["MD-SOLAR"]
    s = project.sizing_details or {}
    from app.services.canonical_source import resolve_canonical_grounding
    bom = dict((s.get("bom") or {}).get("values", {}))
    rods = resolve_canonical_grounding(project).rods
    if rods is not None:
        bom["rods"] = rods
    errors = []

    def check(ok, label):
        if not ok:
            errors.append("Energisa · " + label)

    def num(value, lo, hi):
        return value is not None and lo <= value <= hi

    doc = compensation.digits(project.client_document)
    uc = cfg.uc_number.strip()
    state = f.state.upper()
    city = (
        next((name for name in data.get(state, []) if name.upper() == f.city.upper()), "")
        if state in src["I10"]
        else ""
    )
    utility = "EPB" if city.upper() in PB else "ESS" if city.upper() in ESS else data["uf_codigo"].get(state)
    cls = src["I7"][CLASSES[cfg.consumer_class]] if cfg.consumer_class in CLASSES else ""
    if cls and cfg.consumer_class == "Serviço Público" and not str(cfg.subgroup or "").strip():
        from app.services.canonical_source import read_canonical_source

        cls_prov = read_canonical_source(project).provenance_v1.get("consumer_class")
        if cls_prov and cls_prov.origem == "fatura":
            cls = ""
    check(
        re.fullmatch(r"[0-9]+", uc) and uc.strip("0") or uc == "UC NOVA",
        "Solicitação C7 · informe o código da UC sem prefixo ou dígito, ou UC NOVA.",
    )
    check(cls, "Solicitação I7 · confira a classe da UC.")
    check(project.client_name.strip(), "Solicitação C8 · informe o titular.")
    check(compensation.valid_id(doc), "Solicitação C13 · confira CPF/CNPJ do titular.")
    check(f.street, "Solicitação C9 · informe o logradouro.")
    check(re.fullmatch(r"[0-9]{1,13}", f.number), "Solicitação C10 · informe número do imóvel.")
    check(f.district, "Solicitação E10 · informe o bairro.")
    check(state in src["I10"], "Solicitação I10 · selecione a UF.")
    check(city and utility == code, "Solicitação I11 · confira cidade, UF e distribuidora na lista Energisa.")
    cep = compensation.digits(f.postal_code)
    check(re.fullmatch(r"[0-9]{8}", cep), "Solicitação K10 · informe o CEP com oito dígitos.")
    for cell, text in (("C11", f.email), ("G27", f.applicant_email)):
        check(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", text), f"Solicitação {cell} · confira o e-mail.")
    for cell, text in (("C12", f.phone), ("I12", f.mobile), ("C27", f.applicant_phone)):
        check(
            re.fullmatch(r"[1-9][0-9]{9,10}", compensation.digits(text)),
            f"Solicitação {cell} · informe o telefone com DDD.",
        )
    check(f.applicant, "Solicitação D26 · identifique o cliente/procurador legal.")
    check(
        cfg.grid_voltage in data.get(code, []),
        "Solicitação J15 · selecione a tensão da rede compatível com a distribuidora.",
    )
    check(project.connection_type.upper() in src["D16"], "Solicitação D16 · confira o tipo de conexão.")
    check(f.service in src["D17"], "Solicitação D17 · informe o tipo de ramal.")
    check(f.loads, "Relação de carga · adicione os equipamentos e fatores de demanda.")
    loads = {}
    total = Decimal(0)
    for n, load in enumerate(f.loads, 16):
        if not (
            load.name
            and num(load.watts, 0.001, 9999000)
            and num(load.quantity, 1, 9999)
            and num(load.factor, 0, 1)
        ):
            errors.append(
                f"Energisa · Relação de carga, linha {n} · informe equipamento, quantidade, W e fator de 0 a 1."
            )
            continue
        total += Decimal(str(load.watts)) * load.quantity / 1000
        loads.update({f"B{n}": load.quantity, f"C{n}": load.name, f"F{n}": load.watts, f"H{n}": load.factor})
    check(0 < total <= 9999, "Solicitação D15 · confira a soma das potências instaladas.")
    request = {
        "C7": uc,
        "I7": cls,
        "C8": project.client_name,
        "C9": f.street,
        "C10": int(f.number) if re.fullmatch(r"[0-9]{1,13}", f.number) else None,
        "E10": f.district,
        "I10": state,
        "K10": cep,
        "C11": f.email,
        "I11": city,
        "C12": compensation.digits(f.phone),
        "I12": compensation.digits(f.mobile),
        "C13": doc,
        "D15": float(total),
        "J15": cfg.grid_voltage,
        "D16": project.connection_type.upper(),
        "D17": f.service,
        "D20": src["D20"][0],
        "H20": src["H20"][1],
        "D26": f.applicant,
        "C27": compensation.digits(f.applicant_phone),
        "G27": f.applicant_email,
    }
    declared = set(f.declarations)
    check(declared <= {int(k) for k in data["declaracoes"] if k != "29"}, "Formulário · marcação inválida.")
    required = {6, 7 if len(doc) == 14 else 8, 9, 10, 17, 19, 20, 21, 32}
    if cfg.credit_allocations:
        required.add(22)
    if f.modality in ("multiplas", "compartilhada"):
        required.add(23)
    for n in sorted(required - declared):
        errors.append(f"Energisa · Formulário K{n} · confira a declaração ou documentação correspondente.")
    check(f.inspection is not None, "Formulário K29 · indique se deseja a vistoria após aprovação.")
    form = {f"K{n}": "X" for n in declared}
    form["K29"] = data["FORMULARIO"]["K29"][0 if f.inspection else 1]
    check(
        f.existing_gd is False,
        "GD EXISTENTE · confirme ausência de geração anterior. Ampliação sem desenho validado.",
    )
    check(
        f.exclusive_transformer is False,
        "MD-SOLAR J61 · confirme ausência de transformador exclusivo. Caso especial bloqueado.",
    )
    check(not cfg.coupling_transformer, "MD-SOLAR J58 · transformador de acoplamento sem desenho validado.")
    check(cfg.generation_installed is not None, "MD-SOLAR H22 · indique se a GD já foi instalada.")
    check(cfg.entrance_environment, "MD-SOLAR K22 · informe o ambiente da entrada.")
    check(cfg.entrance_breaker_a, "MD-SOLAR B15 · informe o disjuntor geral.")
    check(num(f.power_factor, 0.001, 1), "MD-SOLAR D15 · informe fator de potência maior que 0 e até 1.")
    check(f.modality in MODES, "MD-SOLAR B17 · selecione modalidade de compensação.")
    check(f.conductors in (1, 2), "MD-SOLAR C22 · informe 1 ou 2 cabos por fase.")
    for cell, size in (("E22", f.phase_mm2), ("F22", f.neutral_mm2), ("G22", f.earth_mm2)):
        check(
            num(size, 1, 999999999), f"MD-SOLAR {cell} · confira bitola inteira do padrão de entrada em mm²."
        )
    check(num(f.planned_month, 1, 12), "MD-SOLAR I22 · informe mês de ligação.")
    check(str(f.planned_year) in md["J22"], "MD-SOLAR J22 · ano fora da lista original de 2023 a 2027.")
    try:
        pos = sirgas_utm(f.entry_latitude, f.entry_longitude)
        band = "CDEFGHJKLMNPQRSTUVWX"[int((f.entry_latitude + 80) // 8)]
        zone = str(pos["fuso"]) + band
        x, y = round(pos["easting"]), round(pos["northing"])
        check(
            zone in md["F19"] and x >= 111111 and 1111111 <= y <= 9999999,
            "MD-SOLAR F19/H19/J19 · coordenadas fora das opções UTM do modelo.",
        )
    except (TypeError, ValueError, IndexError):
        zone = x = y = None
        errors.append("Energisa · MD-SOLAR F19/H19/J19 · informe as coordenadas reais do padrão de entrada.")
    check(
        f.spd_rating in ("In", "Imax"),
        "MD-SOLAR I16/K16 · confirme com o RT qual corrente do DPS usar, In ou Imax.",
    )
    rating = "_in_ka" if f.spd_rating == "In" else "_max"
    for cell, key, limit in (
        ("E17", "rods", 9999),
        ("I16", "ac" + rating, 1000),
        ("K16", "dc" + rating, 1000),
        ("L16", "dc_breaker", 10000),
    ):
        check(
            num(bom.get(key), 0.001, limit),
            f"MD-SOLAR {cell} · confira { {'E17': 'hastes', 'I16': 'DPS CA', 'K16': 'DPS CC', 'L16': 'disjuntor CC'}[cell] } no dimensionamento.",
        )
    check(project.breaker_rating_a and project.breaker_rating_a > 0, "MD-SOLAR J16 · confira disjuntor CA.")
    mod, model = _equipment("modulos", code, s.get("module_model"))
    inv, inverter = _equipment("inversores", code, project.inverter_model)
    check(mod, "MD-SOLAR D31/G31 · módulo ausente ou ambíguo no catálogo oficial. Confira o modelo exato.")
    check(inv, "MD-SOLAR D46/G46 · inversor ausente ou ambíguo no catálogo oficial. Confira o modelo exato.")
    area = f.array_area
    if bom.get("length") and bom.get("width"):
        area = round(bom["length"] * bom["width"] * project.module_count / 1e6, 4)
    check(num(area, 0.001, 100000), "MD-SOLAR J31 · informe a área total dos módulos em m².")
    check(
        num(project.module_count, 1, 9999)
        and num(project.module_power_wp, 100, 999)
        and abs(project.module_count * project.module_power_wp / 1000 - project.system_power_kwp) < 0.0051,
        "MD-SOLAR C31/K31 · potência CC diverge do projeto ou excede os limites do modelo.",
    )
    from app.services.canonical_source import is_grupo_b_subgroup

    check(
        s.get("inverter_quantity") == 1
        and s.get("inverter_type") == "string"
        and num(project.inverter_power_kw, 0.001, 75)
        and is_grupo_b_subgroup(cfg.subgroup),
        "MD-SOLAR C46/J46 · somente microgeração BT com um inversor string.",
    )
    check(s.get("nominal_voltage_v"), "MD-SOLAR L46 · confira tensão nominal do inversor.")
    memorial = {
        "B15": cfg.entrance_breaker_a,
        "D15": f.power_factor,
        "B17": md["B17"][MODES.get(f.modality, 0)],
        "E17": bom.get("rods"),
        "I16": bom.get("ac" + rating),
        "J16": project.breaker_rating_a,
        "K16": bom.get("dc" + rating),
        "L16": bom.get("dc_breaker"),
        "F19": zone,
        "H19": x,
        "J19": y,
        "B22": "BAIXA",
        "C22": f.conductors,
        "E22": f.phase_mm2,
        "F22": f.neutral_mm2,
        "G22": f.earth_mm2,
        "H22": "SIM" if cfg.generation_installed else "NÃO",
        "I22": md["I22"][f.planned_month - 1] if num(f.planned_month, 1, 12) else "",
        "J22": str(f.planned_year),
        "K22": "RURAL" if cfg.entrance_environment == "rural" else "URBANO",
        "C31": project.module_count,
        "D31": mod,
        "G31": model,
        "J31": area,
        "K31": project.module_power_wp / 1000,
        "C46": s.get("inverter_quantity"),
        "D46": inv,
        "G46": inverter,
        "J46": project.inverter_power_kw,
        "L46": s.get("nominal_voltage_v"),
        "J58": "NÃO",
        "J61": "NÃO",
    }
    for cell, kw in (("G15", f.contracted_load_kw), ("G17", f.contracted_generation_kw)):
        if kw is not None:
            check(num(kw, 0, 10000), f"MD-SOLAR {cell} · confira demanda contratada em kW.")
            memorial[cell] = kw
    if not cfg.credit_allocations and 22 in declared:
        errors.append("Energisa · Formulário K22 marcado sem beneficiárias.")
    errors.extend("Energisa · Anexo III · " + error for error in compensation.checks(project, cfg))
    check(
        len(cfg.credit_allocations) <= 10,
        "UC BENEFICIARIAS · a planilha tem dez vagas. Solicite orientação à Energisa para o excedente.",
    )
    rows = {}
    for n, r in enumerate(cfg.credit_allocations, 15):
        rows.update(
            {
                f"B{n}": r.uc_number,
                f"C{n}": r.holder_name,
                f"F{n}": compensation.digits(r.document),
                f"H{n}": r.address,
                f"K{n}": r.percentage,
            }
        )
    cells = {6: request, 7: loads, 8: form, 10: memorial, 11: rows}
    for number, entries in cells.items():
        for address, value in entries.items():
            if isinstance(value, str) and (
                value.strip().casefold()
                in {"todo", "tbd", "xxx", "exemplo", "não informado", "nao informado", "não informada"}
                or re.search(r"[\x00-\x1f]|_x[0-9a-fA-F]{4}_", value)
            ):
                errors.append(f"Energisa · substitua o conteúdo inválido da aba {number}, célula {address}.")
    return cells, errors
