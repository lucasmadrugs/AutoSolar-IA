"""Endpoints do Motor Transversal de Fluxo Guiado Universal (etapas 1–7, SIRGAS2000 e documentos por manifesto)."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, Response, UploadFile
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



# Motivo nomeado por etapa quando ela está incompleta mas nenhuma pendência
# de pendencias_por_etapa aponta para ela (ex.: dossiê nunca gerado, revisão
# nunca confirmada, diagrama nunca gerado). Sem isto a etapa muda só dizia
# "Pendente" e o usuário não sabia o que faltava (bug 7).
_MOTIVO_SEM_PENDENCIA = {
    "cliente_uc": "Dados obrigatórios do cliente/UC ou o pino SIRGAS 2000 ainda não foram confirmados.",
    "equipamentos": "Dimensionamento/equipamentos ainda incompletos (módulos e inversor).",
    "rt_art": "Perfil do responsável técnico ou conferência da ART/TRT ainda não concluída.",
    "documentos_concessionaria": "Campos ou anexos obrigatórios da concessionária ainda pendentes nesta etapa.",
    "diagramas": "Diagrama ainda não gerado ou não conferido.",
    "revisao_final": "Revisão final ainda não confirmada.",
    "dossie": "Dossiê ainda não gerado. Gere o pacote na etapa Dossiê.",
}
_MOTIVO_DESATUALIZADA = {
    "diagramas": "Diagrama desatualizado: os dados-base mudaram após a geração. Regere o diagrama.",
    "dossie": "Dossiê desatualizado: os dados-base mudaram após a geração. Regere o dossiê.",
}


def _with_etapa_motivos(flow: GuidedFlowResponse) -> GuidedFlowResponse:
    """Preenche etapas[].motivos onde há incompletude sem pendência nomeada."""
    pendencias = flow.pendencias_por_etapa or {}
    total_outras = sum(len(v) for v in pendencias.values())
    for etapa in flow.etapas:
        if (
            etapa.numero is None
            or not etapa.desbloqueada
            or etapa.concluida
            or pendencias.get(etapa.id)
            or etapa.estado not in ("incompleta", "desatualizada", "em_andamento")
        ):
            continue
        if etapa.estado == "desatualizada" and etapa.id in _MOTIVO_DESATUALIZADA:
            etapa.motivos = [_MOTIVO_DESATUALIZADA[etapa.id]]
        elif etapa.id == "revisao_final" and total_outras:
            etapa.motivos = [
                f"Há {total_outras} pendência(s) em etapas anteriores; resolva-as e confirme a revisão final."
            ]
        elif etapa.id in _MOTIVO_SEM_PENDENCIA:
            etapa.motivos = [_MOTIVO_SEM_PENDENCIA[etapa.id]]
    return flow


@router.get("/projects/{project_id}/guided-flow", response_model=GuidedFlowResponse)
def get_project_guided_flow(
    project_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    """Retorna o estado do fluxo guiado universal, manifesto avaliado, coordenadas SIRGAS2000 e Revisão final."""
    project = get_owned_project_or_403(db, project_id, ctx)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    return _with_etapa_motivos(build_guided_flow_response(db, project, profile))


@router.post("/projects/{project_id}/guided-flow/ess-confirmations", response_model=GuidedFlowResponse)
def confirm_ess_item(
    project_id: str,
    payload: EssConfirmation,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    from app.services.ess_review import build_ess_review, confirmation
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        set_version_headers,
    )

    cc = extract_concurrency_context(request)
    requested_fields = [f"ess_confirmations.{payload.item}"]
    payload_sha = compute_payload_sha256("revisao_final", payload.model_dump(mode="json"))

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    ess_review.require_integrator(ctx.role)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section="revisao_final",
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
    )
    if replay is not None:
        set_version_headers(response, project, replayed=True)
        return _with_etapa_motivos(build_guided_flow_response(db, project, profile))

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
        set_version_headers(response, fresh_project)
        return _with_etapa_motivos(
            build_guided_flow_response(db, fresh_project, _get_tenant_profile(fresh_project, db, ctx.integrador_id))
        )
    state["ess_confirmations"] = {**(state.get("ess_confirmations") or {}), payload.item: receipt}
    state["ess_revision"] = receipt["revision"]
    _set_guided_state_raw(project, state)
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section="revisao_final",
        changed_fields=requested_fields,
        payload_sha256=payload_sha,
    )
    record_audit_log(
        db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
        acao="CONFIRM_ESS_ITEM", entidade="projeto", entidade_id=project.id, ip=ctx.client_ip,
        detalhes={k: v for k, v in receipt.items() if k not in ("reference", "by", "actor_name")}, commit=False,
    )
    db.commit()
    set_version_headers(response, project)
    return _with_etapa_motivos(build_guided_flow_response(db, project, profile))


@router.put("/projects/{project_id}/guided-flow/state", response_model=GuidedFlowResponse)
def save_project_guided_flow_state(
    project_id: str,
    payload: GuidedFlowStateUpdate,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> GuidedFlowResponse:
    """Salva rascunho de etapa/subetapa (sem pular etapa não visitada), campos extras do manifesto e pino SIRGAS2000."""
    from app.services.guided_flow_service import STEP_ID_BY_NUMBER, STEP_NUMBER_BY_ID, STEP_TITLE_BY_ID, _infer_legacy_unlocked_step
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        persist_draft_navigation_without_bump,
        set_version_headers,
    )

    data_fields = (
        set(payload.model_fields_set)
        - {"etapa_atual", "subetapa_atual", "avancar", "versao_base", "mutation_id", "draft_mode"}
    )
    is_pure_navigation = len(data_fields) == 0

    if is_pure_navigation:
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        profile = _get_tenant_profile(project, db, ctx.integrador_id)
        hom_cfg = dict(project.homologation_config or {})
        state = dict(hom_cfg.get("guided_flow") or {})
        maior = max(1, min(7, int(state.get("maior_etapa_desbloqueada") or _infer_legacy_unlocked_step(project))))
        visitadas = set(state.get("visitadas") or [])
        etapa_dest = str(project.draft_etapa or state.get("etapa_atual") or "visao_geral")
        if payload.etapa_atual is not None:
            target = payload.etapa_atual
            if target in STEP_NUMBER_BY_ID:
                target_num = STEP_NUMBER_BY_ID[target]
                if target_num > maior:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Etapa {target_num} ({STEP_TITLE_BY_ID[target]}) ainda não foi desbloqueada. Avance pela etapa anterior usando Continuar.",
                    )
                visitadas.add(target)
                if payload.avancar:
                    next_num = min(7, target_num + 1)
                    maior = max(maior, next_num)
                    next_id = STEP_ID_BY_NUMBER[next_num]
                    visitadas.add(next_id)
                    etapa_dest = next_id
                else:
                    etapa_dest = target
            else:
                etapa_dest = target
                visitadas.add(target)
        elif payload.avancar:
            current_num = STEP_NUMBER_BY_ID.get(etapa_dest, 1)
            next_num = min(7, current_num + 1)
            maior = max(maior, next_num)
            next_id = STEP_ID_BY_NUMBER[next_num]
            visitadas.add(etapa_dest)
            visitadas.add(next_id)
            etapa_dest = next_id

        state["etapa_atual"] = etapa_dest
        state["maior_etapa_desbloqueada"] = maior
        state["visitadas"] = sorted(visitadas)
        # fields_set distingue "não mexer" (omitido) de "limpar" (null
        # explícito): sem isto, navegar sem subetapa ressuscitava a antiga.
        subetapa_informada = "subetapa_atual" in payload.model_fields_set
        subetapa_dest = payload.subetapa_atual
        if subetapa_informada:
            if subetapa_dest is None:
                state.pop("subetapa_atual", None)
            else:
                state["subetapa_atual"] = subetapa_dest
        hom_cfg["guided_flow"] = state
        persist_draft_navigation_without_bump(
            db,
            project,
            ctx,
            etapa_atual=etapa_dest,
            subetapa_atual=subetapa_dest,
            subetapa_informada=subetapa_informada,
            new_hom_cfg=hom_cfg,
        )
        set_version_headers(response, project)
        return _with_etapa_motivos(build_guided_flow_response(db, project, profile))

    cc = extract_concurrency_context(
        request,
        body_versao_base=payload.versao_base,
        body_mutation_id=payload.mutation_id,
        body_draft_mode=payload.draft_mode,
    )
    requested_fields: list[str] = []
    for k in sorted(data_fields):
        if k == "module_fields" and isinstance(payload.module_fields, dict):
            requested_fields.extend(f"module_fields.{mk}" for mk in sorted(payload.module_fields.keys()))
        else:
            requested_fields.append(k)
    requested_fields = sorted(set(requested_fields)) or ["guided_flow"]
    section = "cliente_uc" if set(data_fields).issubset({"latitude", "longitude", "coordenada_confirmada"}) else (
        "revisao_final" if set(data_fields) == {"marcar_revisao_concluida"} else "documentos_concessionaria"
    )
    payload_sha = compute_payload_sha256(
        section,
        payload.model_dump(exclude_unset=True, exclude={"versao_base", "mutation_id"}, mode="json"),
    )

    def _read_gf_fields(proj: Project, fields: list[str]) -> dict:
        gf = (proj.homologation_config or {}).get("guided_flow") or {}
        art_c = proj.art_config or {}
        mf_all = gf.get("module_fields") or {}
        flat_mf: dict = {}
        for v in mf_all.values():
            if isinstance(v, dict):
                flat_mf.update(v)
        vals: dict = {}
        for f in fields:
            if f.startswith("module_fields."):
                mk = f.removeprefix("module_fields.")
                vals[f] = flat_mf.get(mk)
            elif f in ("latitude", "longitude"):
                vals[f] = art_c.get(f, "")
            elif f == "coordenada_confirmada":
                vals[f] = bool(gf.get("coordenada_confirmada", False))
            elif f == "applicant_is_holder":
                from app.services.canonical_source import resolve_applicant_is_holder

                vals[f] = resolve_applicant_is_holder(project, gf, project.homologation_config or {})
            elif f == "credit_change_requested":
                vals[f] = bool(gf.get("credit_change_requested", False))
            elif f == "marcar_revisao_concluida":
                vals[f] = bool(gf.get("revisao_concluida", False))
        return vals

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section=section,
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_gf_fields,
    )
    if replay is not None:
        set_version_headers(response, project, replayed=True)
        return _with_etapa_motivos(build_guided_flow_response(db, project, profile))

    before_gf_vals = _read_gf_fields(project, requested_fields)
    update_guided_flow_state(
        db,
        project,
        profile,
        payload,
        actor=ctx.usuario_id,
        actor_name=ctx.usuario_nome,
        commit=False,
        draft_mode=cc.draft_mode,
    )
    after_gf_vals = _read_gf_fields(project, requested_fields)
    changed_fields = [
        f for f in requested_fields if f not in before_gf_vals or before_gf_vals.get(f) != after_gf_vals.get(f)
    ] or requested_fields
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section=section,
        changed_fields=changed_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_gf_fields,
    )
    db.commit()
    db.refresh(project)
    guided_response = _with_etapa_motivos(build_guided_flow_response(db, project, profile))
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPDATE_GUIDED_FLOW_STATE",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={
            "etapa_atual": guided_response.etapa_atual,
            "maior_etapa_desbloqueada": guided_response.maior_etapa_desbloqueada,
            "coordenada_confirmada": guided_response.coordenadas_sirgas.confirmada,
        },
    )
    set_version_headers(response, project)
    return guided_response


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
    hom_cfg = dict(current.homologation_config or {})
    hom_cfg["guided_flow"] = state
    from app.services.project_concurrency import persist_homologation_bookkeeping_without_bump

    persist_homologation_bookkeeping_without_bump(db, current, hom_cfg)
    db.refresh(project)


@router.post("/projects/{project_id}/guided-flow/upload/{doc_kind}")
async def upload_guided_flow_document(
    project_id: str,
    doc_kind: GuidedUploadKind,
    request: Request,
    response: Response,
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
    from app.services.project_concurrency import (
        check_concurrency_or_replay,
        compute_payload_sha256,
        extract_concurrency_context,
        finalize_project_mutation,
        precheck_version_only,
        set_version_headers,
    )
    from app.services.utility_modules.neo_gd.evidence import safe_name

    cc = extract_concurrency_context(request)
    requested_fields = [f"uploads.{doc_kind}"]
    payload_sha = compute_payload_sha256(
        "documentos_concessionaria",
        {"doc_kind": doc_kind, "filename": file.filename or "", "replace_sha256": replace_sha256 or ""},
    )

    is_art = doc_kind == KIND
    is_evidence = doc_kind in ess_review.EVIDENCE.values()
    candidate = doc_kind.startswith("neo_") or doc_kind in retention.SHARED
    is_shared = doc_kind in SHARED_DOC_KINDS
    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    replay_pre = precheck_version_only(
        db, project, ctx, cc=cc, section="documentos_concessionaria", requested_fields=requested_fields, payload_sha256=payload_sha
    )
    if replay_pre is not None:
        prev_up = (_guided_state_raw(project).get("uploads") or {}).get(doc_kind) or {}
        set_version_headers(response, project, replayed=True)
        return {
            "doc_kind": doc_kind,
            "file_url": str(prev_up.get("file_url") or ""),
            "original_filename": str(prev_up.get("original_filename") or ""),
            "uploaded_at": str(prev_up.get("uploaded_at") or ""),
            "project_versao": str(project.versao),
        }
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
        # Só exige confirmação de substituição quando existe PDF atual.
        # Review órfão (sem anexo) exigia replace_sha256 de um arquivo que
        # não existe mais: deadlock sem saída pela UI (bug 6).
        if replace_sha256 and replace_sha256 != previous.get("sha256"):
            raise HTTPException(409, "Confirme a substituição do PDF atual antes de enviar.")
        if previous.get("sha256") and (project.art_config or {}).get("review") and not replace_sha256:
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
        replay = check_concurrency_or_replay(
            db,
            project,
            ctx,
            cc=cc,
            section="documentos_concessionaria",
            requested_fields=requested_fields,
            payload_sha256=payload_sha,
        )
        if replay is not None:
            delete_private_file(str(saved["storage_key"]), missing_ok=True)
            prev_up = (_guided_state_raw(project).get("uploads") or {}).get(doc_kind) or {}
            set_version_headers(response, project, replayed=True)
            return {
                "doc_kind": doc_kind,
                "file_url": str(prev_up.get("file_url") or ""),
                "original_filename": str(prev_up.get("original_filename") or ""),
                "uploaded_at": str(prev_up.get("uploaded_at") or ""),
                "project_versao": str(project.versao),
            }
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
        finalize_project_mutation(
            db,
            project,
            ctx,
            cc=cc,
            section="rt_art" if is_art else "documentos_concessionaria",
            changed_fields=requested_fields,
            payload_sha256=payload_sha,
        )
        db.commit()
    except Exception:
        db.rollback()
        key = str(saved["storage_key"])
        try:
            removed = delete_private_file(key, missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            current = get_owned_project_or_403(db, project_id, ctx, lock=True)
            if is_evidence:
                state = _guided_state_raw(current)
                state["ess_pending_deletes"] = [*state.get("ess_pending_deletes", []), key]
                ess_review.pending_deletes(current, state)
                hom_cfg = dict(current.homologation_config or {})
                hom_cfg["guided_flow"] = state
                _audit_cleanup(db, ctx, current, "ESS_DELETE_PENDING", key)
                from app.services.project_concurrency import persist_homologation_bookkeeping_without_bump

                persist_homologation_bookkeeping_without_bump(db, current, hom_cfg)
            else:
                enqueue_pending_purges(
                    db, ctx, current,
                    [{"storage_key": key, "doc_kind": doc_kind, "sha256": hashlib.sha256(saved["raw_bytes"]).hexdigest(), "reason": "upload_rollback_failed"}],
                    persist_without_bump=True,
                )
        raise
    if old_key:
        _retry_cleanup(db, ctx, project)
    drain_project_pending_purges(
        db,
        ctx,
        project_id,
        delete_fn=retention.delete_private_file if is_neo else delete_private_file,
    )
    set_version_headers(response, project)
    return {
        "doc_kind": doc_kind,
        "file_url": str(saved["file_url"]),
        "original_filename": str(saved["original_filename"]),
        "uploaded_at": uploaded_at,
        "project_versao": str(project.versao),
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
    x_confirm_free_project: str | None = Header(default=None, alias="X-Confirm-Free-Project"),
) -> Response:
    """Baixa PDF de conferência/transcrição para subetapas sem template oficial (bloqueado se houver erro grave)."""
    from app.models.integrador import Integrador, Usuario
    from app.services.entitlement_service import (
        commit_extraction_and_record,
        confirm_header_enabled,
        preflight_extraction_entitlement,
    )

    project = get_owned_project_or_403(db, project_id, ctx)
    confirm_free = confirm_header_enabled(x_confirm_free_project)
    integrador = db.get(Integrador, ctx.integrador_id)
    usuario = db.get(Usuario, ctx.usuario_id)
    preflight = preflight_extraction_entitlement(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    with metered_operation(db, ctx, "pdf"):
        dossier = evaluate_homologation_dossier(db, project, profile)
        require_export(dossier)
        flow = build_guided_flow_response(db, project, profile)
        pdf_bytes, filename = generate_module_conference_pdf(project, profile, flow, doc_id)

    db.commit()
    commit_extraction_and_record(
        db,
        project=project,
        integrador=integrador,
        usuario=usuario,
        preflight=preflight,
        extraction_type="module_conference_pdf",
        artifact_key=doc_id,
        payload_bytes=pdf_bytes,
        confirm_free_project=confirm_free,
        requires_dxf=False,
    )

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
