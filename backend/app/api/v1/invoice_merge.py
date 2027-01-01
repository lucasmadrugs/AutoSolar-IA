"""Endpoints de prévia e aplicação de merge de fatura sem sobrescrita silenciosa."""
from __future__ import annotations

from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.services.utility_availability import require_available
from app.models.attachment import ProjectAttachment
from app.schemas.extraction import UploadedFileRef
from app.schemas.provenance import (
    InvoiceMergeApplyRequest,
    InvoiceMergeApplyResponse,
    InvoiceMergePreviewResponse,
)
from app.services.audit_service import record_audit_log
from app.services.invoice_extractor import extract_saved_invoice
from app.services.draft_promotion import (
    clear_project_draft_promotion,
    release_reservation_in_project,
    reserve_project_draft_promotion,
)
from app.services.invoice_merge import (
    apply_invoice_merge,
    build_extraction_provenance,
    compute_invoice_merge_preview,
    validate_invoice_merge_preconditions,
)
from app.services.storage_service import (
    build_tenant_storage_key,
    extract_storage_key_from_ref,
    promote_draft_storage_key,
    revert_promoted_storage_key,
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


    saved = await save_uploaded_file(
        file,
        db=db,
        category="invoice",
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    db.commit()
    extracted, _status, method, _confidence, _warnings, _preview = await extract_saved_invoice(db, ctx, saved)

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
    request: Request,
    response: Response,
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    db: Session = Depends(get_db),
) -> InvoiceMergeApplyResponse:
    """Aplica decisões explícitas de merge protegendo campos confirmados e isolando tenant."""
    from app.services.engineering_engine import sync_project_engineering_result
    from app.services.invoice_merge import _read_current_values
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        precheck_version_only,
        set_version_headers,
    )

    cc = extract_concurrency_context(
        request,
        body_versao_base=payload.versao_base,
        body_mutation_id=payload.mutation_id,
    )
    requested_fields = sorted(
        {d.campo for d in payload.decisions if d.escolha != "manter_atual"}
    ) or ["invoice_merge"]
    payload_sha = compute_payload_sha256(
        "cliente_uc",
        payload.model_dump(exclude={"versao_base", "mutation_id"}, mode="json"),
    )

    def _read_merge_fields(proj, fields: list[str]) -> dict:
        vals = _read_current_values(proj)
        return {f: vals.get(f) for f in fields if f in vals}

    att = payload.attachment if (payload.attachment and payload.attachment.storage_key) else None
    promo_id: str | None = None
    raw_key = ""
    final_key = ""

    if att is not None:
        raw_key = att.storage_key or extract_storage_key_from_ref(att.file_url) or ""
        target_key = build_tenant_storage_key(
            integrador_id=ctx.integrador_id,
            projeto_id=project_id,
            tipo_documento="invoice",
            stored_filename=att.stored_filename,
        )

        def _precheck(proj):
            replay_pre = precheck_version_only(
                db,
                proj,
                ctx,
                cc=cc,
                section="cliente_uc",
                requested_fields=requested_fields,
                payload_sha256=payload_sha,
            )
            if replay_pre is not None:
                raise HTTPException(status_code=200, detail="REPLAY")
            _, incoming, preview, _, _ = validate_invoice_merge_preconditions(proj, payload)
            # Só a mudança efetiva de distribuidora deve bloquear a promoção do arquivo.
            choices = {d.campo: d.escolha for d in payload.decisions}
            for diff in preview.diffs:
                if diff.campo != "utility_company" or diff.acao_sugerida == "ignorar_estimativa":
                    continue
                default = "usar_lido" if diff.acao_sugerida == "preencher_candidato" else None
                if choices.get(diff.campo, default) in ("usar_lido", "confirmar_candidato"):
                    require_available(db, incoming[diff.campo].valor)

        # Fase 1: validações e reserva sob lock curto (sem lock_budget e sem I/O remoto).
        try:
            promo_id = reserve_project_draft_promotion(
                db,
                project_id=project_id,
                ctx=ctx,
                draft_key=raw_key,
                target_key=target_key,
                precheck_fn=_precheck,
            )
        except HTTPException as exc:
            if exc.status_code == 200 and exc.detail == "REPLAY":
                existing = get_owned_project_or_403(db, project_id, ctx)
                set_version_headers(response, existing, replayed=True)
                return InvoiceMergeApplyResponse(project_id=existing.id, project_versao=int(existing.versao))
            raise
        final_key = target_key if raw_key else ""
        # Fase 2: promoção física fora de qualquer transação/lock de banco.
        if promo_id:
            try:
                final_key = promote_draft_storage_key(
                    db=None,
                    current_key=raw_key,
                    integrador_id=ctx.integrador_id,
                    projeto_id=project_id,
                    tipo_documento="invoice",
                    stored_filename=att.stored_filename,
                    content_type=att.content_type,
                )
            except Exception:
                clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
                raise

    # Fase 3: reconferência e commit sob lock curto.
    try:
        db.expire_all()
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        replay = check_concurrency_or_replay(
            db,
            project,
            ctx,
            cc=cc,
            section="cliente_uc",
            requested_fields=requested_fields,
            payload_sha256=payload_sha,
            current_field_reader=_read_merge_fields,
        )
        if replay is not None:
            if promo_id:
                revert_promoted_storage_key(promoted_key=final_key, draft_key=raw_key, integrador_id=ctx.integrador_id)
                clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
            set_version_headers(response, project, replayed=True)
            return InvoiceMergeApplyResponse(project_id=project.id, project_versao=int(project.versao))

        if promo_id:
            release_reservation_in_project(project, promo_id)
        result = apply_invoice_merge(project, payload, user_id=ctx.usuario_id)
        # A disponibilidade pode mudar durante a promoção, fora da transação.
        require_available(db, project.utility_company)

        if att is not None and final_key:
            existing_keys = {a.storage_key for a in project.attachments}
            if final_key not in existing_keys and raw_key not in existing_keys:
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

        sync_project_engineering_result(project, db=db)
        changed_fields = list(result.updated_fields) or requested_fields
        finalize_project_mutation(
            db,
            project,
            ctx,
            cc=cc,
            section="cliente_uc",
            changed_fields=changed_fields,
            payload_sha256=payload_sha,
            current_field_reader=_read_merge_fields,
        )
        result.project_versao = int(project.versao)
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
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        if promo_id:
            revert_promoted_storage_key(
                promoted_key=final_key,
                draft_key=raw_key,
                integrador_id=ctx.integrador_id,
            )
            clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
        raise
    set_version_headers(response, project)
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
    saved = await save_uploaded_file(
        file,
        db=db,
        category="invoice",
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    db.commit()
    extracted, _status, method, _confidence, warnings, _preview = await extract_saved_invoice(db, ctx, saved, keep=False)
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
