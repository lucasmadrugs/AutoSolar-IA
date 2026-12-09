from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.sizing import ConnectionType, MonthlyConsumptionItem, QuickSizingResponse, UtilityCompany


class UploadedFileRef(BaseModel):
    category: Literal["invoice", "complementary"] = "invoice"
    original_filename: str
    stored_filename: str
    content_type: str
    file_size: int
    file_url: str
    storage_provider: str = "local_private"
    storage_key: str = ""


class ExtractedInvoiceData(BaseModel):
    client_name: str = ""
    client_document: str = ""
    installation_address: str = ""
    utility_company: UtilityCompany = "CPFL"
    connection_type: ConnectionType = "Bifásico"
    tariff_brl_kwh: float = 0.92
    consumption_history: list[MonthlyConsumptionItem] = Field(default_factory=list)
    average_consumption_kwh: float = 0.0


class InvoiceExtractionResponse(BaseModel):
    extraction_status: Literal["success", "partial", "fallback"]
    extraction_method: Literal["pdf_text", "ocr_tesseract", "ai_vision", "manual_fallback"]
    confidence_score: int = Field(..., ge=0, le=100)
    warnings: list[str] = Field(default_factory=list)
    raw_text_preview: str | None = None
    attachment: UploadedFileRef
    extracted: ExtractedInvoiceData
    quick_sizing: QuickSizingResponse
