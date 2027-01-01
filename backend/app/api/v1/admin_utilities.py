"""Controle operacional de concessionárias por administradores da plataforma."""
from contextlib import nullcontext

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from app.api.v1.admin_entitlements import require_admin_csrf
from app.core.auth import CurrentIntegradorContext, require_platform_admin
from app.core.database import get_db
from app.services.admin_service import enforce_admin_rate_limit
from app.services.audit_service import record_audit_log
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES
from app.services.utility_availability import change_availability, paused_keys

router = APIRouter(prefix="/admin/utility-flags", tags=["Admin · Concessionárias"])


class Availability(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


@router.get("")
def list_availability(db: Session = Depends(get_db), ctx: CurrentIntegradorContext = Depends(require_platform_admin)):
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    paused = paused_keys(db)
    return [{"key": key, "enabled": key not in paused} for key in sorted(CONCESSIONARIAS_CAD_RULES)]


@router.patch("/{key}", dependencies=[Depends(require_admin_csrf)])
def set_availability(key: str, payload: Availability, db: Session = Depends(get_db),
                     ctx: CurrentIntegradorContext = Depends(require_platform_admin)):
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    # Em PostgreSQL a sessão da requisição usa a role de tenant, somente leitura nesta tabela.
    bind = db.get_bind()
    with (Session(bind) if bind.dialect.name == "postgresql" else nullcontext(db)) as work:
        if change_availability(work, key, payload.enabled):
            record_audit_log(
                work, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, ip=ctx.client_ip,
                acao="ADMIN_UTILITY_ENABLED" if payload.enabled else "ADMIN_UTILITY_DISABLED",
                entidade="concessionaria", entidade_id=key, commit=False,
            )
        work.commit()
    return {"key": key, "enabled": payload.enabled}
