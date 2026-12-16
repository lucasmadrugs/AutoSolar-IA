from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EquipmentDocument(Base):
    """
    Biblioteca de Equipamentos, Datasheets Oficiais e Registros INMETRO (Portaria 140/2022).
    - integrador_id IS NULL: catálogo global sincronizado com grandes fornecedores do Brasil.
    - integrador_id preenchido: equipamentos customizados exclusivos daquele integrador.
    """

    __tablename__ = "equipment_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # "module" | "inverter"
    brand: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    power_label: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    inmetro_registry: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    datasheet_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    datasheet_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    inmetro_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    inmetro_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Metadados técnicos reais do datasheet e sincronização de fornecedores Brasil
    specs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    suppliers_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_popular: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    popularity_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=999)
    datasheet_source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="reference")
    official_source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
