from __future__ import annotations

import mimetypes
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_cliente_or_403,
    get_owned_document_or_403,
)
from app.core.database import get_db
from app.core.security_crypto import ANONYMIZED_PLACEHOLDER, hash_cpf_cnpj
from app.models.audit_log import AuditLog
from app.models.cliente import Cliente
from app.models.project import Project
from app.models.project_review import ProjectReviewEvent
from app.schemas.security import (
    AuditLogResponse,
    ClienteAnonymizeResponse,
    ClienteResponse,
    DocumentDownloadUrlResponse,
)
from app.services.audit_service import record_audit_log
from app.services.storage_service import (
    delete_private_file,
    extract_storage_key_from_ref,
    generate_signed_download_url,
    read_private_file_bytes,
    verify_signed_download_token,
)

router = APIRouter(tags=["Segurança LGPD, Documentos Assinados & Auditoria"])


def _cliente_to_response(cliente: Cliente) -> ClienteResponse:
    return ClienteResponse(
        id=cliente.id,
        integrador_id=cliente.integrador_id,
        nome=cliente.nome,
        cpf_cnpj=cliente.decrypted_cpf_cnpj,
        telefone=cliente.decrypted_telefone,
        email=cliente.decrypted_email,
        endereco_completo=cliente.decrypted_endereco_completo,
        anonimizado_lgpd=cliente.anonimizado_lgpd,
        anonimizado_em=cliente.anonimizado_em,
        created_at=cliente.created_at,
    )


# ==================== SIGNED URLs (BUCKET 100% PRIVADO) ====================


@router.get("/documentos/{document_id}/download-url", response_model=DocumentDownloadUrlResponse)
def get_document_signed_download_url(
    document_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> DocumentDownloadUrlResponse:
    """
    Verifica a posse do integrador_id e gera uma Signed URL temporária válida por 10 minutos
    para download seguro do documento no bucket privado.
    """
    doc = get_owned_document_or_403(db, document_id, ctx)
    storage_key = doc.storage_key or extract_storage_key_from_ref(doc.file_url)
    if not storage_key:
        raise HTTPException(status_code=404, detail="Arquivo privado não localizado no storage.")

    signed_url, ttl, expires_at = generate_signed_download_url(
        storage_key=storage_key,
        integrador_id=ctx.integrador_id,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        expires_in_seconds=600,
    )

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_DOCUMENT",
        entidade="documento",
        entidade_id=doc.id,
        ip=ctx.client_ip,
        detalhes={
            "project_id": doc.project_id,
            "filename": doc.original_filename,
            "storage_key": storage_key,
            "ttl_seconds": ttl,
        },
    )

    return DocumentDownloadUrlResponse(
        document_id=doc.id,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        storage_provider=doc.storage_provider,
        storage_key=storage_key,
        download_url=signed_url,
        expires_in_seconds=ttl,
        expires_at=expires_at,
    )


from app.core.file_security import (
    SAFE_INLINE_MIMES,
    build_safe_content_disposition,
    sanitize_download_filename,
    sniff_safe_inline_mime,
    validate_tenant_storage_key,
)


def _asset_mime(raw: bytes, key: str):
    if "/art_assinada/" in key:
        from app.services.art_evidence import inspect_stored
        inspect_stored(raw, key.split("/")[1])
        return "application/pdf"
    return sniff_safe_inline_mime(raw)


@router.get("/storage/signed")
def serve_local_private_signed_file(
    token: str = Query(..., min_length=10),
    inline: bool = Query(default=False),
) -> Response:
    """
    Entrega o arquivo do cofre privado validando assinatura HMAC e expiração (10 min).
    Por padrão serve como `attachment` inerte; `inline` é aceito apenas para PDF/imagem validados.
    """
    meta = verify_signed_download_token(token)
    safe_key = validate_tenant_storage_key(meta["key"], meta["integrador_id"])
    raw = read_private_file_bytes(safe_key)
    if raw is None:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado ou já excluído (LGPD).")

    verified_mime = _asset_mime(raw, safe_key)
    allow_inline = bool(inline and verified_mime in SAFE_INLINE_MIMES)
    disposition = "inline" if allow_inline else "attachment"
    response_mime = verified_mime if verified_mime in SAFE_INLINE_MIMES else "application/octet-stream"
    return Response(
        content=raw,
        media_type=response_mime,
        headers={
            "Content-Disposition": build_safe_content_disposition(disposition, meta["filename"]),
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/storage/asset")
def serve_authenticated_tenant_asset(
    key: str = Query(..., min_length=8),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """
    Serve imagens/PDFs privados (logo, assinatura, fotos do padrão e datasheets customizados)
    exclusivamente para o integrador autenticado dono do prefixo tenants/{integrador_id}/.
    """
    safe_key = validate_tenant_storage_key(key, ctx.integrador_id)
    raw = read_private_file_bytes(safe_key)
    if raw is None:
        raise HTTPException(status_code=404, detail="Recurso privado não encontrado.")

    verified_mime = _asset_mime(raw, safe_key)
    filename = sanitize_download_filename(safe_key.rsplit("/", 1)[-1])
    if verified_mime in SAFE_INLINE_MIMES:
        disposition = "inline"
        media_type = verified_mime
    else:
        disposition = "attachment"
        media_type = "application/octet-stream"

    return Response(
        content=raw,
        media_type=media_type,
        headers={
            "Content-Disposition": build_safe_content_disposition(disposition, filename),
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ==================== CLIENTES (CRIPTOGRAFIA LGPD + BUSCA HMAC) ====================


@router.get("/clientes", response_model=list[ClienteResponse])
def list_or_search_clientes(
    cpf_cnpj: str | None = Query(
        default=None,
        description="Busca exata por CPF/CNPJ via índice HMAC-SHA256 sem expor documento em texto puro",
    ),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[ClienteResponse]:
    """Lista clientes do integrador autenticado ou localiza por cpf_cnpj_hash (HMAC-SHA256)."""
    stmt = (
        select(Cliente)
        .where(Cliente.integrador_id == ctx.integrador_id)
        .order_by(desc(Cliente.created_at))
    )
    if cpf_cnpj and cpf_cnpj.strip():
        doc_hash = hash_cpf_cnpj(cpf_cnpj)
        stmt = stmt.where(Cliente.cpf_cnpj_hash == doc_hash)

    clientes = db.execute(stmt).scalars().all()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="VIEW_SENSITIVE_DATA",
        entidade="cliente",
        entidade_id=clientes[0].id if len(clientes) == 1 else None,
        ip=ctx.client_ip,
        detalhes={"busca_cpf_cnpj_hmac": bool(cpf_cnpj), "resultados": len(clientes)},
    )
    return [_cliente_to_response(c) for c in clientes]


@router.post("/clientes/{cliente_id}/anonimizar", response_model=ClienteAnonymizeResponse)
def anonymize_cliente_lgpd(
    cliente_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ClienteAnonymizeResponse:
    """
    Direito ao Esquecimento (LGPD Art. 18):
    - Exclui permanentemente todos os arquivos do cliente no bucket privado (faturas, documentos, fotos).
    - Substitui nome, CPF/CNPJ, telefone, e-mail e endereço por [ANONIMIZADO_LGPD].
    - Preserva métricas técnicas dos projetos (kWp, concessionária, data) para analytics internos.
    """
    from app.services.attachment_retention import collect_all_project_file_refs, enqueue_pending_purges

    cliente = get_owned_cliente_or_403(db, cliente_id, ctx)

    projects = (
        db.execute(
            select(Project)
            .options(selectinload(Project.attachments), selectinload(Project.acompanhamento))
            .where(
                Project.integrador_id == ctx.integrador_id,
                Project.cliente_id == cliente.id,
            )
            .order_by(Project.id)
        )
        .scalars()
        .all()
    )

    storage_error = (
        "Anonimização incompleta. Não foi possível confirmar a remoção de todos os arquivos. "
        "As referências foram preservadas e registradas para nova tentativa."
    )
    planned: dict[str, list[tuple[str, str]]] = {
        proj.id: collect_all_project_file_refs(proj) for proj in projects
    }
    db.rollback()

    deleted_files = 0
    failed_by_project: dict[str, list[dict[str, str]]] = {}
    for proj_id, refs in planned.items():
        for kind, ref in refs:
            try:
                removed = delete_private_file(ref, missing_ok=True)
            except Exception:
                removed = False
            if removed:
                deleted_files += 1
            else:
                failed_by_project.setdefault(proj_id, []).append(
                    {"storage_key": ref, "doc_kind": kind, "reason": "anonymize_delete_failed"}
                )

    cliente = get_owned_cliente_or_403(db, cliente_id, ctx)
    projects = (
        db.execute(
            select(Project)
            .options(selectinload(Project.attachments), selectinload(Project.acompanhamento), selectinload(Project.proposta))
            .where(
                Project.integrador_id == ctx.integrador_id,
                Project.cliente_id == cliente.id,
            )
            .order_by(Project.id)
            .with_for_update()
        )
        .scalars()
        .all()
    )

    if failed_by_project:
        for proj in projects:
            if proj.id in failed_by_project:
                enqueue_pending_purges(db, ctx, proj, failed_by_project[proj.id], reason="anonymize_delete_failed")
        db.commit()
        raise HTTPException(status_code=503, detail=storage_error)

    for proj in projects:
        attempted = {ref for _, ref in planned.get(proj.id, [])}
        current_refs = collect_all_project_file_refs(proj)
        if any(ref not in attempted for _, ref in current_refs):
            db.rollback()
            raise HTTPException(status_code=409, detail="Novos arquivos foram anexados durante a anonimização. Tente novamente.")

    for proj in projects:
        for att in list(proj.attachments):
            db.delete(att)

        hom_cfg = dict(proj.homologation_config or {})
        for photo_field in ("entrance_photo_url", "breaker_photo_url"):
            if photo_field in hom_cfg:
                hom_cfg[photo_field] = None
        if hom_cfg.get("uc_number"):
            hom_cfg["uc_number"] = ANONYMIZED_PLACEHOLDER
        if hom_cfg.get("credit_allocations"):
            hom_cfg["credit_allocations"] = []
            hom_cfg["remote_self_consumption"] = False
        hom_cfg.pop("neo_photos", None)
        hom_cfg.pop("photo_history", None)
        hom_cfg.pop("localizacao_v1", None)
        hom_cfg.pop("irradiacao_v1", None)
        hom_cfg.pop("official_forms", None)
        hom_cfg.pop("official_forms_draft", None)
        hom_cfg.pop("site_survey", None)
        hom_cfg.pop("provenance_v1", None)
        for key in ("consumer_class", "subgroup", "grid_voltage", "reference_month"):
            hom_cfg.pop(key, None)
        proj.engineering_result = {}
        proj.consumer_class = proj.subgroup = proj.grid_voltage = ""
        if (proj.sizing_details or {}).get("bom"):
            from copy import deepcopy
            sizing = deepcopy(proj.sizing_details)
            sizing["bom"]["values"]["latitude"] = None
            sizing["bom"]["config"].get("values", {}).pop("latitude", None)
            proj.sizing_details = sizing
        proj.art_config = {}
        gf = hom_cfg.get("guided_flow")
        if isinstance(gf, dict):
            gf_copy = dict(gf)
            for key in (
                "ess_pending_deletes",
                "ess_confirmations",
                "neo_review",
                "neo_events",
                "art_history",
                "neo_history",
                "attachment_history",
                "pending_purges",
                "utility_switch_notice",
            ):
                gf_copy.pop(key, None)
            gf_copy["uploads"] = {}
            gf_copy["module_fields"] = {}
            gf_copy["archived_module_deltas"] = []
            hom_cfg["guided_flow"] = gf_copy
        proj.homologation_config = hom_cfg

        # As condições da minuta podem identificar representantes e testemunhas.
        proj.proposal_config = {k: v for k, v in (proj.proposal_config or {}).items() if k != "contract"}
        if proj.proposta and proj.proposta.integrador_id == ctx.integrador_id:
            proj.proposta.config_json = {k: v for k, v in proj.proposta.config_json.items() if k != "contract"}
        proj.client_name = ANONYMIZED_PLACEHOLDER
        proj.client_document = ANONYMIZED_PLACEHOLDER
        proj.installation_address = ANONYMIZED_PLACEHOLDER
        if hasattr(proj, "uc_number"):
            proj.uc_number = ANONYMIZED_PLACEHOLDER
        if hasattr(proj, "canonical_data"):
            proj.canonical_data = {}
        proj.notes = ANONYMIZED_PLACEHOLDER if proj.notes else None
        if proj.acompanhamento:
            proj.acompanhamento.observacoes = None
        proj.diagram_revisions.clear()
        db.execute(delete(ProjectReviewEvent).where(
            ProjectReviewEvent.integrador_id == ctx.integrador_id, ProjectReviewEvent.project_id == proj.id,
        ))
        proj.anonimizado_lgpd = True

    cliente.anonymize_lgpd()
    db.commit()
    db.refresh(cliente)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="ANONYMIZE_CLIENT_LGPD",
        entidade="cliente",
        entidade_id=cliente.id,
        ip=ctx.client_ip,
        detalhes={
            "projetos_afetados": len(projects),
            "arquivos_excluidos": deleted_files,
            "metricas_tecnicas_preservadas": True,
        },
    )

    return ClienteAnonymizeResponse(
        cliente_id=cliente.id,
        anonimizado_lgpd=True,
        anonimizado_em=cliente.anonimizado_em or datetime.now(timezone.utc),
        projetos_afetados=len(projects),
        arquivos_excluidos=deleted_files,
        mensagem=(
            "Campos de identificação substituídos. Métricas técnicas preservadas. "
            "Confira separadamente as cópias exportadas."
        ),
    )


# ==================== TRILHA DE AUDITORIA LGPD ====================


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    entidade_id: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[AuditLogResponse]:
    """Retorna os logs de auditoria LGPD exclusivos do integrador autenticado."""
    from app.services.admin_validators import GLOBAL_AUDIT_ACTIONS
    stmt = (
        select(AuditLog)
        .where(
            AuditLog.integrador_id == ctx.integrador_id,
            AuditLog.entidade.notin_(("crm_card", "entitlement_ledger", "beta_invite")),
            AuditLog.acao.notin_(GLOBAL_AUDIT_ACTIONS),
        )
        .order_by(desc(AuditLog.timestamp))
        .limit(limit)
    )
    if entidade_id:
        stmt = stmt.where(AuditLog.entidade_id == entidade_id)
    logs = db.execute(stmt).scalars().all()
    return [AuditLogResponse.model_validate(item) for item in logs]


@router.get("/security/quotas")
def get_security_quotas(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict:
    """Retorna o consumo atual e os limites configuráveis do plano do integrador autenticado."""
    from app.services.quota_service import get_tenant_quota_status

    return get_tenant_quota_status(db, integrador_id=ctx.integrador_id, plano=ctx.plano)
