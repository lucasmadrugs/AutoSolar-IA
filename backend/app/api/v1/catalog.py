"""Operações comerciais do catálogo que complementam o editor de BOM."""
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from pydantic import Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.core.database import get_db
from app.models.bom import CatalogItem
from app.models.equipment_document import EquipmentDocument
from app.schemas.bom import CATEGORIES, FIELDS, CatalogInput, Configuration, Key, Price, Strict
from app.services.company_catalog import (
    as_item, audit, commit_items, inventory, owned_item, reference, require_manager, set_price, store_item, used,
)

router = APIRouter(prefix="/catalogo")
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


class ItemInput(CatalogInput):
    chave: Key = Field(default_factory=lambda: f"item:{uuid4()}")
    favorito: bool = False
    fornecedor: str | None = Field(None, max_length=120)
    observacao: str | None = Field(None, max_length=400)


class UpdatePrice(Strict):
    id: Key
    preco_unitario: Price | None


class State(Strict):
    ativo: bool


class Link(Strict):
    chave: Key


# Função, rótulo e unidade das linhas geradas pelo motor. A opção extra é livre.
FUNCTIONS = {
    CATEGORIES[0]: {"module": ("Módulo", "un"), "inverter": ("Inversor", "un")},
    CATEGORIES[1]: {"frame": ("Kit de estrutura", "kit"), "rails": ("Trilho", "un"),
                    "supports": ("Suporte", "un")},
    CATEGORIES[2]: {"breaker": ("Disjuntor CA", "un"), "spd_dc": ("DPS CC", "un"),
                    "spd_ac": ("DPS CA", "un"), "gpv": ("Fusível gPV", "un")},
    CATEGORIES[3]: {"cable_dc": ("Cabo CC", "m"), "cable_ac": ("Cabo CA", "m"),
                    "conduit": ("Eletroduto", "m")},
    CATEGORIES[4]: {"earth": ("Condutor de aterramento", "m"), "rod": ("Haste", "un"), "bep": ("BEP", "kit")},
    CATEGORIES[5]: {"battery": ("Bateria", "un"), "entrance": ("Padrão de entrada", "vb")},
    CATEGORIES[6]: {"freight": ("Frete", "vb"), "labor": ("Mão de obra", "vb"), "design": ("Projeto elétrico", "vb")},
}

# Parâmetros lidos pelo BOM para cada função. Sem campo de atestado ou certificado.
PARAMETERS = {
    "module": "power_wp technology width length weight voc isc vmpp imp beta_voc max_fuse",
    "inverter": "power_kw phase voltage inverter_type mppt_count strings_per_mppt mppt_min_v mppt_max_v max_dc_voltage_v max_input_current_a max_isc",
    "rails": "material stock", "supports": "material", "frame": "material rail",
    "breaker": "breaker_type breaker poles curve icu", "spd_dc": "dc_class ucpv dc_in_ka dc_max iimp up",
    "spd_ac": "ac_class uc arrangement ac_in_ka ac_max", "gpv": "fuse_a dc_v",
    "cable_ac": "ac_material ac_section ac_insulation", "cable_dc": "dc_material dc_section dc_insulation colors",
    "battery": "chemistry battery_v kwh", "entrance": "kva ratio",
}
EXTRA_FIELDS = {
    "power_wp": dict(label="Potência (Wp)", kind="number", low=330, high=750, integer=True),
    "power_kw": dict(label="Potência (kW)", kind="number", low=0.5, high=10000),
    "phase": dict(label="Fase", kind="select", options=["Monofásico/Bifásico", "Trifásico"]),
    "inverter_type": dict(label="Tipo", kind="select", options=["string", "hybrid", "micro", "mlpe"]),
}


def specs(data):
    values = data.especificacoes_json.copy()
    if values.keys() - set(PARAMETERS.get(data.subcategoria, "").split()):
        raise HTTPException(422, "Especificação inválida para a função.")
    for key, field in EXTRA_FIELDS.items():
        if key not in values:
            continue
        v = values.pop(key)
        if field["kind"] == "number":
            valid = (type(v) in (float, int) and field["low"] <= v <= field["high"]
                     and (not field.get("integer") or int(v) == v))
        else:
            valid = v in field["options"]
        if not valid:
            raise HTTPException(422, field["label"])
    try:
        normalized = Configuration(values=values).values
    except ValidationError as exc:
        raise HTTPException(422, "Verifique as especificações informadas.") from exc
    technical = {("voltage_v" if k == "voltage" else k): v for k, v in data.especificacoes_json.items()}
    for name, value in normalized.items():
        if name != "voltage":
            technical[name] = value
    if "power_wp" in technical:
        technical["power_wp"] = int(technical["power_wp"])
    if "phase" in technical and "voltage_v" in technical:
        technical["phase"] += f" {technical['voltage_v']}V"
    return technical


@router.get("")
def list_items(db: DB, ctx: Tenant):
    return {"functions": FUNCTIONS, "items": inventory(db, ctx.integrador_id), "categories": CATEGORIES,
            "fields": {**FIELDS, **EXTRA_FIELDS}, "parameters": PARAMETERS,
            "can_edit": ctx.role in ("admin", "owner")}


@router.get("/itens/{item_id}")
def get_item(item_id: str, db: DB, ctx: Tenant):
    row = owned_item(db, ctx, item_id)
    return as_item(row, reference(db, ctx.integrador_id, row.chave), row.chave)


@router.post("/vinculos", status_code=201)
def link_item(data: Link, db: DB, ctx: Tenant):
    require_manager(ctx)
    source = reference(db, ctx.integrador_id, data.chave)
    if not source:
        raise HTTPException(404, "Referência indisponível.")
    item = store_item(db, ctx, data.chave, source=source)
    commit_items(db)
    return {"id": item.id}


@router.post("/itens", status_code=201)
@router.put("/itens/{item_id}")
def write_item(data: ItemInput, db: DB, ctx: Tenant, item_id: str | None = None):
    require_manager(ctx)
    tenant = ctx.integrador_id
    row = owned_item(db, ctx, item_id) if item_id else None
    key = row.chave if row else f"item:{uuid4()}"
    source = reference(db, tenant, key) if row else None
    if row and (data.categoria, data.subcategoria, data.unidade) != (row.categoria, row.subcategoria, row.unidade):
        raise HTTPException(422, "Preserve categoria, função e unidade nas referências existentes.")
    if data.categoria not in CATEGORIES:
        raise HTTPException(422, "Categoria inválida.")
    if not row and data.subcategoria != "extra":
        function = FUNCTIONS[data.categoria].get(data.subcategoria)
        if not function or function[1] != data.unidade:
            raise HTTPException(422, "Função ou unidade incompatível com a categoria.")
    if not source or isinstance(source, EquipmentDocument) and source.integrador_id == tenant:
        technical = specs(data)
        if data.subcategoria in ("module", "inverter"):
            if data.categoria != CATEGORIES[0] or data.unidade != "un" or len(data.modelo) > 180 or len(data.fabricante) > 100:
                raise HTTPException(422, "Confira os dados do equipamento de geração.")
            if not source:
                source = EquipmentDocument(id=str(uuid4()), integrador_id=tenant, category=data.subcategoria)
                key = f"{source.category}:{source.id}"
                db.add(source)
            if source.inmetro_url:
                raise HTTPException(409, "Preserve a ficha com certificado. Altere o preço na tabela.")
            source.brand, source.model_name = data.fabricante, data.modelo
            source.specs_json = {k: v for k, v in (source.specs_json or {}).items()
                                 if k not in PARAMETERS[data.subcategoria].split() and k != "voltage_v"}
            source.specs_json = {**source.specs_json, **technical}
            unit = "Wp" if source.category == "module" else "kW"
            power = technical.get("power_" + unit.lower())
            source.power_label = f"{power} {unit}" if power else ""
    item = store_item(db, ctx, key, data=data, source=source, item=row)
    item.favorito, item.fornecedor, item.observacao = data.favorito, data.fornecedor, data.observacao
    commit_items(db)
    return {"id": item.id, "chave": item.chave}


@router.put("/precos")
def prices(rows: Annotated[list[UpdatePrice], Body(min_length=1, max_length=1000)], db: DB, ctx: Tenant):
    require_manager(ctx)
    changes = {r.id: r.preco_unitario for r in rows}
    items = db.scalars(select(CatalogItem).filter_by(tenant_id=ctx.integrador_id)
                       .where(CatalogItem.id.in_(changes)).order_by(CatalogItem.id).with_for_update()).all()
    if len(items) != len(rows):
        raise HTTPException(404, "Item indisponível ou repetido.")
    for item in items:
        set_price(db, ctx, item, changes[item.id])
    commit_items(db)
    return {"updated": len(items)}


@router.patch("/itens/{item_id}")
def archive(item_id: str, data: State, db: DB, ctx: Tenant):
    require_manager(ctx)
    item = owned_item(db, ctx, item_id)
    item.ativo = data.ativo
    audit(db, ctx, "CATALOGO_REATIVAR" if item.ativo else "CATALOGO_ARQUIVAR", item)
    commit_items(db)
    return {"ativo": item.ativo}


@router.delete("/itens/{item_id}", status_code=204)
def remove(item_id: str, db: DB, ctx: Tenant):
    require_manager(ctx)
    item = owned_item(db, ctx, item_id)
    if used(db, ctx.integrador_id, item.chave):
        raise HTTPException(409, "Item em uso. Arquive para preservar os projetos e kits.")
    audit(db, ctx, "CATALOGO_EXCLUIR", item)
    db.delete(item)
    commit_items(db)


def protect_equipment_link(request: Request, db: DB, ctx: Tenant):
    """Proteger a referência antes de a biblioteca remover o PDF e o documento."""
    if request.method != "DELETE" or "doc_id" not in request.path_params:
        return
    doc_id = request.path_params["doc_id"]
    doc = db.scalar(select(EquipmentDocument).filter_by(id=doc_id, integrador_id=ctx.integrador_id)
                    .with_for_update())
    if doc:
        key = f"{doc.category}:{doc.id}"
        if db.scalar(select(CatalogItem.id).filter_by(tenant_id=ctx.integrador_id, chave=key)) or used(
            db, ctx.integrador_id, key
        ):
            raise HTTPException(409, "Equipamento em uso. Arquive o item no Catálogo da Empresa.")
