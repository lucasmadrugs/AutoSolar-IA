from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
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
from app.schemas.art import ArtConfigInput, ArtDraftResponse
from app.services.art_evidence import reuse_verified_pdf
from app.services.art_service import build_art_draft
from app.services.audit_service import record_audit_log
from app.services.engineering_engine import compute_engineering_result

router = APIRouter(prefix="/projects", tags=["Conferência de ART/TRT"])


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


def _draft(project, db, ctx, override=None, *, check_file: bool = False):
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    eng = compute_engineering_result(project, db=db)
    return build_art_draft(project, profile, override, eng=eng, check_file=check_file)


@router.get("/{project_id}/art", response_model=ArtDraftResponse)
def get_project_art_draft(
    project_id: str,
    verify_integrity: bool = False,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    return _draft(get_owned_project_or_403(db, project_id, ctx), db, ctx, check_file=verify_integrity)


@router.post("/{project_id}/art/preview", response_model=ArtDraftResponse)
def preview_project_art_draft(
    project_id: str,
    payload: ArtConfigInput,
    verify_integrity: bool = False,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    return _draft(get_owned_project_or_403(db, project_id, ctx), db, ctx, payload, check_file=verify_integrity)


@router.put("/{project_id}/art/config", response_model=ArtDraftResponse)
@reuse_verified_pdf()
def save_project_art_config(
    project_id: str,
    payload: ArtConfigInput,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    from app.services.art_evidence import attachment, verified_bytes

    if payload.confirm_review:
        # Leitura remota / verificação de bytes ocorre estritamente fora do lock de projeto.
        unlocked = get_owned_project_or_403(db, project_id, ctx, lock=False)
        if unlocked.anonimizado_lgpd:
            raise HTTPException(422, "Projeto anonimizado.")
        meta_unlocked = attachment(unlocked)
        if not meta_unlocked or payload.review_sha256 != meta_unlocked.get("sha256"):
            raise HTTPException(409, "O projeto ou o PDF mudou. Reabra a conferência.")
        if verified_bytes(unlocked) is None:
            raise HTTPException(422, "Arquivo antigo, ausente ou alterado. Anexe novamente o PDF emitido.")
        db.rollback()
        db.expire_all()

    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    if project.anonimizado_lgpd:
        raise HTTPException(422, "Projeto anonimizado.")
    cfg = dict(project.art_config or {})
    if "activity_description" in payload.model_fields_set:
        cfg["activity_description"] = payload.activity_description
    for key in ("protocol_number", "validation_code", "latitude", "longitude"):
        if key in payload.model_fields_set:
            value = (getattr(payload, key) or "").strip()
            if value != cfg.get(key, ""):
                if payload.confirm_review:
                    raise HTTPException(409, "A identificação mudou. Salve e confira os dados novamente.")
                cfg.pop("review", None)
            cfg[key] = value
    project.art_config = cfg
    draft = _draft(project, db, ctx, check_file=False)
    check = draft.review
    if payload.confirm_review:
        if payload.review_sha256 != check["sha256"] or payload.review_fingerprint != check["fingerprint"]:
            raise HTTPException(409, "O projeto ou o PDF mudou. Reabra a conferência.")
        if not check["can_confirm"]:
            raise HTTPException(422, check["message"])
        required = check["required_attestations"]
        if set(payload.attested_items) != set(required):
            raise HTTPException(422, "Confira e marque cada item do PDF antes de confirmar.")
        project.art_config = {
            **cfg,
            "review": {
                "sha256": check["sha256"],
                "fingerprint": check["fingerprint"],
                "user_id": ctx.usuario_id,
                "attested_items": required,
                "at": datetime.now(timezone.utc).isoformat(),
            },
        }
        draft = _draft(project, db, ctx, check_file=False)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        ip=ctx.client_ip,
        acao="ART_REVIEW" if payload.confirm_review else "ART_METADATA",
        entidade="projeto",
        entidade_id=project.id,
        detalhes={
            "sha256": check["sha256"],
            "state": draft.review["state"],
            "attested_items": draft.review["attested_items"],
            "reviewed_at": draft.review["reviewed_at"],
        },
        commit=False,
    )
    db.commit()
    return draft
