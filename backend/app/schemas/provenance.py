"""Schemas de proveniência por campo, diff de fatura e merge sem sobrescrita silenciosa."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.extraction import ExtractedInvoiceData, UploadedFileRef
from app.schemas.field_provenance import FieldOrigin, FieldProvenance, FieldState

__all__ = [
    "FieldOrigin",
    "FieldState",
    "FieldProvenance",
    "FieldDiffItem",
    "WrongBillAlert",
    "InvoiceMergePreviewResponse",
    "InvoiceMergeDecision",
    "InvoiceMergeApplyRequest",
    "InvoiceMergeApplyResponse",
]


class FieldDiffItem(BaseModel):
    campo: str
    rotulo: str
    valor_atual: Any = None
    origem_atual: FieldOrigin | None = None
    estado_atual: FieldState | None = None
    valor_lido: Any = None
    confianca_lida: float = Field(default=0.0, ge=0.0, le=1.0)
    acao_sugerida: Literal[
        "preencher_candidato",
        "sugerir_baixa_confianca",
        "manter_atual_confirmado",
        "exigir_escolha",
        "ignorar_estimativa",
    ]
    motivo: str
    bloqueante: bool = False


class WrongBillAlert(BaseModel):
    codigo: Literal["UC_DIVERGENTE", "DOCUMENTO_DIVERGENTE", "DISTRIBUIDORA_DIVERGENTE"]
    severidade: Literal["critico"] = "critico"
    campo: str
    valor_atual: str
    valor_lido: str
    mensagem: str


class InvoiceMergePreviewResponse(BaseModel):
    project_id: str
    attachment: UploadedFileRef | None = None
    extracted: ExtractedInvoiceData
    field_provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    diffs: list[FieldDiffItem] = Field(default_factory=list)
    wrong_bill_alerts: list[WrongBillAlert] = Field(default_factory=list)
    auto_fillable_fields: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False


class InvoiceMergeDecision(BaseModel):
    campo: str
    escolha: Literal["usar_lido", "manter_atual", "confirmar_candidato"]


class InvoiceMergeApplyRequest(BaseModel):
    extracted: ExtractedInvoiceData
    field_provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    attachment: UploadedFileRef | None = None
    decisions: list[InvoiceMergeDecision] = Field(default_factory=list)
    confirmar_fatura_divergente: bool = False
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)


class InvoiceMergeApplyResponse(BaseModel):
    project_id: str
    project_versao: int = 1
    updated_fields: list[str] = Field(default_factory=list)
    kept_fields: list[str] = Field(default_factory=list)
    pending_divergences: list[str] = Field(default_factory=list)
    wrong_bill_alerts: list[WrongBillAlert] = Field(default_factory=list)
    field_provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
