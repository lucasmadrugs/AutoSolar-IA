from __future__ import annotations

from pathlib import Path
from typing import Literal, Any

from pydantic import BaseModel, Field, model_validator

from app.core.file_security import MIME_BY_SUFFIX, safe_upload_name, upload_error
from app.schemas.field_provenance import FieldProvenance
from app.schemas.sizing import ConnectionType, MonthlyConsumptionItem, QuickSizingResponse
from app.services.invoice_parser import StructuredAddress


class UploadedFileRef(BaseModel):
    preview_token: str | None = None
    category: Literal["invoice", "complementary"] = "invoice"
    original_filename: str
    stored_filename: str
    content_type: str
    file_size: int
    file_url: str
    storage_provider: str = "local_private"
    storage_key: str = ""

    @model_validator(mode="after")
    def validate_reference(self) -> "UploadedFileRef":
        # O cliente devolve estes campos ao anexar o rascunho ao projeto.
        self.original_filename = safe_upload_name(self.original_filename)
        self.stored_filename = safe_upload_name(self.stored_filename)
        suffix = Path(self.stored_filename).suffix.lower()
        if (Path(self.original_filename).suffix.lower() != suffix
                or self.content_type not in MIME_BY_SUFFIX.get(suffix, ())):
            raise upload_error("reference_mismatch", "O nome ou o tipo do anexo diverge do arquivo enviado.")
        return self


class InvoiceField(BaseModel):
    alternative: Any = None
    state: Literal["lido", "revisar", "nao_localizado", "estimado"]
    confidence: float | None = None
    engine: str
    reason: str = ""


class ExtractedInvoiceData(BaseModel):
    fields: dict[str, InvoiceField] = Field(default_factory=dict)
    codes: list[str] = Field(default_factory=list)
    peak_kib: int = Field(default=0, exclude=True)
    current_consumption_kwh: float | None = None
    due_date: str = ""
    client_name: str = ""
    client_document: str = ""
    uc_number: str = ""
    uc_valid: bool | None = None
    uc_validation_error: str | None = None
    consumer_class: str = ""
    subgroup: str = ""
    nominal_voltage: str = ""
    reference_month: str = ""
    installation_address: str = ""
    mailing_address: str = ""
    installation_address_structured: StructuredAddress | None = None
    mailing_address_structured: StructuredAddress | None = None
    utility_company: str = ""
    connection_type: ConnectionType | None = None
    connection_type_is_default: bool = False
    tariff_brl_kwh: float = 0.92
    tariff_type: Literal["lida", "calculada", "padrao"] = "padrao"
    consumption_history: list[MonthlyConsumptionItem] = Field(default_factory=list)
    average_consumption_kwh: float = 0.0
    manual_reading_required: bool = False
    extractor_version: str = "invoice_parser_v2"


class InvoiceExtractionResponse(BaseModel):
    extraction_status: Literal["success", "partial", "fallback"]
    extraction_method: Literal["pdf_text", "ocr_hybrid", "ocr_tesseract", "ai_vision", "manual_fallback"]
    confidence_score: int = Field(..., ge=0, le=100)
    warnings: list[str] = Field(default_factory=list)
    raw_text_preview: str | None = None
    attachment: UploadedFileRef
    extracted: ExtractedInvoiceData
    field_provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    quick_sizing: QuickSizingResponse | None
