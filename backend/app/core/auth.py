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
from app.core.permissions import permissions_for_platform_role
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
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": usuario_id,
        "integrador_id": integrador_id,
        "role": role,
        "pwd": password_changed_at,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def issue_auth_cookies(
    response: Response,
    *,
    usuario: Usuario,
) -> tuple[str, str]:
    """Emite Access Token e Refresh Token JWT em cookies HttpOnly seguros."""
    access_delta = timedelta(minutes=settings.jwt_access_token_minutes)
    refresh_delta = timedelta(days=settings.jwt_refresh_token_days)

    access_token = create_jwt_token(
        usuario_id=usuario.id,
        integrador_id=usuario.integrador_id,
        role=usuario.role,
        password_changed_at=usuario.password_changed_at,
        token_type="access",
        expires_delta=access_delta,
    )
    refresh_token = create_jwt_token(
        usuario_id=usuario.id,
        integrador_id=usuario.integrador_id,
        role=usuario.role,
        password_changed_at=usuario.password_changed_at,
        token_type="refresh",
        expires_delta=refresh_delta,
    )

    cookie_kwargs: dict[str, Any] = {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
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
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/")


def decode_token_payload(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decodifica JWT emitido pelo AutoSolar IA ou opcionalmente pelo Supabase Auth
    (quando SUPABASE_JWT_SECRET estiver configurado).
    """
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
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
    except jwt.PyJWTError:
        # Fallback opcional: aceita token JWT emitido pelo Supabase Auth quando configurado
        if expected_type == "access" and settings.supabase_jwt_secret:
            try:
                sb_payload = jwt.decode(
                    token,
                    settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    options={"verify_aud": False},
                )
                return {
                    "sub": sb_payload.get("sub"),
                    "email": sb_payload.get("email", ""),
                    "integrador_id": (sb_payload.get("app_metadata") or {}).get("integrador_id")
                    or (sb_payload.get("user_metadata") or {}).get("integrador_id"),
                    "type": "access",
                    "provider": "supabase",
                    "iat": sb_payload.get("iat", 0),
                }
            except jwt.PyJWTError:
                pass

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido.",
        )


def _extract_raw_access_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_current_integrador(
    request: Request,
    db: Session = Depends(get_db),
) -> CurrentIntegradorContext:
    """
    Dependency obrigatória de isolamento Multi-Tenant no FastAPI.
    Valida o token JWT (cookie HttpOnly ou Bearer), carrega o integrador_id do usuário
    e aplica o contexto RLS no PostgreSQL.
    """
    raw_token = _extract_raw_access_token(request)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação obrigatória. Faça login como integrador.",
        )

    payload = decode_token_payload(raw_token, expected_type="access")
    sub = str(payload.get("sub") or "")
    provider = payload.get("provider")

    if provider == "supabase":
        usuario = db.execute(
            select(Usuario).where(Usuario.supabase_user_id == sub)
        ).scalar_one_or_none()
        if usuario is None and payload.get("email"):
            usuario = db.execute(
                select(Usuario).where(Usuario.email_hash == email_lookup(str(payload["email"]).lower()))
            ).scalar_one_or_none()
    else:
        usuario = db.execute(select(Usuario).where(Usuario.id == sub)).scalar_one_or_none()

    if usuario is None or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado ou desativado.",
        )

    if provider == "supabase":
        stale = usuario.password_changed_at and int(payload.get("iat") or 0) <= usuario.password_changed_at
    else:
        stale = payload.get("pwd", 0) != usuario.password_changed_at
    if stale:
        raise HTTPException(status_code=401, detail="Sessão encerrada. Entre novamente.")

    integrador = db.execute(
        select(Integrador).where(Integrador.id == usuario.integrador_id)
    ).scalar_one_or_none()
    if integrador is None or not integrador.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organização integradora inativa ou sem permissão.",
        )

    # Garante isolamento também na camada PostgreSQL RLS
    apply_postgres_rls_context(
        db,
        integrador.id,
        user_role=usuario.role,
        platform_role=usuario.platform_role,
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
        platform_role=usuario.platform_role,
        platform_permissions=permissions_for_platform_role(usuario.platform_role),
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


def get_owned_project_or_403(
    db: Session,
    project_id: str,
    ctx: CurrentIntegradorContext,
    *, lock: bool = False,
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
