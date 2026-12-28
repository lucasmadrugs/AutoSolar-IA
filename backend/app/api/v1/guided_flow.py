"""Endpoints do Motor Transversal de Fluxo Guiado Universal (etapas 1–7, SIRGAS2000 e documentos por manifesto)."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.guided_flow import (
    CoordenadasSirgasPayload,
    CoordinatesConvertRequest,
    EssConfirmation,
    GuidedFlowResponse,
    GuidedFlowStateUpdate,
)
from app.services.art_evidence import KIND, attachment
from app.services import ess_review
from app.services.art_service import build_art_draft
from app.services.audit_service import record_audit_log
from app.services.engineering_engine import compute_engineering_result
from app.services.guided_flow_service import (
    UPLOAD_LABELS,
    _guided_state_raw,
    _set_guided_state_raw,
    build_guided_flow_response,
    generate_module_conference_pdf,
    update_guided_flow_state,
)
from app.services.homologation_service import evaluate_homologation_dossier
from app.services.quota_service import metered_operation
from app.services.storage_service import delete_private_file, save_uploaded_file
from app.services.utility_modules.coordinates import format_sirgas_bundle
from app.services.utility_modules.neo_gd import retention
from app.services.utility_modules.protocol import require_export

router = APIRouter(tags=["Fluxo Guiado Universal & Manifestos de Concessionária"])

GuidedUploadKind = Literal[
    "procuracao_assinada",
    "art_assinada",
    "identificacao_titular",
    "vista_frontal_padrao",
    "planta_situacao",
    "ess_ensaio", "ess_certificado", "ess_prancha", "ess_assinatura",
    "neo_formulario",
    "neo_memorial",
    "neo_simplificado",
    "neo_lista",
    "neo_contrato",
    "neo_ficha_modulo",
    "neo_ficha_inversor",
    "neo_registro_modulo",
    "neo_registro_inversor",
    "cpfl_certidao_rt",
    "cpfl_certificado_inversor",
    "cpfl_contrato_social_pj",
]


def _get_tenant_profile(project: Project, db: Session, integrador_id: str) -> TechnicalProfile | None:
    if project.technical_profile_id:
        profile = db.execute(
            select(TechnicalProfile).where(
                TechnicalProfile.id == project.technical_profile_id,
                TechnicalProfile.integrador_id == integrador_id,
            )
        ).scalar_one_or_none()
        if profile is not None:
            return profile
    return db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()


@router.get("/projects/{project_id}/guided-flow", response_model=GuidedFlowResponse)
def get_project_guided_flow(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    """Retorna o estado do fluxo guiado universal, manifesto avaliado, coordenadas SIRGAS2000 e Revisão final."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return build_guided_flow_response(db, project, profile)


@router.post("/projects/{project_id}/guided-flow/ess-confirmations", response_model=GuidedFlowResponse)
def confirm_ess_item(
    project_id: str,
    payload: EssConfirmation,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    from app.services.ess_review import build_ess_review, confirmation

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    ess_review.require_integrator(ctx.role)
    if project.anonimizado_lgpd:
        raise HTTPException(422, "Projeto anonimizado.")
    report = build_ess_review(project, profile, compute_engineering_result(project, db=db))
    receipt = confirmation(report, payload, ctx.usuario_id, ctx.role, ctx.usuario_nome)
    state = _guided_state_raw(project)
    previous = (state.get("ess_confirmations") or {}).get(payload.item)
    if (previous and any(i["id"] == payload.item and i["confirmed"] for i in report["items"])
            and all(previous.get(k) == v for k, v in receipt.items() if k != "at")):
        db.rollback()
        fresh_project = get_owned_project_or_403(db, project_id, ctx)
        return build_guided_flow_response(db, fresh_project, _get_tenant_profile(fresh_project, db, ctx.integrador_id))
    state["ess_confirmations"] = {**(state.get("ess_confirmations") or {}), payload.item: receipt}
    state["ess_revision"] = receipt["revision"]
    _set_guided_state_raw(project, state)
    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
        acao="CONFIRM_ESS_ITEM", entidade="projeto", entidade_id=project.id, ip=ctx.client_ip,
        detalhes={k: v for k, v in receipt.items() if k not in ("reference", "by", "actor_name")}, commit=False,
    )
    db.commit()
    return build_guided_flow_response(db, project, profile)


@router.put("/projects/{project_id}/guided-flow/state", response_model=GuidedFlowResponse)
def save_project_guided_flow_state(
    project_id: str,
    payload: GuidedFlowStateUpdate,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    """Salva rascunho de etapa/subetapa (sem pular etapa não visitada), campos extras do manifesto e pino SIRGAS2000."""
    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    response = update_guided_flow_state(db, project, profile, payload, actor=ctx.usuario_id, actor_name=ctx.usuario_nome)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPDATE_GUIDED_FLOW_STATE",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "etapa_atual": response.etapa_atual,
            "maior_etapa_desbloqueada": response.maior_etapa_desbloqueada,
            "coordenada_confirmada": response.coordenadas_sirgas.confirmada,
        },
    )
    return response


@router.post("/projects/{project_id}/guided-flow/coordinates/convert", response_model=CoordenadasSirgasPayload)
def convert_project_coordinates(
    project_id: str,
    payload: CoordinatesConvertRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> CoordenadasSirgasPayload:
    """Converte coordenadas decimais para SIRGAS 2000 (Decimal, GMS e UTM) em tempo real para conferência na Etapa 1."""
    get_owned_project_or_403(db, project_id, ctx)
    bundle = format_sirgas_bundle(payload.latitude, payload.longitude, confirmada=payload.confirmada)
    if bundle["erro"]:
        raise HTTPException(status_code=422, detail=str(bundle["erro"]))
    return CoordenadasSirgasPayload(
        confirmada=bool(bundle["confirmada"]),
        source="manual" if bundle["decimal"] else "ausente",
        latitude_str=payload.latitude.strip(),
        longitude_str=payload.longitude.strip(),
        decimal=bundle["decimal"],
        gms=bundle["gms"],
        utm=bundle["utm"],
        erro=bundle["erro"],
    )


MAX_ART_HISTORY = 5


def _art_version(project, db, ctx):
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    draft = build_art_draft(project, profile, eng=compute_engineering_result(project, db=db))
    return (
        draft.review["project_fingerprint"],
        draft.review["fingerprint"],
        attachment(project).get("storage_key"),
        project.updated_at,
    )


def _purge_history(db, ctx, project, gf):
    history = gf.get("art_history", [])
    if len(history) <= MAX_ART_HISTORY:
        return
    kept = history[-MAX_ART_HISTORY:]
    protected = {item.get("storage_key") for item in [*kept, gf["uploads"][KIND]]}
    prefix = f"tenants/{ctx.integrador_id}/projetos/{project.id}/{KIND}/"
    queue = [dict(x) for x in (gf.get("pending_purges") or []) if isinstance(x, dict)]
    existing_keys = {str(x.get("storage_key") or "") for x in queue}
    for expired in history[:-MAX_ART_HISTORY]:
        key = expired.get("storage_key", "")
        if key in protected or not re.fullmatch(
            re.escape(prefix) + r"[a-f0-9]{32}\.(?:pdf|jpe?g|png|webp)", key
        ):
            raise HTTPException(409, "Histórico inconsistente. A substituição foi cancelada.")
        if key in existing_keys:
            continue
        existing_keys.add(key)
        queue.append({
            "storage_key": key,
            "doc_kind": KIND,
            "sha256": expired.get("sha256"),
            "reason": "history_cap_exceeded",
            "audit_action": "ART_HISTORY_PURGED",
            "queued_at": datetime.now(timezone.utc).isoformat(),
        })
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            ip=ctx.client_ip,
            acao="STORAGE_PURGE_PENDING",
            entidade="projeto",
            entidade_id=project.id,
            detalhes={"doc_kind": KIND, "sha256": expired.get("sha256"), "reason": "history_cap_exceeded"},
            commit=False,
        )
    gf["pending_purges"] = queue
    gf["art_history"] = kept


def _ess_upload_version(db, project, ctx, kind):
    if project.anonimizado_lgpd or not ess_review.is_ess(project.utility_company):
        raise HTTPException(409, "O projeto não está disponível para esta evidência ESS.")
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    report = ess_review.build_ess_review(project, profile, compute_engineering_result(project, db=db))
    if not any((i["evidence"] or {}).get("kind") == kind for i in report["items"]):
        raise HTTPException(422, "Este documento não se aplica ao projeto.")
    entry = (_guided_state_raw(project).get("uploads") or {}).get(kind)
    key = ess_review.evidence_key(project, kind, entry)
    if entry and not key:
        raise HTTPException(409, "Confira a versão do anexo antes de substituir.")
    return project.updated_at, report["fingerprint"], key, (entry or {}).get("sha256")


def _audit_cleanup(db, ctx, project, action, key):
    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, ip=ctx.client_ip,
        acao=action, entidade="projeto", entidade_id=project.id,
        detalhes={"operation_id": ess_review.digest(key)}, commit=False,
    )


def _enqueue_cleanup(db, ctx, project, key):
    state = _guided_state_raw(project)
    state["ess_pending_deletes"] = [*state.get("ess_pending_deletes", []), key]
    ess_review.pending_deletes(project, state)
    _set_guided_state_raw(project, state)
    _audit_cleanup(db, ctx, project, "ESS_DELETE_PENDING", key)


def _remove_evidence(key):
    try:
        return delete_private_file(key, missing_ok=True)
    except Exception:
        return False  # A fila permanece disponível para nova tentativa.


def _retry_cleanup(db, ctx, project):
    # Os nomes de objeto são UUIDs novos e nunca voltam a ser usados.
    # O DELETE remoto ocorre sem lock de projeto e pode ser repetido após uma interrupção.
    pid = project.id
    keys = ess_review.pending_deletes(project, _guided_state_raw(project))
    if not keys:
        return
    for key in keys:
        if not _remove_evidence(key):
            raise HTTPException(503, "Há um PDF anterior com exclusão pendente. Recarregue a revisão.")
    db.expire_all()
    current = get_owned_project_or_403(db, pid, ctx, lock=True)
    state = _guided_state_raw(current)
    pending = ess_review.pending_deletes(current, state)
    for key in set(keys).intersection(pending):
        _audit_cleanup(db, ctx, current, "ESS_DELETE_DONE", key)
    state["ess_pending_deletes"] = [key for key in pending if key not in keys]
    _set_guided_state_raw(current, state)
    db.commit()
    db.refresh(project)


@router.post("/projects/{project_id}/guided-flow/upload/{doc_kind}")
async def upload_guided_flow_document(
    project_id: str,
    doc_kind: GuidedUploadKind,
    file: UploadFile = File(...),
    replace_sha256: str | None = Form(default=None, max_length=64),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict[str, str]:
    """Armazena no cofre privado (com isolamento multi-tenant e cobertura LGPD) anexos exigidos pelas etapas guiadas."""
    from app.services.attachment_retention import (
        SHARED_DOC_KINDS,
        drain_project_pending_purges,
        enqueue_pending_purges,
    )
    from app.services.utility_modules.neo_gd.evidence import safe_name

    is_art = doc_kind == KIND
    is_evidence = doc_kind in ess_review.EVIDENCE.values()
    candidate = doc_kind.startswith("neo_") or doc_kind in retention.SHARED
    is_shared = doc_kind in SHARED_DOC_KINDS
    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    is_neo = candidate and project.utility_company == "Neoenergia Elektro"
    if (doc_kind.startswith("neo_") and not is_neo) or (is_neo and not safe_name(file.filename)):
        raise HTTPException(422, "Verifique distribuidora, projeto e nome original do documento.")
    version = old_key = None
    if is_evidence:
        ess_review.require_integrator(ctx.role)
        _retry_cleanup(db, ctx, project)
        version = _ess_upload_version(db, project, ctx, doc_kind)
        _, _, old_key, previous_sha = version
        if replace_sha256 != previous_sha or (old_key and not replace_sha256):
            raise HTTPException(409, "Confira a versão do anexo antes de substituir.")
    elif is_neo:
        version = retention.upload_version(project, doc_kind)
        if replace_sha256 and replace_sha256 != version[-1]:
            raise HTTPException(409, "O arquivo mudou. Reabra a etapa antes de substituir.")
    elif is_art:
        if project.anonimizado_lgpd:
            raise HTTPException(422, "Projeto anonimizado.")
        previous = attachment(project)
        if (project.art_config or {}).get("review") or replace_sha256:
            if not replace_sha256 or replace_sha256 != previous.get("sha256"):
                raise HTTPException(409, "Confirme a substituição do PDF atual antes de enviar.")
        version = _art_version(project, db, ctx)
    else:
        if project.anonimizado_lgpd:
            raise HTTPException(422, "Projeto anonimizado.")
        prev_entry = (_guided_state_raw(project).get("uploads") or {}).get(doc_kind) or {}
        if replace_sha256 and replace_sha256 != prev_entry.get("sha256"):
            raise HTTPException(409, "O arquivo mudou. Reabra a etapa antes de substituir.")
        version = (project.updated_at, project.utility_company, prev_entry.get("storage_key"), prev_entry.get("sha256"))
    saved = await save_uploaded_file(
        file,
        db=db,
        category=doc_kind,
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    try:
        # Sob READ COMMITTED o SELECT com lock deve reler o objeto do banco,
        # mantendo sempre a ordem canônica quota:storage -> projects FOR UPDATE.
        db.expire_all()
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        if is_art:
            current = _art_version(project, db, ctx)
        elif is_evidence:
            current = _ess_upload_version(db, project, ctx, doc_kind)
        elif is_neo:
            if project.utility_company != "Neoenergia Elektro":
                raise HTTPException(409, "A distribuidora mudou durante o envio. Reabra a etapa.")
            current = retention.upload_version(project, doc_kind)
        else:
            prev_entry = (_guided_state_raw(project).get("uploads") or {}).get(doc_kind) or {}
            current = (project.updated_at, project.utility_company, prev_entry.get("storage_key"), prev_entry.get("sha256"))
        if project.anonimizado_lgpd or current != version:
            raise HTTPException(409, "O projeto ou o anexo mudou durante o envio. Reabra a etapa.")
        uploaded_at = _persist_upload(db, ctx, project, doc_kind, saved, version, is_shared=is_shared)
        if old_key:
            _enqueue_cleanup(db, ctx, project, old_key)
        db.commit()
    except Exception:
        db.rollback()
        key = str(saved["storage_key"])
        try:
            removed = delete_private_file(key, missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            if is_evidence:
                current = get_owned_project_or_403(db, project_id, ctx, lock=True)
                _enqueue_cleanup(db, ctx, current, key)
                db.commit()
            else:
                current = get_owned_project_or_403(db, project_id, ctx, lock=True)
                enqueue_pending_purges(
                    db, ctx, current,
                    [{"storage_key": key, "doc_kind": doc_kind, "sha256": hashlib.sha256(saved["raw_bytes"]).hexdigest(), "reason": "upload_rollback_failed"}],
                )
                db.commit()
        raise
    if old_key:
        _retry_cleanup(db, ctx, project)
    drain_project_pending_purges(
        db,
        ctx,
        project_id,
        delete_fn=retention.delete_private_file if is_neo else delete_private_file,
    )
    return {
        "doc_kind": doc_kind,
        "file_url": str(saved["file_url"]),
        "original_filename": str(saved["original_filename"]),
        "uploaded_at": uploaded_at,
    }


def _persist_upload(db, ctx, project, doc_kind, saved, version, *, is_shared: bool = False):
    from app.services.attachment_retention import SHARED_DOC_KINDS, archive_replaced_version

    file_url = str(saved["file_url"])
    now_iso = datetime.now(timezone.utc).isoformat()

    hom_cfg = dict(project.homologation_config or {})
    gf = dict(hom_cfg.get("guided_flow") or {})
    uploads = dict(gf.get("uploads") or {})
    previous = uploads.get(doc_kind) or {}
    uploads[doc_kind] = {
        "doc_kind": doc_kind,
        "rotulo": UPLOAD_LABELS[doc_kind],
        "file_url": file_url,
        "storage_key": str(saved["storage_key"]),
        "original_filename": str(saved["original_filename"]),
        "uploaded_at": now_iso,
        "sha256": hashlib.sha256(saved["raw_bytes"]).hexdigest(),
        "uploaded_by": ctx.usuario_id,
        "file_size": saved["file_size"],
    }
    if doc_kind in ess_review.EVIDENCE.values():
        uploads[doc_kind]["metadata_digest"] = ess_review.metadata_digest(uploads[doc_kind])
    if doc_kind == KIND:
        uploads[doc_kind].update(
            fields=saved["art_fields"],
            page_count=saved["art_pages"],
            fingerprint=version[0],
        )
        if previous:
            gf["art_history"] = [
                *gf.get("art_history", []),
                {k: v for k, v in previous.items() if k != "fields"},
            ]
        cfg = dict(project.art_config or {})
        cfg.pop("review", None)
        if previous:
            cfg.pop("protocol_number", None)
            cfg.pop("validation_code", None)
        project.art_config = cfg
    gf["uploads"] = uploads
    if previous and project.utility_company == "Neoenergia Elektro" and (doc_kind.startswith("neo_") or doc_kind in retention.SHARED):
        retention.archive(db, ctx, project, gf, [previous])
    elif previous and is_shared:
        archive_replaced_version(
            db, ctx, project, gf, [previous],
            history_key="attachment_history",
            audit_action="ATTACHMENT_HISTORY_PURGED",
            allowed_kinds=SHARED_DOC_KINDS,
            delete_fn=delete_private_file,
        )
    if doc_kind == KIND:
        _purge_history(db, ctx, project, gf)
    hom_cfg["guided_flow"] = gf
    project.homologation_config = hom_cfg

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPLOAD_GUIDED_FLOW_DOCUMENT",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "doc_kind": doc_kind,
            "sha256": uploads[doc_kind].get("sha256"),
            "previous_sha256": previous.get("sha256"),
        },
        commit=False,
    )
    db.flush()
    return now_iso


@router.post("/projects/{project_id}/guided-flow/module-summary/{doc_id}")
def download_module_conference_pdf(
    project_id: str,
    doc_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    """Baixa PDF de conferência/transcrição para subetapas sem template oficial (bloqueado se houver erro grave)."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    dossier = evaluate_homologation_dossier(db, project, profile)
    require_export(dossier)
    flow = build_guided_flow_response(db, project, profile)
    with metered_operation(db, ctx, "pdf"):
        pdf_bytes, filename = generate_module_conference_pdf(project, profile, flow, doc_id)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DOWNLOAD_MODULE_CONFERENCE_PDF",
        entidade="dossie",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"doc_id": doc_id, "filename": filename},
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Homologation-Filename": filename,
        },
    )
