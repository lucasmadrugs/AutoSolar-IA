"""Papéis e permissões de plataforma separados dos papéis internos do tenant (empresa)."""
from __future__ import annotations

from typing import Final

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.integrador import Usuario
from app.services.audit_service import record_audit_log

# Permissões granulares de plataforma (nunca derivadas do papel interno do tenant)
PERM_GLOBAL_NORMA_CREATE: Final[str] = "global_norma:create"
PERM_GLOBAL_NORMA_EDIT: Final[str] = "global_norma:edit"
PERM_GLOBAL_NORMA_DELETE: Final[str] = "global_norma:delete"
PERM_GLOBAL_RULE_MANAGE: Final[str] = "global_rule:manage"
PERM_GLOBAL_CATALOG_SYNC: Final[str] = "global_catalog:sync"
PERM_PLATFORM_ROLE_MANAGE: Final[str] = "platform_role:manage"
PERM_PLATFORM_SUPPORT_READ: Final[str] = "platform_support:read"
PERM_PLATFORM_BILLING_READ: Final[str] = "platform_billing:read"
PERM_PLATFORM_ADMIN_READ: Final[str] = "platform_admin:read"

PLATFORM_ROLE_ADMIN: Final[str] = "platform_admin"
PLATFORM_ROLE_EDITOR: Final[str] = "platform_editor"
PLATFORM_ROLE_SUPPORT: Final[str] = "platform_support"
PLATFORM_ROLE_BILLING: Final[str] = "platform_billing"

PLATFORM_ROLE_PERMISSIONS: Final[dict[str, frozenset[str]]] = {
    PLATFORM_ROLE_ADMIN: frozenset(
        {
            PERM_GLOBAL_NORMA_CREATE,
            PERM_GLOBAL_NORMA_EDIT,
            PERM_GLOBAL_NORMA_DELETE,
            PERM_GLOBAL_RULE_MANAGE,
            PERM_GLOBAL_CATALOG_SYNC,
            PERM_PLATFORM_ROLE_MANAGE,
            PERM_PLATFORM_SUPPORT_READ,
            PERM_PLATFORM_BILLING_READ,
            PERM_PLATFORM_ADMIN_READ,
        }
    ),
    PLATFORM_ROLE_EDITOR: frozenset(
        {
            PERM_GLOBAL_NORMA_CREATE,
            PERM_GLOBAL_NORMA_EDIT,
            PERM_GLOBAL_RULE_MANAGE,
            PERM_GLOBAL_CATALOG_SYNC,
        }
    ),
    PLATFORM_ROLE_SUPPORT: frozenset({PERM_PLATFORM_SUPPORT_READ}),
    PLATFORM_ROLE_BILLING: frozenset({PERM_PLATFORM_BILLING_READ}),
}

VALID_PLATFORM_ROLES: Final[frozenset[str]] = frozenset(PLATFORM_ROLE_PERMISSIONS.keys())


def normalize_platform_role(raw: str | None) -> str | None:
    """Normaliza e valida um papel de plataforma (`None` significa sem papel de plataforma)."""
    if raw is None:
        return None
    cleaned = raw.strip().lower()
    if not cleaned or cleaned in {"none", "null"}:
        return None
    if cleaned not in VALID_PLATFORM_ROLES:
        allowed = ", ".join(sorted(VALID_PLATFORM_ROLES))
        raise ValueError(f"Papel de plataforma inválido '{raw}'. Permitidos: {allowed} ou vazio/none.")
    return cleaned


def permissions_for_platform_role(platform_role: str | None) -> frozenset[str]:
    if not platform_role:
        return frozenset()
    return PLATFORM_ROLE_PERMISSIONS.get(platform_role.strip().lower(), frozenset())


def has_platform_permission(platform_role: str | None, permission: str) -> bool:
    return permission in permissions_for_platform_role(platform_role)


def set_user_platform_role(
    db: Session,
    *,
    target_user: Usuario,
    new_role: str | None,
    actor_user_id: str | None,
    actor_integrador_id: str | None,
    actor_ip: str = "",
    via: str = "api",
    allow_self_change: bool = False,
    actor_session_id: str | None = None,
    current_password: str = "",
    confirmation: str = "",
    code: str = "",
) -> tuple[str | None, str | None]:
    """
    Concede, altera ou revoga o papel de plataforma de um usuário com proteções críticas:
    1. Bloqueia admin alterando o próprio papel de plataforma (salvo bootstrap explícito via CLI).
    2. Impede remoção/rebaixamento do último `platform_admin` ativo da plataforma.
    3. Registra auditoria com ator, ação, alvo e papéis (sem segredo nem dado pessoal desnecessário).
    """
    try:
        normalized_new = normalize_platform_role(new_role)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # A decisão e a auditoria pertencem à mesma transação da alteração.
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(70420184)"))
    else:
        db.execute(text("UPDATE usuarios SET ativo=ativo WHERE false"))
    db.refresh(target_user, with_for_update=True)
    if via == "cli_bootstrap":
        from app.core.config import settings
        from app.core.ddl_guard import _local
        if (settings.app_env not in {"development", "test"} or not _local(db.get_bind().url)
                or not target_user.ativo
                or normalized_new != PLATFORM_ROLE_ADMIN
                or db.scalar(select(Usuario.id).where(Usuario.platform_role == PLATFORM_ROLE_ADMIN).limit(1))):
            raise HTTPException(409, "Bootstrap indisponível.")
    elif via in {"api", "cli"}:
        actor = db.get(Usuario, actor_user_id, populate_existing=True) if actor_user_id else None
        if not actor or not actor.ativo or actor.platform_role != PLATFORM_ROLE_ADMIN:
            raise HTTPException(403, "Administrador de plataforma ativo obrigatório.")
    old_role = target_user.platform_role

    if not allow_self_change and actor_user_id and actor_user_id == target_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Um administrador de plataforma não pode alterar o próprio papel de plataforma.",
        )

    if old_role == PLATFORM_ROLE_ADMIN and normalized_new != PLATFORM_ROLE_ADMIN:
        active_admins = db.scalar(
            select(func.count(Usuario.id)).where(
                Usuario.platform_role == PLATFORM_ROLE_ADMIN,
                Usuario.ativo.is_(True),
            )
        ) or 0
        if active_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Não é permitido remover ou rebaixar o último platform_admin ativo da plataforma.",
            )

    if via not in {"api", "cli", "cli_bootstrap"}:
        raise HTTPException(403, "Origem administrativa inválida.")
    if old_role == normalized_new:
        return old_role, normalized_new

    if PLATFORM_ROLE_ADMIN in (normalized_new, old_role) and via != "cli_bootstrap":
        from app.services import second_factor as mfa
        from app.services.session_service import revoke_all_user_sessions

        actor = mfa.lock_user(db, actor_user_id, actor_session_id)
        if (mfa.effective_role(db, actor) != PLATFORM_ROLE_ADMIN or not actor.integrador.ativo
                or actor.suspension_scope == "login" or actor.integrador.suspension_scope == "login"):
            raise HTTPException(403, "Administrador ativo e verificado obrigatório.")
        promoting = normalized_new == PLATFORM_ROLE_ADMIN
        if promoting and (not target_user.ativo or not target_user.integrador.ativo
                          or target_user.suspension_scope == "login" or target_user.integrador.suspension_scope == "login"):
            raise HTTPException(409, "Conta de destino inativa ou suspensa.")
        if confirmation != ("PROMOVER" if promoting else "REVOGAR"):
            raise HTTPException(403, "Confira a confirmação da alteração de administrador.")
        mfa.confirm_identity(db, actor, current_password, code)
        revoke_all_user_sessions(db, usuario_id=target_user.id, reason="platform_role_changed")

    target_user.platform_role = normalized_new
    db.flush()

    from app.core.database import apply_postgres_rls_context
    apply_postgres_rls_context(db, actor_integrador_id or target_user.integrador_id, user_id=actor_user_id or "")
    action = (
        "PLATFORM_ROLE_REVOKED"
        if normalized_new is None
        else ("PLATFORM_ROLE_GRANTED" if old_role is None else "PLATFORM_ROLE_CHANGED")
    )
    record_audit_log(
        db,
        integrador_id=actor_integrador_id or target_user.integrador_id,
        usuario_id=actor_user_id,
        acao=action,
        entidade="usuario",
        entidade_id=target_user.id,
        ip=actor_ip,
        detalhes={
            "target_usuario_id": target_user.id,
            "target_integrador_id": target_user.integrador_id,
            "old_platform_role": old_role,
            "new_platform_role": normalized_new,
            "via": via,
        },
        commit=False,
    )
    return old_role, normalized_new
