from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security_crypto import (
    ANONYMIZED_PLACEHOLDER,
    decrypt_sensitive,
    encrypt_sensitive,
    hash_cpf_cnpj,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Cliente(Base):
    """
    Cadastro de clientes finais de cada integrador com criptografia LGPD (Fernet)
    para campos sensíveis e índice cego HMAC-SHA256 (cpf_cnpj_hash).
    """

    __tablename__ = "clientes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integrador_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integradores.id", ondelete="CASCADE"), nullable=False, index=True
    )

    nome: Mapped[str] = mapped_column(String(200), nullable=False)

    # Campos sensíveis armazenados criptografados com Fernet (LGPD_ENCRYPTION_KEY)
    cpf_cnpj: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cpf_cnpj_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    telefone: Mapped[str] = mapped_column(Text, nullable=False, default="")
    email: Mapped[str] = mapped_column(Text, nullable=False, default="")
    endereco_completo: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Controle de Direito ao Esquecimento (LGPD Art. 18)
    anonimizado_lgpd: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    anonimizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    integrador = relationship("Integrador", back_populates="clientes")
    projects = relationship("Project", back_populates="cliente")

    def set_sensitive_data(
        self,
        *,
        cpf_cnpj: str | None = None,
        telefone: str | None = None,
        email: str | None = None,
        endereco_completo: str | None = None,
    ) -> None:
        if cpf_cnpj is not None:
            self.cpf_cnpj = encrypt_sensitive(cpf_cnpj)
            self.cpf_cnpj_hash = hash_cpf_cnpj(cpf_cnpj)
        if telefone is not None:
            self.telefone = encrypt_sensitive(telefone)
        if email is not None:
            self.email = encrypt_sensitive(email)
        if endereco_completo is not None:
            self.endereco_completo = encrypt_sensitive(endereco_completo)

    @property
    def decrypted_cpf_cnpj(self) -> str:
        return decrypt_sensitive(self.cpf_cnpj)

    @property
    def decrypted_telefone(self) -> str:
        return decrypt_sensitive(self.telefone)

    @property
    def decrypted_email(self) -> str:
        return decrypt_sensitive(self.email)

    @property
    def decrypted_endereco_completo(self) -> str:
        return decrypt_sensitive(self.endereco_completo)

    def anonymize_lgpd(self) -> None:
        self.nome = ANONYMIZED_PLACEHOLDER
        self.cpf_cnpj = ANONYMIZED_PLACEHOLDER
        self.cpf_cnpj_hash = ""
        self.telefone = ANONYMIZED_PLACEHOLDER
        self.email = ANONYMIZED_PLACEHOLDER
        self.endereco_completo = ANONYMIZED_PLACEHOLDER
        self.anonimizado_lgpd = True
        self.anonimizado_em = _utcnow()
