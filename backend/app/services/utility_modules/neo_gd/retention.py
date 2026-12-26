"""Versões privadas de anexos Elektro. Não persistir dados livres na auditoria."""
from collections import Counter

from fastapi import HTTPException

from app.services.audit_service import record_audit_log
from app.services.storage_service import delete_private_file

from .evidence import owns_key
from .profiles import UPLOADS
from .validation import state_for

MAX_PREVIOUS = 5
SHARED = {"identificacao_titular", "procuracao_assinada"}
PHOTOS = {"entrance_photo", "breaker_photo"}


def upload_version(project, kind):
    if project.anonimizado_lgpd:
        raise HTTPException(409, "Projeto anonimizado.")
    if kind in PHOTOS:
        files = (project.homologation_config or {}).get("neo_photos", {})
    else:
        files = state_for(project).get("uploads", {})
    current = files.get(kind, {})
    return (project.updated_at, project.utility_company, project.uc_number,
            current.get("storage_key"), current.get("sha256"))


def archive(db, ctx, project, state, previous):
    """Manter os cinco últimos por tipo inclusive ao arquivar por troca de empresa."""
    history = [*state.get("neo_history", []), *previous]
    counts = Counter()
    kept, expired = [], []
    for item in reversed(history):
        kind = item.get("doc_kind")
        counts[kind] += 1
        (kept if counts[kind] <= MAX_PREVIOUS else expired).append(item)

    photos = (project.homologation_config or {}).get("neo_photos", {})
    protected = {v.get("storage_key") for v in [*kept, *state.get("uploads", {}).values(), *photos.values()]}
    for item in expired:
        kind, key = item.get("doc_kind"), item.get("storage_key")
        if (kind not in UPLOADS.keys() | SHARED | PHOTOS or key in protected
                or not owns_key(project, kind, key) or project.integrador_id != ctx.integrador_id):
            raise HTTPException(409, "Referência de histórico inválida. Revise os anexos.")
    for item in expired:
        try:
            removed = delete_private_file(item["storage_key"], missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            raise HTTPException(503, "Falha ao expurgar a versão anterior. Anexo atual preservado.")
        record_audit_log(
            db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, ip=ctx.client_ip,
            acao="NEO_HISTORY_PURGED", entidade="projeto", entidade_id=project.id,
            detalhes={"doc_kind": item["doc_kind"], "sha256": item.get("sha256")}, commit=False,
        )
    state["neo_history"] = list(reversed(kept))
