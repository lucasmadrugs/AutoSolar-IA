from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security_crypto import EncryptedText


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _deny_ledger_mutation(mapper, connection, target) -> None:
    raise ValueError(f"Tabela append-only: {mapper.local_table.name} não aceita UPDATE nem DELETE.")


class EntitlementLedgerEvent(Base):
    """Livro append-only de direitos, designações, consumos, concessões, correções e suspensões por CNPJ."""

    __tablename__ = "entitlement_ledger_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    cnpj_hash: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    integrador_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    reference_event_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("entitlement_ledger_events.id"), nullable=True, index=True
    )
    actor_usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scope: Mapped[str | None] = mapped_column(String(24), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(EncryptedText(), nullable=False, default="")
    public_reason: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True, default=None)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('consume_free_project','designate_free_project',"
            "'grant_extra_free_project','grant_access_window','grant_dxf_access','paid_project_right',"
            "'revoke_grant','suspend_company',"
            "'reactivate_company','suspend_user','reactivate_user','correct_company_cnpj',"
            "'correct_identity_snapshot','correction_note')",
            name="ck_entitlement_ledger_event_type",
        ),
        CheckConstraint(
            "scope IS NULL OR scope IN ('login','extraction')",
            name="ck_entitlement_ledger_scope",
        ),
        Index("ix_entitlement_ledger_cnpj_created", "cnpj_hash", "created_at"),
    )


class ProjectIdentitySnapshot(Base):
    """Foto imutável (append-only, versionada por supersedes_snapshot_id) da identidade do cliente final."""

    __tablename__ = "project_identity_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    integrador_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    cnpj_hash: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    uc_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    holder_doc_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    holder_name_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    utility_company_norm: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    address_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    coords_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    entitlement_event_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("entitlement_ledger_events.id"), nullable=True
    )
    supersedes_snapshot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("project_identity_snapshots.id"), nullable=True
    )
    captured_by_usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        Index("ix_project_identity_snapshots_project_captured", "project_id", "captured_at", "id"),
    )


class ExtractionLedgerEvent(Base):
    """Livro append-only de cada extração técnica de valor entregue (sem conteúdo nem PII)."""

    __tablename__ = "extraction_ledger_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    integrador_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    cnpj_hash: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    extraction_type: Mapped[str] = mapped_column(String(48), nullable=False)
    artifact_key: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    entitlement_source: Mapped[str] = mapped_column(String(32), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uc_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    holder_doc_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    holder_name_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    utility_company_norm: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    address_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    coords_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    drift_fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint(
            "extraction_type IN ('cad_pdf','cad_dxf','cad_svg','library_dxf','homologation_document','dossier_zip',"
            "'dossier_unified_pdf','module_conference_pdf')",
            name="ck_extraction_ledger_type",
        ),
        CheckConstraint(
            "entitlement_source IN ('free_project','extra_free_project','access_window','dxf_grant','paid_project')",
            name="ck_extraction_ledger_source",
        ),
        CheckConstraint("file_size_bytes >= 0", name="ck_extraction_ledger_size"),
    )


class EntitlementConsumptionSignal(Base):
    """Sinais HMAC (RT, telefone, e-mail) registrados no consumo para alerta humano no CRM."""

    __tablename__ = "entitlement_consumption_signals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    entitlement_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entitlement_ledger_events.id"), nullable=False
    )
    cnpj_hash: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    integrador_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    signal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    signal_hash: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "signal_type IN ('rt_registration','responsible_phone','responsible_email')",
            name="ck_entitlement_signal_type",
        ),
        UniqueConstraint("entitlement_event_id", "signal_type", "signal_hash", name="uq_entitlement_signal_event"),
        Index("ix_entitlement_signals_type_hash", "signal_type", "signal_hash"),
    )


for _model_cls in (
    EntitlementLedgerEvent,
    ProjectIdentitySnapshot,
    ExtractionLedgerEvent,
    EntitlementConsumptionSignal,
):
    event.listen(_model_cls, "before_update", _deny_ledger_mutation)
    event.listen(_model_cls, "before_delete", _deny_ledger_mutation)
