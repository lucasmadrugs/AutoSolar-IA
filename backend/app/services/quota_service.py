from __future__ import annotations

import logging
import threading
from contextlib import contextmanager
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select, update, text
from sqlalchemy.orm import Session

from app.core.beta import BETA_QUOTA_KEY, beta
from app.core.config import settings
from app.models.integrador import OperationLock, TenantUsageEvent
from app.models.project import Project

logger = logging.getLogger("autosolar.quotas")

GLOBAL_SYNC_LOCK_KEY = "global_catalog_sync"



@dataclass(frozen=True)
class PlanQuota:
    plano: str
    max_projects: int
    max_files: int
    max_storage_bytes: int
    daily_limits: dict[str, int]
    user_hourly_limit: int


def get_plan_quota(plano: str | None) -> PlanQuota:
    """Retorna cotas configuráveis por plano (com suporte a ajustes via Settings)."""
    key = (plano or "free_dev").strip().lower()
    # Marcador técnico de admissão. O cadastro nunca aceita o plano do cliente.
    if key == BETA_QUOTA_KEY:
        base = get_plan_quota("free_dev")
        return PlanQuota(BETA_QUOTA_KEY, beta.beta_max_projects, base.max_files, base.max_storage_bytes,
                         {**base.daily_limits, "pdf": beta.beta_pdf_daily}, base.user_hourly_limit)
    if key == "enterprise":
        return PlanQuota(
            plano="enterprise",
            max_projects=10_000,
            max_files=100_000,
            max_storage_bytes=100 * 1024 * 1024 * 1024,
            daily_limits={
                "ocr": 5_000,
                "pdf": 20_000,
                "zip": 5_000,
                "cad": 20_000,
                "libreoffice": 3_000,
                "external_nasa": 5_000,
            },
            user_hourly_limit=max(settings.quota_user_hourly_limit * 10, 600),
        )
    if key == "pro":
        return PlanQuota(
            plano="pro",
            max_projects=1_000,
            max_files=10_000,
            max_storage_bytes=10 * 1024 * 1024 * 1024,
            daily_limits={
                "ocr": 500,
                "pdf": 2_000,
                "zip": 500,
                "cad": 2_500,
                "libreoffice": 300,
                "external_nasa": 1_000,
            },
            user_hourly_limit=max(settings.quota_user_hourly_limit * 3, 180),
        )
    if key == "starter":
        return PlanQuota(
            plano="starter",
            max_projects=200,
            max_files=1_500,
            max_storage_bytes=2 * 1024 * 1024 * 1024,
            daily_limits={
                "ocr": 150,
                "pdf": 600,
                "zip": 150,
                "cad": 800,
                "libreoffice": 100,
                "external_nasa": 300,
            },
            user_hourly_limit=max(settings.quota_user_hourly_limit * 2, 120),
        )
    # Padrão atual: free_dev (limites configuráveis via variáveis de ambiente)
    return PlanQuota(
        plano=key or "free_dev",
        max_projects=max(1, int(settings.quota_free_max_projects)),
        max_files=max(1, int(settings.quota_free_max_files)),
        max_storage_bytes=max(1024, int(settings.quota_free_max_storage_bytes)),
        daily_limits={
            "ocr": max(1, int(settings.quota_free_ocr_daily)),
            "pdf": max(1, int(settings.quota_free_pdf_daily)),
            "zip": max(1, int(settings.quota_free_zip_daily)),
            "cad": max(1, int(settings.quota_free_cad_daily)),
            "libreoffice": max(1, int(settings.quota_free_libreoffice_daily)),
            "external_nasa": max(1, int(settings.quota_free_external_daily)),
        },
        user_hourly_limit=max(1, int(settings.quota_user_hourly_limit)),
    )


def record_usage_event(
    db: Session,
    *,
    integrador_id: str,
    usuario_id: str | None,
    operation: str,
    units: int = 1,
    bytes_processed: int = 0,
    duration_ms: int = 0,
    event_status: str = "ok",
    commit: bool = True,
    attempt_id: str | None = None,
) -> TenantUsageEvent:
    """Registra consumo operacional por tenant para controle de custo e abuso (zero conteúdo pessoal)."""
    if attempt_id:
        event = db.get(TenantUsageEvent, attempt_id)
        if not event or (event.integrador_id, event.operation, event.status) != (integrador_id, operation, "attempt"):
            raise ValueError("Reserva de operação inválida")
        event.status = event_status
        event.bytes_processed = max(0, bytes_processed)
        event.duration_ms = max(0, duration_ms)
    else:
        event = TenantUsageEvent(
            integrador_id=integrador_id,
            usuario_id=usuario_id,
            operation=operation[:48],
            units=max(1, int(units)),
            bytes_processed=max(0, int(bytes_processed)),
            duration_ms=max(0, int(duration_ms)),
            status=event_status[:24],
        )
        db.add(event)
    if commit:
        db.commit()
    logger.info(
        "tenant_usage integrador=%s op=%s status=%s bytes=%d duration_ms=%d",
        integrador_id,
        event.operation,
        event.status,
        event.bytes_processed,
        event.duration_ms,
    )
    return event


def lock_budget(db: Session, tenant: str, kind: str) -> None:
    """Mantém a reserva até o commit/rollback do chamador."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                   {"key": f"quota:{tenant}:{kind}"})
    else:
        # SQLite serializa escritores, inclusive para um UPDATE sem linhas.
        db.execute(text("UPDATE tenant_usage_events SET units=units WHERE false"))


def sample_denial(db: Session, tenant: str, user: str | None, operation: str) -> None:
    recent = db.scalar(select(TenantUsageEvent.id).where(
        TenantUsageEvent.integrador_id == tenant, TenantUsageEvent.status == "quota_exceeded",
        TenantUsageEvent.operation == operation,
        TenantUsageEvent.created_at >= datetime.now(timezone.utc) - timedelta(minutes=5)
    ).limit(1))
    if not recent:
        record_usage_event(db, integrador_id=tenant, usuario_id=user, operation=operation,
                           event_status="quota_exceeded", commit=False)


def _tenant_storage_totals(db: Session, integrador_id: str) -> tuple[int, int]:
    from app.services.storage_service import tenant_storage_totals
    return tenant_storage_totals(integrador_id)


def enforce_project_quota(db: Session, *, integrador_id: str, usuario_id: str, plano: str) -> None:
    """Impede criação acima da cota do plano sem apagar nem bloquear leitura dos projetos existentes."""
    quota = get_plan_quota(plano)
    lock_budget(db, integrador_id, "projects")
    current_projects = int(
        db.scalar(select(func.count(Project.id)).where(Project.integrador_id == integrador_id)) or 0
    )
    if current_projects >= quota.max_projects:
        if quota.plano == BETA_QUOTA_KEY:
            raise HTTPException(429, f"Limite do beta de {quota.max_projects} projetos atingido. "
                                "Seus projetos continuam disponíveis. Solicite liberação à administração.")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Limite do plano ({quota.plano}) atingido: máximo de {quota.max_projects} projetos. "
                "Seus projetos existentes continuam disponíveis para consulta."
            ),
        )


def enforce_storage_quota(
    db: Session,
    *,
    integrador_id: str,
    plano: str,
    incoming_bytes: int,
) -> None:
    """Impede novos uploads acima da cota de arquivos ou armazenamento sem afetar arquivos existentes."""
    quota = get_plan_quota(plano)
    lock_budget(db, integrador_id, "storage")
    total_files, total_bytes = _tenant_storage_totals(db, integrador_id)
    if total_files + 1 > quota.max_files:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"X-Upload-Error": "tenant_file_count"},
            detail=(
                f"Cota de arquivos do plano ({quota.plano}) excedida ({quota.max_files} arquivos). "
                "Os arquivos existentes permanecem acessíveis."
            ),
        )
    if total_bytes + max(0, incoming_bytes) > quota.max_storage_bytes:
        limit_mb = round(quota.max_storage_bytes / (1024 * 1024), 1)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"X-Upload-Error": "tenant_storage_bytes"},
            detail=(
                f"Cota de armazenamento do plano ({quota.plano}) excedida ({limit_mb} MB). "
                "Os arquivos existentes permanecem acessíveis."
            ),
        )


def countable_usage(now: datetime):
    """A reserva de OCR expira se a API morrer antes do estorno (prazo do job de 15 s)."""
    return TenantUsageEvent.status.in_(("ok", "attempt", "failed")) & (
        (TenantUsageEvent.operation != "ocr")
        | (TenantUsageEvent.status != "attempt")
        | (TenantUsageEvent.created_at >= now - timedelta(minutes=2))
    )


def _check_operation_quota(
    db: Session,
    *,
    integrador_id: str,
    usuario_id: str | None,
    plano: str,
    operation: str,
) -> None:
    """Valida limites diário (por tenant) e horário (por usuário) para operações caras."""
    quota = get_plan_quota(plano)
    now = datetime.now(timezone.utc)
    day_since = now - timedelta(hours=24)
    hour_since = now - timedelta(hours=1)

    daily_limit = quota.daily_limits.get(operation)
    if daily_limit is not None:
        used_day = int(
            db.scalar(
                select(func.coalesce(func.sum(TenantUsageEvent.units), 0)).where(
                    TenantUsageEvent.integrador_id == integrador_id,
                    TenantUsageEvent.operation == operation,
                    countable_usage(now),
                    TenantUsageEvent.created_at >= day_since,
                )
            )
            or 0
        )
        if used_day >= daily_limit:
            if quota.plano == BETA_QUOTA_KEY and operation == "pdf":
                raise HTTPException(429, f"Limite do beta de {daily_limit} PDFs em 24 horas atingido. "
                                    "Aguarde a renovação ou solicite liberação à administração.")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Cota diária do plano ({quota.plano}) excedida para '{operation}' ({daily_limit}/24h). "
                    "A leitura dos seus dados existentes continua liberada."
                ),
                headers={"Retry-After": "3600"},
            )

    if not usuario_id:
        return

    used_user_hour = int(
        db.scalar(
            select(func.coalesce(func.sum(TenantUsageEvent.units), 0)).where(
                TenantUsageEvent.integrador_id == integrador_id,
                TenantUsageEvent.usuario_id == usuario_id,
                TenantUsageEvent.operation == operation,
                countable_usage(now),
                TenantUsageEvent.created_at >= hour_since,
            )
        )
        or 0
    )
    if used_user_hour >= quota.user_hourly_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Limite horário por usuário excedido para '{operation}' ({quota.user_hourly_limit}/hora). "
                "Aguarde antes de gerar novas operações."
            ),
            headers={"Retry-After": "600"},
        )


def enforce_operation_quota(db: Session, *, integrador_id: str, usuario_id: str | None,
                            plano: str, operation: str) -> str:
    """Reserva antes do trabalho. OCR tem estorno e prazo próprios."""
    from app.core.database import apply_postgres_rls_context
    denied = None
    with Session(db.get_bind()) as ledger, ledger.begin():
        if scope := db.info.get("autosolar_scope"):
            apply_postgres_rls_context(ledger, *scope)
        if operation == "ocr":
            from app.services.ai_budget import check_ai_budget
            check_ai_budget(ledger, integrador_id, usuario_id, paid=False)
        lock_budget(ledger, integrador_id, operation)
        try:
            _check_operation_quota(ledger, integrador_id=integrador_id, usuario_id=usuario_id,
                                   plano=plano, operation=operation)
        except HTTPException as exc:
            denied = exc
            sample_denial(ledger, integrador_id, usuario_id, operation)
        else:
            attempt = record_usage_event(ledger, integrador_id=integrador_id, usuario_id=usuario_id,
                                         operation=operation, event_status="attempt", commit=False)
            ledger.flush()
            attempt_id = attempt.id
    if denied:
        raise denied
    return attempt_id


def get_tenant_quota_status(db: Session, *, integrador_id: str, plano: str) -> dict[str, Any]:
    """Retorna consumo atual e limites do plano do integrador (sem dados pessoais)."""
    quota = get_plan_quota(plano)
    projects_count = int(
        db.scalar(select(func.count(Project.id)).where(Project.integrador_id == integrador_id)) or 0
    )
    files_count, storage_bytes = _tenant_storage_totals(db, integrador_id)
    now = datetime.now(timezone.utc)
    day_since = now - timedelta(hours=24)
    op_rows = db.execute(
        select(TenantUsageEvent.operation, func.coalesce(func.sum(TenantUsageEvent.units), 0))
        .where(
            TenantUsageEvent.integrador_id == integrador_id,
            countable_usage(now),
            TenantUsageEvent.created_at >= day_since,
        )
        .group_by(TenantUsageEvent.operation)
    ).all()
    daily_usage = {str(op): int(total) for op, total in op_rows}

    return {
        "plano": quota.plano,
        "projects": {"used": projects_count, "limit": quota.max_projects},
        "files": {"used": files_count, "limit": quota.max_files},
        "storage_bytes": {"used": storage_bytes, "limit": quota.max_storage_bytes},
        "operations_24h": {
            op: {"used": daily_usage.get(op, 0), "limit": limit}
            for op, limit in quota.daily_limits.items()
        },
        "user_hourly_limit": quota.user_hourly_limit,
    }


def _clock(db: Session) -> int:
    if db.get_bind().dialect.name == "postgresql":
        return int(db.scalar(text("SELECT extract(epoch FROM clock_timestamp())")))
    return int(time.time())


def acquire_global_sync_lock(db: Session, *, actor_id: str) -> str:
    owner = str(uuid.uuid4())
    now = _clock(db)
    cooldown = max(0, settings.global_sync_cooldown_seconds)
    acquired = db.scalar(text("""
        INSERT INTO operation_locks
            (lock_key, owner_id, locked_until, last_actor_id, last_status, last_summary, last_run_at)
        VALUES (:key, :owner, :expiry, :actor, 'running', '{}', 0)
        ON CONFLICT (lock_key) DO UPDATE SET
            owner_id = excluded.owner_id, locked_until = excluded.locked_until,
            last_actor_id = excluded.last_actor_id, last_status = 'running'
        WHERE operation_locks.locked_until <= :now AND operation_locks.last_run_at <= :cutoff
        RETURNING owner_id
    """), dict(key=GLOBAL_SYNC_LOCK_KEY, owner=owner, expiry=now + max(30, settings.global_sync_lock_ttl_seconds),
               actor=actor_id, now=now, cutoff=now - cooldown))
    if not acquired:
        row = db.get(OperationLock, GLOBAL_SYNC_LOCK_KEY, populate_existing=True)
        if row and not row.owner_id and row.last_run_at + cooldown > now:
            raise HTTPException(429, "Sincronização executada recentemente.",
                                headers={"Retry-After": str(row.last_run_at + cooldown - now)})
        raise HTTPException(409, "Sincronização global já em andamento.")
    db.commit()
    return owner


def _owned_lock(owner: str):
    if not owner:
        raise ValueError("Token de posse ausente.")
    return update(OperationLock).where(OperationLock.lock_key == GLOBAL_SYNC_LOCK_KEY,
                                       OperationLock.owner_id == owner)


def renew_global_sync_lock(db: Session, owner: str) -> bool:
    now = _clock(db)
    return db.execute(_owned_lock(owner).where(OperationLock.locked_until > now)
                      .values(locked_until=now + max(30, settings.global_sync_lock_ttl_seconds))).rowcount == 1


@contextmanager
def sync_heartbeat(db: Session, owner: str):
    from app.core.database import apply_postgres_rls_context
    stop = threading.Event()
    engine = db.get_bind()
    scope = db.info.get("autosolar_scope")

    def heartbeat():
        while not stop.wait(max(30, settings.global_sync_lock_ttl_seconds) / 3):
            try:
                with Session(engine) as worker, worker.begin():
                    if scope:
                        apply_postgres_rls_context(worker, *scope)
                    if not renew_global_sync_lock(worker, owner):
                        return
            except Exception:
                logger.exception("Falha ao renovar trava do catálogo")
                return

    thread = threading.Thread(target=heartbeat, daemon=True)
    db.info["sync_owner"] = owner
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=2)
        db.info.pop("sync_owner", None)


def release_global_sync_lock(db: Session, *, owner_id: str, run_status: str,
                             summary: dict[str, Any] | None = None) -> None:
    db.execute(_owned_lock(owner_id).values(owner_id="", locked_until=0, last_run_at=_clock(db),
                                            last_status=run_status[:32], last_summary=summary or {}))
    db.commit()


@contextmanager
def metered_operation(db: Session, ctx, operation: str):
    """Reserva a tentativa, limita concorrência e confirma o evento junto à transação da rota."""
    from app.core.resource_guards import guarded_operation

    attempt_id = enforce_operation_quota(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                                         plano=ctx.plano, operation=operation)
    start = time.monotonic()
    with guarded_operation(operation, tenant=ctx.integrador_id):
        yield
    record_usage_event(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, operation=operation,
                       attempt_id=attempt_id, duration_ms=int((time.monotonic() - start) * 1000), commit=False)
