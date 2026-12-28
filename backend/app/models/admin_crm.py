from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security_crypto import EncryptedJSON, EncryptedText


def _now():
    return datetime.now(timezone.utc)


class CrmCard(Base):
    __tablename__ = "admin_crm_cards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    version: Mapped[int] = mapped_column(Integer, default=1)
    name: Mapped[str] = mapped_column(EncryptedText())
    city: Mapped[str] = mapped_column(EncryptedText())
    data: Mapped[dict] = mapped_column(EncryptedJSON())
    stage: Mapped[str] = mapped_column(String(32), default="prospectada")
    reason: Mapped[str | None] = mapped_column(String(32))
    owner_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id"))
    company_id: Mapped[str | None] = mapped_column(ForeignKey("integradores.id"))
    due_on: Mapped[date | None] = mapped_column(Date)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    __mapper_args__ = {"version_id_col": version}


class CrmEvent(Base):
    __tablename__ = "admin_crm_events"
    __table_args__ = (UniqueConstraint("card_id", "version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    card_id: Mapped[str] = mapped_column(ForeignKey("admin_crm_cards.id"))
    version: Mapped[int] = mapped_column(Integer)
    author_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    action: Mapped[str] = mapped_column(String(24))
    data: Mapped[dict] = mapped_column(EncryptedJSON())
    grant_cnpj: Mapped[str | None] = mapped_column(String(64), index=True)
