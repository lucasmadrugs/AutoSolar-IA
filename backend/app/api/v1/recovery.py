from __future__ import annotations

import hashlib
import logging
import secrets
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import case, select, update
from sqlalchemy.orm import Session

from app.api.v1.beta import public as beta_router
from app.core.auth import clear_auth_cookies, extract_client_ip, hash_password
from app.core.config import settings
from app.core.database import apply_postgres_rls_context, get_db
from app.core.password_policy import validate_password_policy
from app.core.security_crypto import email_lookup
from app.models.integrador import Integrador, Usuario
from app.services.audit_service import record_audit_log
from app.services.rate_limit_service import consume_fixed_window, record_security_event

router = APIRouter()
logger = logging.getLogger(__name__)
NOTICE = "Se houver uma conta ativa com esse e-mail, você receberá um link para redefinir sua senha."
INVALID = "Link inválido, expirado ou já utilizado. Solicite um novo link."


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=5, max_length=200, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


class PasswordReset(BaseModel):
    token: str
    password: str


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
def forgot_password(
    payload: RecoveryRequest,
    request: Request,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    origin = settings.public_web_url.rstrip("/")
    url = urlsplit(origin)
    if not (
        settings.resend_api_key
        and settings.password_reset_from
        and url.hostname
        and not (url.path or url.query or url.fragment or url.username)
        and (url.scheme == "https" or (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}))
    ):
        raise HTTPException(503, "Recuperação por e-mail indisponível no momento. Tente mais tarde.")

    email = payload.email.strip().lower()
    client_ip = extract_client_ip(request)
    ip_decision = consume_fixed_window(
        db,
        scope=f"recovery_ip:{client_ip}",
        limit=settings.auth_recovery_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not ip_decision.allowed:
        record_security_event(
            db,
            event_type="RECOVERY_RATE_LIMITED",
            client_ip=client_ip,
            details={"scope": "ip", "hits": ip_decision.hits, "retry_after": ip_decision.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas solicitações de recuperação. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(ip_decision.retry_after)},
        )

    email_decision = consume_fixed_window(
        db,
        scope=f"recovery_email:{email}",
        limit=settings.auth_recovery_email_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if email_decision.allowed:
        token = secrets.token_urlsafe(32)
        recipient = db.scalar(
            update(Usuario)
            .where(
                Usuario.email_hash == email_lookup(email),
                Usuario.ativo.is_(True),
                Usuario.integrador_id.in_(select(Integrador.id).where(Integrador.ativo.is_(True))),
            )
            .values(
                reset_digest=hashlib.sha256(token.encode()).hexdigest(),
                reset_expiry=int(time.time()) + 1800,
            )
            .returning(Usuario.email)
        )
        if recipient:
            tasks.add_task(_send, recipient, f"{origin}/redefinir-senha#token={token}")
    else:
        record_security_event(
            db,
            event_type="RECOVERY_RATE_LIMITED",
            client_ip=client_ip,
            subject=email,
            details={"scope": "email", "hits": email_decision.hits},
        )
    db.commit()
    return {"message": NOTICE}


@router.post("/reset-password")
def reset_password(
    payload: PasswordReset,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    client_ip = extract_client_ip(request)
    ip_decision = consume_fixed_window(
        db,
        scope=f"reset_ip:{client_ip}",
        limit=settings.auth_reset_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not ip_decision.allowed:
        record_security_event(
            db,
            event_type="RESET_RATE_LIMITED",
            client_ip=client_ip,
            details={"scope": "ip", "hits": ip_decision.hits, "retry_after": ip_decision.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de redefinição. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(ip_decision.retry_after)},
        )

    password_error = validate_password_policy(payload.password)
    if password_error:
        db.commit()
        raise HTTPException(400, password_error)

    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    valid = (
        Usuario.reset_digest == digest,
        Usuario.ativo.is_(True),
        Usuario.integrador_id.in_(select(Integrador.id).where(Integrador.ativo.is_(True))),
    )
    if not db.scalar(select(Usuario.id).where(*valid, Usuario.reset_expiry > int(time.time()))):
        record_security_event(
            db,
            event_type="RESET_TOKEN_INVALID",
            client_ip=client_ip,
            details={"reason": "invalid_or_expired"},
            commit=True,
        )
        raise HTTPException(400, INVALID)

    # A condição no UPDATE consome o link uma única vez, inclusive em envios simultâneos.
    password_hash = hash_password(payload.password)
    now = int(time.time())
    user = db.execute(
        update(Usuario)
        .where(*valid, Usuario.reset_expiry > now)
        .values(
            password_hash=password_hash,
            reset_digest=None,
            reset_expiry=None,
            password_changed_at=case(
                (Usuario.password_changed_at >= now, Usuario.password_changed_at + 1),
                else_=now,
            ),
        )
        .returning(Usuario.id, Usuario.integrador_id, Usuario.role, Usuario.platform_role)
    ).first()
    if not user:
        db.commit()
        raise HTTPException(400, INVALID)
    from app.services.session_service import revoke_all_user_sessions

    revoke_all_user_sessions(db, usuario_id=user.id, reason="password_reset")
    db.commit()
    apply_postgres_rls_context(
        db,
        user.integrador_id,
        user_id=user.id,
        user_role=user.role,
        platform_role=user.platform_role,
    )
    record_audit_log(
        db,
        integrador_id=user.integrador_id,
        usuario_id=user.id,
        acao="PASSWORD_RESET",
        entidade="usuario",
        entidade_id=user.id,
        ip=client_ip,
    )
    clear_auth_cookies(response)
    return {"message": "Senha redefinida. Entre com a nova senha."}

router.include_router(beta_router)
