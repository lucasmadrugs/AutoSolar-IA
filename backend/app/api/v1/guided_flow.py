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
from app.services.utility_modules.protocol import require_export

router = APIRouter(tags=["Fluxo Guiado Universal & Manifestos de Concessionária"])

GuidedUploadKind = Literal[
    "procuracao_assinada",
    "art_assinada",
    "identificacao_titular",
    "vista_frontal_padrao",
    "planta_situacao",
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
    report = build_ess_review(project, profile, compute_engineering_result(project, db=db))
    receipt = confirmation(report, payload, ctx.usuario_id)
    state = _guided_state_raw(project)
    state["ess_confirmations"] = {**(state.get("ess_confirmations") or {}), payload.item: receipt}
    state.setdefault("ess_revision", receipt["revision"])
    _set_guided_state_raw(project, state)
    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
        acao="CONFIRM_ESS_ITEM", entidade="projeto", entidade_id=project.id, ip=ctx.client_ip,
        detalhes={k: v for k, v in receipt.items() if k not in ("reference", "by")}, commit=False,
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
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    response = update_guided_flow_state(db, project, profile, payload)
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
    for expired in history[:-MAX_ART_HISTORY]:
        key = expired.get("storage_key", "")
        if key in protected or not re.fullmatch(
            re.escape(prefix) + r"[a-f0-9]{32}\.(?:pdf|jpe?g|png|webp)", key
        ):
            raise HTTPException(409, "Histórico inconsistente. A substituição foi cancelada.")
        try:
            removed = delete_private_file(key, missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            raise HTTPException(
                503, "Não foi possível remover a versão mais antiga. O PDF atual foi mantido."
            )
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            ip=ctx.client_ip,
            acao="ART_HISTORY_PURGED",
            entidade="projeto",
            entidade_id=project.id,
            detalhes={"sha256": expired.get("sha256")},
            commit=False,
        )
    gf["art_history"] = kept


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
    is_art = doc_kind == KIND
    project = get_owned_project_or_403(db, project_id, ctx, lock=not is_art)
    version = None
    if is_art:
        if project.anonimizado_lgpd:
            raise HTTPException(422, "Projeto anonimizado.")
        previous = attachment(project)
        if (project.art_config or {}).get("review") or replace_sha256:
            if not replace_sha256 or replace_sha256 != previous.get("sha256"):
                raise HTTPException(409, "Confirme a substituição do PDF atual antes de enviar.")
        version = _art_version(project, db, ctx)
    saved = await save_uploaded_file(
        file,
        db=db,
        category=doc_kind,
        integrador_id=ctx.integrador_id,
        projeto_id=project.id,
    )
    try:
        if is_art:
            # Sob READ COMMITTED o SELECT com lock deve reler o objeto do banco.
            db.expire_all()
            project = get_owned_project_or_403(db, project_id, ctx, lock=True)
            if project.anonimizado_lgpd or _art_version(project, db, ctx) != version:
                raise HTTPException(409, "O projeto ou o anexo mudou durante o envio. Reabra a etapa.")
        uploaded_at = _persist_upload(db, ctx, project, doc_kind, saved, version)
    except Exception:
        db.rollback()
        if is_art:
            delete_private_file(saved["storage_key"], missing_ok=True)
        raise
    db.commit()
    return {
        "doc_kind": doc_kind,
        "file_url": str(saved["file_url"]),
        "original_filename": str(saved["original_filename"]),
        "uploaded_at": uploaded_at,
    }


def _persist_upload(db, ctx, project, doc_kind, saved, version):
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
    }
    if doc_kind == KIND:
        uploads[doc_kind].update(
            sha256=hashlib.sha256(saved["raw_bytes"]).hexdigest(),
            file_size=saved["file_size"],
            uploaded_by=ctx.usuario_id,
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
