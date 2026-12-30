"""Coordenação persistente da geração, sem cache de documentos de clientes."""
from concurrent.futures import ThreadPoolExecutor, wait
from contextvars import copy_context
from datetime import datetime, timedelta, timezone
from functools import wraps
import hashlib
import json
from threading import BoundedSemaphore
import time

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.auth import get_owned_project_or_403
from app.core.config import settings
from app.core.database import _set_tenant, apply_postgres_rls_context
from app.core.observability import alert, generation
from app.models.integrador import TenantUsageEvent as Usage
from app.services.quota_service import lock_budget

# Sem fila ilimitada de renders ou de sessões. Os limites por tipo e empresa continuam em vigor.
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="render")
_slots = BoundedSemaphore(4)


def _error(status, code, message, state="failed"):
    headers = {"X-Generation-State": state}
    if state == "pending":
        headers["Retry-After"] = "2"
    return HTTPException(status, {"code": code, "message": message}, headers=headers)


def _timeout():
    return _error(504, "generation_timeout", "Tempo de geração esgotado. Tente novamente.")


def _digest(values):
    raw = json.dumps(values, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def _reserve(db, ctx, kind, args):
    project = get_owned_project_or_403(db, args["project_id"], ctx)
    key = args["idempotency_key"]
    # Separar a identidade da tentativa do conteúdo. Nunca persistir a chave ou o payload.
    params = jsonable_encoder({k: v for k, v in args.items() if k not in ("db", "ctx", "idempotency_key")},
                              exclude_unset=True)
    fingerprint = _digest([ctx.integrador_id, ctx.usuario_id, kind, params])
    identity = ["key", key] if key else ["auto", project.versao, fingerprint]
    prefix = "gen:" + _digest([ctx.integrador_id, ctx.usuario_id, project.id, kind, identity])[:22] + ":"
    operation = prefix + fingerprint[:21]
    db.rollback()  # libera a conexão da autenticação antes de esperar o render
    with db.begin():
        lock_budget(db, ctx.integrador_id, prefix)
        now = datetime.now(timezone.utc)
        previous = db.scalar(select(Usage).where(
            Usage.integrador_id == ctx.integrador_id, Usage.usuario_id == ctx.usuario_id,
            Usage.operation.startswith(prefix), Usage.status.in_(("pending", "completed")),
            Usage.created_at >= now - timedelta(days=1),
        ).order_by(Usage.created_at.desc()).limit(1).with_for_update())
        if previous and previous.operation != operation:
            raise _error(409, "generation_key_conflict", "Chave já utilizada com outros parâmetros.")
        if previous and previous.status == "pending":
            start = previous.created_at
            if start.tzinfo is None:
                start = start.replace(tzinfo=timezone.utc)
            if now < start + timedelta(seconds=settings.generation_timeout_seconds):
                raise _error(409, "generation_pending", "Geração em andamento. Aguarde.", "pending")
            previous.status = "timeout"
        if previous and previous.status == "completed" and key:
            raise _error(409, "generation_completed", "Documento já gerado para esta chave.", "completed")
        receipt = Usage(operation=operation, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                        status="pending", created_at=now)
        db.add(receipt)
        db.flush()
        return receipt.id


def _transition(db, ticket, status):
    receipt, tenant, user, _ = ticket
    return db.execute(update(Usage).where(
        Usage.id == receipt, Usage.integrador_id == tenant, Usage.usuario_id == user,
        Usage.status == "pending",
    ).values(status=status)).rowcount == 1


def confirm_generation(db: Session, transaction: Session) -> None:
    """O recibo e o evento de extração (ou proposta) são confirmados na mesma transação."""
    ticket = db.info.get("generation_ticket")
    if ticket is not None:
        if db is not transaction and transaction.get_bind().dialect.name == "postgresql":
            # Enviar primeiro os registros exclusivos da plataforma. O recibo é a última
            # escrita da transação e exige a role do tenant. SET LOCAL expira no commit.
            transaction.flush()
            _set_tenant(transaction.connection(), *db.info["autosolar_scope"])
        if time.monotonic() >= ticket[-1] or not _transition(transaction, ticket, "completed"):
            raise _timeout()


def _run(view, bind, scope, ticket, args):
    # Nunca compartilhar a sessão da requisição com uma thread que pode sobreviver ao HTTP.
    with Session(bind, autoflush=False) as worker:
        if scope:
            apply_postgres_rls_context(worker, *scope)
        worker.info["generation_ticket"] = ticket
        return view(db=worker, **args)


def generation_endpoint(view):
    """Após autenticação e validação do FastAPI, antes da cota e do trabalho pesado."""
    kind = view.__name__

    @wraps(view)
    def controlled(**args):
        db, ctx = args["db"], args["ctx"]
        try:
            receipt = _reserve(db, ctx, kind, args)
        except HTTPException as exc:
            reason = exc.detail.get("code") if isinstance(exc.detail, dict) else None
            generation(kind, "duplicate" if reason in ("generation_completed", "generation_pending") else "rejected")
            raise
        timeout = settings.generation_timeout_seconds
        ticket = (receipt, ctx.integrador_id, ctx.usuario_id, time.monotonic() + timeout)
        del args["db"]
        try:
            if not _slots.acquire(blocking=False):
                raise _error(503, "generation_busy", "Geração ocupada. Tente novamente.")
            try:
                future = _pool.submit(copy_context().run, _run, view, db.get_bind(),
                                      db.info.get("autosolar_scope"), ticket, args)
            except Exception:
                _slots.release()
                raise
            future.add_done_callback(lambda _: _slots.release())
            generation(kind, "started")
            if not wait([future], timeout=timeout).done:
                raise _timeout()
            result = future.result()
        except Exception as exc:
            timed_out = isinstance(exc, HTTPException) and exc.status_code == 504
            state = "timeout" if timed_out else "failed"
            with db.begin():
                changed = _transition(db, ticket, state)
            if not changed:
                # Uma confirmação já durável vence uma falha posterior ou o relógio do HTTP.
                if db.scalar(select(Usage.status).where(Usage.id == receipt, Usage.integrador_id == ctx.integrador_id)) == "completed":
                    raise _error(409, "generation_completed", "Geração já confirmada.", "completed") from None
            generation(kind, state)
            if timed_out:
                alert("generation_timeout")
            if isinstance(exc, HTTPException):
                exc.headers = {**(exc.headers or {}), "X-Generation-State": "failed"}
                raise
            raise _error(500, "generation_failed", "Falha na geração. Tente novamente.") from None
        generation(kind, "completed")
        result.headers["X-Generation-State"] = "completed"
        return result

    return controlled
