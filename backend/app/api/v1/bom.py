from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.bom import BomPreset, CatalogItem
from app.schemas.bom import CATEGORIES, FIELDS, CatalogInput, Configuration, Preset
from app.services.bom_service import catalog_for, legacy_configuration, simulate
from app.services.equipment_library import save_equipment_pdf
from app.services.kit_service import preset_preferences

router = APIRouter(prefix="/bom", tags=["Equipamentos e materiais"])
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


@router.get("")
def library(db: DB, ctx: Tenant):
    rows = catalog_for(db, ctx.integrador_id).values()
    presets = db.scalars(select(BomPreset).filter_by(tenant_id=ctx.integrador_id).order_by(BomPreset.nome))
    return {
        "fields": FIELDS,
        "categories": CATEGORIES,
        "catalog": [
            {
                **CatalogInput.model_validate(row, from_attributes=True).model_dump(),
                "datasheet_url": row.datasheet_url,
            }
            for row in rows
        ],
        "presets": [
            {"nome": p.nome, "config": p.config, "preferencias": preset_preferences(p.config)} for p in presets
        ],
    }


@router.put("/catalogo")
def import_catalog(rows: Annotated[list[CatalogInput], Body(min_length=1, max_length=1000)], db: DB, ctx: Tenant):
    if len({r.chave for r in rows}) != len(rows):
        raise HTTPException(422, "Chave repetida.")
    owned = {
        r.chave: r
        for r in db.scalars(
            select(CatalogItem)
            .filter_by(tenant_id=ctx.integrador_id)
            .where(CatalogItem.chave.in_([r.chave for r in rows]))
        )
    }
    for data in rows:
        if data.categoria not in CATEGORIES:
            raise HTTPException(422, "Categoria inválida.")
        item = owned.get(data.chave)
        if item is None:
            item = CatalogItem(tenant_id=ctx.integrador_id)
            db.add(item)
        for key, value in data.model_dump().items():
            setattr(item, key, value)
    db.commit()
    return {"updated": len(rows)}


@router.post("/catalogo/{key}/pdf")
async def attach_pdf(key: str, file: UploadFile, db: DB, ctx: Tenant):
    row = db.scalar(select(CatalogItem).filter_by(tenant_id=ctx.integrador_id, chave=key))
    if not row:
        raise HTTPException(404, "Item indisponível.")
    _, url = await save_equipment_pdf(file, "datasheet", db=db, integrador_id=ctx.integrador_id)
    row.datasheet_url = url
    db.commit()
    return {"datasheet_url": url}


@router.put("/presets")
def save_preset(payload: Preset, db: DB, ctx: Tenant):
    row = db.scalar(select(BomPreset).filter_by(tenant_id=ctx.integrador_id, nome=payload.nome))
    if row is None:
        row = BomPreset(tenant_id=ctx.integrador_id, nome=payload.nome)
        db.add(row)
    row.config = preset_preferences(payload.config.model_dump(exclude_unset=True))
    db.commit()
    return {"nome": payload.nome}


@router.post("/{project_id}/preview")
def preview(project_id: str, db: DB, ctx: Tenant, config: Configuration | None = None):
    project = get_owned_project_or_403(db, project_id, ctx)
    if config is None and (project.sizing_details or {}).get("bom"):
        return project.sizing_details
    return simulate(db, project, config or legacy_configuration(project), legacy=config is None)
