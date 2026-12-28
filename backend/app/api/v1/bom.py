from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1 import catalog
from app.models.equipment_document import EquipmentDocument
from app.services.company_catalog import audit, commit_items, reference, require_editable_sheet, require_manager, store_item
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
from app.services.kit_service import get_owned_kit, preset_preferences

router = APIRouter(prefix="/bom", tags=["Equipamentos e materiais"])
router.include_router(catalog.router)
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


@router.get("")
def library(db: DB, ctx: Tenant):
    rows = catalog_for(db, ctx.integrador_id).values()
    presets = db.scalars(select(BomPreset).filter_by(tenant_id=ctx.integrador_id).order_by(BomPreset.nome))
    return {
        "fields": FIELDS,
        "archived": [row.chave for row in rows if not row.ativo],
        "can_edit": ctx.role in ("admin", "owner"),
        "categories": CATEGORIES,
        "catalog": [
            {
                **CatalogInput.model_validate(row, from_attributes=True).model_dump(),
                "datasheet_url": row.datasheet_url,
            }
            for row in rows if row.ativo
        ],
        "presets": [
            {"nome": p.nome, "config": p.config, "preferencias": preset_preferences(p.config)} for p in presets
        ],
    }


@router.put("/catalogo")
def import_catalog(rows: Annotated[list[CatalogInput], Body(min_length=1, max_length=1000)], db: DB, ctx: Tenant):
    require_manager(ctx)
    if len({r.chave for r in rows}) != len(rows):
        raise HTTPException(422, "Chave repetida.")
    owned = {
        r.chave: r
        for r in db.scalars(
            select(CatalogItem)
            .filter_by(tenant_id=ctx.integrador_id)
            .where(CatalogItem.chave.in_([r.chave for r in rows]))
            .order_by(CatalogItem.id).with_for_update()
        )
    }
    for data in rows:
        source = reference(db, ctx.integrador_id, data.chave)
        catalog.validate_published(data, source)
        store_item(db, ctx, data.chave, data=data, source=source, item=owned.get(data.chave))
    commit_items(db)
    return {"updated": len(rows)}


@router.post("/catalogo/{key}/pdf")
async def attach_pdf(key: str, file: UploadFile, db: DB, ctx: Tenant):
    require_manager(ctx)
    row = db.scalar(select(CatalogItem).filter_by(tenant_id=ctx.integrador_id, chave=key).with_for_update())
    if not row:
        raise HTTPException(404, "Item indisponível.")
    source = reference(db, ctx.integrador_id, key)
    if source and (not isinstance(source, EquipmentDocument) or source.integrador_id is None):
        raise HTTPException(403, "Ficha global protegida.")
    require_editable_sheet(db, row, source)
    filename, url = await save_equipment_pdf(file, "datasheet", db=db, integrador_id=ctx.integrador_id)
    if source:
        source.datasheet_filename, source.datasheet_url = filename, url
        source.datasheet_source_type = "custom_upload"
    else:
        row.datasheet_url = url
    audit(db, ctx, "CATALOGO_PDF", row)
    db.commit()
    return {"datasheet_url": url}


@router.put("/presets")
def save_preset(payload: Preset, db: DB, ctx: Tenant):
    require_manager(ctx)
    row = db.scalar(select(BomPreset).filter_by(tenant_id=ctx.integrador_id, nome=payload.nome))
    if row is None:
        row = BomPreset(tenant_id=ctx.integrador_id, nome=payload.nome)
        db.add(row)
    row.config = preset_preferences(payload.config.model_dump(exclude_unset=True))
    db.flush()
    audit(db, ctx, "BOM_PRESET_SALVAR", row)
    db.commit()
    return {"nome": payload.nome}


@router.post("/{project_id}/preview")
def preview(project_id: str, db: DB, ctx: Tenant, config: Configuration | None = None):
    project = get_owned_project_or_403(db, project_id, ctx)
    previous = (project.sizing_details or {}).get("bom") or {}
    if config and config.kit_id and config.kit_id != previous.get("config", {}).get("kit_id"):
        get_owned_kit(db, ctx.integrador_id, config.kit_id)
    if config is None and previous:
        return project.sizing_details
    return simulate(db, project, config or legacy_configuration(project), legacy=config is None)
