from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security_crypto import EncryptedText


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProjectAttachment(Base):
    """Faturas de energia e documentos privados vinculados a um projeto e integrador."""

    __tablename__ = "project_attachments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )

    category: Mapped[str] = mapped_column(String(32), nullable=False, default="invoice")
    original_filename: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False, default="application/octet-stream")
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Storage privado padronizado: tenants/{integrador_id}/projetos/{projeto_id}/{tipo_documento}/{arquivo}
    storage_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="local_private")
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, default="", index=True)
    # Mantido como referência interna ou rota protegida (nunca URL pública aberta para arquivos de cliente)
    file_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project = relationship("Project", back_populates="attachments")
