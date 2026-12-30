"""Outbox da migration 015. O produtor sempre usa a transação do evento de origem."""
import hashlib
import json
import logging
import re
import secrets
import time
from datetime import timezone
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import DateTime, bindparam, inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security_crypto import email_lookup, get_fernet
from app.models.beta import BetaInvite, utcnow
from app.models.integrador import Integrador, Usuario
from app.services.rate_limit_service import hash_security_identifier

logger = logging.getLogger(__name__)
RECOVERY_SECONDS = 1800
QUEUE_TTL = 1800
COOLDOWN = 60
EMAIL = re.compile(r"[^@\s,;<>\x00-\x1f]+@[^@\s,;<>\x00-\x1f]+\.[^@\s,;<>\x00-\x1f]+")
SENDER = re.compile(r'(?:[^<>,;\r\n]+<([^<>]+)>|([^<>]+))')


def now_seconds():
    return int(time.time())


def invite_expiry(invite: BetaInvite) -> int:
    # SQLite devolve UTC sem fuso. PostgreSQL pode usar o fuso da conexão.
    expiry = invite.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return int(expiry.timestamp())


def ready(db: Session) -> bool:
    available = inspect(db.connection()).has_table("transactional_emails")
    if not available:
        logger.warning("transactional_email.queue_unavailable")
    return available


def origin():
    value = settings.public_web_url.rstrip("/")
    if not value or re.search(r'[\s\\?#<>"\x00-\x1f]', value):
        return ""
    try:
        url = urlsplit(value)
        if not url.hostname or url.username is not None or url.path or url.port == 0:
            return ""
    except ValueError:
        return ""
    local = settings.app_env in ("development", "test") and url.hostname in ("localhost", "127.0.0.1")
    return value if url.scheme == "https" or (url.scheme == "http" and local) else ""


def sender(kind):
    mode = settings.transactional_email_provider
    if mode == "disabled" or not settings.resend_api_key.strip():
        return ""
    address = settings.transactional_email_from if mode == "resend" else ""
    if kind == "recovery":
        address = settings.password_reset_from or address
    if kind in ("invite", "recovery") and not origin():
        return ""
    match = SENDER.fullmatch(address)
    if not match or not EMAIL.fullmatch(match.group(1) or match.group(2)):
        return ""
    return address


def _enqueue(db, kind, subject_id, recipient, *, token="", expires_at=None):
    now = now_seconds()
    deadline = min(now + QUEUE_TTL, expires_at) if expires_at else now + QUEUE_TTL
    job_id = str(uuid4())
    key = f"{kind}:{subject_id}"
    if kind == "recovery":
        key = "recovery:" + hash_security_identifier("email-event", token)
    address = sender(kind)
    enabled = bool(address and EMAIL.fullmatch(recipient))
    sealed = None
    if enabled:
        # Não duplicar o destinatário de contas/convites. Somente o comprovante
        # de exclusão precisa do endereço original, pois ele será substituído.
        data = {
            "id": job_id, "kind": kind, "subject": subject_id,
            "recipient": recipient if kind == "deleted" else email_lookup(recipient),
            "token": token, "origin": origin() if token else "", "sender": address,
            "link_expiry": expires_at, "deadline": deadline,
        }
        sealed = get_fernet().encrypt(json.dumps(data).encode()).decode()
    state = "pending" if enabled else "disabled"
    inserted = db.scalar(text("""
        INSERT INTO transactional_emails
            (id, kind, subject_id, event_key, state, reason, created_at, available_at,
             expires_at, finished_at, sealed)
        VALUES (:id, :kind, :subject, :key, :state, :reason, :now, :now, :expires, :finished, :sealed)
        ON CONFLICT (event_key) DO NOTHING RETURNING id
    """), {
        "id": job_id, "kind": kind, "subject": subject_id, "key": key, "state": state,
        "reason": None if enabled else "not_configured", "now": now, "expires": deadline,
        "finished": None if enabled else now, "sealed": sealed,
    })
    return state if inserted else "deduplicated"


def invitation(db: Session, invite: BetaInvite, code: str) -> str:
    if not ready(db):
        return "queue_unavailable"
    if sender("invite"):
        # Diferentes emissões no mesmo intervalo não geram uma rajada de e-mails.
        # O código manual continua sob controle da operação de convites.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:scope))"),
                       {"scope": "mail-invite:" + invite.email_hash})
        query = text("""
            SELECT 1 FROM transactional_emails m JOIN beta_invites b ON b.id=m.subject_id
            WHERE m.kind='invite' AND m.state IN ('pending','sent') AND m.created_at > :since
              AND b.email_hash=:lookup AND b.revoked_at IS NULL AND b.used_at IS NULL
              AND b.expires_at > :now
        """).bindparams(bindparam("now", type_=DateTime(timezone=True)))
        duplicate = db.scalar(query, {"since": now_seconds() - COOLDOWN, "lookup": invite.email_hash, "now": utcnow()})
        if duplicate:
            return "deduplicated"
    expiry = invite_expiry(invite)
    return _enqueue(db, "invite", invite.id, invite.email, token=code, expires_at=expiry)


def _cancel_invites(db, user):
    db.execute(text("""
        UPDATE transactional_emails SET state='failed', reason='superseded', finished_at=:now, sealed=NULL
        WHERE kind='invite' AND state='pending' AND subject_id IN
          (SELECT id FROM beta_invites WHERE email_hash=:lookup AND (company_id=:cid OR company_id IS NULL))
    """), {"now": now_seconds(), "lookup": user.email_hash, "cid": user.integrador_id})


def account_created(db, user):
    if not ready(db):
        return "queue_unavailable"
    _cancel_invites(db, user)
    return _enqueue(db, "created", user.id, user.email)


def account_deleted(db, user):
    if not ready(db):
        return "queue_unavailable"
    _cancel_invites(db, user)
    db.execute(text("""
        UPDATE transactional_emails SET state='failed', reason='superseded', finished_at=:now, sealed=NULL
        WHERE subject_id=:uid AND state='pending' AND kind IN ('created','recovery')
    """), {"now": now_seconds(), "uid": user.id})
    return _enqueue(db, "deleted", user.id, user.email)


def recovery(db: Session, email: str):
    user = db.scalar(select(Usuario).where(
        Usuario.email_hash == email_lookup(email), Usuario.ativo.is_(True),
        Usuario.integrador_id.in_(select(Integrador.id).where(Integrador.ativo.is_(True))),
    ).with_for_update())
    if not user:
        return
    now = now_seconds()
    if user.reset_digest and user.reset_expiry and user.reset_expiry > now:
        if db.scalar(text("""
            SELECT 1 FROM transactional_emails WHERE kind='recovery' AND subject_id=:uid
              AND state IN ('pending','sent') AND created_at > :since
        """), {"uid": user.id, "since": now - COOLDOWN}):
            return
    token = secrets.token_urlsafe(32)
    db.execute(text("""
        UPDATE transactional_emails SET state='failed', reason='superseded', finished_at=:now, sealed=NULL
        WHERE subject_id=:uid AND state='pending' AND kind='recovery'
    """), {"now": now, "uid": user.id})
    user.reset_digest = hashlib.sha256(token.encode()).hexdigest()
    user.reset_expiry = now + RECOVERY_SECONDS
    _enqueue(db, "recovery", user.id, user.email, token=token, expires_at=user.reset_expiry)
