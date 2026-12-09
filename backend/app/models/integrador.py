from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Integrador(Base):
    """Organização / Empresa integradora assinante da plataforma AutoSolar IA (Tenant raiz)."""

    __tablename__ = "integradores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    nome_empresa: Mapped[str] = mapped_column(String(200), nullable=False)
    cnpj: Mapped[str] = mapped_column(String(24), nullable=False, default="")
    plano: Mapped[str] = mapped_column(String(32), nullable=False, default="free_dev")
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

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
    nome: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="admin")
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    supabase_user_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    integrador = relationship("Integrador", back_populates="usuarios")
