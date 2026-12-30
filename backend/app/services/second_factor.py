"""Segundo fator do próprio usuário. Escritas serializadas pela linha do usuário."""
from __future__ import annotations

import base64
import hashlib
import io
import secrets
import time
from datetime import datetime, timezone

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from fastapi import HTTPException
from PIL import Image
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_runtime_schema_status
from app.models.integrador import UserMfa, UserSession, Usuario
from app.services.audit_service import record_audit_log
from app.services.rate_limit_service import consume_fixed_window


def now() -> int:
    return int(time.time())


def check_schema(db):
    if db.get_bind().dialect.name == "postgresql" and not get_runtime_schema_status().mfa_ready:
        raise HTTPException(503, "Autenticação em duas etapas indisponível. Confira a migração 015.")


def enabled(db: Session, uid: str) -> bool:
    check_schema(db)
    return bool(db.scalar(select(UserMfa.secret.is_not(None)).where(UserMfa.usuario_id == uid)))


def effective_role(db, user):
    if (settings.admin_2fa_required and user.platform_role == "platform_admin"
            and not enabled(db, user.id)):
        return None
    return user.platform_role


def throttle(db, uid: str):
    # Persistir mesmo quando a verificação falhar e a operação for revertida.
    with Session(db.get_bind()) as limiter, limiter.begin():
        decision = consume_fixed_window(limiter, scope=f"mfa:{uid}", limit=8, window_seconds=300)
    if not decision.allowed:
        raise HTTPException(429, "Aguarde antes de tentar novamente.",
                            headers={"Retry-After": str(decision.retry_after)})


def lock_user(db, uid: str, session_id: str | None = None):
    check_schema(db)
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("UPDATE usuarios SET ativo=ativo WHERE false"))
    user = db.get(Usuario, uid, with_for_update=True, populate_existing=True)
    if not user or not user.ativo:
        raise HTTPException(403, "Conta indisponível.")
    if session_id is not None and not db.scalar(select(UserSession.id).where(
        UserSession.id == session_id, UserSession.usuario_id == uid, UserSession.revoked_at.is_(None),
        UserSession.expires_at > datetime.now(timezone.utc),
    )):
        raise HTTPException(401, "Sessão encerrada.")
    return user


def log(db, user, event):
    if user.platform_role == "platform_admin":
        record_audit_log(db, integrador_id=user.integrador_id, usuario_id=user.id,
                         entidade="usuario", entidade_id=user.id, acao=event, commit=False)


def _matches(secret: str, code: str, timestamp: int) -> bool:
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return False
    totp = TOTP(base64.b32decode(secret), 6, hashes.SHA1(), 30)
    return secrets.compare_digest(totp.generate(timestamp), code.encode())


def consume(factor: UserMfa, code: str) -> str | None:
    """Aceita só o passo corrente e nunca reutiliza um código consumido."""
    timestamp = now()
    step = timestamp // 30
    if (factor.last_step is None or step > factor.last_step) and _matches(factor.secret, code, timestamp):
        factor.last_step = step
        return "totp"
    digest = hashlib.sha256(code.encode()).hexdigest()
    for saved in factor.recovery:
        if secrets.compare_digest(saved, digest):
            factor.recovery = [entry for entry in factor.recovery if entry != saved]
            return "recovery"
    return None


def recently_recovered(db: Session, factor: UserMfa | None, session_id: str | None) -> bool:
    if not session_id or not factor or factor.recovery_session != session_id:
        return False
    return bool(db.scalar(select(UserSession.id).where(
        UserSession.id == session_id, UserSession.usuario_id == factor.usuario_id,
        UserSession.created_at > datetime.fromtimestamp(now() - 600, timezone.utc),
        UserSession.revoked_at.is_(None),
    )))


def confirm_identity(db, user, password: str, code: str, *, reset_session=None):
    from app.core.auth import verify_password_constant_time

    if not verify_password_constant_time(password, user.password_hash):
        raise HTTPException(403, "Confira a senha atual.")
    factor = db.get(UserMfa, user.id)
    if factor and factor.secret:
        if recently_recovered(db, factor, reset_session):
            return factor
        result = consume(factor, code)
        if not result:
            raise HTTPException(403, "Confira o segundo fator ou aguarde um novo código.")
        if result == "recovery":
            log(db, user, "ADMIN_MFA_RECOVERY")
    return factor


def start(db, user, session_id, password, code):
    factor = confirm_identity(db, user, password, code, reset_session=session_id)
    if factor is None:
        factor = UserMfa(usuario_id=user.id)
        db.add(factor)
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    factor.pending = secret
    factor.pending_until = now() + 600
    factor.pending_session = session_id

    # Sem nome, e-mail ou serviço externo. O QR contém a chave de ativação.
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(f"otpauth://totp/AutoSolar%20IA:{user.id}?secret={secret}&issuer=AutoSolar%20IA")
    qr.make()
    side = qr.getModuleCount()
    image = Image.new("1", (side + 8, side + 8), 1)
    for y in range(side):
        for x in range(side):
            if qr.isDark(y, x):
                image.putpixel((x + 4, y + 4), 0)
    out = io.BytesIO()
    image.resize(((side + 8) * 6,) * 2, Image.Resampling.NEAREST).save(out, "PNG")
    return {"secret": secret, "qr": "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()}


def activate(db, user, session_id, code):
    from app.services.session_service import revoke_all_user_sessions

    factor = db.get(UserMfa, user.id)
    timestamp = now()
    if (not factor or not factor.pending or factor.pending_session != session_id
            or timestamp >= factor.pending_until or not _matches(factor.pending, code, timestamp)):
        raise HTTPException(403, "Código inválido ou configuração expirada.")
    codes = [secrets.token_hex(16) for _ in range(10)]
    factor.recovery = [hashlib.sha256(c.encode()).hexdigest() for c in codes]
    factor.secret = factor.pending
    factor.last_step = timestamp // 30
    factor.pending = factor.pending_until = factor.pending_session = factor.recovery_session = None
    revoke_all_user_sessions(db, usuario_id=user.id, reason="mfa_enabled")
    log(db, user, "ADMIN_MFA_ENABLED")
    return {"recovery_codes": codes}
