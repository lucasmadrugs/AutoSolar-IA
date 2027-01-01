from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import apply_postgres_rls_context, get_db
from app.core.permissions import (
    PERM_PLATFORM_ADMIN_READ,
    PLATFORM_ROLE_ADMIN,
    permissions_for_platform_role,
)
from app.models.attachment import ProjectAttachment
from app.models.cliente import Cliente
from app.core.security_crypto import email_lookup
from app.models.integrador import Integrador, Usuario
from app.models.project import Project
from app.services.audit_service import record_audit_log

ACCESS_COOKIE_NAME = "autosolar_access_token"
REFRESH_COOKIE_NAME = "autosolar_refresh_token"
PBKDF2_ITERATIONS = 200_000


@dataclass(frozen=True)
class CurrentIntegradorContext:
    """Contexto imutável do integrador autenticado injetado em todas as rotas protegidas."""

    integrador_id: str
    integrador_nome: str
    integrador_cnpj: str
    plano: str
    usuario_id: str
    usuario_nome: str
    usuario_email: str
    role: str
    client_ip: str
    platform_role: str | None = None
    platform_permissions: frozenset[str] = frozenset()
    session_id: str | None = None
    admin_mfa_pending: bool = False

    def has_platform_permission(self, permission: str) -> bool:
        return permission in self.platform_permissions


from app.core.client_ip import extract_client_ip  # noqa: F401


def hash_password(password: str) -> str:
    """Gera hash PBKDF2-HMAC-SHA256 com salt aleatório de 16 bytes."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def verify_password_constant_time(password: str, stored_hash: str | None) -> bool:
    """Executa sempre PBKDF2 com o mesmo custo mesmo quando o e-mail não existe."""
    if not stored_hash:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return False
    return verify_password(password, stored_hash)


def create_jwt_token(
    *,
    usuario_id: str,
    integrador_id: str,
    role: str,
    password_changed_at: int,
    token_type: str,
    expires_delta: timedelta,
    session_id: str,
    family_id: str,
    jti: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": usuario_id,
        "integrador_id": integrador_id,
        "role": role,
        "pwd": password_changed_at,
        "type": token_type,
        "sid": session_id,
        "fid": family_id,
        "jti": jti or secrets.token_urlsafe(24),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def issue_auth_cookies(
    response: Response,
    *,
    usuario: Usuario,
    session_id: str,
    family_id: str,
    refresh_jti: str,
) -> tuple[str, str]:
    """Emite Access Token e Refresh Token JWT exclusivamente em cookies HttpOnly seguros."""
    access_delta = timedelta(minutes=settings.jwt_access_token_minutes)
    refresh_delta = timedelta(days=settings.jwt_refresh_token_days)

    access_token = create_jwt_token(
        usuario_id=usuario.id,
        integrador_id=usuario.integrador_id,
        role=usuario.role,
        password_changed_at=usuario.password_changed_at,
        token_type="access",
        expires_delta=access_delta,
        session_id=session_id,
        family_id=family_id,
    )
    refresh_token = create_jwt_token(
        usuario_id=usuario.id,
        integrador_id=usuario.integrador_id,
        role=usuario.role,
        password_changed_at=usuario.password_changed_at,
        token_type="refresh",
        expires_delta=refresh_delta,
        session_id=session_id,
        family_id=family_id,
        jti=refresh_jti,
    )

    cookie_kwargs: dict[str, Any] = {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
        "path": "/",
    }
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=int(access_delta.total_seconds()),
        **cookie_kwargs,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=int(refresh_delta.total_seconds()),
        **cookie_kwargs,
    )
    return access_token, refresh_token


def clear_auth_cookies(response: Response) -> None:
    cookie_kwargs: dict[str, Any] = {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
        "path": "/",
    }
    response.delete_cookie(ACCESS_COOKIE_NAME, **cookie_kwargs)
    response.delete_cookie(REFRESH_COOKIE_NAME, **cookie_kwargs)


def decode_token_payload(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decodifica JWT emitido exclusivamente pelo AutoSolar IA validando assinatura HS256,
    emissor (`iss`), audiência (`aud`), expiração (`exp`) e claims de sessão (`sid`, `jti`).
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "type", "sid", "jti"]},
        )
        if payload.get("type") != expected_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tipo de token inválido.",
            )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão expirada. Faça login novamente ou atualize o token.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido.",
        ) from exc


def _extract_raw_access_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_current_integrador(
    request: Request,
    db: Session = Depends(get_db),
) -> CurrentIntegradorContext:
    """
    Dependency obrigatória de isolamento Multi-Tenant no FastAPI.
    Valida o token JWT (cookie HttpOnly), verifica sessão ativa no banco,
    carrega o integrador_id do usuário e aplica o contexto RLS no PostgreSQL.
    """
    from app.models.integrador import UserSession

    raw_token = _extract_raw_access_token(request)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação obrigatória. Faça login como integrador.",
        )

    payload = decode_token_payload(raw_token, expected_type="access")
    sub = str(payload.get("sub") or "")
    sid = str(payload.get("sid") or "")

    usuario = db.execute(select(Usuario).where(Usuario.id == sub)).scalar_one_or_none()
    if usuario is None or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado ou desativado.",
        )

    if payload.get("pwd", 0) != usuario.password_changed_at:
        raise HTTPException(status_code=401, detail="Sessão encerrada. Entre novamente.")

    # Ler o requisito antes da sessão. Se o 2FA acabou de ser ativado, a
    # consulta seguinte já observa a revogação das sessões anteriores.
    from app.services.second_factor import effective_role
    platform_role = effective_role(db, usuario)
    session_row = db.execute(
        select(UserSession).where(
            UserSession.id == sid,
            UserSession.usuario_id == usuario.id,
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    expires_at = session_row.expires_at if session_row is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if session_row is None or session_row.revoked_at is not None or (expires_at is not None and expires_at <= now):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão encerrada ou revogada. Entre novamente.",
        )

    integrador = db.execute(
        select(Integrador).where(Integrador.id == usuario.integrador_id)
    ).scalar_one_or_none()
    if integrador is None or not integrador.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organização integradora inativa ou sem permissão.",
        )

    from app.services.entitlement_service import get_effective_suspension

    susp_scope, susp_reason = get_effective_suspension(db, integrador, usuario, for_login=True)
    if susp_scope == "login":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=susp_reason or "Acesso temporariamente suspenso pelo administrador da plataforma.",
        )

    # Garante isolamento também na camada PostgreSQL RLS
    apply_postgres_rls_context(
        db,
        integrador.id,
        user_id=usuario.id,
        user_role=usuario.role,
        platform_role=platform_role,
    )

    return CurrentIntegradorContext(
        integrador_id=integrador.id,
        integrador_nome=integrador.nome_empresa,
        integrador_cnpj=integrador.cnpj,
        plano=integrador.plano,
        usuario_id=usuario.id,
        usuario_nome=usuario.nome,
        usuario_email=usuario.email,
        role=usuario.role,
        client_ip=extract_client_ip(request),
        platform_role=platform_role,
        platform_permissions=permissions_for_platform_role(platform_role),
        session_id=session_row.id,
        admin_mfa_pending=platform_role != usuario.platform_role,
    )


def require_platform_permission(permission: str):
    """Dependency FastAPI que exige permissão específica de plataforma (nunca papel do tenant)."""

    def _dependency(
        ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    ) -> CurrentIntegradorContext:
        if not ctx.has_platform_permission(permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permissão de plataforma insuficiente para executar esta ação global.",
            )
        return ctx

    return _dependency


def require_platform_admin(
    ctx: CurrentIntegradorContext = Depends(require_platform_permission(PERM_PLATFORM_ADMIN_READ)),
) -> CurrentIntegradorContext:
    """Dependency FastAPI exclusiva de `platform_admin` (rejeita tenant admins e outros papéis de plataforma)."""
    if ctx.platform_role != PLATFORM_ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores da plataforma.",
        )
    return ctx


def get_owned_project_or_403(
    db: Session,
    project_id: str,
    ctx: CurrentIntegradorContext,
    *, lock: bool = False, for_deletion: bool = False,
) -> Project:
    """
    Busca um projeto por ID e garante posse do integrador_id autenticado.
    Retorna HTTP 404 se inexistente e HTTP 403 se pertencer a outro integrador.
    """
    statement = select(Project).where(Project.id == project_id).options(
        selectinload(Project.attachments), selectinload(Project.cliente)
    )
    if lock:
        statement = statement.with_for_update()
    project = db.execute(statement).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    if project.integrador_id != ctx.integrador_id:
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CROSS_TENANT_ACCESS_BLOCKED",
            entidade="projeto",
            entidade_id=project_id,
            ip=ctx.client_ip,
            detalhes={"motivo": "Tentativa de acesso a projeto de outro integrador"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado (Multi-Tenant): este projeto pertence a outro integrador.",
        )
    if not for_deletion:
        from app.services.utility_availability import require_available
        require_available(db, project.utility_company)
    return project


def get_owned_cliente_or_403(
    db: Session,
    cliente_id: str,
    ctx: CurrentIntegradorContext,
) -> Cliente:
    cliente = db.execute(select(Cliente).where(Cliente.id == cliente_id)).scalar_one_or_none()
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado.")
    if cliente.integrador_id != ctx.integrador_id:
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CROSS_TENANT_ACCESS_BLOCKED",
            entidade="cliente",
            entidade_id=cliente_id,
            ip=ctx.client_ip,
            detalhes={"motivo": "Tentativa de acesso a cliente de outro integrador"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado (Multi-Tenant): este cliente pertence a outro integrador.",
        )
    return cliente


def get_owned_document_or_403(
    db: Session,
    document_id: str,
    ctx: CurrentIntegradorContext,
) -> ProjectAttachment:
    doc = db.execute(
        select(ProjectAttachment).where(ProjectAttachment.id == document_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    if doc.integrador_id != ctx.integrador_id:
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CROSS_TENANT_ACCESS_BLOCKED",
            entidade="documento",
            entidade_id=document_id,
            ip=ctx.client_ip,
            detalhes={"motivo": "Tentativa de acesso a documento de outro integrador"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado (Multi-Tenant): este documento pertence a outro integrador.",
        )
    return doc
