from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from math import ceil

from fastapi import HTTPException

from app.schemas.bom import CATEGORIES, SERVICES, STRUCTURE, LineEdit


def money(amount):
    return amount.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


def materialize(s, v, config, catalog, docs, plan, error, warn):
    items = []
    n, wp = s["module_count"], s["module_count"] * s["module_power_wp"]
    units = s["inverter_quantity"]

    # Um componente da mesma função substitui a linha calculada. Conservar os
    # mínimos e as verificações do motor, inclusive para itens de kits antigos.
    pending = {}
    for item_key in dict.fromkeys(config.extras):
        component = catalog.get(item_key)
        if not component or component.subcategoria in ("module", "inverter"):
            raise HTTPException(422, "Componente adicional indisponível.")
        pending[item_key] = component

    def add(
        section, role, model, quantity=1, unit="un", *, spec="", doc=None, key=None, flexible=False, cert=None
    ):
        if quantity <= 0:
            return
        category = CATEGORIES[max(0, section - 2)]
        if not doc and not key and role != "extra":
            key = next((k for k, x in pending.items() if (x.categoria, x.subcategoria, x.unidade)
                        == (category, role, unit)), None)
            if key:
                pending.pop(key)
        params = {k: v[k] for k in spec.split()}
        # Chave interna independente de quantidade, metragem, fabricante e preço. Não é um SKU.
        identity = str((model, unit, params)).encode()
        key = key or (f"{role}:{doc.id}" if doc else f"{role}:{sha256(identity).hexdigest()[:16]}")
        edit = config.lines.get(key, LineEdit())
        selected = catalog.get(edit.catalogo or key)
        if selected and not selected.ativo and not (config.kit_id or edit.catalogo or key in config.extras):
            selected = None
        if edit.catalogo and not selected:
            raise HTTPException(422, "Item de catálogo indisponível para esta empresa.")
        if selected and (
            selected.unidade != unit or selected.subcategoria != role or selected.categoria != category
        ):
            raise HTTPException(422, f"Categoria, função ou unidade incompatível com {model}.")
        if doc and edit.catalogo:
            raise HTTPException(422, "Troque o equipamento na biblioteca de geração.")
        if selected and (edit.catalogo or key in config.extras or section in (4, 5)):
            for param, value in selected.especificacoes_json.items():
                if param in params and params[param] != value:
                    error(
                        "catalog_" + role,
                        f"{model} diverge do catálogo em {param}. Confira a ficha ou troque o item.",
                    )
            if not selected.especificacoes_json and section in (4, 5):
                warn("catalog_" + role, f"Confirme na ficha de {selected.modelo} as especificações de {model}.")
        price = selected.preco_unitario if selected else None
        origin = "catalogo_global" if selected and selected.tenant_id is None else "manual_tenant"
        if "preco_unitario" in edit.model_fields_set:
            price = edit.preco_unitario
            origin = "manual_tenant"
        if doc and edit.quantidade is not None and edit.quantidade != quantity:
            error("qty_" + role, "Altere a quantidade de equipamentos na seção de dimensionamento.")
        if edit.quantidade is not None:
            if not flexible and edit.quantidade < round(quantity, 4):
                error("qty_" + role, f"{model} exige no mínimo {quantity:g} {unit}.")
            if edit.quantidade % 1 and unit in ("un", "kit"):
                error("fraction_" + role, "Unidades e kits exigem quantidade inteira.")
            quantity = edit.quantidade
        quantity = round(quantity, 4)
        total = money(Decimal(str(quantity)) * Decimal(str(price))) if price is not None else None
        items.append(
            {
                "chave": key,
                "section": section,
                "categoria": category,
                "subcategoria": role,
                "descricao": model,
                "unidade": unit,
                "quantidade": quantity,
                "modelo": doc.model_name if doc else selected.modelo if selected else model,
                "fabricante": doc.brand if doc else selected.fabricante if selected else "",
                "codigo_sku": selected.codigo_sku if selected else None,
                "especificacoes_json": {**(selected.especificacoes_json if selected and not doc else {}), **params},
                "modo_selecao": "manual"
                if edit.model_fields_set or config.values.keys() & params.keys()
                else "auto",
                "preco_unitario": float(price) if price is not None else None,
                "origem_preco": origin if price is not None else "nao_precificado",
                "incluir_na_proposta": edit.incluir_na_proposta,
                "datasheet_url": (selected.datasheet_url if selected and not doc else None)
                or (doc.datasheet_url if doc else None),
                "certificacao_ref": (selected.certificacao_ref if selected and not doc else None)
                or cert
                or (doc.inmetro_registry if doc and doc.integrador_id else None),
                "subtotal": float(total) if total is not None else None,
            }
        )

    add(
        1,
        "module",
        s["module_model"],
        n,
        doc=docs[0],
        spec="technology width length weight voc isc vmpp imp beta_voc max_fuse mod_warranty",
    )
    items[-1]["especificacoes_json"]["power_wp"] = s["module_power_wp"]
    add(
        2,
        "inverter",
        docs[1].model_name if docs[1] else s["inverter_model"],
        v["units"],
        doc=docs[1],
        spec="architecture voltage mppt_count strings_per_mppt mppt_min_v mppt_max_v max_dc_voltage_v max_input_current_a max_isc afci_in rsd_in dc_in ac_in switch_in ip_rating warranty_years",
    )
    items[-1]["especificacoes_json"]["power_kw"] = s["inverter_unit_power_kw"]
    items[-1]["especificacoes_json"]["modules"] = n - sum(e.modules for e in config.inverters)
    for extra, doc in zip(config.inverters, docs[2:]):
        add(2, "inverter", doc.model_name, extra.units, doc=doc)
        items[-1]["especificacoes_json"] = {**doc.specs_json, "modules": extra.modules}

    rows = min(v["rows"], n)
    if rows != v["rows"]:
        error("rows", "O número de fileiras excede o número de módulos.")
    per = v["per_table"] or ceil(n / rows)
    tables = []
    for i in range(rows):
        count = n // rows + int(i < n % rows)
        tables += [per] * (count // per) + ([count % per] if count % per else [])
    width = v["width"] if v["orientation"] == "Retrato" else v["length"]
    if not width:
        warn("width", "Informe as dimensões reais do módulo para calcular perfis, emendas e apoios.")
    segments = [ceil(count * (width or 0) / 1000 / v["stock"]) for count in tables]
    supports = sum(2 * (1 + ceil(count * (width or 0) / 1000 / v["span"])) for count in tables)
    mount = {
        "Telhado Cerâmico / Colonial": "Gancho",
        "Metálico zipado / Standing Seam": "Grampo sem perfuração",
        "Laje plana · lastro": "Lastro sem perfuração",
    }.get(v["roof"], "Suporte")
    if v["rail"] == "Mini-trilho" and not v["roof"].startswith("Metálico"):
        warn("mini", "Confirme compatibilidade do mini-trilho com a cobertura escolhida.")
    if v["rail"] == "Mini-trilho":
        supports = 2 * (n + len(tables))
    component_qty = {
        "rails": 2 * sum(segments),
        "joints": 2 * sum(max(0, x - 1) for x in segments),
        "supports": supports,
        "end": 4 * len(tables),
        "middle": 2 * (n - len(tables)),
        "screws": supports * v["screws"],
    }
    if v["rail"] == "Mini-trilho":
        component_qty.update(rails=0, joints=0, mini=supports)
    v["structure_qty"] = component_qty
    if v["pricing"] != "Componentes":
        qty, unit = {"Kit": (1, "kit"), "Módulo": (n, "un"), "Wp": (wp, "Wp")}[v["pricing"]]
        add(3, "frame", v["roof"], qty, unit, spec="roof material rail foundation", flexible=True)
    else:
        if v["rail"] == "Mini-trilho":
            add(3, "mini", "Mini-trilho", supports, spec="material roof", flexible=True)
        else:
            add(
                3,
                "rails",
                f"Trilho {v['stock']:g} m",
                component_qty["rails"],
                spec="material stock",
                flexible=True,
            )
            add(3, "joints", "Emenda", component_qty["joints"], spec="material", flexible=True)
        add(3, "supports", mount + " · " + v["roof"], supports, spec="material foundation roof", flexible=True)
        add(3, "end", "Grampo final", component_qty["end"], spec="material", flexible=True)
        add(3, "middle", "Grampo intermediário", component_qty["middle"], spec="material", flexible=True)
        add(3, "screws", "Parafuso de fixação", component_qty["screws"], spec="material", flexible=True)
        if v["foundation"]:
            add(3, "foundation", v["foundation"], len(tables), "kit", flexible=True)
    if v["salinity"] != "Normal":
        add(3, "epdm", "Vedação EPDM reforçada · " + v["salinity"], supports)
    for k, label in STRUCTURE.items():
        if v[k]:
            add(3, k, label, 1, "vb", flexible=True)

    channels = len({mppt for _, mppt in plan})
    strings = len(plan)
    if v["topology"] == "String Box CC externa":
        add(
            4,
            "box",
            f"String Box CC {v['inputs']}E/{v['outputs']}S · {v['box']}",
            v["boxes_dc"],
            spec="box inputs outputs",
        )
        add(
            4,
            "switch",
            f"Seccionadora CC {v['switch_a']:g} A · {v['dc_v']} V",
            channels,
            spec="switch_a dc_v dc_poles",
        )
        add(
            4,
            "spd_dc",
            f"DPS CC Y 3P · {v['dc_class']} · {v['ucpv']:g} V",
            channels,
            spec="dc_class ucpv dc_in_ka dc_max iimp up",
        )
    if v["fuse"] != "Sem fusível":
        qty = strings * (2 if v["fuse"] == "Ambos os polos" else 1)
        add(4, "gpv", f"Fusível gPV {v['fuse_a']:g} A · {v['dc_v']} V", qty, spec="fuse_a dc_v")
        add(4, "holder", "Porta-fusível gPV", qty, spec="fuse_a dc_v")
    if v["dc_breaker"]:
        add(4, "dc_breaker", "Disjuntor CC polarizado", channels, spec="dc_breaker dc_breaker_v")
    if v["board"] == "Quadro dedicado":
        add(4, "board", "Quadro CA dedicado")
    add(
        4,
        "breaker",
        s["breaker_specification"],
        spec="breaker_type breaker poles curve icu" + (" dr_ma dr_type" if v["dr"] == "DDR" else ""),
    )
    for idx, b in enumerate(v["branches"]):
        add(
            4,
            f"branch_{idx}",
            f"Disjuntor do ramal {b['power_kw']:g} kW · {b['rating']} A",
            b["units"],
            spec="poles curve icu",
        )
    if v["dr"] == "IDR":
        add(4, "idr", f"IDR {v['dr_type']} · {v['dr_ma']} mA", spec="dr_type dr_ma dr_a poles")
    if v["ac_in"] == "Não":
        add(4, "spd_ac", f"DPS CA {v['ac_class']} · {v['uc']:g} V", spec="ac_class uc arrangement ac_in_ka ac_max")
    if v["disconnect"] == "Sim":
        add(4, "disconnect", "Seccionadora CA com cadeado", spec="poles breaker")
    if v["relay"]:
        add(4, "relay", "Relé de interface · " + v["ansi"])
    if v["meter"]:
        add(4, "meter", "Medidor CA e TC bipartido", 1, "kit")

    slack = 1 + v["slack"] / 100
    ac_length = v["ac_distance"] + v["feed_distance"]
    wires = (5 if "Trifásico" in s["inverter_phase"] else 3) * v["runs"]
    add(
        5,
        "cable_dc",
        "Cabo CC · " + s["dc_cable_specification"],
        strings * v["dc_distance"] * slack,
        "m",
        spec="dc_material dc_section dc_insulation colors",
    )
    installed_ac = v["ac_distance"] * units + v["feed_distance"]
    add(
        5,
        "cable_ac",
        f"Cabo CA · {v['ac_section']:g} mm² {v['ac_material']} {v['ac_insulation']}",
        wires * installed_ac * slack,
        "m",
        spec="ac_material ac_section ac_insulation",
    )
    add(5, "plug", "Par de conectores " + v["plug"], strings * 2, "kit", spec="male female")
    if v["y"]:
        add(5, "y", "Conector Y", 2 * (strings - channels))
    add(5, "gland", "Prensa-cabo", 2 * strings + 2)
    add(5, "term", "Terminal " + v["term"], 2 * wires * (units + int(v["feed_distance"] > 0)))
    add(5, "tape", "Fita autofusão e abraçadeiras · " + v["ties"], 1, "kit")
    route = v["dc_distance"] / 2 + ac_length
    add(5, "conduit", v["conduit"], route, "m")
    add(5, "clamp", "Suporte da infraestrutura", ceil(route / v["support_span"]))
    add(5, "boxes", "Caixa de passagem", v["boxes"])

    add(6, "earth", f"{v['earth']} {v['pe']:g} mm²", v["pe_length"] or route, "m")
    for k, model in [("rod", "Haste " + v["rod"]), ("bond", v["bond"]), ("inspection", "Caixa de inspeção")]:
        add(6, k, model, v["rods"])
    add(6, "clips", "Clipe de equipotencialização", n)
    for k, label in {
        "bep": "BEP",
        "upgrade": "Adequações SPDA",
        "signage": "Placas GD",
        "labels": "Etiquetas UV",
    }.items():
        if v[k]:
            add(6, k, label, 1, "kit")
    if v["afci"] == "Externo":
        add(6, "afci", "AFCI externo", units)
    if v["rsd"] in ("Otimizadores MLPE", "Módulo RSD"):
        add(6, "rsd", v["rsd"], n)
    if v["emergency"] == "Sim":
        add(6, "emergency", "Botão de emergência")
    if v["battery"] == "Sim":
        add(
            7,
            "battery",
            f"Bateria {v['chemistry']} · {v['battery_v']}",
            v["batteries"],
            spec="chemistry battery_v kwh",
            cert=v["cert"],
        )
        if v["bms"]:
            add(7, "bms", "BMS")
        if v["rack"]:
            add(7, "rack", "Rack / gabinete")
        if v["backup"] != "Sem EPS":
            add(7, "eps", "Quadro EPS · " + v["backup"], 1, "kit")
            add(7, "eps_breaker", "Disjuntores EPS", v["eps"])
    if v["logger"] != "Nenhum":
        add(7, "logger", "Datalogger " + v["logger"])
    if v["smart"] or v["zero"]:
        add(7, "smart", "Smart Meter + TCs", 1, "kit")
    if v["station"]:
        add(7, "station", "Estação solarimétrica")
    if v["entrance"] != "Nenhuma":
        add(7, "entrance", v["entrance"], 1, "vb", spec="kva ratio")
    for k, label in SERVICES.items():
        if v[k]:
            add(8, k, label, 1, "vb", flexible=True)
    if v["labor"] != "Não incluir":
        qty, unit = {"Fechada": (1, "vb"), "Por módulo": (n, "un"), "Por kWp": (wp / 1000, "kWp")}[v["labor"]]
        add(8, "labor", "Instalação elétrica e mecânica", qty, unit)
    for key, item in pending.items():
        if item.subcategoria in ("spd_dc", "spd_ac", "gpv", "holder"):
            error("protecao_" + key, f"{item.modelo} fora do arranjo calculado. Confira DPS integrado e fusíveis ou remova a duplicidade.")
        elif item.subcategoria != "extra":
            warn("complemento_" + key, f"{item.modelo} como complemento. Confira a necessidade na obra.")
        add(
            CATEGORIES.index(item.categoria) + 2,
            item.subcategoria,
            item.modelo,
            1,
            item.unidade,
            key=key,
            flexible=True,
        )
    return items


def totals(items, v, watts, previous):
    groups = dict.fromkeys(CATEGORIES, Decimal(0))
    missing = 0
    for item in items:
        if item["incluir_na_proposta"]:
            groups[item["categoria"]] += Decimal(str(item["subtotal"] or 0))
            missing += int(item["subtotal"] is None)
    cost = sum(groups.values())

    def pct(k):
        return Decimal(str(v[k])) / 100

    final = money(cost * (1 + pct("bdi")) * (1 + pct("margin")) * (1 - pct("discount")) / (1 - pct("taxes")))
    return {
        "categories": {k: float(val) for k, val in groups.items()},
        "cost": float(cost),
        "final": float(final),
        "per_wp": float((cost / watts).quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)),
        "unpriced": missing,
        "delta": float(cost - Decimal(str(previous))) if previous is not None else None,
    }
