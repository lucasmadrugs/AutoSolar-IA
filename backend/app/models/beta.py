"""Dados exclusivos da plataforma, fora da sessão RLS de integradoras."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DDL, DateTime, ForeignKey, String, event
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security_crypto import EncryptedText


def utcnow():
    return datetime.now(timezone.utc)


class BetaInvite(Base):
    __tablename__ = "beta_invites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str] = mapped_column(EncryptedText())
    email_hash: Mapped[str] = mapped_column(String(64))
    cnpj_hash: Mapped[str | None] = mapped_column(String(64))
    created_by: Mapped[str] = mapped_column(ForeignKey("usuarios.id"))
    card_id: Mapped[str | None] = mapped_column(ForeignKey("admin_crm_cards.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[str | None] = mapped_column(ForeignKey("usuarios.id"))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    company_id: Mapped[str | None] = mapped_column(ForeignKey("integradores.id"), unique=True)


class BetaInterest(Base):
    __tablename__ = "beta_interest"

    email_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    card_id: Mapped[str] = mapped_column(ForeignKey("admin_crm_cards.id"))
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    purpose: Mapped[str] = mapped_column(String(96))


for model in (BetaInvite, BetaInterest):
    event.listen(
        model.__table__,
        "after_create",
        DDL(f"ALTER TABLE {model.__tablename__} ENABLE ROW LEVEL SECURITY").execute_if(dialect="postgresql"),
    )
