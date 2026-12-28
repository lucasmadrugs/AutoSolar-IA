"""Composição comercial sem projeto, rede presumida, distância ou temperatura de obra."""
from decimal import Decimal
from typing import Annotated

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select

from app.models.bom import CatalogItem
from app.schemas.bom import Configuration, Key, Price, Strict
from app.services.bom_electrical import layout
from app.services.bom_materials import money
from app.services.company_catalog import reference


class Component(Strict):
    id: Key
    quantidade: Decimal = Field(gt=0, le=10**8, decimal_places=4)
    preco_unitario: Price | None
    modulos: int | None = Field(None, ge=1, le=2000, strict=True)


Composition = Annotated[list[Component], Field(min_length=2, max_length=112)]


def check_specs(module, inverters, kwp, kw):
    issues = []
    if kwp > kw * 1.5:
        issues.append("Relação CC/CA acima de 150%. Revise a potência dos inversores.")
    elif kwp < kw * .75 or kwp > kw * 1.3:
        issues.append("Relação CC/CA fora da referência de 75 a 130%. Confira a ficha.")
    m = module.specs_json
    for doc, units, modules in inverters:
        spec = doc.specs_json
        if spec.get("max_dc_kwp") and modules * m["power_wp"] > units * spec["max_dc_kwp"] * 1000:
            issues.append(f"{doc.model_name} · Potência acima do limite CC da ficha.")
        if not (all(m.get(k) for k in ("voc", "vmpp", "imp", "isc")) and all(spec.get(k) for k in (
            "mppt_min_v", "mppt_max_v", "mppt_count", "strings_per_mppt", "max_dc_voltage_v",
            "max_input_current_a",
        ))):
            issues.append("Ficha incompleta. Confira as características elétricas antes de aplicar.")
            continue

        def report(code, message):
            if code == "voc":
                message = "Voc da série na condição de ensaio supera o limite CC."
            issues.append(f"{doc.model_name} · {message}")

        # Apenas STC. A correção pela temperatura local é feita no destino.
        arch = "Microinversor" if spec.get("inverter_type") == "micro" else "String"
        layout(modules, dict(spec, architecture=arch), units, m, m["voc"], 0, report, report)
    return list(dict.fromkeys(issues))


def compose(db, kit, parts):
    items = {r.id: r for r in db.scalars(select(CatalogItem).filter_by(tenant_id=kit.tenant_id)
             .where(CatalogItem.id.in_([p.id for p in parts])).order_by(CatalogItem.id).with_for_update())}
    if len(items) != len(parts):
        raise HTTPException(404, "Item indisponível ou repetido.")
    previous = {x["id"] for x in (kit.resumo or {}).get("composicao", [])}
    modules, fleet, extras, lines, saved = [], [], [], {}, []
    total = Decimal(0)
    missing = 0
    for part in parts:
        row = items[part.id]
        if not row.ativo and part.id not in previous:
            raise HTTPException(409, "Escolha um item ativo.")
        qty = part.quantidade
        if row.unidade in ("un", "kit") and qty % 1:
            raise HTTPException(422, "Unidades e kits exigem quantidade inteira.")
        price = part.preco_unitario
        if price is None:
            missing += 1
        else:
            total += money(qty * price)
        lines[row.chave] = {"preco_unitario": float(price) if price is not None else None}
        saved.append({**part.model_dump(), **lines[row.chave], "quantidade": float(qty)})
        if row.subcategoria in ("module", "inverter"):
            doc = reference(db, kit.tenant_id, row.chave)
            if not doc or not doc.specs_json.get("power_wp" if row.subcategoria == "module" else "power_kw"):
                raise HTTPException(422, "Informe a potência na ficha do equipamento.")
            if row.subcategoria == "module":
                modules.append((doc, int(qty)))
            else:
                fleet.append((doc, int(qty), part.modulos))
        else:
            extras.append(row.chave)
            lines[row.chave]["quantidade"] = float(qty)

    if len(modules) != 1 or not fleet or len(fleet) > 11 or len(extras) > 100:
        raise HTTPException(422, "Selecione um modelo de módulo, de 1 a 11 inversores e até 100 complementos.")
    module, count = modules[0]
    main, units, _ = fleet[0]
    if count > 2000 or any(n > 200 for _, n, _ in fleet):
        raise HTTPException(422, "Limite de 2.000 módulos e 200 inversores por modelo.")
    if any(not n for _, _, n in fleet[1:]):
        raise HTTPException(422, "Distribua os módulos entre os inversores adicionais.")
    remaining = count - sum(n for _, _, n in fleet[1:])
    if remaining <= 0:
        raise HTTPException(422, "Reserve módulos para o inversor principal.")
    fleet[0] = main, units, remaining
    kwp = count * module.specs_json["power_wp"] / 1000
    kw = sum(n * d.specs_json["power_kw"] for d, n, _ in fleet)
    config = dict(module_doc_id=module.id, inverter_doc_id=main.id, values=dict(modules=count, units=units),
                  inverters=[dict(doc_id=d.id, units=u, modules=m) for d, u, m in fleet[1:]],
                  extras=extras, lines=lines)
    if any(r.subcategoria == "frame" and r.unidade == "kit" for r in items.values()):
        config["values"]["pricing"] = "Kit"
    kit.config = Configuration.model_validate(config).model_dump(exclude_unset=True)
    kit.resumo = dict(
        kwp=round(kwp, 4), kw=round(kw, 4), modulo=module.model_name, modulos=count,
        inversores=[dict(modelo=d.model_name, quantidade=n) for d, n, _ in fleet],
        estrutura="Definir no projeto", arranjo="Verificar no projeto", fase=main.specs_json.get("phase") or "",
        tensao=main.specs_json.get("voltage_v"), bateria=any(i.subcategoria == "battery" for i in items.values()),
        itens=len(items), sem_preco=missing, custo=float(total), valor=float(total),
        composicao=saved, alertas=check_specs(module, fleet, kwp, kw),
    )
