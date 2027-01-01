"""Simulação sem gravação e aplicação atômica no mesmo snapshot do projeto."""

import re
from copy import deepcopy

from fastapi import HTTPException
from sqlalchemy import or_, select

from app.models.bom import CatalogItem
from app.models.normas import Concessionaria, NormaConcessionariaRegra
from app.schemas.bom import FIELDS, ROOFS, Configuration
from app.schemas.sizing import QuickSizingRequest
from app.services.bom_electrical import electrical
from app.services.bom_materials import materialize, totals
from app.services.concessionarias_rules import LEGACY_UTILITY_ALIASES
from app.services.equipment_library import get_accessible_equipment_doc
from app.services.financial_engine import sync_energy
from app.services.irradiation import monthly_plane, project_profile, weighted_mean
from app.services.solar_engine import calculate_quick_sizing
from app.services.utility_modules import module_for


def catalog_for(db, tenant):
    rows = db.scalars(
        select(CatalogItem).where(or_(CatalogItem.tenant_id == tenant, CatalogItem.tenant_id.is_(None)))
    )
    merged = {}
    for row in sorted(rows, key=lambda x: x.tenant_id is not None):
        source = merged.get(row.chave)
        if source and row.tenant_id:
            # A projeção não altera a linha global nem replica sua ficha no banco.
            row = CatalogItem(**{
                name: getattr(row if name in ("id", "tenant_id", "preco_unitario", "ativo", "codigo_sku") else source, name)
                for name in CatalogItem.__table__.columns.keys()
            })
        merged[row.chave] = row
    return merged


def utility_rules(db, project):
    name = LEGACY_UTILITY_ALIASES.get(project.utility_company, project.utility_company)
    rule = NormaConcessionariaRegra
    rows = db.scalars(
        select(rule)
        .join(Concessionaria)
        .where(
            Concessionaria.utility_key == name,
            or_(rule.tenant_id == project.integrador_id, rule.tenant_id.is_(None)),
        )
    )
    merged = {}
    for row in sorted(rows, key=lambda x: x.tenant_id is not None):
        merged.update(row.regras_json)
    return merged


def legacy_configuration(project):
    s, hom = project.sizing_details or {}, project.homologation_config or {}
    roof = s.get("structure_type", "")
    values = {
        "modules": project.module_count or None,
        "units": s.get("inverter_quantity"),
        "pr": round(100 * (s.get("performance_ratio") or 0.78), 4),
        "ac_distance": s.get("ac_cable_distance_m") or hom.get("ac_cable_distance_m", 15),
        "dc_distance": 2 * (s.get("dc_cable_distance_m") or hom.get("dc_cable_distance_m", 12)),
        "min_temp": s.get("min_ambient_temp_c", hom.get("min_ambient_temp_c", 5)),
        "simultaneity": (project.proposal_config or {}).get("simultaneity_pct", 30),
    }
    if roof:
        values["roof"] = next(
            (r for r in ROOFS if roof == r or roof in r),
            next(
                (r for r in ROOFS if r.split()[0].lower() in roof.lower() and r.split()[0] != "Telhado"), ROOFS[0]
            ),
        )
    return Configuration(
        module_doc_id=s.get("selected_module_doc_id") or hom.get("module_doc_id"),
        inverter_doc_id=s.get("selected_inverter_doc_id") or hom.get("inverter_doc_id"),
        values={k: x for k, x in values.items() if x is not None},
    )


def solar_geometry(project, v, warn):
    profile = project_profile(project)
    if v["latitude"] is None:
        # O JSON técnico guarda só a latitude aproximada necessária à projeção.
        v["latitude"] = round(profile["lat"], 2) if profile["lat"] is not None else None
        if v["tilt"] and profile["origin"] not in ("confirmado", "cep"):
            warn("latitude", "Latitude de referência. Confira o CEP ou confirme o ponto da instalação.")
    ratio = weighted_mean(monthly_plane(profile, v)) / profile["hsp"]
    v["projection"] = round(ratio, 5)
    v["yield_factor"] = ratio * (1 + v["gain"] / 100) * (1 - v["shade"] / 100)


def geometry(project, s, v, warn):
    solar_geometry(project, v, warn)
    n = s["module_count"]
    if v["length"] and v["width"]:
        area = v["length"] * v["width"] * n / 1e6
        across = v["width"] if v["orientation"] == "Retrato" else v["length"]
        s["estimated_roof_area_m2"] = round(
            area + (v["rows"] - 1) * v["gap"] * across / 1000 * -(-n // v["rows"]), 2
        )
        v["load"] = round(v["weight"] * n / area, 2) if v["weight"] else None
    if v["rows"] > 1 and v["tilt"]:
        warn("shadow", "Valide sombra entre fileiras no local e informe a perda em Ajustes.")


def refresh_energy(project):
    """Atualiza somente os resultados energéticos, preservando equipamentos e cotação."""
    sizing = deepcopy(project.sizing_details or {})
    if not sizing.get("system_power_kwp"):
        return
    sizing["tariff_brl_kwh"] = project.tariff_brl_kwh
    if bom := sizing.get("bom"):
        v = bom["values"]
        v["latitude"] = bom["config"].get("values", {}).get("latitude")
        bom["alerts"] = [a for a in bom["alerts"] if a["code"] != "latitude"]

        def warn(code, message):
            bom["alerts"].append({"code": code, "message": message, "level": "warning"})

        solar_geometry(project, v, warn)
        sizing["engineering_notes"] = [a["message"] for a in bom["alerts"]]
    sync_energy(project, sizing)
    project.sizing_details = sizing
    for name in ("estimated_monthly_generation_kwh", "estimated_monthly_savings_brl", "estimated_annual_savings_brl"):
        setattr(project, name, sizing[name])


def safety(v, warn):
    building = not v["roof"].startswith("Solo")
    v["site"] = v["site"] or ("Edificação" if building else "Solo livre")
    building = v["site"] == "Edificação"
    v["pe"] = v["pe"] or (16 if v["spda"] and not v["separated"] else 6)
    if v["spda"] and not v["separated"] and v["pe"] < 16:
        warn("pe", "NBR 5419 · adote ao menos 16 mm² Cu quando houver parcela da corrente de descarga.")
    v["afci"] = v["afci"] or ("Integrado" if v["afci_in"] else "Externo" if building else "Dispensado")
    v["rsd"] = v["rsd"] or ("Integrado" if v["rsd_in"] else "Módulo RSD" if building else "Não aplicável")
    v["emergency"] = v["emergency"] or ("Sim" if building else "Não")
    issues = []
    if building:
        if v["afci"] == "Dispensado" or (v["afci"] == "Integrado" and not v["afci_in"]):
            issues.append("AFCI")
        if v["rsd"] == "Não aplicável" or (v["rsd"] == "Integrado" and not v["rsd_in"]) or not v["confirmed"]:
            issues.append("FDR ≤ 120 Vcc em 30 s a 300 mm")
        if v["emergency"] == "Não" or not v["location"]:
            issues.append("local do botão de emergência")
        if not v["cbm"]:
            issues.append("acesso dos bombeiros e regras estaduais")
    v["fire"] = "Alerta" if issues else "OK" if building else "N/A"
    if issues:
        warn("fire", "NBR 17193 · verificar " + ", ".join(issues) + ".")
    if v["site"] == "Solo livre" and not v["roof"].startswith("Solo"):
        warn("site", "Confirme a aplicação em solo livre. A estrutura escolhida é associada a edificação.")
        v["fire"] = "Alerta"
    v["battery"] = v["battery"] or ("Sim" if v["architecture"] == "Híbrido" else "Não")
    if v["battery"] == "Sim":
        if not v["kwh"] or not v["cert"] or v["architecture"] != "Híbrido":
            warn("battery", "Confira capacidade, compatibilidade do inversor/BMS e certificação da bateria.")
        v["energy"] = round(v["batteries"] * v["kwh"], 3) if v["kwh"] else None
    if "Transformador" in v["entrance"] and (not v["ratio"] or not v["kva"]):
        warn("transformer", "Informe a potência e a relação do transformador.")


def simulate(db, project, config, *, legacy=False):
    tenant = project.integrador_id
    v = {k: f["default"] for k, f in FIELDS.items()}
    v.update(config.values)
    alerts = {}

    def error(code, message):
        alerts[code] = {"code": code, "level": "error", "message": message}

    def warn(code, message):
        alerts[code] = {"code": code, "level": "warning", "message": message}

    def document(key, category):
        doc = get_accessible_equipment_doc(db, key, category=category, integrador_id=tenant)
        if key and not doc:
            if not legacy:
                raise HTTPException(422, "Equipamento indisponível para esta empresa.")
            warn("legacy", "Documento antigo indisponível. Verifique a sugestão antes de aplicar.")
        return doc

    mod = document(config.module_doc_id, "module")
    inv = document(config.inverter_doc_id, "inverter")
    if legacy:
        config = config.model_copy(
            update={"module_doc_id": mod.id if mod else None, "inverter_doc_id": inv.id if inv else None}
        )
    request = QuickSizingRequest(
        utility_company=project.utility_company,
        connection_type=project.connection_type,
        tariff_brl_kwh=project.tariff_brl_kwh,
        consumption_history=project.consumption_history,
        average_consumption_kwh=project.average_consumption_kwh,
        module_power_wp=project.module_power_wp,
        module_doc_id=mod.id if mod else None,
        inverter_doc_id=inv.id if inv else None,
        performance_ratio=v["pr"] / 100,
        module_count_override=v["modules"],
        inverter_quantity=v["units"],
        min_ambient_temp_c=v["min_temp"],
        structure_type=v["roof"],
    )
    s = calculate_quick_sizing(request, db=db, integrador_id=tenant, for_bom=True, daily_hsp=project_profile(project)["hsp"]).model_dump()
    mod = mod or document(s["selected_module_doc_id"], "module")
    inv = inv or document(s["selected_inverter_doc_id"], "inverter")
    docs = [mod, inv]
    m, i = (mod.specs_json if mod else {}), (inv.specs_json if inv else {})
    dims = re.findall(r"\d+(?:\.\d+)?", m.get("dimensions_mm", ""))
    arch = {"string": "String", "micro": "Microinversor", "hybrid": "Híbrido", "mlpe": "MLPE / Otimizado"}
    defaults = {
        "modules": s["module_count"],
        "units": s["inverter_quantity"],
        "technology": s["module_technology"],
        "length": m.get("length") or (float(dims[0]) if dims else None),
        "width": m.get("width") or (float(dims[1]) if len(dims) > 1 else None),
        "weight": m.get("weight_kg", m.get("weight")),
        "mod_warranty": m.get("warranty_product_years"),
        "max_fuse": m.get("max_fuse"),
        "voltage": i.get("voltage_v", s["nominal_voltage_v"]),
        "architecture": arch.get(s["inverter_type"], "String"),
        "mppt_count": i.get("mppt_count", s["inverter_mppt_count"] // s["inverter_quantity"]),
        "max_dc_voltage_v": s["inverter_max_dc_v"],
        "max_input_current_a": s["inverter_max_input_current_a"],
        "strings_per_mppt": 1,
        "mppt_min_v": 80,
        "mppt_max_v": s["inverter_max_dc_v"],
    }
    for k in ("voc", "isc", "vmpp", "imp", "beta_voc"):
        name = "module_" + k + ("_v" if k in ("voc", "vmpp") else "_a" if k in ("isc", "imp") else "")
        v[k] = config.values.get(k, m.get(k, m.get(name[7:], s[name])))
        if not v[k] and k != "beta_voc":
            raise HTTPException(422, "Parâmetro inválido na ficha do módulo.")
        original = m.get(k, m.get(name[7:]))
        if original is not None and k in config.values and v[k] != original:
            error("spec_" + k, f"{FIELDS[k]['label']} diverge da ficha do módulo ({original}).")
            v[k] = original
        s[name] = v[k]
        if not m.get(k) and not m.get(name[7:]) and k not in config.values:
            error("data_" + k, "Complete a ficha do módulo · " + FIELDS[k]["label"])
    for k, field in FIELDS.items():
        if k not in config.values:
            if field["section"] == 2 and k in i:
                v[k] = i[k]
            elif k in defaults:
                v[k] = defaults[k]
    # Aceita limites mais conservadores ou o preenchimento de lacunas da ficha.
    for key in ("max_dc_voltage_v", "mppt_max_v", "mppt_min_v", "max_input_current_a",
                "mppt_count", "strings_per_mppt", "max_isc", "max_fuse"):
        reference = (m if key == "max_fuse" else i).get(key)
        if reference and v[key] and (v[key] < reference if key == "mppt_min_v" else v[key] > reference):
            error("limit_" + key, f"{FIELDS[key]['label']} incompatível com a ficha ({reference}). Revise o equipamento.")
            v[key] = reference
    if v["vmpp"] >=  v["voc"] or v["imp"] > v["isc"] or v["temperature"] < v["min_temp"]:
        error("data", "Confira Vmp < Voc, Imp ≤ Isc e temperaturas mínima e máxima.")
    if v["gain"] and "bifacial" not in v["technology"].lower() and not m.get("bifacial"):
        warn("gain", "Confirme o ganho informado para um módulo bifacial.")
    for k in (
        "mppt_count",
        "mppt_min_v",
        "mppt_max_v",
        "max_dc_voltage_v",
        "max_input_current_a",
        "strings_per_mppt",
    ):
        if k not in i and k not in config.values:
            error("data_" + k, "Complete a ficha do inversor · " + FIELDS[k]["label"])
    v["max_dc_kwp"] = i.get("max_dc_kwp")
    if mod and m.get("max_system_voltage_v"):
        v["module_max_v"] = m["max_system_voltage_v"]
    if v["mppt_min_v"] > v["mppt_max_v"] or v["mppt_max_v"] > v["max_dc_voltage_v"]:
        error("range", "Faixa MPPT incompatível com o limite CC.")
    if not v["length"] or not v["width"]:
        error("dimensions", "Informe comprimento e largura do módulo para calcular a estrutura.")
    if not v["max_dc_kwp"]:
        warn("max_dc", "Confirme a potência CC máxima do inversor na ficha.")
    if inv and i.get("inverter_type") in arch and v["architecture"] != arch[i["inverter_type"]]:
        error(
            "architecture",
            "A arquitetura deve corresponder à ficha. Selecione outro inversor ou cadastre o modelo correto.",
        )
    v["inmetro"] = (
        "Fora do escopo Port. 140 (>75 kW)"
        if s["inverter_unit_power_kw"] > 75
        else "Opcional/Isento"
        if v["exempt"]
        else "INMETRO · referência"
        if inv and not inv.integrador_id
        else "INMETRO"
        if s["inverter_inmetro_registry"]
        else "INMETRO a verificar"
    )
    if i.get("voltage_v") and v["voltage"] != i["voltage_v"]:
        error("voltage", "Tensão selecionada incompatível com a ficha do inversor.")
    if not s["phase_compatible"]:
        warn("phase", "Verifique fase e tensão disponíveis na entrada ou inclua adequação de padrão.")
    remaining = v["modules"] - sum(x.modules for x in config.inverters)
    if remaining < 1:
        error("distribution", "Reserve módulos para o inversor principal.")
    fleets = [(v, v["units"], max(1, remaining))]
    for extra in config.inverters:
        doc = document(extra.doc_id, "inverter")
        if not doc:
            raise HTTPException(422, "Inversor adicional indisponível.")
        if doc in docs:
            raise HTTPException(422, "Para inversores iguais altere a quantidade.")
        docs.append(doc)
        spec = doc.specs_json.copy()
        if not spec.get("phase"):
            raise HTTPException(422, "Informe a fase do inversor adicional.")
        spec["architecture"] = arch.get(spec.get("inverter_type"), "String")
        if not all(
            spec.get(k)
            for k in (
                "mppt_count",
                "power_kw",
                "max_dc_voltage_v",
                "mppt_min_v",
                "mppt_max_v",
                "max_input_current_a",
                "strings_per_mppt",
            )
        ):
            raise HTTPException(422, "Ficha incompleta do inversor adicional.")
        if (
            spec.get("voltage_v") != v["voltage"]
            or ("Trifásico" in spec["phase"]) != ("Trifásico" in s["inverter_phase"])
            or (spec["architecture"] == "Microinversor") != (v["architecture"] == "Microinversor")
        ):
            error("mixed_fleet", "Use inversores com a mesma saída CA e topologia CC compatível.")
        fleets.append((spec, extra.units, extra.modules))
        s["inverter_model"] += f" + {extra.units}× {doc.model_name}"
        s["inverter_quantity"] += extra.units
        s["inverter_power_kw"] += extra.units * spec["power_kw"]
    from app.services.engineering_validations import active_certificate
    for doc in docs:
        if doc and doc.integrador_id:
            if doc.category == "module":
                warn("documento_module", f"{doc.model_name} · Confira fabricante, código e ficha oficial do módulo.")
            elif not (doc.datasheet_url and active_certificate(doc, doc.model_name)):
                warn("documento_inverter", f"{doc.model_name} · Confira datasheet e INMETRO do inversor antes do protocolo.")
    if (
        v["architecture"] == "Microinversor"
        and i.get("modules_per_unit")
        and remaining > i["modules_per_unit"] * v["units"]
    ):
        error("micro_count", "Número de módulos superior à capacidade dos microinversores.")
    if len(fleets) > 1:
        warn(
            "fleet",
            "Confira proteção, seccionamento e cabos de cada ramal individual. A proteção geral cobre a saída conjunta.",
        )
    s["system_power_kwp"] = v["modules"] * s["module_power_wp"] / 1000
    fdi = round(s["system_power_kwp"] * 100 / s["inverter_power_kw"], 1)
    if fdi > 150:
        error("fdi", "FDI acima de 150%. Revise a potência CA.")
    elif fdi < 75 or fdi > 130:
        warn("fdi", "FDI fora da faixa de referência do motor (75 a 130%). Confira a ficha.")
    s.update(
        module_technology=v["technology"],
        inverter_type={label: k for k, label in arch.items()}.get(v["architecture"], "string"),
        inverter_max_dc_v=v["max_dc_voltage_v"],
        inverter_max_input_current_a=v["max_input_current_a"],
        inverter_mppt_range_v=f"{v['mppt_min_v']}–{v['mppt_max_v']} V",
        fdi_percent=fdi,
        fdi_status="error" if fdi > 150 else "warning" if "fdi" in alerts else "ok",
    )
    rules = utility_rules(db, project) if v["link"] else {}
    module = module_for(project.utility_company)
    if module and getattr(module, "DSV", None):
        warn("disconnect_review", module.DSV)
    v["utility_note"] = rules.get("obs_padrao_entrada", "")
    geometry(project, s, v, warn)
    from app.services.ess_review import is_ess
    plan = electrical(s, v, fleets, rules.get("exige_dsv_ca", False), error, warn,
                      ess=is_ess(project.utility_company))
    if v.get("module_max_v") and s["voc_max_corrected_v"] > v["module_max_v"]:
        error("module_v", "Voc excede a tensão máxima de sistema do módulo.")
    safety(v, warn)
    items = materialize(s, v, config, catalog_for(db, tenant), docs, plan, error, warn)
    previous = (project.sizing_details or {}).get("bom", {}).get("totals", {}).get("cost")
    prices = totals(items, v, v["modules"] * s["module_power_wp"], previous)
    if prices["final"] > 50_000_000 or prices["cost"] > 50_000_000:
        error("limit", "Preço acima do limite de R$ 50 milhões da proposta.")
    s.update(
        estimated_capex_brl=prices["final"],
        voc_within_limit=not alerts.keys() & {"voc", "module_v", "limit_max_dc_voltage_v"},
        mppt_current_compatible=not alerts.keys() & {"imp", "isc", "limit_max_input_current_a", "limit_max_isc"},
        engineering_notes=[a["message"] for a in alerts.values()],
    )
    s["bom"] = {
        "version": 1,
        "config": config.model_dump(exclude_unset=True),
        "values": v,
        "items": items,
        "totals": prices,
        "strings": plan,
        "alerts": list(alerts.values()),
    }
    sync_energy(project, s)
    return s


def apply_configuration(db, project, config):

    s = simulate(db, project, config)
    bom = s["bom"]
    errors = [a["message"] for a in bom["alerts"] if a["level"] == "error"]
    if errors:
        raise HTTPException(422, " ".join(errors))
    for key in (
        "module_power_wp",
        "average_consumption_kwh",
        "system_power_kwp",
        "module_count",
        "inverter_model",
        "inverter_power_kw",
        "breaker_rating_a",
        "ac_cable_section_mm2",
        "dc_cable_section_mm2",
        "estimated_monthly_generation_kwh",
        "estimated_monthly_savings_brl",
        "estimated_annual_savings_brl",
    ):
        # A coluna legada comporta 160 caracteres. A lista completa fica no snapshot.
        value = s[key]
        if key == "inverter_model" and len(value) > 160:
            value = value[:159] + "…"
        setattr(project, key, value)
    # Congele os preços, inclusive nulos, até uma sincronização explícita.
    frozen = bom["config"].setdefault("lines", {})
    for item in bom["items"]:
        frozen.setdefault(item["chave"], {})["preco_unitario"] = item["preco_unitario"]
    # Remova edições órfãs ao persistir. Preserva valores calculados sem trocar por outra cotação.
    bom["config"]["lines"] = {item["chave"]: frozen[item["chave"]] for item in bom["items"]}
    project.sizing_details = {**(project.sizing_details or {}), **s}
    project.homologation_config = dict(
        project.homologation_config or {},
        study_defaults=[key for key, source in (("dc_cable_distance_m", "dc_distance"),
                                                ("ac_cable_distance_m", "ac_distance"),
                                                ("min_ambient_temp_c", "min_temp"))
                        if config.values.get(source) is None],
        module_doc_id=s["selected_module_doc_id"],
        inverter_doc_id=s["selected_inverter_doc_id"],
        dc_cable_distance_m=s["dc_cable_distance_m"],
        ac_cable_distance_m=s["ac_cable_distance_m"],
        min_ambient_temp_c=s["min_ambient_temp_c"],
    )
    prices = bom["totals"]
    project.proposal_config = dict(
        project.proposal_config or {},
        base_cost_brl=prices["cost"] or None,
        final_price_brl=prices["final"] or None,
        price_entered=False,
        margin_percent=bom["values"]["margin"],
        simultaneity_pct=bom["values"]["simultaneity"],
        system_losses_pct=100 - bom["values"]["pr"],
    )
    if project.proposta:
        project.proposta.valor_final_brl = prices["final"]
        project.proposta.payback_simples_anos = s["estimated_payback_years"] or 0
        project.proposta.margem_percent = bom["values"]["margin"]
        project.proposta.config_json = project.proposal_config
