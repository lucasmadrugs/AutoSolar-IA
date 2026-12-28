"""Reserva curta e liberação de promoções de rascunho fora de lock de banco."""
from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_owned_project_or_403
from app.core.file_security import validate_tenant_storage_key

logger = logging.getLogger("autosolar.storage")

RESERVATION_TTL_SECONDS = 120
RESERVATION_KEY = "pending_promotions"


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _active_reservations(entries: Any, now: datetime) -> list[dict[str, Any]]:
    if not isinstance(entries, list):
        return []
    active: list[dict[str, Any]] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        started = _parse_iso(item.get("started_at"))
        if started is None:
            continue
        if (now - started).total_seconds() <= RESERVATION_TTL_SECONDS:
            active.append(dict(item))
    return active


def reserve_project_draft_promotion(
    db: Session,
    *,
    project_id: str,
    ctx: CurrentIntegradorContext,
    draft_key: str,
    target_key: str,
    precheck_fn: Callable[[Any], None] | None = None,
) -> str | None:
    """Reserva a promoção sob lock curto e encerra a transação antes de qualquer I/O remoto."""
    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    if precheck_fn is not None:
        precheck_fn(project)

    existing_keys = {a.storage_key for a in project.attachments}
    if not draft_key or draft_key == target_key or draft_key in existing_keys or target_key in existing_keys:
        db.commit()
        return None

    validate_tenant_storage_key(draft_key, ctx.integrador_id)
    validate_tenant_storage_key(target_key, ctx.integrador_id)

    now = datetime.now(timezone.utc)
    hom_cfg = dict(project.homologation_config or {})
    gf = dict(hom_cfg.get("guided_flow") or {})
    active = _active_reservations(gf.get(RESERVATION_KEY), now)

    for entry in active:
        if entry.get("draft_key") == draft_key or entry.get("target_key") == target_key:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="A promoção desta fatura já está em andamento. Aguarde alguns segundos e tente novamente.",
            )

    promo_id = uuid.uuid4().hex
    active.append(
        {
            "id": promo_id,
            "draft_key": draft_key,
            "target_key": target_key,
            "started_at": now.isoformat(),
        }
    )
    gf[RESERVATION_KEY] = active
    hom_cfg["guided_flow"] = gf
    project.homologation_config = hom_cfg
    db.commit()
    return promo_id


def release_reservation_in_project(project: Any, promo_id: str | None) -> bool:
    """Remove a reserva da configuração em memória (marca o JSON como alterado)."""
    if not promo_id:
        return False
    hom_cfg = dict(project.homologation_config or {})
    gf = hom_cfg.get("guided_flow")
    if not isinstance(gf, dict):
        return False
    entries = gf.get(RESERVATION_KEY)
    if not isinstance(entries, list):
        return False
    remaining = [dict(item) for item in entries if isinstance(item, dict) and item.get("id") != promo_id]
    if len(remaining) == len(entries):
        return False
    gf_copy = dict(gf)
    if remaining:
        gf_copy[RESERVATION_KEY] = remaining
    else:
        gf_copy.pop(RESERVATION_KEY, None)
    hom_cfg["guided_flow"] = gf_copy
    project.homologation_config = hom_cfg
    return True


def clear_project_draft_promotion(
    db: Session,
    *,
    project_id: str,
    ctx: CurrentIntegradorContext,
    promo_id: str | None,
) -> None:
    """Limpa a reserva em transação curta sem mascarar a exceção original."""
    if not promo_id:
        return
    try:
        if db.in_transaction():
            db.rollback()
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        if release_reservation_in_project(project, promo_id):
            db.commit()
        else:
            db.rollback()
    except Exception:
        logger.warning("Não foi possível limpar reserva de promoção %s do projeto %s.", promo_id, project_id)
        try:
            if db.in_transaction():
                db.rollback()
        except Exception:
            pass
