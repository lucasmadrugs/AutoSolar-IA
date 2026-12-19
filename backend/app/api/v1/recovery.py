from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, select, text, update
from sqlalchemy.orm import Session

from app.core.auth import clear_auth_cookies, hash_password
from app.core.config import settings
from app.core.database import apply_postgres_rls_context, get_db
from app.core.security_crypto import email_lookup
from app.models.integrador import Integrador, RecoveryLimit, Usuario
from app.services.audit_service import record_audit_log

router = APIRouter()
logger = logging.getLogger(__name__)
NOTICE = "Se houver uma conta ativa com esse e-mail, você receberá um link para redefinir sua senha."
INVALID = "Link inválido, expirado ou já utilizado. Solicite um novo link."


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=5, max_length=200, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


class PasswordReset(BaseModel):
    token: str
    password: str


def _allowed(db: Session, scope: str, limit: int) -> bool:
    now = int(time.time())
    bucket = hmac.new(settings.jwt_secret_key.encode(), scope.encode(), "sha256").hexdigest()
    db.execute(delete(RecoveryLimit).where(RecoveryLimit.expires <= now))
    result = db.execute(text("""
        INSERT INTO recovery_limits (bucket, expires, requests) VALUES (:bucket, :expires, 1)
        ON CONFLICT (bucket) DO UPDATE SET requests = recovery_limits.requests + 1
        WHERE recovery_limits.requests < :maximum
        RETURNING requests
    """), {"bucket": bucket, "expires": now + 900, "maximum": limit}).scalar()
    return result is not None


def _send(email: str, link: str) -> None:
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": settings.password_reset_from,
                "to": [email],
                "subject": "Redefinição de senha | AutoSolar IA",
                "text": f"Redefina sua senha do AutoSolar IA em até 30 minutos.\n{link}\nSe não solicitou, ignore esta mensagem.",
                "html": (
                    '<div style="font:16px Arial;color:#0F172A;max-width:520px;margin:auto;padding:24px">'
                    '<strong>AutoSolar IA</strong><h1>Redefinição de senha</h1>'
                    '<p>Recebemos uma solicitação para alterar sua senha. O link vale por 30 minutos e só pode ser usado uma vez.</p>'
                    f'<a href="{link}" style="display:inline-block;padding:14px 20px;background:#F59E0B;color:#0F172A;border-radius:6px;font-weight:bold">Redefinir minha senha</a>'
                    '<p>Se não solicitou a alteração, ignore este e-mail. Sua senha continuará a mesma.</p></div>'
                ),
            },
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        logger.error("Falha na entrega do e-mail de recuperação pelo Resend.")


@router.post("/forgot-password", status_code=202)
def forgot_password(payload: RecoveryRequest, request: Request, tasks: BackgroundTasks,
                    db: Session = Depends(get_db)) -> dict[str, str]:
    origin = settings.public_web_url.rstrip("/")
    url = urlsplit(origin)
    if not (settings.resend_api_key and settings.password_reset_from and url.hostname
            and not (url.path or url.query or url.fragment or url.username)
            and (url.scheme == "https" or (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}))):
        raise HTTPException(503, "Recuperação por e-mail indisponível no momento. Tente mais tarde.")

    email = payload.email.lower()
    host = request.client.host if request.client else "unknown"
    if _allowed(db, f"ip:{host}", 20) and _allowed(db, f"email:{email}", 3):
        token = secrets.token_urlsafe(32)
        recipient = db.scalar(
            update(Usuario).where(
                Usuario.email_hash == email_lookup(email), Usuario.ativo.is_(True),
                Usuario.integrador_id.in_(select(Integrador.id).where(Integrador.ativo.is_(True))),
            ).values(reset_digest=hashlib.sha256(token.encode()).hexdigest(),
                     reset_expiry=int(time.time()) + 1800).returning(Usuario.email)
        )
        if recipient:
            tasks.add_task(_send, recipient, f"{origin}/redefinir-senha#token={token}")
    db.commit()
    return {"message": NOTICE}


@router.post("/reset-password")
def reset_password(payload: PasswordReset, response: Response, db: Session = Depends(get_db)) -> dict[str, str]:
    if not 8 <= len(payload.password) <= 128 or not payload.password.strip():
        raise HTTPException(400, "Use uma senha com 8 a 128 caracteres.")
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    valid = (Usuario.reset_digest == digest, Usuario.ativo.is_(True),
             Usuario.integrador_id.in_(select(Integrador.id).where(Integrador.ativo.is_(True))))
    if not db.scalar(select(Usuario.id).where(*valid, Usuario.reset_expiry > int(time.time()))):
        raise HTTPException(400, INVALID)

    # A condição no UPDATE consome o link uma única vez, inclusive em envios simultâneos.
    password_hash = hash_password(payload.password)
    now = int(time.time())
    user = db.execute(
        update(Usuario).where(*valid, Usuario.reset_expiry > now)
        .values(password_hash=password_hash, reset_digest=None, reset_expiry=None,
                password_changed_at=case((Usuario.password_changed_at >= now, Usuario.password_changed_at + 1), else_=now))
        .returning(Usuario.id, Usuario.integrador_id, Usuario.role)
    ).first()
    if not user:
        raise HTTPException(400, INVALID)
    apply_postgres_rls_context(db, user.integrador_id, user_role=user.role)
    record_audit_log(db, integrador_id=user.integrador_id, usuario_id=user.id,
                     acao="PASSWORD_RESET", entidade="usuario", entidade_id=user.id)
    clear_auth_cookies(response)
    return {"message": "Senha redefinida. Entre com a nova senha."}
