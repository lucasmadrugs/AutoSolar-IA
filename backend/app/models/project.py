from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, ClassVar

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security_crypto import EncryptedJSON, EncryptedText


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    """Projeto fotovoltaico isolado por integrador_id com proteção LGPD nos dados do cliente."""

    __tablename__ = "projects"
    __table_args__ = (CheckConstraint("versao >= 1", name="ck_projects_versao_pos"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cliente_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("clientes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    technical_profile_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("technical_profiles.id", ondelete="SET NULL"), nullable=True
    )

    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="dimensionado", index=True)
    anonimizado_lgpd: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    # Concorrência otimista e recuperação de rascunho (migration 010)
    versao: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    last_saved_section: Mapped[str | None] = mapped_column(String(48), nullable=True)
    last_saved_fields: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    draft_etapa: Mapped[str | None] = mapped_column(String(48), nullable=True)
    draft_subetapa: Mapped[str | None] = mapped_column(String(80), nullable=True)

    __mapper_args__: ClassVar[dict[str, Any]] = {"version_id_col": versao}

    # Dados do Cliente e da Unidade Consumidora (CPF/CNPJ e Endereço criptografados em repouso via Fernet)
    client_name: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    client_document: Mapped[str] = mapped_column(EncryptedText(empty_if_none=True), nullable=False, default="")
    installation_address: Mapped[str] = mapped_column(EncryptedText(empty_if_none=True), nullable=False, default="")
    utility_company: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    connection_type: Mapped[str] = mapped_column(String(30), nullable=False)
    uc_number: Mapped[str] = mapped_column(EncryptedText(empty_if_none=True), nullable=False, default="")
    consumer_class: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    subgroup: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    grid_voltage: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    tariff_brl_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=0.92)

    # Histórico de Consumo (12 meses)
    consumption_history: Mapped[list[dict[str, Any]]] = mapped_column(EncryptedJSON(), nullable=False, default=list)
    average_consumption_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Parâmetros e Resultados do Dimensionamento Rápido
    module_power_wp: Mapped[int] = mapped_column(Integer, nullable=False, default=555)
    system_power_kwp: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    module_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inverter_model: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    inverter_power_kw: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    breaker_rating_a: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ac_cable_section_mm2: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    dc_cable_section_mm2: Mapped[float] = mapped_column(Float, nullable=False, default=6.0)

    # Indicadores Energéticos e Financeiros
    estimated_monthly_generation_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_monthly_savings_brl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_annual_savings_brl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sizing_details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    canonical_data: Mapped[dict[str, Any]] = mapped_column(EncryptedJSON(), nullable=False, default=dict)
    engineering_result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    proposal_config: Mapped[dict[str, Any]] = mapped_column(EncryptedJSON(), nullable=False, default=dict)
    art_config: Mapped[dict[str, Any]] = mapped_column(EncryptedJSON(), nullable=False, default=dict)
    homologation_config: Mapped[dict[str, Any]] = mapped_column(EncryptedJSON(), nullable=False, default=dict)

    notes: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    integrador = relationship("Integrador", back_populates="projects")
    cliente = relationship("Cliente", back_populates="projects")
    technical_profile = relationship("TechnicalProfile", back_populates="projects")
    updated_by_user = relationship("Usuario", foreign_keys=[updated_by])
    proposta = relationship("Proposta", back_populates="project", uselist=False, cascade="all, delete-orphan")
    acompanhamento = relationship(
        "ProjetoAcompanhamento",
        primaryjoin=(
            "and_(Project.id == ProjetoAcompanhamento.projeto_id, "
            "Project.integrador_id == ProjetoAcompanhamento.tenant_id)"
        ),
        uselist=False,
        cascade="all, delete-orphan",
    )
    diagram_revisions = relationship("DiagramRevision", cascade="all, delete-orphan")
    mutation_receipts = relationship("ProjectMutationReceipt", cascade="all, delete-orphan")
    attachments = relationship(
        "ProjectAttachment",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectAttachment.created_at",
    )
