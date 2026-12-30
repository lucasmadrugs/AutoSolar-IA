"""Consome a fila em lotes curtos. Nenhuma conexão SQL fica presa durante HTTP."""
import hashlib
import json
import os

import httpx
from cryptography.fernet import InvalidToken
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security_crypto import email_lookup, get_fernet
from app.models.beta import BetaInvite
from app.models.integrador import Integrador, Usuario
from app.services import email_outbox as queue
from app.services.email_templates import render

DELAYS = (60, 300)
LEASE = 90
LIMIT = len(DELAYS) + 1


def _claim(engine, now):
    # UPDATE condicional também protege SQLite. A tentativa é a versão da reserva.
    with engine.begin() as conn:
        lock = " FOR UPDATE SKIP LOCKED" if conn.dialect.name == "postgresql" else ""
        return conn.execute(text("""
            UPDATE transactional_emails SET attempts=attempts+1, available_at=:lease
            WHERE id=(
                SELECT id FROM transactional_emails
                WHERE state='pending' AND available_at <= :now AND expires_at > :now AND attempts < :limit
                ORDER BY available_at, id LIMIT 1
            """ + lock + """)
            AND state='pending' AND available_at <= :now AND attempts < :limit
            RETURNING id, kind, subject_id, attempts, expires_at, sealed
        """), {"now": now, "lease": now + LEASE, "limit": LIMIT}).mappings().first()


def _finish(engine, job, now, reason, retry=False):
    retry = retry and job.attempts < LIMIT
    due = now + DELAYS[job.attempts - 1] if retry else now
    if due >= job.expires_at:
        retry = False
    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE transactional_emails
            SET state=:state, reason=:reason, available_at=:due, finished_at=:finished,
                sealed=CASE WHEN :retry THEN sealed ELSE NULL END
            WHERE id=:id AND state='pending' AND attempts=:attempt
        """), {
            "id": job.id, "attempt": job.attempts, "reason": reason, "retry": retry,
            "state": "pending" if retry else ("failed" if reason else "sent"),
            "finished": None if retry else now, "due": due,
        })


def _recipient(db, job, data, now):
    if job.kind == "invite":
        invite = db.get(BetaInvite, job.subject_id)
        if not invite or invite.used_at or invite.revoked_at:
            return None
        if queue.invite_expiry(invite) != data["link_expiry"]:
            return None
        if hashlib.sha256(data["token"].encode()).hexdigest() != invite.digest:
            return None
        email = invite.email
    else:
        user = db.get(Usuario, job.subject_id)
        if not user:
            return None
        if job.kind == "deleted":
            return data["recipient"] if not user.ativo and user.role == "excluido" else None
        if not user.ativo or not db.scalar(select(Integrador.ativo).where(Integrador.id == user.integrador_id)):
            return None
        if job.kind == "recovery" and (
            user.reset_expiry != data["link_expiry"] or user.reset_expiry <= now
            or user.reset_digest != hashlib.sha256(data["token"].encode()).hexdigest()
        ):
            return None
        email = user.email
    return email if email_lookup(email) == data["recipient"] else None


def _deliver(engine, job, now, client):
    try:
        data = json.loads(get_fernet().decrypt(job.sealed.encode()))
        if (data["id"], data["kind"], data["subject"]) != (job.id, job.kind, job.subject_id):
            return "invalid_payload", False
        if data["deadline"] != job.expires_at or job.expires_at <= now:
            return "expired", False
        if queue.sender(job.kind) != data["sender"] or (data["token"] and data["origin"] != queue.origin()):
            return "configuration_changed", False
        with Session(engine) as db:
            recipient = _recipient(db, job, data, now)
        if not recipient or not queue.EMAIL.fullmatch(recipient):
            return "stale_event", False
        message = render(job.kind, origin=data["origin"], token=data["token"], expires_at=data["link_expiry"])
    except (InvalidToken, ValueError, KeyError, TypeError):
        return "invalid_payload", False
    try:
        result = client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}", "Idempotency-Key": job.id},
            json={"from": data["sender"], "to": [recipient], **message},
        )
    except httpx.RequestError:
        return "provider_unavailable", True
    if result.status_code in (408, 429) or result.status_code >= 500:
        return "provider_unavailable", True
    if not result.is_success:
        return "provider_rejected", False
    try:
        response = result.json()
    except ValueError:
        response = None
    message_id = response.get("id") if isinstance(response, dict) else None
    if not isinstance(message_id, str) or not message_id.strip():
        return "invalid_response", True
    return None, False


def run_batch(engine, *, limit=25, transport=None, now=None):
    if settings.app_env == "test" and not isinstance(transport, httpx.MockTransport):
        raise RuntimeError("Testes exigem transporte sem rede.")
    if not 1 <= limit <= 100:
        raise ValueError("Lote inválido")

    def clock():
        return now if now is not None else queue.now_seconds()

    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE transactional_emails SET state='failed', sealed=NULL, finished_at=:now,
                reason=CASE WHEN expires_at <= :now THEN 'expired' ELSE 'attempts_exhausted' END
            WHERE state='pending' AND (expires_at <= :now OR (attempts >= :limit AND available_at <= :now))
        """), {"now": clock(), "limit": LIMIT})
    count = 0
    with httpx.Client(transport=transport, timeout=10, follow_redirects=False, trust_env=False) as client:
        for _ in range(limit):
            job = _claim(engine, clock())
            if job is None:
                break
            try:
                reason, retry = _deliver(engine, job, clock(), client)
            except Exception:
                # Exceções externas podem trazer endereço, tokens ou trechos do corpo.
                reason, retry = "worker_error", True
            _finish(engine, job, clock(), reason, retry)
            count += 1
    return count


def main():
    import argparse
    from app.core.database import engine

    parser = argparse.ArgumentParser(description="Processar um lote transacional.")
    parser.add_argument("--deliver", required=True, action="store_true")
    parser.add_argument("--limit", type=int, default=25, choices=range(1, 101), metavar="1..100")
    args = parser.parse_args()
    if not os.environ.get("DATABASE_URL") or settings.app_env == "test":
        parser.error("Exige DATABASE_URL explícito e ambiente fora de teste.")
    try:
        count = run_batch(engine, limit=args.limit)
    except Exception:
        parser.exit(1, "transactional_email.worker_unavailable\n")
    print(f"transactional_email.processed={count}")


if __name__ == "__main__":
    main()
