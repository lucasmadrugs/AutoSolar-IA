"""Reserva por página OCR ou chamada paga. Nenhum cliente externo é habilitado aqui."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import apply_postgres_rls_context
from app.core.observability import alert
from app.models.integrador import TenantUsageEvent as Usage
from app.services.quota_service import lock_budget


def check_ai_budget(ledger: Session, tenant: str, user: str | None, *, paid: bool) -> None:
    """Chamar dentro da transação que insere a reserva. Serializa OCR e APIs por empresa."""
    cost = settings.ai_call_max_cents if paid else 0
    if paid and not all((cost, settings.ai_tenant_daily_cents, settings.ai_tenant_monthly_cents,
                         settings.ai_user_daily_cents, settings.ai_user_monthly_cents)):
        alert("ai_budget_unconfigured")
        raise HTTPException(503, {"code": "ai_budget_unconfigured", "message": "IA paga desabilitada."})

    lock_budget(ledger, tenant, "ai_budget")
    day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    # Uma reserva tentada conta mesmo se o fornecedor falhar ou a página for estornada.
    rows = ledger.execute(select(
        (Usage.usuario_id == user).label("own"), (Usage.created_at >= day).label("today"), func.count(),
        func.sum(case((Usage.operation == "ai_api", Usage.units), else_=0)),
    ).where(
        Usage.integrador_id == tenant, Usage.created_at >= day.replace(day=1),
        Usage.operation.in_(("ocr", "ai_api")), Usage.status != "quota_exceeded",
    ).group_by("own", "today")).all()
    reached = False
    for scope in ("tenant", "user"):
        for period in ("daily", "monthly"):
            selected = [(calls, cents) for own, today, calls, cents in rows
                        if (scope == "tenant" or own) and (period == "monthly" or today)]
            calls_left = getattr(settings, f"ai_{scope}_{period}_calls") - sum(c for c, _ in selected)
            cents_left = getattr(settings, f"ai_{scope}_{period}_cents") - sum(c for _, c in selected)
            if calls_left < 1 or (paid and cents_left < cost):
                alert("ai_budget_exceeded")
                raise HTTPException(429, {
                    "code": "ai_budget_exceeded", "scope": scope, "period": period,
                    "message": "Limite de processamento de IA atingido. Preencha manualmente ou aguarde a renovação.",
                }, headers={"X-Invoice-Error": "ai_budget_exceeded"} if not paid else None)
            reached |= calls_left == 1 or (paid and cents_left < 2 * cost)
    if reached:
        alert("ai_budget_last_reservation")


def call_paid_ai(db: Session, ctx, dispatch):
    """Uma chamada sem retry automático, com custo máximo garantido pelo adaptador."""
    with Session(db.get_bind()) as ledger, ledger.begin():
        if scope := db.info.get("autosolar_scope"):
            apply_postgres_rls_context(ledger, *scope)
        check_ai_budget(ledger, ctx.integrador_id, ctx.usuario_id, paid=True)
        ledger.add(Usage(integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                         operation="ai_api", units=settings.ai_call_max_cents, status="reserved"))
    return dispatch()
