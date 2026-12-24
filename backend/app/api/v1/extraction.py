from __future__ import annotations

from typing import Literal

from fastapi import Header
from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.audit_service import record_audit_log
from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.schemas.extraction import InvoiceExtractionResponse, UploadedFileRef
from app.schemas.sizing import QuickSizingRequest
from app.services.invoice_extractor import extract_invoice_data, generate_sample_invoice_pdf
from app.services.financial_engine import quick_site_preview
from app.services.storage_service import save_uploaded_file

router = APIRouter(prefix="/extraction", tags=["Extração Inteligente de Faturas"])


@router.post("/invoice", response_model=InvoiceExtractionResponse)
async def extract_invoice_endpoint(
    file: UploadFile = File(...),
    module_power_wp: int = Form(default=555),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
    x_declaracao: Literal["dados-cliente-v1+leitura-automatica-v1"] = Header(...),
) -> InvoiceExtractionResponse:
    """
    Recebe uma fatura de energia (PDF, JPG ou PNG), armazena no bucket privado do integrador
    (tenants/{integrador_id}/projetos/rascunho/invoice/...), realiza extração local por OCR/PDF
    e retorna os dados estruturados + dimensionamento rápido imediato.
    """
    import time
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
        acao="CLIENT_DATA_DECLARATION", entidade="rascunho",
        detalhes={"declaracao": x_declaracao},
    )
    started = time.monotonic()
    saved = await save_uploaded_file(
        file,
        db=db,
        category="invoice",
        integrador_id=ctx.integrador_id,
        projeto_id="rascunho",
    )
    raw_bytes = saved["raw_bytes"]
    assert isinstance(raw_bytes, bytes)

    # O rascunho já consta no inventário. Libere a trava de storage antes do OCR.
    db.commit()
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="ocr"
    )
    extracted, status, method, confidence, warnings, preview = await extract_invoice_data(
        tenant=ctx.integrador_id,
        raw_bytes=raw_bytes,
        local_only=True,  # O piloto não delega a ativação de serviços pagos ao cliente.
        filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
    )
    record_usage_event(
        db,
        attempt_id=attempt_id,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="ocr",
        bytes_processed=int(saved["file_size"] or 0),
        duration_ms=int((time.monotonic() - started) * 1000),
    )

    sizing = quick_site_preview(
        QuickSizingRequest(
            installation_address=extracted.installation_address,
            utility_company=extracted.utility_company or "UNIVERSAL_ABNT",
            connection_type=extracted.connection_type or "Bifásico",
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
        storage_provider=str(saved["storage_provider"]),
        storage_key=str(saved["storage_key"]),
    )

    from app.services.invoice_merge import build_extraction_provenance

    field_provenance = build_extraction_provenance(
        extracted,
        method=method,
        attachment_id=attachment_ref.storage_key or None,
    )

    from app.services.invoice_merge import sign_preview
    sign_preview(ctx.integrador_id, None, attachment_ref, field_provenance, method)
    return InvoiceExtractionResponse(
        extraction_status=status,  # type: ignore[arg-type]
        extraction_method=method,  # type: ignore[arg-type]
        confidence_score=confidence,
        warnings=warnings,
        raw_text_preview=preview,
        attachment=attachment_ref,
        extracted=extracted,
        field_provenance=field_provenance,
        quick_sizing=sizing,
    )


@router.post("/attachment", response_model=UploadedFileRef)
async def upload_complementary_attachment(
    file: UploadFile = File(...),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
    x_declaracao: Literal["dados-cliente-v1"] = Header(...),
) -> UploadedFileRef:
    """Faz upload privado de documentos complementares sob o prefixo do integrador autenticado."""
    from app.services.quota_service import record_usage_event

    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
        acao="CLIENT_DATA_DECLARATION", entidade="rascunho",
        detalhes={"declaracao": x_declaracao},
    )
    saved = await save_uploaded_file(
        file,
        db=db,
        category="complementary",
        integrador_id=ctx.integrador_id,
        projeto_id="rascunho",
    )
    record_usage_event(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        operation="upload",
        bytes_processed=int(saved["file_size"] or 0),
    )
    return UploadedFileRef(
        category="complementary",
        original_filename=str(saved["original_filename"]),
        stored_filename=str(saved["stored_filename"]),
        content_type=str(saved["content_type"]),
        file_size=int(saved["file_size"] or 0),
        file_url=str(saved["file_url"]),
        storage_provider=str(saved["storage_provider"]),
        storage_key=str(saved["storage_key"]),
    )


@router.get("/sample-invoice")
def download_sample_invoice(
    profile: Literal["cpfl_residencial", "cemig_comercial", "energisa_ess_bifasico"] = "cpfl_residencial",
) -> Response:
    """Gera e devolve um PDF real de fatura brasileira para demonstração do upload e extração."""
    pdf_bytes, filename = generate_sample_invoice_pdf(profile=profile)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/reference/ceps.zip", include_in_schema=False)
def public_postcode_index():
    """Base derivada ODbL separada de qualquer dado de projeto."""
    from fastapi.responses import FileResponse
    from app.services.geo_index import POSTCODES
    return FileResponse(POSTCODES, media_type="application/zip", filename="ceps.zip")
