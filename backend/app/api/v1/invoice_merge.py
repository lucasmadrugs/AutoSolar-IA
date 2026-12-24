"""Endpoints de prévia e aplicação de merge de fatura sem sobrescrita silenciosa."""
from __future__ import annotations

from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, UploadFile
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.attachment import ProjectAttachment
from app.schemas.extraction import UploadedFileRef
from app.schemas.provenance import (
    InvoiceMergeApplyRequest,
    InvoiceMergeApplyResponse,
    InvoiceMergePreviewResponse,
)
from app.services.audit_service import record_audit_log
from app.services.invoice_extractor import extract_invoice_data
from app.services.invoice_merge import (
    apply_invoice_merge,
    build_extraction_provenance,
    compute_invoice_merge_preview,
)
from app.services.storage_service import (
    extract_storage_key_from_ref,
    promote_draft_storage_key,
    save_uploaded_file,
)

router = APIRouter(prefix="/projects", tags=["Merge e Proveniência de Fatura"])


@router.post("/{project_id}/invoice/preview-merge", response_model=InvoiceMergePreviewResponse)
async def preview_invoice_merge_endpoint(
    project_id: str,
    file: UploadFile = File(...),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
    x_declaracao: Literal["dados-cliente-v1+leitura-automatica-v1"] = Header(...),
) -> InvoiceMergePreviewResponse:
    """Extrai fatura como candidata e retorna diff campo a campo sem alterar o projeto."""
    project = get_owned_project_or_403(db, project_id, ctx)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="INVOICE_MERGE_PREVIEW",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"declaracao": x_declaracao},
    )

    import time
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    started = time.monotonic()
    saved = await save_uploaded_file(
        file,
        db=db,
        category="invoice",
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    raw_bytes = saved["raw_bytes"]
    assert isinstance(raw_bytes, bytes)

    db.commit()
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="ocr"
    )
    extracted, _status, method, _confidence, _warnings, _preview = await extract_invoice_data(
        tenant=ctx.integrador_id,
        raw_bytes=raw_bytes,
        filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
        local_only=True,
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
    field_provenance = build_extraction_provenance(
        extracted,
        method=method,
        attachment_id=attachment_ref.storage_key or None,
    )
    from app.services.invoice_merge import sign_preview
    sign_preview(ctx.integrador_id, project.id, attachment_ref, field_provenance, method, extracted)
    return compute_invoice_merge_preview(
        project,
        extracted,
        field_provenance=field_provenance,
        method=method,
        attachment=attachment_ref,
    )


@router.post("/{project_id}/invoice/apply-merge", response_model=InvoiceMergeApplyResponse)
def apply_invoice_merge_endpoint(
    project_id: str,
    payload: InvoiceMergeApplyRequest,
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
) -> InvoiceMergeApplyResponse:
    """Aplica decisões explícitas de merge protegendo campos confirmados e isolando tenant."""
    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    result = apply_invoice_merge(project, payload, user_id=ctx.usuario_id)

    if payload.attachment and payload.attachment.storage_key:
        att = payload.attachment
        existing_keys = {a.storage_key for a in project.attachments}
        raw_key = att.storage_key or extract_storage_key_from_ref(att.file_url) or ""
        if raw_key and raw_key not in existing_keys:
            final_key = promote_draft_storage_key(
                db=db,
                current_key=raw_key,
                integrador_id=ctx.integrador_id,
                projeto_id=project.id,
                tipo_documento="invoice",
                stored_filename=att.stored_filename,
                content_type=att.content_type,
            )
            if final_key not in existing_keys:
                project.attachments.append(
                    ProjectAttachment(
                        integrador_id=ctx.integrador_id,
                        category="invoice",
                        original_filename=att.original_filename,
                        stored_filename=att.stored_filename,
                        content_type=att.content_type,
                        file_size=att.file_size,
                        storage_provider=att.storage_provider or "local_private",
                        storage_key=final_key,
                        file_url=f"/api/v1/storage/asset?key={quote(final_key, safe='')}",
                    )
                )

    from app.services.engineering_engine import sync_project_engineering_result
    sync_project_engineering_result(project, db=db)
    db.commit()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="INVOICE_MERGE_APPLIED",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "updated_count": len(result.updated_fields),
            "kept_count": len(result.kept_fields),
            "wrong_bill_alert_count": len(result.wrong_bill_alerts),
        },
    )
    return result


@router.post("/{project_id}/beneficiaries/from-invoice")
async def extract_beneficiary_from_invoice_endpoint(
    project_id: str,
    file: UploadFile = File(...),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
    x_declaracao: Literal["dados-cliente-v1+leitura-automatica-v1"] = Header(...),
) -> dict[str, object]:
    """Extrai dados candidatos de UC beneficiária a partir da fatura (percentual fica para o usuário)."""
    import time
    from app.services.quota_service import enforce_operation_quota, record_usage_event

    project = get_owned_project_or_403(db, project_id, ctx)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="BENEFICIARY_FROM_INVOICE",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"declaracao": x_declaracao},
    )
    started = time.monotonic()
    saved = await save_uploaded_file(
        file,
        db=db,
        category="complementary",
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    raw_bytes = saved["raw_bytes"]
    assert isinstance(raw_bytes, bytes)
    db.commit()
    attempt_id = enforce_operation_quota(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="ocr"
    )
    extracted, _status, method, _confidence, warnings, _preview = await extract_invoice_data(
        tenant=ctx.integrador_id,
        raw_bytes=raw_bytes,
        filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
        local_only=True,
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
    return {
        "uc_number": extracted.uc_number,
        "holder_name": extracted.client_name,
        "document": extracted.client_document,
        "address": extracted.installation_address,
        "percentage": None,
        "extraction_method": method,
        "manual_reading_required": extracted.manual_reading_required,
        "warnings": warnings,
    }
