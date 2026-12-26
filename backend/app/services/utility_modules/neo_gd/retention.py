"""Versões privadas de anexos Elektro. Delega ao módulo universal de retenção."""
from fastapi import HTTPException

from app.services.attachment_retention import (
    MAX_PREVIOUS,
    PHOTO_KINDS as PHOTOS,
    archive_replaced_version,
)
from app.services.storage_service import delete_private_file

from .profiles import UPLOADS
from .validation import state_for

SHARED = {"identificacao_titular", "procuracao_assinada"}


def upload_version(project, kind):
    if project.anonimizado_lgpd:
        raise HTTPException(409, "Projeto anonimizado.")
    if kind in PHOTOS:
        files = (project.homologation_config or {}).get("neo_photos", {})
    else:
        files = state_for(project).get("uploads", {})
    current = files.get(kind, {})
    return (
        project.updated_at,
        project.utility_company,
        project.uc_number,
        current.get("storage_key"),
        current.get("sha256"),
    )


def archive(db, ctx, project, state, previous):
    """Mantém até cinco versões anteriores por tipo inclusive ao arquivar por troca de empresa."""
    archive_replaced_version(
        db,
        ctx,
        project,
        state,
        previous,
        history_key="neo_history",
        audit_action="NEO_HISTORY_PURGED",
        allowed_kinds=frozenset(UPLOADS.keys()) | SHARED | PHOTOS,
        delete_fn=delete_private_file,
    )
