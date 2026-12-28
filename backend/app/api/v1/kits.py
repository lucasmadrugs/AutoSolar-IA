"""Kits da integradora. A prévia nunca grava no projeto de destino."""

from uuid import uuid4
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer
from sqlalchemy.orm.exc import StaleDataError

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.bom import BomKit, CatalogItem
from app.models.project import Project
from app.schemas.bom import Configuration, Key, Strict
from app.schemas.project import KitPreview
from app.schemas.sizing import ConnectionType
from app.services.bom_materials import totals
from app.services.bom_service import legacy_configuration, simulate
from app.services.company_catalog import require_manager, audit
from app.services.kit_composition import Component, Composition, compose
from app.services.kit_service import (
    WORK_FIELDS,
    STALE,
    get_owned_kit,
    kit_configuration,
    preview_revision,
)

router = APIRouter(prefix="/bom/kits", tags=["Kits do integrador"])
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]
Name = Annotated[str, Field(min_length=1, max_length=100)]
Description = Annotated[str, Field(max_length=400)]
Version = Annotated[int, Field(ge=1)]


class Source(Strict):
    project_id: Key
    config: Configuration | None = None


class Create(Source):
    nome: Name
    descricao: Description = ""
    favorito: bool = False


class Direct(Strict):
    nome: Name
    descricao: Description = ""
    favorito: bool = False
    composicao: Composition


class CopyKit(Strict):
    id: Key
    versao: Version
    nome: Name
    descricao: Description = ""
    favorito: bool = False


class EditKit(Strict):
    composicao: Composition | None = None
    versao: Version
    nome: Name | None = None
    descricao: Description | None = None
    favorito: bool | None = None
    origem: Source | None = None


class Destination(Strict):
    local: Configuration | None = None
    project_id: Key
    versao: Version
    precos: Literal["kit", "catalogo"] = "kit"


def describe(kit):
    return {
        k: getattr(kit, k) for k in ("id", "nome", "descricao", "favorito", "versao", "resumo", "atualizado_em")
    }


def save(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Já existe um kit com esse nome na empresa.") from exc
    except StaleDataError as exc:
        db.rollback()
        raise HTTPException(409, STALE) from exc


def capture(db, ctx, source, kit):
    project = get_owned_project_or_403(db, source.project_id, ctx)
    if source.config is not None:
        sizing = simulate(db, project, source.config)
    elif (project.sizing_details or {}).get("bom"):
        sizing = project.sizing_details
    else:
        sizing = simulate(db, project, legacy_configuration(project), legacy=True)
    bom = sizing["bom"]
    values = bom["values"]
    if any(a["level"] == "error" for a in bom["alerts"]):
        raise HTTPException(422, "Resolva os erros críticos do dimensionamento antes de salvar o kit.")
    if not sizing.get("selected_module_doc_id") or not sizing.get("selected_inverter_doc_id"):
        raise HTTPException(422, "Selecione o módulo e o inversor na biblioteca para criar o kit.")

    # Fixar modelos e quantidades inclusive quando a seleção de origem era automática.
    # Não copiar cliente, endereço, anexos, coordenadas ou atestados específicos da obra.
    config = Configuration.model_validate(bom["config"]).model_dump(exclude_unset=True)
    config.pop("kit_id", None)
    config.update(
        module_doc_id=sizing["selected_module_doc_id"], inverter_doc_id=sizing["selected_inverter_doc_id"]
    )
    settings = config.setdefault("values", {})
    settings.update(modules=values["modules"], units=values["units"])
    for key in WORK_FIELDS:
        settings.pop(key, None)
    # A adequação do padrão e seu orçamento pertencem só ao destino.
    local_keys = {row["chave"] for row in bom["items"] if row["subcategoria"] == "entrance"}
    items = [row for row in bom["items"] if row["chave"] not in local_keys]
    if local_keys:
        config["extras"] = [key for key in config.get("extras", []) if key not in local_keys]
    prices = totals(items, values, sizing["module_count"] * sizing["module_power_wp"], None)
    edits = config.get("lines", {})
    config["lines"] = {
        row["chave"]: {**edits.get(row["chave"], {}), "preco_unitario": row["preco_unitario"]}
        for row in items
    }
    kit.config = config
    kit.resumo = {
        "kwp": sizing["system_power_kwp"],
        "kw": sizing["inverter_power_kw"],
        "modulo": sizing["module_model"],
        "modulos": sizing["module_count"],
        "inversores": [
            {"modelo": r["modelo"], "quantidade": r["quantidade"]}
            for r in items
            if r["subcategoria"] == "inverter"
        ],
        "estrutura": "Definir no projeto",
        "bateria": values["battery"] == "Sim",
        "arranjo": sizing["string_configuration"],
        "fase": sizing["inverter_phase"],
        "tensao": values["voltage"],
        "itens": len(items),
        "sem_preco": prices["unpriced"],
        "custo": prices["cost"],
        "valor": prices["final"],
    }


@router.get("")
def list_kits(
    db: DB,
    ctx: Tenant,
    alvo_kwp: Annotated[float | None, Query(gt=0, le=1_000_000)] = None,
    ligacao: ConnectionType | None = None,
):
    # Apenas projetos efetivamente salvos. Simulações e reaplicações não somam usos.
    origin = Project.sizing_details["bom"]["config"]["kit_id"].as_string()
    projects = (
        select(origin.label("kit_id"))
        .where(
            Project.integrador_id == ctx.integrador_id,
            Project.anonimizado_lgpd.is_(False),
        )
        .subquery()
    )
    counts = dict(
        db.execute(
            select(projects.c.kit_id, func.count())
            .where(projects.c.kit_id.is_not(None))
            .group_by(projects.c.kit_id)
        ).all()
    )
    rows = db.scalars(
        select(BomKit).options(undefer(BomKit.config))
        .filter_by(tenant_id=ctx.integrador_id)
        .order_by(BomKit.favorito.desc(), BomKit.atualizado_em.desc(), BomKit.nome)
    )
    prices = {
        row.chave: float(row.preco_unitario) if row.preco_unitario is not None else None
        for row in db.execute(select(CatalogItem.chave, CatalogItem.preco_unitario)
                              .filter_by(tenant_id=ctx.integrador_id))
    }
    results = []
    for kit in rows:
        info = describe(kit)
        info["precos_divergentes"] = any(
            line.get("preco_unitario") != prices.get(line.get("catalogo") or key)
            for key, line in kit.config.get("lines", {}).items()
        )
        info["projetos"] = counts.get(kit.id, 0)
        if alvo_kwp is not None and kit.resumo.get("kwp") is not None:
            info["distancia_kwp"] = round(abs(kit.resumo["kwp"] - alvo_kwp), 4)
        if ligacao and ligacao != "Trifásico" and "Trifásico" in kit.resumo.get("fase", ""):
            info["alerta_ligacao"] = "O inversor exige ligação trifásica."
        results.append(info)
    return results


@router.post("/prever")
def preview_new_project(data: KitPreview, db: DB, ctx: Tenant):
    # Sem cliente, anexos, código de projeto ou escrita no banco.
    kit = get_owned_kit(db, ctx.integrador_id, data.kit.id, data.kit.versao)
    project = Project(integrador_id=ctx.integrador_id, **data.model_dump(exclude={"kit"}))
    sizing = simulate(db, project, kit_configuration(kit, project, data.kit.precos))
    return {**sizing, "revisao": preview_revision(sizing)}


@router.get("/projetos")
def project_choices(db: DB, ctx: Tenant):
    rows = db.execute(
        select(Project.id, Project.code, Project.client_name)
        .where(Project.integrador_id == ctx.integrador_id, Project.anonimizado_lgpd.is_(False))
        .order_by(Project.created_at.desc())
    )
    return [dict(row._mapping) for row in rows]


@router.post("", status_code=201)
def create_kit(data: Create | Direct | CopyKit, db: DB, ctx: Tenant):
    require_manager(ctx)
    kit = BomKit(
        id=str(uuid4()),
        tenant_id=ctx.integrador_id,
        nome=data.nome,
        nome_normalizado=data.nome.casefold(),
        descricao=data.descricao,
        favorito=data.favorito,
    )
    if isinstance(data, CopyKit):
        original = get_owned_kit(db, ctx.integrador_id, data.id, data.versao)
        if parts := original.resumo.get("composicao"):
            compose(db, kit, [Component.model_validate(part) for part in parts])
        else:
            config = Configuration.model_validate(original.config).model_dump(exclude_unset=True)
            for key in WORK_FIELDS:
                config.get("values", {}).pop(key, None)
            kit.config = config
            kit.resumo = {**original.resumo, "estrutura": "Definir no projeto"}
    elif isinstance(data, Direct):
        compose(db, kit, data.composicao)
    else:
        capture(db, ctx, data, kit)
    audit(db, ctx, "KIT_CRIAR", kit)
    db.add(kit)
    save(db)
    return describe(kit)


@router.get("/{kit_id}")
def get_kit(kit_id: str, db: DB, ctx: Tenant):
    return describe(get_owned_kit(db, ctx.integrador_id, kit_id))


@router.patch("/{kit_id}")
def edit_kit(kit_id: str, data: EditKit, db: DB, ctx: Tenant):
    require_manager(ctx)
    kit = get_owned_kit(db, ctx.integrador_id, kit_id, data.versao)
    if data.composicao:
        if data.origem:
            raise HTTPException(422, "Escolha uma única origem para a composição.")
        compose(db, kit, data.composicao)
    audit(db, ctx, "KIT_EDITAR", kit)
    if data.origem is not None:
        capture(db, ctx, data.origem, kit)
    if data.nome is not None:
        kit.nome = data.nome
        kit.nome_normalizado = data.nome.casefold()
    if data.descricao is not None:
        kit.descricao = data.descricao
    if data.favorito is not None:
        kit.favorito = data.favorito
    save(db)
    return describe(kit)


@router.delete("/{kit_id}", status_code=204)
def delete_kit(kit_id: str, versao: Annotated[int, Query(ge=1)], db: DB, ctx: Tenant):
    require_manager(ctx)
    kit = get_owned_kit(db, ctx.integrador_id, kit_id, versao)
    audit(db, ctx, "KIT_EXCLUIR", kit)
    db.delete(kit)
    save(db)


@router.post("/{kit_id}/simular")
def use_kit(kit_id: str, data: Destination, db: DB, ctx: Tenant):
    kit = get_owned_kit(db, ctx.integrador_id, kit_id, data.versao)
    project = get_owned_project_or_403(db, data.project_id, ctx)
    config = kit_configuration(kit, project, data.precos)
    if data.local:
        config.values.update({k: v for k, v in data.local.values.items() if k in WORK_FIELDS})
    sizing = simulate(db, project, config)
    # Congelar também a escolha "catálogo atual" entre esta prévia e o PATCH.
    bom = sizing["bom"]
    for row in bom["items"]:
        bom["config"].setdefault("lines", {}).setdefault(row["chave"], {})["preco_unitario"] = row["preco_unitario"]
    return sizing
