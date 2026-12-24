"""Tipos base de proveniência por campo (sem imports internos para evitar ciclos)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

FieldOrigin = Literal["fatura", "manual", "cliente_existente", "calculo", "padrao", "importacao", "legado"]
FieldState = Literal["candidato", "confirmado", "estimado", "divergente", "bloqueado"]


class FieldProvenance(BaseModel):
    valor: Any = None
    origem: FieldOrigin = "padrao"
    estado: FieldState = "estimado"
    confianca: float = Field(default=0.0, ge=0.0, le=1.0)
    anexo_id: str | None = None
    evidencia: str | None = None
    versao_extrator: str | None = None
    extraido_em: str | None = None
    confirmado_por: str | None = None
    confirmado_em: str | None = None
    valor_anterior: Any = None


def read_saved_provenance(raw: Any) -> dict[str, FieldProvenance]:
    """Tolera apenas na leitura registros legados inválidos. A entrada HTTP segue estrita."""
    from pydantic import ValidationError

    valid = {}
    for key, data in (raw.items() if isinstance(raw, dict) else ()):
        try:
            valid[key] = FieldProvenance.model_validate(data)
        except ValidationError:
            continue
    return valid
