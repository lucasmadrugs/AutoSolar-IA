from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, case, false, func
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.core.database import Base
from app.core.security_crypto import EncryptedText


class ProjetoAcompanhamento(Base):
    __tablename__ = "projeto_acompanhamento"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), index=True
    )
    projeto_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True
    )
    data_contato: Mapped[date | None] = mapped_column(Date)
    aceite: Mapped[bool] = mapped_column(Boolean, server_default=false())
    data_aceite: Mapped[date | None] = mapped_column(Date)
    contrato: Mapped[bool] = mapped_column(Boolean, server_default=false())
    data_contrato: Mapped[date | None] = mapped_column(Date)
    pagamento: Mapped[bool] = mapped_column(Boolean, server_default=false())
    data_pagamento: Mapped[date | None] = mapped_column(Date)
    data_instalacao: Mapped[date | None] = mapped_column(Date)
    instalado: Mapped[bool] = mapped_column(Boolean, server_default=false())
    concluido: Mapped[bool] = mapped_column(Boolean, server_default=false())
    data_concluido: Mapped[date | None] = mapped_column(Date)
    observacoes: Mapped[str | None] = mapped_column(EncryptedText())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Uma única expressão para a leitura, a listagem (inclusive sem CRM) e o filtro.
    etapa_atual = column_property(
        case(
            (concluido, "Concluído"),
            (instalado, "Instalado"),
            (data_instalacao.is_not(None), "Instalação Agendada"),
            (pagamento, "Pagamento"),
            (contrato, "Contrato"),
            (aceite, "Aceite"),
            (data_contato.is_not(None), "Contato"),
            else_="Dimensionado",
        )
    )
