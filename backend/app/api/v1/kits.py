"""Kits da integradora. A prévia nunca grava no projeto de destino."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.bom import BomKit
from app.models.project import Project
from app.schemas.bom import Configuration, Key, Strict
from app.services.bom_service import legacy_configuration, simulate

router = APIRouter(prefix="/bom/kits", tags=["Kits do integrador"])
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]
Name = Annotated[str, Field(min_length=1, max_length=100)]
Description = Annotated[str, Field(max_length=400)]
Version = Annotated[int, Field(ge=1)]
STALE = "O kit mudou em outra sessão. Atualize a lista antes de continuar."


class Source(Strict):
    project_id: Key
    config: Configuration | None = None


class Create(Source):
    nome: Name
    descricao: Description = ""
    favorito: bool = False


class EditKit(Strict):
    versao: Version
    nome: Name | None = None
    descricao: Description | None = None
    favorito: bool | None = None
    origem: Source | None = None


class Destination(Strict):
    project_id: Key
    versao: Version
    precos: Literal["kit", "catalogo"] = "kit"


def owned(db, ctx, kit_id, version):
    kit = db.scalar(select(BomKit).filter_by(tenant_id=ctx.integrador_id, id=kit_id))
    if kit is None:
        raise HTTPException(404, "Kit indisponível.")
    if kit.versao != version:
        raise HTTPException(409, STALE)
    return kit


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
    config.update(
        module_doc_id=sizing["selected_module_doc_id"], inverter_doc_id=sizing["selected_inverter_doc_id"]
    )
    settings = config.setdefault("values", {})
    settings.update(modules=values["modules"], units=values["units"])
    for key in SITE_FIELDS:
        settings.pop(key, None)
    edits = config.get("lines", {})
    config["lines"] = {
        row["chave"]: {**edits.get(row["chave"], {}), "preco_unitario": row["preco_unitario"]}
        for row in bom["items"]
    }
    kit.config = config
    kit.resumo = {
        "kwp": sizing["system_power_kwp"],
        "kw": sizing["inverter_power_kw"],
        "modulo": sizing["module_model"],
        "modulos": sizing["module_count"],
        "inversores": [
            {"modelo": r["modelo"], "quantidade": r["quantidade"]}
            for r in bom["items"]
            if r["subcategoria"] == "inverter"
        ],
        "estrutura": values["roof"],
        "bateria": values["battery"] == "Sim",
        "arranjo": sizing["string_configuration"],
        "tensao": values["voltage"],
        "itens": len(bom["items"]),
        "sem_preco": bom["totals"]["unpriced"],
        "custo": bom["totals"]["cost"],
        "valor": bom["totals"]["final"],
    }


SITE_FIELDS = (
    "latitude",
    "location",
    "confirmed",
    "cbm",
    "fault",
    "link",
    "min_temp",
    "temperature",
    "spda",
    "separated",
)


@router.get("")
def list_kits(db: DB, ctx: Tenant):
    rows = db.scalars(
        select(BomKit)
        .filter_by(tenant_id=ctx.integrador_id)
        .order_by(BomKit.favorito.desc(), BomKit.atualizado_em.desc(), BomKit.nome)
    )
    return [describe(k) for k in rows]


@router.get("/projetos")
def project_choices(db: DB, ctx: Tenant):
    rows = db.execute(
        select(Project.id, Project.code, Project.client_name)
        .where(Project.integrador_id == ctx.integrador_id, Project.anonimizado_lgpd.is_(False))
        .order_by(Project.created_at.desc())
    )
    return [dict(row._mapping) for row in rows]


@router.post("", status_code=201)
def create_kit(data: Create, db: DB, ctx: Tenant):
    kit = BomKit(
        tenant_id=ctx.integrador_id,
        nome=data.nome,
        nome_normalizado=data.nome.casefold(),
        descricao=data.descricao,
        favorito=data.favorito,
    )
    capture(db, ctx, data, kit)
    db.add(kit)
    save(db)
    return describe(kit)


@router.patch("/{kit_id}")
def edit_kit(kit_id: str, data: EditKit, db: DB, ctx: Tenant):
    kit = owned(db, ctx, kit_id, data.versao)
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
    db.delete(owned(db, ctx, kit_id, versao))
    save(db)


@router.post("/{kit_id}/simular")
def use_kit(kit_id: str, data: Destination, db: DB, ctx: Tenant):
    kit = owned(db, ctx, kit_id, data.versao)
    project = get_owned_project_or_403(db, data.project_id, ctx)
    config = Configuration.model_validate(kit.config).model_dump(exclude_unset=True)
    if data.precos == "catalogo":
        for line in config["lines"].values():
            line.pop("preco_unitario", None)
    target = (project.sizing_details or {}).get("bom")
    local = target["config"].get("values", {}) if target else legacy_configuration(project).values
    config["values"].update({key: local[key] for key in SITE_FIELDS if key in local})
    return simulate(db, project, Configuration.model_validate(config))
