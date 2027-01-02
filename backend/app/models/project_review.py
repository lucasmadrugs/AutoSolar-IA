from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security_crypto import EncryptedText


class ProjectReviewEvent(Base):
    """Registro interno, separado dos dados exportáveis do projeto."""

    __tablename__ = "project_review_events"
    __table_args__ = (
        CheckConstraint("version > 0"),
        CheckConstraint("(kind = 'comment' AND body IS NOT NULL) OR (kind = 'approval' AND body IS NULL)"),
        Index("ix_review_timeline", "integrador_id", "project_id", "created_at", "id"),
        Index("uq_review_approval", "project_id", "version", unique=True,
              sqlite_where=text("kind = 'approval'"), postgresql_where=text("kind = 'approval'")),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    integrador_id: Mapped[str] = mapped_column(ForeignKey("integradores.id", ondelete="CASCADE"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    usuario_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))
    version: Mapped[int] = mapped_column(Integer)
    body: Mapped[str | None] = mapped_column(EncryptedText())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
