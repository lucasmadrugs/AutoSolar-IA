from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TechnicalProfile(Base):
    """Dados persistentes da empresa integradora e do responsável técnico (isolado por integrador_id)."""

    __tablename__ = "technical_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )

    # Dados da Empresa
    company_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    cnpj: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    address: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Dados do Responsável Técnico
    engineer_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    professional_title: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Engenheiro Eletricista"
    )
    registration_number: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    rnp: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    signature_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Identidade Visual Padrão das Propostas Comerciais (cores, design e tipo simples/detalhada)
    proposal_branding: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    integrador = relationship("Integrador", back_populates="technical_profile")
    projects = relationship("Project", back_populates="technical_profile")
