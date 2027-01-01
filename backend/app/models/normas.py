from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Concessionaria(Base):
    """Cadastro persistente das 66 concessionárias e permissionárias brasileiras (escopo global)."""

    __tablename__ = "concessionarias"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    utility_key: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    sigla: Mapped[str] = mapped_column(String(80), nullable=False)
    nome_oficial: Mapped[str] = mapped_column(String(240), nullable=False)
    grupo_economico: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    ufs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    regiao: Mapped[str] = mapped_column(String(16), nullable=False, default="SE")
    tipo_agente: Mapped[str] = mapped_column(String(32), nullable=False, default="Concessionária")
    url_portal_gd: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    url_pagina_normas: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    canal_tecnico: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    ultima_verificacao_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    documentos = relationship(
        "NormaConcessionariaDocumento",
        back_populates="concessionaria",
        cascade="all, delete-orphan",
    )
    regras = relationship(
        "NormaConcessionariaRegra",
        back_populates="concessionaria",
        cascade="all, delete-orphan",
    )


class NormaConcessionariaDocumento(Base):
    """
    Normas técnicas, modelos editáveis, formulários, procurações e portais das concessionárias
    e da Base Regulatória Nacional (concessionaria_id = NULL).
    Multi-Tenant: tenant_id = NULL (global do sistema) ou tenant_id = integrador_id (privado com RLS).
    """

    __tablename__ = "normas_concessionaria_documentos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=True, index=True
    )
    concessionaria_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("concessionarias.id", ondelete="CASCADE"), nullable=True, index=True
    )
    categoria: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    titulo: Mapped[str] = mapped_column(String(240), nullable=False)
    codigo_norma: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    revisao: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    data_publicacao: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    formato: Mapped[str] = mapped_column(String(24), nullable=False, default="PDF")
    url_oficial: Mapped[str | None] = mapped_column(String(700), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(260), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resumo_exigencias: Mapped[str] = mapped_column(Text, nullable=False, default="")
    notas_praticas: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status_verificacao: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default="pendente_upload_manual"
    )
    ultima_verificacao_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observacao_verificacao: Mapped[str] = mapped_column(Text, nullable=False, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    concessionaria = relationship("Concessionaria", back_populates="documentos")


class NormaConcessionariaRegra(Base):
    """
    Checklist estruturado de exigências de projeto por concessionária (regras_projeto).
    Multi-Tenant: tenant_id = NULL (baseline global verificado) ou tenant_id = integrador_id (personalização privada).
    """

    __tablename__ = "normas_concessionaria_regras"
    __table_args__ = (
        UniqueConstraint("concessionaria_id", "tenant_id", name="uq_normas_regras_conc_tenant"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concessionaria_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("concessionarias.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=True, index=True
    )
    regras_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ultima_verificacao_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    concessionaria = relationship("Concessionaria", back_populates="regras")


class UtilityPause(Base):
    __tablename__ = "utility_pauses"
    utility_key: Mapped[str] = mapped_column(String(80), primary_key=True)
