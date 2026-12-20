"""Aplicação de kits sem transportar as condições da obra de origem."""

import json
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.bom import BomKit
from app.models.project import Project
from app.schemas.bom import FIELDS, Configuration
from app.services.bom_service import legacy_configuration

STALE = "O kit mudou em outra sessão. Atualize a lista antes de continuar."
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


def get_owned_kit(db: Session, tenant: str, kit_id: str, version: int | None = None) -> BomKit:
    kit = db.scalar(select(BomKit).filter_by(tenant_id=tenant, id=kit_id))
    if kit is None:
        raise HTTPException(404, "Kit indisponível.")
    if version is not None and kit.versao != version:
        raise HTTPException(409, STALE)
    return kit


def kit_configuration(kit: BomKit, project: Project, precos: Literal["kit", "catalogo"]) -> Configuration:
    config = Configuration.model_validate(kit.config).model_dump(exclude_unset=True)
    if precos == "catalogo":
        for line in config.get("lines", {}).values():
            line.pop("preco_unitario", None)
    target = (project.sizing_details or {}).get("bom")
    local = target["config"].get("values", {}) if target else legacy_configuration(project).values
    config.setdefault("values", {}).update({key: local[key] for key in SITE_FIELDS if key in local})
    return Configuration.model_validate({**config, "kit_id": kit.id})


def preset_preferences(config: dict) -> dict:
    """Preferências reutilizáveis sem os equipamentos, quantidades de linha ou dados do local."""
    local = {*SITE_FIELDS, "ac_distance", "dc_distance", "feed_distance"}
    values = {
        key: value
        for key, value in config.get("values", {}).items()
        if key in FIELDS and FIELDS[key]["section"] > 2 and key not in local
    }
    lines = {}
    for key, line in config.get("lines", {}).items():
        if key.startswith(("module:", "inverter:")):
            continue
        edit = {k: v for k, v in line.items() if k != "quantidade" and v is not None}
        if edit:
            lines[key] = edit
    return {"values": values, "lines": lines, "extras": config.get("extras", [])}


def preview_revision(sizing: dict) -> str:
    """Detecta alterações de preços, escopo e alertas entre a prévia e a criação."""
    bom = sizing["bom"]
    data = {
        "items": bom["items"],
        "totals": bom["totals"],
        "alerts": bom["alerts"],
        "generation": sizing["estimated_monthly_generation_kwh"],
        "savings": sizing["estimated_monthly_savings_brl"],
    }
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
