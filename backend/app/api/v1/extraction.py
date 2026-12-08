from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, File, Form, Response, UploadFile

from app.schemas.extraction import InvoiceExtractionResponse, UploadedFileRef
from app.schemas.sizing import QuickSizingRequest
from app.services.invoice_extractor import extract_invoice_data, generate_sample_invoice_pdf
from app.services.solar_engine import calculate_quick_sizing
from app.services.storage_service import save_uploaded_file

router = APIRouter(prefix="/extraction", tags=["Extração Inteligente de Faturas"])


@router.post("/invoice", response_model=InvoiceExtractionResponse)
async def extract_invoice_endpoint(
    file: UploadFile = File(...),
    module_power_wp: int = Form(default=555),
) -> InvoiceExtractionResponse:
    """
    Recebe uma fatura de energia (PDF, JPG ou PNG), realiza extração OCR/PDF/IA
    e retorna os dados estruturados + dimensionamento rápido imediato.
    """
    saved = await save_uploaded_file(file, category="invoice")
    raw_bytes = saved["raw_bytes"]
    assert isinstance(raw_bytes, bytes)

    extracted, status, method, confidence, warnings, preview = await extract_invoice_data(
        raw_bytes=raw_bytes,
        filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
    )

    sizing = calculate_quick_sizing(
        QuickSizingRequest(
            utility_company=extracted.utility_company,
            connection_type=extracted.connection_type,
            tariff_brl_kwh=extracted.tariff_brl_kwh,
            consumption_history=extracted.consumption_history,
            average_consumption_kwh=extracted.average_consumption_kwh,
            module_power_wp=module_power_wp,
        )
    )

    attachment_ref = UploadedFileRef(
        category="invoice",
        original_filename=str(saved["original_filename"]),
        stored_filename=str(saved["stored_filename"]),
        content_type=str(saved["content_type"]),
        file_size=int(saved["file_size"] or 0),
        file_url=str(saved["file_url"]),
    )

    return InvoiceExtractionResponse(
        extraction_status=status,  # type: ignore[arg-type]
        extraction_method=method,  # type: ignore[arg-type]
        confidence_score=confidence,
        warnings=warnings,
        raw_text_preview=preview,
        attachment=attachment_ref,
        extracted=extracted,
        quick_sizing=sizing,
    )


@router.post("/attachment", response_model=UploadedFileRef)
async def upload_complementary_attachment(
    file: UploadFile = File(...),
) -> UploadedFileRef:
    """Faz upload de documentos complementares (CNH/RG, procuração, foto do telhado/padrão)."""
    saved = await save_uploaded_file(file, category="complementary")
    return UploadedFileRef(
        category="complementary",
        original_filename=str(saved["original_filename"]),
        stored_filename=str(saved["stored_filename"]),
        content_type=str(saved["content_type"]),
        file_size=int(saved["file_size"] or 0),
        file_url=str(saved["file_url"]),
    )


@router.get("/sample-invoice")
def download_sample_invoice(
    profile: Literal["cpfl_residencial", "cemig_comercial"] = "cpfl_residencial",
) -> Response:
    """Gera e devolve um PDF real de fatura brasileira para demonstração do upload e extração."""
    pdf_bytes, filename = generate_sample_invoice_pdf(profile=profile)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
