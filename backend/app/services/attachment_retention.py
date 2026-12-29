"""Retenção universal de anexos/fotos e fila auditável de expurgo para todas as concessionárias."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.audit_service import record_audit_log
from app.services.storage_service import delete_private_file, extract_storage_key_from_ref
from app.services.utility_modules.neo_gd.profiles import UPLOADS as NEO_UPLOADS

MAX_PREVIOUS = 5
SHARED_DOC_KINDS = frozenset({
    "identificacao_titular",
    "procuracao_assinada",
    "vista_frontal_padrao",
    "planta_situacao",
})
PHOTO_KINDS = frozenset({"entrance_photo", "breaker_photo"})
ALL_MANAGED_KINDS = frozenset(NEO_UPLOADS.keys()) | SHARED_DOC_KINDS | PHOTO_KINDS | {"art_assinada"}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def owns_project_key(project: Any, kind: str, key: Any) -> bool:
    """Confirma que a chave pertence ao tenant, projeto e categoria esperados."""
    if not isinstance(key, str) or not key:
        return False
    prefix = f"tenants/{project.integrador_id}/projetos/{project.id}/{kind}/"
    extension = "pdf" if kind in NEO_UPLOADS else "(pdf|jpg|jpeg|png|webp)"
    return bool(re.fullmatch(re.escape(prefix) + r"[a-f0-9]{32}\." + extension, key))


def _ref_from_entry(entry: Any) -> str | None:
    if isinstance(entry, str):
        return entry.strip() or None
    if isinstance(entry, dict):
        raw = entry.get("storage_key") or entry.get("file_url")
        return str(raw).strip() if raw else None
    return None


def collect_all_project_file_refs(project: Any) -> list[tuple[str, str]]:
    """Coleta todas as referências de arquivo ligadas ao projeto (vivos, históricos e filas pendentes)."""
    refs: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(kind: str, ref: Any) -> None:
        raw = _ref_from_entry(ref)
        if not raw:
            return
        dedupe = extract_storage_key_from_ref(raw) or raw
        if dedupe in seen:
            return
        seen.add(dedupe)
        refs.append((kind, raw))

    for att in list(getattr(project, "attachments", None) or []):
        add(str(getattr(att, "category", None) or "attachment"), getattr(att, "storage_key", None) or getattr(att, "file_url", None))

    hom_cfg = project.homologation_config or {}
    for photo_field, kind in (("entrance_photo_url", "entrance_photo"), ("breaker_photo_url", "breaker_photo")):
        add(kind, hom_cfg.get(photo_field))

    neo_photos = hom_cfg.get("neo_photos")
    if isinstance(neo_photos, dict):
        for kind, entry in neo_photos.items():
            add(str(kind), entry)

    for entry in hom_cfg.get("photo_history") or []:
        if isinstance(entry, dict):
            add(str(entry.get("doc_kind") or "photo"), entry)

    gf = hom_cfg.get("guided_flow")
    if isinstance(gf, dict):
        uploads = gf.get("uploads")
        if isinstance(uploads, dict):
            for kind, entry in uploads.items():
                add(str(kind), entry)
        for hist_key in ("art_history", "neo_history", "attachment_history"):
            for entry in gf.get(hist_key) or []:
                if isinstance(entry, dict):
                    add(str(entry.get("doc_kind") or hist_key), entry)
        for key in gf.get("ess_pending_deletes") or []:
            add("ess_pending", key)
        for entry in gf.get("pending_purges") or []:
            if isinstance(entry, dict):
                add(str(entry.get("doc_kind") or "pending_purge"), entry)
            else:
                add("pending_purge", entry)

    return refs


def cap_photo_history_with_evicted(
    cfg: dict[str, Any],
    doc_kind: str,
    entry: dict[str, Any],
    *,
    max_previous: int = MAX_PREVIOUS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Adiciona entrada ao photo_history mantendo no máximo max_previous itens por doc_kind e retorna excedentes."""
    history = [dict(x) for x in (cfg.get("photo_history") or []) if isinstance(x, dict)]
    history.append({"doc_kind": doc_kind, **entry})
    counts: Counter[str] = Counter()
    kept_rev: list[dict[str, Any]] = []
    evicted: list[dict[str, Any]] = []
    for item in reversed(history):
        kind = str(item.get("doc_kind") or "")
        counts[kind] += 1
        if counts[kind] <= max_previous:
            kept_rev.append(item)
        else:
            evicted.append(item)
    return list(reversed(kept_rev)), evicted


def cap_photo_history(
    cfg: dict[str, Any],
    doc_kind: str,
    entry: dict[str, Any],
    *,
    max_previous: int = MAX_PREVIOUS,
) -> list[dict[str, Any]]:
    """Adiciona entrada ao photo_history mantendo no máximo max_previous itens por doc_kind."""
    kept, _evicted = cap_photo_history_with_evicted(cfg, doc_kind, entry, max_previous=max_previous)
    return kept


def enqueue_evicted_photo_purges(
    db: Session,
    ctx: Any,
    project: Any,
    cfg: dict[str, Any],
    evicted: list[dict[str, Any]],
) -> bool:
    """Enfileira chaves privadas dos itens expulsos de photo_history em cfg['guided_flow']['pending_purges']."""
    if not evicted:
        return False
    protected: set[str] = set()
    for photo_field in ("entrance_photo_url", "breaker_photo_url"):
        raw = cfg.get(photo_field)
        if raw:
            key = extract_storage_key_from_ref(str(raw))
            if key:
                protected.add(key)
    for item in cfg.get("photo_history") or []:
        if isinstance(item, dict):
            ref = _ref_from_entry(item)
            if ref:
                key = extract_storage_key_from_ref(ref)
                if key:
                    protected.add(key)
    neo_photos = cfg.get("neo_photos")
    if isinstance(neo_photos, dict):
        for entry in neo_photos.values():
            if isinstance(entry, dict) and entry.get("storage_key"):
                protected.add(str(entry["storage_key"]))

    gf = dict(cfg.get("guided_flow") or {})
    queue = [dict(x) for x in (gf.get("pending_purges") or []) if isinstance(x, dict)]
    existing_keys = {str(x.get("storage_key") or "") for x in queue}
    queued_any = False
    for item in evicted:
        ref = _ref_from_entry(item)
        if not ref:
            continue
        key = extract_storage_key_from_ref(ref)
        kind = str(item.get("doc_kind") or "photo")
        if not key or key in protected or key in existing_keys or not owns_project_key(project, kind, key):
            continue
        existing_keys.add(key)
        sha256 = item.get("sha256")
        queue.append({
            "storage_key": key,
            "doc_kind": kind,
            "sha256": sha256,
            "reason": "photo_history_cap_exceeded",
            "audit_action": "ATTACHMENT_HISTORY_PURGED",
            "queued_at": _utcnow_iso(),
        })
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            ip=ctx.client_ip,
            acao="STORAGE_PURGE_PENDING",
            entidade="projeto",
            entidade_id=project.id,
            detalhes={"doc_kind": kind, "sha256": sha256, "reason": "photo_history_cap_exceeded"},
            commit=False,
        )
        queued_any = True
    if queued_any:
        gf["pending_purges"] = queue
        cfg["guided_flow"] = gf
    return queued_any


def archive_replaced_version(
    db: Session,
    ctx: Any,
    project: Any,
    state: dict[str, Any],
    previous: list[dict[str, Any]],
    *,
    history_key: str = "attachment_history",
    audit_action: str = "ATTACHMENT_HISTORY_PURGED",
    allowed_kinds: frozenset[str] | set[str] | None = None,
    delete_fn: Callable[..., bool] | None = None,
) -> None:
    """
    Mantém até MAX_PREVIOUS versões anteriores por doc_kind de forma atômica no banco
    (SEM I/O remoto sob lock). Versões excedentes entram em state['pending_purges'] para
    drenagem fora de lock por drain_project_pending_purges.
    """
    del delete_fn  # Mantido apenas por compatibilidade de assinatura; exclusão ocorre fora de lock.
    clean_prev = [item for item in previous if isinstance(item, dict) and item.get("storage_key")]
    if not clean_prev:
        return
    allowed = allowed_kinds if allowed_kinds is not None else ALL_MANAGED_KINDS
    history = [*list(state.get(history_key) or []), *clean_prev]
    counts: Counter[str] = Counter()
    kept: list[dict[str, Any]] = []
    expired: list[dict[str, Any]] = []
    for item in reversed(history):
        kind = str(item.get("doc_kind") or "")
        counts[kind] += 1
        (kept if counts[kind] <= MAX_PREVIOUS else expired).append(item)

    cfg = project.homologation_config or {}
    photos = cfg.get("neo_photos") if isinstance(cfg.get("neo_photos"), dict) else {}
    protected = {
        str(v.get("storage_key"))
        for v in [*kept, *(state.get("uploads") or {}).values(), *photos.values()]
        if isinstance(v, dict) and v.get("storage_key")
    }
    for photo_field in ("entrance_photo_url", "breaker_photo_url"):
        raw = cfg.get(photo_field)
        if raw:
            key = extract_storage_key_from_ref(str(raw))
            if key:
                protected.add(key)

    for item in expired:
        kind = str(item.get("doc_kind") or "")
        key = item.get("storage_key")
        if (
            kind not in allowed
            or key in protected
            or not owns_project_key(project, kind, key)
            or project.integrador_id != ctx.integrador_id
        ):
            raise HTTPException(409, "Referência de histórico inválida. Revise os anexos.")

    if expired:
        queue = [dict(x) for x in (state.get("pending_purges") or []) if isinstance(x, dict)]
        existing_keys = {str(x.get("storage_key") or "") for x in queue}
        for item in expired:
            key = str(item["storage_key"])
            if key in existing_keys:
                continue
            existing_keys.add(key)
            kind = str(item.get("doc_kind") or "attachment")
            sha256 = item.get("sha256")
            queue.append({
                "storage_key": key,
                "doc_kind": kind,
                "sha256": sha256,
                "reason": "history_cap_exceeded",
                "audit_action": audit_action,
                "queued_at": _utcnow_iso(),
            })
            record_audit_log(
                db,
                integrador_id=ctx.integrador_id,
                usuario_id=ctx.usuario_id,
                ip=ctx.client_ip,
                acao="STORAGE_PURGE_PENDING",
                entidade="projeto",
                entidade_id=project.id,
                detalhes={"doc_kind": kind, "sha256": sha256, "reason": "history_cap_exceeded"},
                commit=False,
            )
        state["pending_purges"] = queue
    state[history_key] = list(reversed(kept))


def enqueue_pending_purges(
    db: Session,
    ctx: Any,
    project: Any,
    items: list[dict[str, Any]],
    *,
    reason: str = "delete_failed",
    persist_without_bump: bool = False,
) -> None:
    """Registra falhas de exclusão física em fila auditável no projeto para retry seguro."""
    if not items:
        return
    hom_cfg = dict(project.homologation_config or {})
    gf = dict(hom_cfg.get("guided_flow") or {})
    queue = [dict(x) for x in (gf.get("pending_purges") or []) if isinstance(x, dict)]
    existing_keys = {str(x.get("storage_key") or "") for x in queue}

    for item in items:
        raw_ref = str(item.get("storage_key") or "").strip()
        if not raw_ref or raw_ref in existing_keys:
            continue
        existing_keys.add(raw_ref)
        kind = str(item.get("doc_kind") or "attachment")
        sha256 = item.get("sha256")
        entry: dict[str, Any] = {
            "storage_key": raw_ref,
            "doc_kind": kind,
            "sha256": sha256,
            "reason": str(item.get("reason") or reason),
            "queued_at": _utcnow_iso(),
        }
        if item.get("audit_action"):
            entry["audit_action"] = str(item["audit_action"])
        queue.append(entry)
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            ip=ctx.client_ip,
            acao="STORAGE_PURGE_PENDING",
            entidade="projeto",
            entidade_id=project.id,
            detalhes={"doc_kind": kind, "sha256": sha256, "reason": str(item.get("reason") or reason)},
            commit=False,
        )

    gf["pending_purges"] = queue
    hom_cfg["guided_flow"] = gf
    if persist_without_bump:
        from app.services.project_concurrency import persist_homologation_bookkeeping_without_bump

        persist_homologation_bookkeeping_without_bump(db, project, hom_cfg)
    else:
        project.homologation_config = hom_cfg


def _protected_live_keys(project: Any) -> set[str]:
    cfg = project.homologation_config or {}
    protected: set[str] = set()
    for photo_field in ("entrance_photo_url", "breaker_photo_url"):
        raw = cfg.get(photo_field)
        if raw:
            key = extract_storage_key_from_ref(str(raw))
            if key:
                protected.add(key)
    neo_photos = cfg.get("neo_photos")
    if isinstance(neo_photos, dict):
        for entry in neo_photos.values():
            if isinstance(entry, dict) and entry.get("storage_key"):
                protected.add(str(entry["storage_key"]))
    gf = cfg.get("guided_flow")
    if isinstance(gf, dict):
        for entry in (gf.get("uploads") or {}).values():
            if isinstance(entry, dict) and entry.get("storage_key"):
                protected.add(str(entry["storage_key"]))
        for hist_key in ("art_history", "neo_history", "attachment_history"):
            for entry in gf.get(hist_key) or []:
                if isinstance(entry, dict) and entry.get("storage_key"):
                    protected.add(str(entry["storage_key"]))
    return protected


def _record_purge_done_audits(
    db: Session,
    ctx: Any,
    project_id: str,
    purged_items: list[dict[str, Any]],
) -> None:
    for item in purged_items:
        detalhes = {"doc_kind": item.get("doc_kind"), "sha256": item.get("sha256")}
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            ip=ctx.client_ip,
            acao="STORAGE_PURGE_DONE",
            entidade="projeto",
            entidade_id=project_id,
            detalhes=detalhes,
            commit=False,
        )
        extra_action = item.get("audit_action")
        if extra_action and extra_action != "STORAGE_PURGE_DONE":
            record_audit_log(
                db,
                integrador_id=ctx.integrador_id,
                usuario_id=ctx.usuario_id,
                ip=ctx.client_ip,
                acao=str(extra_action),
                entidade="projeto",
                entidade_id=project_id,
                detalhes=detalhes,
                commit=False,
            )


def drain_pending_purges(
    db: Session,
    ctx: Any,
    project: Any,
    *,
    delete_fn: Callable[..., bool] | None = None,
) -> list[dict[str, Any]]:
    """Tenta concluir exclusões pendentes (chamar fora de lock de projeto). Retorna as que ainda falharam."""
    deleter = delete_fn or delete_private_file
    gf = (project.homologation_config or {}).get("guided_flow") or {}
    queue = [dict(x) for x in (gf.get("pending_purges") or []) if isinstance(x, dict) and x.get("storage_key")]
    if not queue:
        return []
    protected = _protected_live_keys(project)
    succeeded: set[str] = set()
    purged_items: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for item in queue:
        key = str(item["storage_key"])
        norm_key = extract_storage_key_from_ref(key) or key
        if key in protected or norm_key in protected:
            succeeded.add(key)
            continue
        try:
            removed = deleter(key, missing_ok=True)
        except Exception:
            removed = False
        if removed:
            succeeded.add(key)
            purged_items.append(item)
        else:
            failed.append(item)

    if succeeded:
        hom_cfg = dict(project.homologation_config or {})
        gf_upd = dict(hom_cfg.get("guided_flow") or {})
        gf_upd["pending_purges"] = [
            x for x in (gf_upd.get("pending_purges") or [])
            if isinstance(x, dict) and str(x.get("storage_key") or "") not in succeeded
        ]
        hom_cfg["guided_flow"] = gf_upd
        project.homologation_config = hom_cfg
        _record_purge_done_audits(db, ctx, project.id, purged_items)
    return failed


def drain_project_pending_purges(
    db: Session,
    ctx: Any,
    project_id: str,
    *,
    delete_fn: Callable[..., bool] | None = None,
) -> list[dict[str, Any]]:
    """
    Caller de produção lock-free: lê a fila sem lock, encerra transação antes do I/O remoto,
    remove os arquivos fora de lock e re-adquire lock apenas para limpar os itens concluídos e auditar.
    """
    from app.core.auth import get_owned_project_or_403

    deleter = delete_fn or delete_private_file
    project = get_owned_project_or_403(db, project_id, ctx, lock=False)
    gf = (project.homologation_config or {}).get("guided_flow") or {}
    queue = [dict(x) for x in (gf.get("pending_purges") or []) if isinstance(x, dict) and x.get("storage_key")]
    protected = _protected_live_keys(project)
    db.rollback()
    if not queue:
        return []

    succeeded: set[str] = set()
    purged_items: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for item in queue:
        key = str(item["storage_key"])
        norm_key = extract_storage_key_from_ref(key) or key
        if key in protected or norm_key in protected:
            succeeded.add(key)
            continue
        try:
            removed = deleter(key, missing_ok=True)
        except Exception:
            removed = False
        if removed:
            succeeded.add(key)
            purged_items.append(item)
        else:
            failed.append(item)

    if succeeded:
        db.expire_all()
        locked = get_owned_project_or_403(db, project_id, ctx, lock=True)
        hom_cfg = dict(locked.homologation_config or {})
        gf_upd = dict(hom_cfg.get("guided_flow") or {})
        current_queue = [dict(x) for x in (gf_upd.get("pending_purges") or []) if isinstance(x, dict)]
        still_present = {str(x.get("storage_key") or "") for x in current_queue}
        to_audit = [item for item in purged_items if str(item["storage_key"]) in still_present]
        gf_upd["pending_purges"] = [
            x for x in current_queue if str(x.get("storage_key") or "") not in succeeded
        ]
        hom_cfg["guided_flow"] = gf_upd
        _record_purge_done_audits(db, ctx, locked.id, to_audit)
        from app.services.project_concurrency import persist_homologation_bookkeeping_without_bump

        persist_homologation_bookkeeping_without_bump(db, locked, hom_cfg)
    return failed
