from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProjectMutationReceipt(Base):
    """Recibo idempotente e sem PII para deduplicação de retries e detecção de campos em conflito."""

    __tablename__ = "project_mutation_receipts"
    __table_args__ = (
        UniqueConstraint("integrador_id", "project_id", "mutation_id", name="uq_project_mutation_receipt"),
        CheckConstraint("base_version >= 1", name="ck_mutation_receipt_base_ver"),
        CheckConstraint("resulting_version >= 1", name="ck_mutation_receipt_res_ver"),
        Index("ix_project_mutation_receipts_project_ver", "integrador_id", "project_id", "resulting_version"),
        Index("ix_project_mutation_receipts_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    usuario_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    mutation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    section: Mapped[str] = mapped_column(String(48), nullable=False)
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    resulting_version: Mapped[int] = mapped_column(Integer, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    changed_fields: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
