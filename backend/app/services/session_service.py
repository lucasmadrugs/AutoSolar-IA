from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.auth import (
    clear_auth_cookies,
    decode_token_payload,
    extract_client_ip,
    issue_auth_cookies,
)
from app.core.config import settings
from app.models.integrador import Integrador, UsedRefreshToken, UserSession, Usuario
from app.services.rate_limit_service import hash_security_identifier, record_security_event


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_jti(jti: str) -> str:
    return hashlib.sha256((jti or "").encode("utf-8")).hexdigest()


def _summarize_user_agent(request: Request) -> str:
    raw = (request.headers.get("user-agent") or "").strip()
    cleaned = "".join(ch for ch in raw if ord(ch) >= 32)
    return cleaned[:160] or "desconhecido"


def create_session_and_issue_cookies(
    db: Session,
    response: Response,
    *,
    usuario: Usuario,
    request: Request,
) -> UserSession:
    """Cria nova família de sessão persistida e emite cookies HttpOnly de acesso e refresh."""
    now = _utcnow()
    refresh_delta = timedelta(days=settings.jwt_refresh_token_days)
    session_id = str(uuid.uuid4())
    family_id = str(uuid.uuid4())
    refresh_jti = secrets.token_urlsafe(24)

    session = UserSession(
        id=session_id,
        family_id=family_id,
        usuario_id=usuario.id,
        integrador_id=usuario.integrador_id,
        current_refresh_jti_hash=hash_jti(refresh_jti),
        ip_hash=hash_security_identifier("ip", extract_client_ip(request)),
        user_agent_summary=_summarize_user_agent(request),
        created_at=now,
        last_used_at=now,
        expires_at=now + min(refresh_delta, timedelta(days=settings.session_max_days)),
    )
    db.add(session)
    db.flush()

    issue_auth_cookies(
        response,
        usuario=usuario,
        session_id=session_id,
        family_id=family_id,
        refresh_jti=refresh_jti,
    )
    return session


def revoke_session_family(db: Session, *, family_id: str, reason: str) -> int:
    """Revoga todas as sessões de uma família (ex.: reuso de refresh token detectado)."""
    now = _utcnow()
    result = db.execute(
        update(UserSession)
        .where(UserSession.family_id == family_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=reason[:64])
    )
    return int(result.rowcount or 0)


def revoke_session_by_id(
    db: Session,
    *,
    session_id: str,
    usuario_id: str | None = None,
    reason: str = "logout",
) -> bool:
    """Revoga uma sessão específica no banco."""
    now = _utcnow()
    stmt = (
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=reason[:64])
    )
    if usuario_id is not None:
        stmt = stmt.where(UserSession.usuario_id == usuario_id)
    result = db.execute(stmt)
    return int(result.rowcount or 0) > 0


def revoke_all_user_sessions(
    db: Session,
    *,
    usuario_id: str,
    reason: str,
    except_session_id: str | None = None,
) -> int:
    """Revoga todas as sessões ativas de um usuário (troca/reset de senha, desativação, encerrar outras)."""
    now = _utcnow()
    stmt = (
        update(UserSession)
        .where(UserSession.usuario_id == usuario_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=reason[:64])
    )
    if except_session_id:
        stmt = stmt.where(UserSession.id != except_session_id)
    result = db.execute(stmt)
    return int(result.rowcount or 0)


def list_active_sessions(
    db: Session,
    *,
    usuario_id: str,
    current_session_id: str | None = None,
) -> list[dict[str, Any]]:
    """Lista sessões ativas (não revogadas e não expiradas) do usuário autenticado."""
    now = _utcnow()
    rows = (
        db.execute(
            select(UserSession)
            .where(
                UserSession.usuario_id == usuario_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.last_used_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "session_id": row.id,
            "created_at": _as_aware_utc(row.created_at),
            "last_used_at": _as_aware_utc(row.last_used_at),
            "expires_at": _as_aware_utc(row.expires_at),
            "user_agent": row.user_agent_summary,
            "is_current": row.id == current_session_id,
        }
        for row in rows
    ]


def rotate_refresh_session(
    db: Session,
    response: Response,
    *,
    raw_refresh_token: str,
    request: Request,
    client_ip: str,
) -> tuple[Usuario, Integrador, UserSession]:
    """
    Valida e rotaciona o refresh token:
    - Reuso de refresh token antigo ou divergente revoga TODA a família de sessão.
    - Sessão revogada no logout, troca de senha ou desativação é recusada com 401.
    """
    payload = decode_token_payload(raw_refresh_token, expected_type="refresh")
    sub = str(payload.get("sub") or "")
    sid = str(payload.get("sid") or "")
    fid = str(payload.get("fid") or "")
    jti = str(payload.get("jti") or "")
    if not (sub and sid and fid and jti):
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")

    now = _utcnow()
    jti_digest = hash_jti(jti)

    # Limpa registros expirados de tokens usados para evitar crescimento infinito
    db.execute(delete(UsedRefreshToken).where(UsedRefreshToken.expires_at <= now))

    session = db.scalar(select(UserSession).where(UserSession.id == sid)
                        .with_for_update().execution_options(populate_existing=True))
    now = _utcnow()
    already_used = db.get(UsedRefreshToken, jti_digest)
    # Derivação autenticada permite reemitir só o sucessor imediato, sem guardar JWT em claro.
    new_refresh_jti = hash_security_identifier("refresh-successor", f"{sid}:{jti}")
    same_rotation = (
        already_used is not None and session is not None
        and already_used.session_id == sid and already_used.family_id == fid
        and session.current_refresh_jti_hash == hash_jti(new_refresh_jti)
        and session.ip_hash == hash_security_identifier("ip", client_ip)
        and session.user_agent_summary == _summarize_user_agent(request)
        and timedelta(0) <= now - _as_aware_utc(already_used.used_at) <= timedelta(seconds=5)
    )
    if not same_rotation and (already_used is not None or (
        session is not None and session.current_refresh_jti_hash != jti_digest
    )):
        target_family = (
            already_used.family_id
            if already_used is not None
            else (session.family_id if session is not None else fid)
        )
        revoked_count = revoke_session_family(db, family_id=target_family, reason="refresh_reuse_detected")
        record_security_event(
            db,
            event_type="REFRESH_REUSE_DETECTED",
            client_ip=client_ip,
            subject=sub,
            integrador_id=session.integrador_id if session is not None else None,
            details={"revoked_sessions": revoked_count},
            commit=True,
        )
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão encerrada por reutilização de token. Faça login novamente.",
        )

    session_expires = _as_aware_utc(session.expires_at) if session is not None else None
    if (
        session is None
        or session.usuario_id != sub
        or session.family_id != fid
        or session.revoked_at is not None
        or _as_aware_utc(session.created_at) + timedelta(days=settings.session_max_days) <= now
        or (session_expires is not None and session_expires <= now)
    ):
        clear_auth_cookies(response)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão encerrada ou expirada.")

    usuario = db.execute(select(Usuario).where(Usuario.id == sub)).scalar_one_or_none()
    if usuario is None or not usuario.ativo or payload.get("pwd", 0) != usuario.password_changed_at:
        if usuario is not None and not usuario.ativo:
            revoke_all_user_sessions(db, usuario_id=usuario.id, reason="user_deactivated")
        else:
            revoke_session_by_id(db, session_id=sid, reason="credentials_changed")
        clear_auth_cookies(response)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")

    integrador = db.execute(
        select(Integrador).where(Integrador.id == usuario.integrador_id)
    ).scalar_one_or_none()
    if integrador is None or not integrador.ativo:
        revoke_all_user_sessions(db, usuario_id=usuario.id, reason="tenant_inactive")
        clear_auth_cookies(response)
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Integrador inativo.")

    from app.services.entitlement_service import get_effective_suspension

    susp_scope, susp_reason = get_effective_suspension(integrador, usuario, for_login=True)
    if susp_scope == "login":
        revoke_all_user_sessions(db, usuario_id=usuario.id, reason="account_suspended")
        clear_auth_cookies(response)
        db.commit()
        suffix = f" Motivo informado: {susp_reason}" if susp_reason else ""
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Acesso temporariamente suspenso pelo administrador da plataforma.{suffix}",
        )

    # Consome o refresh token atual e emite novo JTI na mesma família
    refresh_delta = timedelta(days=settings.jwt_refresh_token_days)
    if not same_rotation:
        db.add(
            UsedRefreshToken(
                jti_hash=jti_digest,
                session_id=session.id,
                family_id=session.family_id,
                used_at=now,
                expires_at=session_expires or (now + refresh_delta),
            )
        )
        session.current_refresh_jti_hash = hash_jti(new_refresh_jti)
        session.last_used_at = now
        absolute = _as_aware_utc(session.created_at) + timedelta(days=settings.session_max_days)
        session.expires_at = min(now + refresh_delta, absolute)
        session.ip_hash = hash_security_identifier("ip", client_ip)
        session.user_agent_summary = _summarize_user_agent(request)
    db.commit()

    issue_auth_cookies(
        response,
        usuario=usuario,
        session_id=session.id,
        family_id=session.family_id,
        refresh_jti=new_refresh_jti,
    )
    return usuario, integrador, session
