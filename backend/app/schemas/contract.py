"""Condições negociadas na proposta. A exportação não aceita substituições de dados."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

ContractKind = Literal["contract", "mandate", "delivery", "amendment"]


class ContractExport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_versao: int = Field(ge=1)
    remove_warning: StrictBool = False


class ContractTerms(BaseModel):
    """Rascunho parcial, persistido no JSON cifrado da proposta."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["cash", "direct", "bank", "services"] | None = None
    representative: str = Field("", max_length=100)
    authority: str = Field("", max_length=120)
    client_representative: str = Field("", max_length=100)
    client_authority: str = Field("", max_length=120)
    payment_method: str = Field("", max_length=120)
    first_due: str = Field("", max_length=10)
    installments: int | None = Field(None, ge=2, le=120)
    bank: str = Field("", max_length=100)
    service_price_brl: float | None = Field(None, gt=0, le=50_000_000, multiple_of=0.01)
    suppliers: str = Field("", max_length=180)
    venue: str = Field("", max_length=100)
    witness_one: str = Field("", max_length=120)
    witness_two: str = Field("", max_length=120)
    battery_warranty_months: int | None = Field(None, ge=1, le=600)
    battery_limits: str = Field("", max_length=160)
    priority_loads: str = Field("", max_length=160)
    excluded_loads: str = Field("", max_length=160)
    battery_location: str = Field("", max_length=140)
    mandate_days: int | None = Field(None, ge=1, le=365)
    original_revision: int | None = Field(None, ge=1)
    change: str = Field("", max_length=480)
    new_price_brl: float | None = Field(None, gt=0, le=50_000_000, multiple_of=0.01)
    new_days: int | None = Field(None, ge=1, le=730)
