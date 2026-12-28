import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import ClassVar

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CatalogItem(Base):
    __tablename__ = "bom_catalogo_itens"
    __table_args__ = (UniqueConstraint("tenant_id", "chave", name="uq_bom_preco"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("integradores.id", ondelete="CASCADE"), index=True)
    chave: Mapped[str] = mapped_column(String(180))
    categoria: Mapped[str] = mapped_column(String(80))
    subcategoria: Mapped[str] = mapped_column(String(100))
    fabricante: Mapped[str] = mapped_column(String(120))
    modelo: Mapped[str] = mapped_column(String(260))
    codigo_sku: Mapped[str | None] = mapped_column(String(120))
    unidade: Mapped[str] = mapped_column(String(12))
    especificacoes_json: Mapped[dict] = mapped_column(JSON)
    preco_unitario: Mapped[Decimal | None] = mapped_column(Numeric(16, 4))
    ativo: Mapped[bool] = mapped_column(default=True, server_default="true")
    favorito: Mapped[bool] = mapped_column(default=False, server_default="false")
    observacao: Mapped[str | None] = mapped_column(String(400))
    fornecedor: Mapped[str | None] = mapped_column(String(120))
    datasheet_url: Mapped[str | None] = mapped_column(String(500))
    certificacao_ref: Mapped[str | None] = mapped_column(String(180))


class BomPreset(Base):
    __tablename__ = "bom_presets"
    __table_args__ = (UniqueConstraint("tenant_id", "nome", name="uq_bom_preset"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("integradores.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(100))
    config: Mapped[dict] = mapped_column(JSON)


class BomKit(Base):
    __tablename__ = "bom_kits"
    __table_args__ = (UniqueConstraint("tenant_id", "nome_normalizado", name="uq_bom_kit"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("integradores.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(100))
    nome_normalizado: Mapped[str] = mapped_column(String(300))
    descricao: Mapped[str] = mapped_column(String(400), default="")
    favorito: Mapped[bool] = mapped_column(default=False)
    config: Mapped[dict] = mapped_column(JSON, deferred=True)
    resumo: Mapped[dict] = mapped_column(JSON)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )
    versao: Mapped[int] = mapped_column(nullable=False)
    __mapper_args__: ClassVar[dict] = {"version_id_col": versao}
