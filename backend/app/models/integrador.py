from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DDL, Boolean, DateTime, ForeignKey, Integer, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database import Base
from app.core.security_crypto import EncryptedText, email_lookup


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Integrador(Base):
    """Organização / Empresa integradora assinante da plataforma AutoSolar IA (Tenant raiz)."""

    __tablename__ = "integradores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    nome_empresa: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    cnpj: Mapped[str] = mapped_column(EncryptedText(), nullable=False, default="")
    plano: Mapped[str] = mapped_column(String(32), nullable=False, default="free_dev")
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    suspension_scope: Mapped[str | None] = mapped_column(String(24), nullable=True, default=None, deferred=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None, deferred=True)
    suspension_reason_public: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True, default=None, deferred=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    usuarios = relationship("Usuario", back_populates="integrador", cascade="all, delete-orphan")
    technical_profile = relationship(
        "TechnicalProfile", back_populates="integrador", uselist=False, cascade="all, delete-orphan"
    )
    clientes = relationship("Cliente", back_populates="integrador", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="integrador", cascade="all, delete-orphan")


class Usuario(Base):
    """Usuário autenticado vinculado a uma organização integradora (integrador_id)."""

    __tablename__ = "usuarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nome: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    email: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    @validates("email")
    def _index_email(self, key, value):
        self.email_hash = email_lookup(value)
        return value.strip().lower()

    reset_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_expiry: Mapped[int | None] = mapped_column(Integer, nullable=True)
    password_changed_at: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="admin")
    platform_role: Mapped[str | None] = mapped_column(String(32), nullable=True, default=None, index=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    suspension_scope: Mapped[str | None] = mapped_column(String(24), nullable=True, default=None, deferred=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None, deferred=True)
    suspension_reason_public: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True, default=None, deferred=True)
    supabase_user_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    integrador = relationship("Integrador", back_populates="usuarios")


from sqlalchemy import JSON  # noqa: E402


class RecoveryLimit(Base):
    """Contadores temporários compartilhados pelos processos da API."""

    __tablename__ = "recovery_limits"
    bucket: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(Integer, index=True)
    requests: Mapped[int] = mapped_column(Integer)


class AuthRateLimit(Base):
    """Contadores persistentes e backoff progressivo de autenticação (sem PII em claro)."""

    __tablename__ = "auth_rate_limits"

    bucket: Mapped[str] = mapped_column(String(64), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    window_expires: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    locked_until: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)


class AuthSecurityEvent(Base):
    """Eventos de abuso e segurança de autenticação sem senha, token ou PII desnecessária."""

    __tablename__ = "auth_security_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subject_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    integrador_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class TenantUsageEvent(Base):
    """Registro de uso operacional por tenant/usuário para controle de custo e abuso (sem PII)."""

    __tablename__ = "tenant_usage_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    usuario_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    operation: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    units: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bytes_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ok")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class OperationLock(Base):
    """Trava persistente de concorrência e cooldown para tarefas globais administrativas."""

    __tablename__ = "operation_locks"

    lock_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    locked_until: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_run_at: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_status: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    last_actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_summary: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class UserSession(Base):
    """Sessão persistida vinculada a uma família de refresh tokens para rotação e revogação."""

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    family_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    usuario_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    current_refresh_jti_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent_summary: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)


class UsedRefreshToken(Base):
    """Registro de refresh tokens já rotacionados para detecção de reuso e revogação da família."""

    __tablename__ = "used_refresh_tokens"

    jti_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    family_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


for _service_only_table in (
    RecoveryLimit.__table__,
    AuthRateLimit.__table__,
    AuthSecurityEvent.__table__,
    OperationLock.__table__,
    UsedRefreshToken.__table__,
):
    event.listen(
        _service_only_table,
        "after_create",
        DDL(f"ALTER TABLE {_service_only_table.name} ENABLE ROW LEVEL SECURITY").execute_if(dialect="postgresql"),
    )


class UserMfa(Base):
    """Somente o serviço de autenticação tem acesso. Nunca serializar no perfil."""
    __tablename__ = "user_mfa"

    usuario_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True)
    secret: Mapped[str | None] = mapped_column(EncryptedText())
    last_step: Mapped[int | None] = mapped_column(Integer)
    recovery: Mapped[list[str]] = mapped_column(JSON, default=list)
    recovery_session: Mapped[str | None] = mapped_column(String(36))
    pending: Mapped[str | None] = mapped_column(EncryptedText())
    pending_until: Mapped[int | None] = mapped_column(Integer)
    pending_session: Mapped[str | None] = mapped_column(String(36))
