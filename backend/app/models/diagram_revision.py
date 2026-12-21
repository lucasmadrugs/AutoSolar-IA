"""Revisões imutáveis. O carimbo pode conter dados pessoais."""
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, mapped_column, object_session

from app.core.database import Base
from app.core.security_crypto import EncryptedJSON


class DiagramRevision(Base):
    __tablename__ = "projeto_diagrama_overrides"

    __table_args__ = (
        UniqueConstraint("tenant_id", "projeto_id", "variante", "revisao", name="uq_diagrama_revisao"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("integradores.id", ondelete="CASCADE"))
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    variante: Mapped[str] = mapped_column(String(360))
    revisao: Mapped[int] = mapped_column()
    schema_version: Mapped[int] = mapped_column(default=1)
    overrides: Mapped[dict] = mapped_column(EncryptedJSON())
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    @classmethod
    def latest(cls, project, variant: str):
        # Os modelos da biblioteca são projetos transitórios, sem sessão.
        session = object_session(project)
        if session is None or project.anonimizado_lgpd:
            return None
        return session.scalar(
            select(cls).where(
                cls.tenant_id == project.integrador_id, cls.projeto_id == project.id,
                cls.variante == variant, cls.schema_version == 1,
            ).order_by(cls.revisao.desc()).limit(1)
        )
