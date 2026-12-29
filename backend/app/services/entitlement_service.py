"""Livro de concessões por CNPJ, trava de identidade com deriva acumulada, extrações e sinais antifraude."""
from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Final

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security_crypto import _resolve_fernet_key_bytes, normalize_cpf_cnpj
from app.models.entitlement import (
    EntitlementConsumptionSignal,
    EntitlementLedgerEvent,
    ExtractionLedgerEvent,
    ProjectIdentitySnapshot,
)
from app.models.integrador import Integrador, Usuario
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.services.admin_validators import mask_cnpj_lgpd
from app.services.audit_service import record_audit_log
from app.services.concessionarias_rules import resolve_utility_key
from app.services.quota_service import lock_budget
from app.services.session_service import revoke_all_user_sessions

BASE_FREE_PROJECTS_PER_CNPJ: Final[int] = 1
GRANT_EVENT_TYPES: Final[frozenset[str]] = frozenset(
    {"grant_beta_invite", "grant_extra_free_project", "grant_access_window"}
)
SIGNAL_LABELS: Final[dict[str, str]] = {
    "rt_registration": "Mesmo registro do RT",
    "responsible_phone": "Mesmo telefone do responsável",
    "responsible_email": "Mesmo e-mail do responsável",
}
EVENT_LABELS: Final[dict[str, str]] = {
    "consume_free_project": "Projeto grátis consumido",
    "designate_free_project": "Projeto grátis designado (pré-extração)",
    "grant_beta_invite": "Convite beta concedido",
    "grant_extra_free_project": "Projeto grátis extra concedido",
    "grant_access_window": "Período de uso liberado",
    "revoke_grant": "Concessão revogada",
    "suspend_company": "Empresa suspensa",
    "reactivate_company": "Empresa reativada",
    "suspend_user": "Usuário suspenso",
    "reactivate_user": "Usuário reativado",
    "correction_note": "Nota de correção",
}
EXTRACTION_LABELS: Final[dict[str, str]] = {
    "cad_dxf": "Diagrama unifilar DXF",
    "cad_svg": "Diagrama unifilar SVG",
    "homologation_document": "Documento de homologação",
    "dossier_zip": "Dossiê ZIP",
    "dossier_unified_pdf": "Dossiê PDF unificado",
    "module_conference_pdf": "Resumo de conferência da concessionária",
    "proposal_pdf": "Proposta comercial PDF",
}
DRIFT_FIELD_LABELS: Final[dict[str, str]] = {
    "uc": "número da UC",
    "holder_doc": "documento do titular",
    "holder_name": "nome do titular",
    "utility_company": "concessionária",
    "address": "endereço da instalação",
    "coords": "coordenadas",
}
PREVIEW_WATERMARK_TEXT: Final[str] = "PRÉVIA · AUTOSOLAR IA"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _hmac_domain(domain: str, value: str) -> str:
    key = hashlib.sha256(f"{domain}::".encode("utf-8") + _resolve_fernet_key_bytes()).digest()
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()


def hash_entitlement_cnpj(cnpj: str) -> str:
    digits = normalize_cpf_cnpj(cnpj)
    if not digits:
        return ""
    return _hmac_domain("entitlement-cnpj-v1", digits)


def hash_identity_field(kind: str, value: str) -> str:
    if not value:
        return ""
    return _hmac_domain(f"entitlement-identity-{kind}-v1", value)


def hash_fraud_signal(signal_type: str, value: str) -> str:
    if not value:
        return ""
    return _hmac_domain(f"entitlement-signal-{signal_type}-v1", value)


def _unverified_key(integrador_id: str) -> str:
    # Prefixo impede colisão com digests hexadecimais de 64 caracteres de CNPJs verificados.
    return f"unverified:{integrador_id}"


def _detail_payload(code: str, message: str, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"code": code, "message": message}
    payload.update(extra)
    return payload


@dataclass(frozen=True)
class CompanyCnpjResolution:
    status: str  # verified | missing | divergent | invalid
    cnpj: str
    cnpj_hash: str
    cnpj_masked: str | None


def resolve_company_cnpj(db: Session, integrador: Integrador) -> CompanyCnpjResolution:
    profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador.id))
    raw_values = (integrador.cnpj, profile.cnpj if profile else "")
    normalized = {normalize_cpf_cnpj(raw) for raw in raw_values}
    normalized.discard("")
    if not normalized:
        return CompanyCnpjResolution("missing", "", "", None)
    if len(normalized) > 1:
        return CompanyCnpjResolution("divergent", "", "", None)
    cnpj = next(iter(normalized))
    if len(cnpj) != 14 or len(set(cnpj)) == 1:
        return CompanyCnpjResolution("invalid", "", "", mask_cnpj_lgpd(cnpj))
    return CompanyCnpjResolution("verified", cnpj, hash_entitlement_cnpj(cnpj), mask_cnpj_lgpd(cnpj))


def _cnpj_error(resolution: CompanyCnpjResolution) -> HTTPException:
    if resolution.status == "divergent":
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=_detail_payload(
                "CNPJ_DIVERGENT",
                "O CNPJ do cadastro da empresa está diferente do CNPJ do perfil técnico. Alinhe os dois para extrair arquivos.",
            ),
        )
    if resolution.status == "invalid":
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=_detail_payload(
                "CNPJ_INVALID",
                "O CNPJ cadastrado para a integradora é inválido. Corrija o CNPJ antes de extrair arquivos.",
            ),
        )
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=_detail_payload(
            "CNPJ_REQUIRED",
            "Cadastre o CNPJ válido da integradora no perfil da empresa antes de usar ou extrair arquivos.",
        ),
    )


@dataclass(frozen=True)
class ProjectIdentityDigest:
    uc_hash: str
    holder_doc_hash: str
    holder_name_hash: str
    utility_company_norm: str
    address_hash: str
    coords_hash: str


def _normalize_uc(raw: str | None) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    digits = re.sub(r"\D+", "", cleaned)
    if digits:
        return digits.lstrip("0") or "0"
    return re.sub(r"[^A-Za-z0-9]+", "", cleaned).upper()


def _normalize_text(raw: str | None) -> str:
    return re.sub(r"\s+", " ", (raw or "").strip()).casefold()


def _extract_coords_norm(project: Project) -> str:
    for container in (project.homologation_config, project.canonical_data):
        if not isinstance(container, dict):
            continue
        for lat_key, lng_key in (("latitude", "longitude"), ("lat", "lng"), ("site_lat", "site_lng")):
            lat = container.get(lat_key)
            lng = container.get(lng_key)
            try:
                if lat not in (None, "") and lng not in (None, ""):
                    return f"{float(lat):.5f},{float(lng):.5f}"
            except (TypeError, ValueError):
                continue
        nested = container.get("location") or container.get("coordenadas") or container.get("coordinates")
        if isinstance(nested, dict):
            lat = nested.get("lat", nested.get("latitude"))
            lng = nested.get("lng", nested.get("longitude"))
            try:
                if lat not in (None, "") and lng not in (None, ""):
                    return f"{float(lat):.5f},{float(lng):.5f}"
            except (TypeError, ValueError):
                continue
    return ""


def compute_project_identity(project: Project) -> ProjectIdentityDigest:
    canonical = project.canonical_data if isinstance(project.canonical_data, dict) else {}
    uc_raw = project.uc_number or str(canonical.get("uc_number") or canonical.get("uc") or "")
    doc_raw = project.client_document or str(canonical.get("client_document") or canonical.get("titular_documento") or "")
    name_raw = project.client_name or str(canonical.get("client_name") or canonical.get("titular_nome") or "")
    addr_raw = project.installation_address or str(canonical.get("installation_address") or canonical.get("endereco") or "")
    utility_raw = project.utility_company or str(canonical.get("utility_company") or "")
    utility_norm = (resolve_utility_key(utility_raw) or utility_raw.strip().lower())[:80]
    coords_norm = _extract_coords_norm(project)
    return ProjectIdentityDigest(
        uc_hash=hash_identity_field("uc", _normalize_uc(uc_raw)),
        holder_doc_hash=hash_identity_field("holder_doc", normalize_cpf_cnpj(doc_raw)),
        holder_name_hash=hash_identity_field("holder_name", _normalize_text(name_raw)),
        utility_company_norm=utility_norm,
        address_hash=hash_identity_field("address", _normalize_text(addr_raw)),
        coords_hash=hash_identity_field("coords", coords_norm),
    )


def evaluate_identity_drift(
    snapshot: ProjectIdentitySnapshot,
    current: ProjectIdentityDigest,
) -> tuple[list[str], bool]:
    """Compara a identidade atual contra a foto imutável original (deriva acumulada)."""
    drift_fields: list[str] = []
    if current.uc_hash != snapshot.uc_hash:
        drift_fields.append("uc")
    if current.holder_doc_hash != snapshot.holder_doc_hash:
        drift_fields.append("holder_doc")
    if current.holder_name_hash != snapshot.holder_name_hash:
        drift_fields.append("holder_name")
    if current.utility_company_norm != snapshot.utility_company_norm:
        drift_fields.append("utility_company")
    if current.address_hash != snapshot.address_hash:
        drift_fields.append("address")
    if current.coords_hash != snapshot.coords_hash:
        drift_fields.append("coords")

    uc_changed = current.uc_hash != snapshot.uc_hash
    holder_doc_changed = current.holder_doc_hash != snapshot.holder_doc_hash
    holder_name_changed = current.holder_name_hash != snapshot.holder_name_hash
    # Se a foto original já tinha documento, ele governa a identidade do titular;
    # se não tinha documento na foto, a troca de nome conta como troca do titular.
    holder_changed = holder_doc_changed if snapshot.holder_doc_hash else holder_name_changed
    blocked = uc_changed and holder_changed
    return drift_fields, blocked


@dataclass(frozen=True)
class CompanyEntitlementSummary:
    base_free_total: int
    extra_free_granted: int
    free_slots_total: int
    free_slots_used: int
    free_slots_remaining: int
    consumed_project_ids: list[str]
    consumed_sources: dict[str, str]
    designated_project_id: str | None
    has_active_access_window: bool
    active_access_window_expires_at: datetime | None
    has_beta_invite: bool
    revoked_event_ids: frozenset[str]


def get_company_entitlement_summary(
    svc: Session,
    cnpj_hash: str,
    *,
    now: datetime | None = None,
) -> CompanyEntitlementSummary:
    ref_now = _as_utc(now) or _utcnow()
    if not cnpj_hash:
        return CompanyEntitlementSummary(
            base_free_total=BASE_FREE_PROJECTS_PER_CNPJ,
            extra_free_granted=0,
            free_slots_total=BASE_FREE_PROJECTS_PER_CNPJ,
            free_slots_used=0,
            free_slots_remaining=0,
            consumed_project_ids=[],
            consumed_sources={},
            designated_project_id=None,
            has_active_access_window=False,
            active_access_window_expires_at=None,
            has_beta_invite=False,
            revoked_event_ids=frozenset(),
        )
    events = svc.scalars(
        select(EntitlementLedgerEvent)
        .where(EntitlementLedgerEvent.cnpj_hash == cnpj_hash)
        .order_by(EntitlementLedgerEvent.created_at.asc(), EntitlementLedgerEvent.id.asc())
    ).all()
    revoked_ids = frozenset(
        ev.reference_event_id for ev in events if ev.event_type == "revoke_grant" and ev.reference_event_id
    )
    extra_free = 0
    consumed_ids: list[str] = []
    consumed_sources: dict[str, str] = {}
    last_designated: str | None = None
    active_window = False
    max_window_exp: datetime | None = None
    has_beta = False

    for ev in events:
        if ev.event_type == "grant_extra_free_project" and ev.id not in revoked_ids:
            extra_free += 1
        elif ev.event_type == "grant_access_window" and ev.id not in revoked_ids:
            exp = _as_utc(ev.expires_at)
            if exp is None or exp > ref_now:
                active_window = True
                if exp is not None and (max_window_exp is None or exp > max_window_exp):
                    max_window_exp = exp
        elif ev.event_type == "grant_beta_invite" and ev.id not in revoked_ids:
            exp = _as_utc(ev.expires_at)
            if exp is None or exp > ref_now:
                has_beta = True
        elif ev.event_type == "designate_free_project" and ev.project_id:
            last_designated = ev.project_id
        elif ev.event_type == "consume_free_project":
            idx = len(consumed_ids)
            if ev.project_id and ev.project_id not in consumed_sources:
                consumed_sources[ev.project_id] = "free_project" if idx == 0 else "extra_free_project"
                consumed_ids.append(ev.project_id)
            elif not ev.project_id:
                consumed_ids.append("")

    total = BASE_FREE_PROJECTS_PER_CNPJ + extra_free
    used = len(consumed_ids)
    remaining = max(0, total - used)
    pending_designated = (
        last_designated
        if remaining > 0 and last_designated and last_designated not in consumed_sources
        else None
    )
    return CompanyEntitlementSummary(
        base_free_total=BASE_FREE_PROJECTS_PER_CNPJ,
        extra_free_granted=extra_free,
        free_slots_total=total,
        free_slots_used=used,
        free_slots_remaining=remaining,
        consumed_project_ids=[pid for pid in consumed_ids if pid],
        consumed_sources=consumed_sources,
        designated_project_id=pending_designated,
        has_active_access_window=active_window,
        active_access_window_expires_at=max_window_exp,
        has_beta_invite=has_beta,
        revoked_event_ids=revoked_ids,
    )


def get_effective_suspension(
    integrador: Integrador | None,
    usuario: Usuario | None,
    *,
    for_login: bool = False,
) -> tuple[str | None, str | None]:
    """Retorna (scope, reason_public) se a empresa ou usuário estiver suspenso para o escopo pedido."""
    candidates: list[tuple[str | None, str | None, str]] = []
    if integrador is not None:
        candidates.append((integrador.suspension_scope, integrador.suspension_reason_public, "empresa"))
    if usuario is not None:
        candidates.append((usuario.suspension_scope, usuario.suspension_reason_public, "conta"))
    for scope, reason, label in candidates:
        if scope == "login":
            return scope, reason or f"Esta {label} está suspensa temporariamente."
        if not for_login and scope == "extraction":
            return scope, reason or f"A extração de arquivos desta {label} está suspensa temporariamente."
    return None, None


def _raise_suspended(scope: str, reason_public: str | None) -> None:
    suffix = f" Motivo informado: {reason_public}" if reason_public else ""
    if scope == "login":
        message = f"Acesso temporariamente suspenso pelo administrador da plataforma.{suffix}"
    else:
        message = (
            f"Extração de arquivos temporariamente suspensa. Seus projetos e rascunhos continuam preservados.{suffix}"
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload("ACCOUNT_SUSPENDED", message, suspension_scope=scope),
    )


def should_watermark_project_preview(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
) -> bool:
    """Prévia na tela é sempre livre; leva marca d'água até o projeto possuir direito de extração."""
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        if company is None:
            return True
        resolution = resolve_company_cnpj(svc, company)
        if resolution.status != "verified":
            return True
        summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
        if project.id in summary.consumed_sources:
            return False
        if summary.has_active_access_window:
            return False
        return True


def _build_project_status_with_session(
    svc: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario | None,
) -> dict[str, Any]:
    company = svc.get(Integrador, integrador.id) or integrador
    user_row = svc.get(Usuario, usuario.id) if usuario is not None else None
    susp_scope, susp_reason = get_effective_suspension(company, user_row, for_login=False)
    resolution = resolve_company_cnpj(svc, company)
    summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
    snapshot = svc.scalar(
        select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == project.id)
    )
    drift_fields: list[str] = []
    drift_blocked = False
    if snapshot is not None:
        current = compute_project_identity(project)
        drift_fields, drift_blocked = evaluate_identity_drift(snapshot, current)

    is_consumed = project.id in summary.consumed_sources
    is_designated = summary.designated_project_id == project.id
    preview_watermark = not (is_consumed or summary.has_active_access_window)
    can_designate = (
        resolution.status == "verified"
        and not is_consumed
        and not summary.has_active_access_window
        and summary.free_slots_remaining > 0
    )

    blocked_code: str | None = None
    blocked_message: str | None = None
    requires_confirm = False
    can_extract = False

    if susp_scope is not None:
        blocked_code = "ACCOUNT_SUSPENDED"
        blocked_message = (
            f"Extração de arquivos temporariamente suspensa. Motivo informado: {susp_reason}"
            if susp_reason
            else "Extração de arquivos temporariamente suspensa."
        )
    elif resolution.status != "verified":
        exc = _cnpj_error(resolution)
        blocked_code = exc.detail["code"]
        blocked_message = exc.detail["message"]
    elif drift_blocked:
        blocked_code = "IDENTITY_DRIFT_BLOCKED"
        blocked_message = (
            "Este projeto já foi extraído para outro titular e outra unidade consumidora. "
            "Para um novo cliente, crie um novo projeto. Seu rascunho continua editável aqui."
        )
    elif is_consumed or summary.has_active_access_window:
        can_extract = True
    elif summary.free_slots_remaining > 0:
        can_extract = True
        requires_confirm = True
    else:
        blocked_code = "FREE_QUOTA_EXHAUSTED"
        blocked_message = (
            "O projeto grátis deste CNPJ já foi utilizado em outro projeto. "
            "Rascunhos e prévias com marca d'água continuam livres; para extrair novos arquivos, "
            "solicite uma concessão ao suporte ou aguarde a modalidade contratada."
        )

    return {
        "project_id": project.id,
        "cnpj_status": resolution.status,
        "cnpj_verified": resolution.status == "verified",
        "base_free_total": summary.base_free_total,
        "extra_free_granted": summary.extra_free_granted,
        "free_slots_total": summary.free_slots_total,
        "free_slots_used": summary.free_slots_used,
        "free_slots_remaining": summary.free_slots_remaining,
        "has_active_access_window": summary.has_active_access_window,
        "active_access_window_expires_at": summary.active_access_window_expires_at,
        "has_beta_invite": summary.has_beta_invite,
        "is_consumed_project": is_consumed,
        "is_designated_project": is_designated,
        "designated_project_id": summary.designated_project_id,
        "can_designate_here": can_designate,
        "can_extract_now": can_extract,
        "requires_free_confirmation": requires_confirm,
        "preview_watermark_required": preview_watermark,
        "identity_snapshot_exists": snapshot is not None,
        "identity_drift_fields": drift_fields,
        "identity_drift_blocked": drift_blocked,
        "suspension_scope": susp_scope,
        "suspension_reason_public": susp_reason,
        "blocked_code": blocked_code,
        "blocked_message": blocked_message,
    }


def get_project_entitlement_status(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario | None = None,
) -> dict[str, Any]:
    with Session(db.get_bind(), autoflush=False) as svc:
        return _build_project_status_with_session(svc, project=project, integrador=integrador, usuario=usuario)


def designate_free_project(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario,
) -> dict[str, Any]:
    """Permite escolher/trocar o projeto designado antes da primeira extração."""
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        user_row = svc.get(Usuario, usuario.id)
        if company is None or user_row is None:
            raise HTTPException(status_code=404, detail="Empresa ou usuário não encontrado.")
        susp_scope, susp_reason = get_effective_suspension(company, user_row, for_login=False)
        if susp_scope is not None:
            _raise_suspended(susp_scope, susp_reason)
        resolution = resolve_company_cnpj(svc, company)
        if resolution.status != "verified":
            raise _cnpj_error(resolution)

        lock_budget(svc, resolution.cnpj_hash, "entitlement")
        summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
        if project.id in summary.consumed_sources:
            return _build_project_status_with_session(svc, project=project, integrador=company, usuario=user_row)
        if summary.free_slots_remaining <= 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=_detail_payload(
                    "FREE_QUOTA_EXHAUSTED",
                    "Este CNPJ não possui projeto grátis disponível para designação.",
                ),
            )
        if summary.designated_project_id != project.id:
            svc.add(
                EntitlementLedgerEvent(
                    cnpj_hash=resolution.cnpj_hash,
                    event_type="designate_free_project",
                    integrador_id=company.id,
                    usuario_id=user_row.id,
                    project_id=project.id,
                    actor_usuario_id=user_row.id,
                    reason="Designação pré-extração do projeto grátis pela integradora.",
                    metadata_json={"previous_project_id": summary.designated_project_id},
                )
            )
            svc.commit()
        return _build_project_status_with_session(svc, project=project, integrador=company, usuario=user_row)


@dataclass(frozen=True)
class ExtractionPreflight:
    cnpj_hash: str
    entitlement_source: str
    will_consume: bool
    current_identity: ProjectIdentityDigest
    drift_fields: list[str]
    existing_snapshot_id: str | None


def _raise_drift_blocked(drift_fields: list[str]) -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload(
            "IDENTITY_DRIFT_BLOCKED",
            "O projeto grátis já foi utilizado para outro titular e outra unidade consumidora. "
            "Para um novo cliente, crie um novo projeto. Seu rascunho continua editável aqui.",
            drift_fields=drift_fields,
        ),
    )


def _raise_confirm_free(project_id: str, designated_project_id: str | None, is_extra: bool) -> None:
    switching = bool(designated_project_id and designated_project_id != project_id)
    if is_extra:
        msg = (
            "Você tem um projeto grátis extra disponível para este CNPJ. "
            "Deseja usá-lo neste projeto? Após o primeiro arquivo baixado, o direito fica vinculado a este projeto."
        )
    elif switching:
        msg = (
            "Este CNPJ ainda tem o primeiro projeto grátis disponível (atualmente indicado em outro projeto ainda não extraído). "
            "Deseja trocar e usar seu projeto grátis neste projeto? Após a primeira extração, a escolha não pode mais ser trocada."
        )
    else:
        msg = (
            "Deseja usar o primeiro projeto grátis do seu CNPJ neste projeto? "
            "Após confirmar e baixar o primeiro arquivo, corrigir e baixar novamente neste projeto será livre, "
            "mas o direito não poderá ser transferido para outro projeto."
        )
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=_detail_payload(
            "FREE_PROJECT_CONFIRMATION_REQUIRED",
            msg,
            project_id=project_id,
            designated_project_id=designated_project_id,
            is_extra_free_project=is_extra,
        ),
    )


def _evaluate_extraction_gate(
    svc: Session,
    *,
    project: Project,
    company: Integrador,
    user_row: Usuario,
    confirm_free_project: bool,
) -> ExtractionPreflight:
    susp_scope, susp_reason = get_effective_suspension(company, user_row, for_login=False)
    if susp_scope is not None:
        _raise_suspended(susp_scope, susp_reason)
    resolution = resolve_company_cnpj(svc, company)
    if resolution.status != "verified":
        raise _cnpj_error(resolution)

    current = compute_project_identity(project)
    snapshot = svc.scalar(
        select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == project.id)
    )
    drift_fields: list[str] = []
    if snapshot is not None:
        drift_fields, blocked = evaluate_identity_drift(snapshot, current)
        if blocked:
            _raise_drift_blocked(drift_fields)

    summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
    if project.id in summary.consumed_sources:
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source=summary.consumed_sources[project.id],
            will_consume=False,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
        )
    if summary.has_active_access_window:
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source="access_window",
            will_consume=False,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
        )
    if summary.free_slots_remaining > 0:
        is_extra = summary.free_slots_used > 0
        if not confirm_free_project:
            _raise_confirm_free(project.id, summary.designated_project_id, is_extra)
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source="extra_free_project" if is_extra else "free_project",
            will_consume=True,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload(
            "FREE_QUOTA_EXHAUSTED",
            "O projeto grátis deste CNPJ já foi utilizado em outro projeto. "
            "Você pode continuar editando rascunhos e visualizando prévias com marca d'água.",
        ),
    )


def preflight_extraction_entitlement(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario,
    confirm_free_project: bool = False,
) -> ExtractionPreflight:
    """Valida direito/suspensão/deriva ANTES de gerar o arquivo, sem consumir nada."""
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id) or integrador
        user_row = svc.get(Usuario, usuario.id) or usuario
        return _evaluate_extraction_gate(
            svc,
            project=project,
            company=company,
            user_row=user_row,
            confirm_free_project=confirm_free_project,
        )


def _collect_consumption_signals(
    svc: Session,
    *,
    company_id: str,
    user_row: Usuario,
    project: Project,
) -> list[tuple[str, str]]:
    signals: set[tuple[str, str]] = set()
    profile = svc.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == company_id))
    if profile is not None:
        reg = re.sub(r"[^A-Za-z0-9]+", "", profile.registration_number or "").upper()
        if len(reg) >= 4:
            signals.add(("rt_registration", hash_fraud_signal("rt_registration", reg)))
        phone = re.sub(r"\D+", "", profile.phone or "")
        if len(phone) >= 8:
            signals.add(("responsible_phone", hash_fraud_signal("responsible_phone", phone)))
    art_cfg = project.art_config if isinstance(project.art_config, dict) else {}
    for key in ("rt_registro", "registration_number", "crea", "crt"):
        raw = str(art_cfg.get(key) or "")
        reg = re.sub(r"[^A-Za-z0-9]+", "", raw).upper()
        if len(reg) >= 4:
            signals.add(("rt_registration", hash_fraud_signal("rt_registration", reg)))
    email = (user_row.email or "").strip().lower()
    if "@" in email:
        signals.add(("responsible_email", hash_fraud_signal("responsible_email", email)))
    return sorted(signals)


def commit_extraction_and_record(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario,
    preflight: ExtractionPreflight,
    extraction_type: str,
    artifact_key: str,
    payload_bytes: bytes,
    confirm_free_project: bool = False,
) -> ExtractionLedgerEvent:
    """Confirma atomicamente (sob lock por CNPJ) consumo, foto imutável, sinais e evento de extração."""
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        user_row = svc.get(Usuario, usuario.id)
        if company is None or user_row is None:
            raise HTTPException(status_code=403, detail="Empresa ou usuário inválido.")

        lock_budget(svc, preflight.cnpj_hash, "entitlement")
        recheck = _evaluate_extraction_gate(
            svc,
            project=project,
            company=company,
            user_row=user_row,
            confirm_free_project=confirm_free_project,
        )

        consume_event_id: str | None = None
        if recheck.will_consume:
            consume_event = EntitlementLedgerEvent(
                cnpj_hash=recheck.cnpj_hash,
                event_type="consume_free_project",
                integrador_id=company.id,
                usuario_id=user_row.id,
                project_id=project.id,
                actor_usuario_id=user_row.id,
                reason=f"Consumo confirmado na extração ({extraction_type}).",
                metadata_json={"extraction_type": extraction_type, "entitlement_source": recheck.entitlement_source},
            )
            svc.add(consume_event)
            svc.flush()
            consume_event_id = consume_event.id

            for signal_type, signal_hash in _collect_consumption_signals(
                svc, company_id=company.id, user_row=user_row, project=project
            ):
                svc.add(
                    EntitlementConsumptionSignal(
                        entitlement_event_id=consume_event.id,
                        cnpj_hash=recheck.cnpj_hash,
                        integrador_id=company.id,
                        project_id=project.id,
                        signal_type=signal_type,
                        signal_hash=signal_hash,
                    )
                )

        if recheck.existing_snapshot_id is None:
            svc.add(
                ProjectIdentitySnapshot(
                    project_id=project.id,
                    integrador_id=company.id,
                    cnpj_hash=recheck.cnpj_hash,
                    uc_hash=recheck.current_identity.uc_hash,
                    holder_doc_hash=recheck.current_identity.holder_doc_hash,
                    holder_name_hash=recheck.current_identity.holder_name_hash,
                    utility_company_norm=recheck.current_identity.utility_company_norm,
                    address_hash=recheck.current_identity.address_hash,
                    coords_hash=recheck.current_identity.coords_hash,
                    entitlement_event_id=consume_event_id,
                    captured_by_usuario_id=user_row.id,
                )
            )

        extraction_event = ExtractionLedgerEvent(
            project_id=project.id,
            integrador_id=company.id,
            usuario_id=user_row.id,
            cnpj_hash=recheck.cnpj_hash,
            extraction_type=extraction_type,
            artifact_key=(artifact_key or "")[:120],
            entitlement_source=recheck.entitlement_source,
            file_sha256=hashlib.sha256(payload_bytes).hexdigest(),
            file_size_bytes=len(payload_bytes),
            uc_hash=recheck.current_identity.uc_hash,
            holder_doc_hash=recheck.current_identity.holder_doc_hash,
            holder_name_hash=recheck.current_identity.holder_name_hash,
            utility_company_norm=recheck.current_identity.utility_company_norm,
            address_hash=recheck.current_identity.address_hash,
            coords_hash=recheck.current_identity.coords_hash,
            drift_fields=list(recheck.drift_fields),
        )
        svc.add(extraction_event)
        svc.commit()
        svc.refresh(extraction_event)
        return extraction_event


def confirm_header_enabled(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "sim"}


def apply_preview_watermark_svg(svg: str) -> str:
    """Injeta marca d'água diagonal visível no SVG de prévia sem alterar o DXF/PDF de extração."""
    if not svg or 'data-preview-watermark="true"' in svg:
        return svg
    close_idx = svg.rfind("</svg>")
    if close_idx == -1:
        return svg

    vb_match = re.search(
        r'viewBox=["\']\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*["\']',
        svg,
        re.IGNORECASE,
    )
    if vb_match:
        vx, vy, vw, vh = (float(vb_match.group(i)) for i in range(1, 5))
    else:
        w_match = re.search(r'\bwidth=["\']\s*([\d.]+)', svg, re.IGNORECASE)
        h_match = re.search(r'\bheight=["\']\s*([\d.]+)', svg, re.IGNORECASE)
        vx, vy = 0.0, 0.0
        vw = float(w_match.group(1)) if w_match else 1200.0
        vh = float(h_match.group(1)) if h_match else 800.0
    if vw <= 0 or vh <= 0:
        vx, vy, vw, vh = 0.0, 0.0, 1200.0, 800.0

    font_size = max(14.0, min(vw, vh) * 0.062)
    step_x = vw / 2.2
    step_y = vh / 2.4
    labels: list[str] = []
    row = 0
    y = vy + step_y * 0.45
    while y < vy + vh + step_y * 0.25:
        x = vx + (step_x * 0.25 if row % 2 else step_x * 0.05)
        while x < vx + vw + step_x * 0.2:
            labels.append(
                f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
                f'transform="rotate(-24 {x:.1f} {y:.1f})" '
                f'font-family="sans-serif" font-weight="700" font-size="{font_size:.1f}" '
                f'fill="#b45309" fill-opacity="0.22" stroke="#ffffff" stroke-opacity="0.28" '
                f'stroke-width="{max(0.4, font_size * 0.025):.2f}">{PREVIEW_WATERMARK_TEXT}</text>'
            )
            x += step_x
        y += step_y
        row += 1

    overlay = (
        '<g data-preview-watermark="true" pointer-events="none" aria-hidden="true">'
        + "".join(labels)
        + "</g>"
    )
    return svg[:close_idx] + overlay + svg[close_idx:]


def get_fraud_alerts_for_company(svc: Session, integrador_id: str) -> list[dict[str, Any]]:
    """Retorna sinais (RT/telefone/e-mail) compartilhados entre CNPJs distintos que consumiram projeto grátis."""
    own_rows = svc.scalars(
        select(EntitlementConsumptionSignal).where(
            EntitlementConsumptionSignal.integrador_id == integrador_id
        )
    ).all()
    if not own_rows:
        return []
    target_pairs = {(row.signal_type, row.signal_hash) for row in own_rows}
    all_hashes = list({pair[1] for pair in target_pairs})
    matches = svc.scalars(
        select(EntitlementConsumptionSignal).where(EntitlementConsumptionSignal.signal_hash.in_(all_hashes))
    ).all()

    by_pair: dict[tuple[str, str], list[EntitlementConsumptionSignal]] = {}
    for row in matches:
        key = (row.signal_type, row.signal_hash)
        if key in target_pairs:
            by_pair.setdefault(key, []).append(row)

    alerts: list[dict[str, Any]] = []
    for (sig_type, _sig_hash), rows in sorted(by_pair.items()):
        distinct_cnpjs = {r.cnpj_hash for r in rows}
        if len(distinct_cnpjs) < 2:
            continue
        other_companies = sorted({r.integrador_id for r in rows if r.integrador_id != integrador_id})
        last_seen = max((_as_utc(r.created_at) for r in rows if r.created_at is not None), default=None)
        alerts.append(
            {
                "signal_type": sig_type,
                "signal_label": SIGNAL_LABELS.get(sig_type, sig_type),
                "distinct_cnpjs_count": len(distinct_cnpjs),
                "other_company_ids": other_companies[:20],
                "last_seen_at": last_seen,
            }
        )
    return alerts


def get_fraud_alert_counts_for_companies(svc: Session, integrador_ids: list[str]) -> dict[str, int]:
    """Calcula em lote a contagem de sinais antifraude para empresas no CRM/Admin sem N+1."""
    clean_ids = [cid for cid in integrador_ids if cid]
    if not clean_ids:
        return {}
    own_rows = svc.scalars(
        select(EntitlementConsumptionSignal).where(EntitlementConsumptionSignal.integrador_id.in_(clean_ids))
    ).all()
    if not own_rows:
        return {cid: 0 for cid in clean_ids}
    hashes = list({r.signal_hash for r in own_rows})
    all_rows = svc.scalars(
        select(EntitlementConsumptionSignal).where(EntitlementConsumptionSignal.signal_hash.in_(hashes))
    ).all()
    cnpjs_by_pair: dict[tuple[str, str], set[str]] = {}
    for row in all_rows:
        cnpjs_by_pair.setdefault((row.signal_type, row.signal_hash), set()).add(row.cnpj_hash)
    alert_pairs_by_company: dict[str, set[tuple[str, str]]] = {cid: set() for cid in clean_ids}
    for row in own_rows:
        pair = (row.signal_type, row.signal_hash)
        if len(cnpjs_by_pair.get(pair, set())) >= 2:
            alert_pairs_by_company.setdefault(row.integrador_id, set()).add(pair)
    return {cid: len(alert_pairs_by_company.get(cid, set())) for cid in clean_ids}


def list_admin_entitlement_companies(
    svc: Session,
    *,
    search: str,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    truncated = False
    stmt = select(Integrador).order_by(Integrador.created_at.desc(), Integrador.id.asc())
    if search:
        cap = max(1, settings.admin_search_max_scan_rows)
        limit = max(1, settings.admin_search_max_matches)
        rows = svc.execute(
            select(Integrador.id, Integrador.nome_empresa)
            .order_by(Integrador.created_at.desc(), Integrador.id.asc())
            .limit(cap + 1)
        ).all()
        term = search.casefold()
        matched_ids = [r.id for r in rows[:cap] if term in (r.nome_empresa or "").casefold()]
        truncated = len(rows) > cap or len(matched_ids) > limit
        target_ids = matched_ids[:limit]
        total = len(target_ids)
        paged_ids = target_ids[(page - 1) * page_size : page * page_size]
        companies = (
            svc.scalars(
                select(Integrador)
                .where(Integrador.id.in_(paged_ids))
                .order_by(Integrador.created_at.desc(), Integrador.id.asc())
            ).all()
            if paged_ids
            else []
        )
    else:
        total = int(svc.scalar(select(func.count(Integrador.id))) or 0)
        companies = svc.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()

    company_ids = [c.id for c in companies]
    fraud_counts = get_fraud_alert_counts_for_companies(svc, company_ids)
    project_counts = (
        dict(
            svc.execute(
                select(Project.integrador_id, func.count(Project.id))
                .where(Project.integrador_id.in_(company_ids))
                .group_by(Project.integrador_id)
            ).all()
        )
        if company_ids
        else {}
    )
    extraction_counts = (
        dict(
            svc.execute(
                select(ExtractionLedgerEvent.integrador_id, func.count(ExtractionLedgerEvent.id))
                .where(ExtractionLedgerEvent.integrador_id.in_(company_ids))
                .group_by(ExtractionLedgerEvent.integrador_id)
            ).all()
        )
        if company_ids
        else {}
    )

    items: list[dict[str, Any]] = []
    for company in companies:
        resolution = resolve_company_cnpj(svc, company)
        summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
        items.append(
            {
                "company_id": company.id,
                "company_name": company.nome_empresa,
                "cnpj_masked": resolution.cnpj_masked,
                "cnpj_status": resolution.status,
                "cnpj_verified": resolution.status == "verified",
                "free_slots_total": summary.free_slots_total,
                "free_slots_used": summary.free_slots_used,
                "free_slots_remaining": summary.free_slots_remaining,
                "has_active_access_window": summary.has_active_access_window,
                "active_access_window_expires_at": summary.active_access_window_expires_at,
                "has_beta_invite": summary.has_beta_invite,
                "suspension_scope": company.suspension_scope,
                "fraud_alerts_count": fraud_counts.get(company.id, 0),
                "extractions_count": int(extraction_counts.get(company.id, 0)),
                "projects_count": int(project_counts.get(company.id, 0)),
            }
        )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "search_truncated": truncated,
    }


def get_admin_entitlement_company_detail(svc: Session, company_id: str) -> dict[str, Any]:
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    summary = get_company_entitlement_summary(svc, resolution.cnpj_hash)
    ledger_keys = [resolution.cnpj_hash] if resolution.cnpj_hash else []
    ledger_keys.append(_unverified_key(company.id))

    ledger_events = svc.scalars(
        select(EntitlementLedgerEvent)
        .where(
            (EntitlementLedgerEvent.cnpj_hash.in_(ledger_keys))
            | (EntitlementLedgerEvent.integrador_id == company.id)
        )
        .order_by(EntitlementLedgerEvent.created_at.asc(), EntitlementLedgerEvent.id.asc())
    ).all()
    extraction_filter = (
        (ExtractionLedgerEvent.integrador_id == company.id)
        | (ExtractionLedgerEvent.cnpj_hash == resolution.cnpj_hash)
        if resolution.cnpj_hash
        else (ExtractionLedgerEvent.integrador_id == company.id)
    )
    extractions = svc.scalars(
        select(ExtractionLedgerEvent)
        .where(extraction_filter)
        .order_by(ExtractionLedgerEvent.created_at.asc(), ExtractionLedgerEvent.id.asc())
    ).all()
    users = svc.scalars(
        select(Usuario)
        .where(Usuario.integrador_id == company.id)
        .order_by(Usuario.created_at.asc(), Usuario.id.asc())
    ).all()
    projects_count = int(
        svc.scalar(select(func.count(Project.id)).where(Project.integrador_id == company.id)) or 0
    )
    fraud_alerts = get_fraud_alerts_for_company(svc, company.id)

    actor_ids = {ev.actor_usuario_id for ev in ledger_events if ev.actor_usuario_id}
    actor_ids.update(ex.usuario_id for ex in extractions if ex.usuario_id)
    actor_names = (
        dict(svc.execute(select(Usuario.id, Usuario.nome).where(Usuario.id.in_(actor_ids))).all())
        if actor_ids
        else {}
    )

    revokes_by_ref: dict[str, EntitlementLedgerEvent] = {}
    for ev in ledger_events:
        if ev.event_type == "revoke_grant" and ev.reference_event_id:
            revokes_by_ref[ev.reference_event_id] = ev

    grants: list[dict[str, Any]] = []
    timeline: list[dict[str, Any]] = []
    for ev in ledger_events:
        occurred = _as_utc(ev.created_at) or _utcnow()
        actor_nome = actor_names.get(ev.actor_usuario_id or "")
        if ev.event_type in GRANT_EVENT_TYPES:
            rev = revokes_by_ref.get(ev.id)
            grants.append(
                {
                    "id": ev.id,
                    "event_type": ev.event_type,
                    "expires_at": _as_utc(ev.expires_at),
                    "reason": ev.reason,
                    "actor_usuario_id": ev.actor_usuario_id,
                    "actor_nome": actor_nome,
                    "created_at": occurred,
                    "revoked": rev is not None,
                    "revoked_at": _as_utc(rev.created_at) if rev else None,
                    "revoked_by_nome": actor_names.get(rev.actor_usuario_id or "") if rev else None,
                }
            )
        timeline.append(
            {
                "id": ev.id,
                "kind": "ledger",
                "event_type": ev.event_type,
                "label": EVENT_LABELS.get(ev.event_type, ev.event_type),
                "occurred_at": occurred,
                "actor_nome": actor_nome,
                "project_id": ev.project_id,
                "usuario_id": ev.usuario_id,
                "reference_event_id": ev.reference_event_id,
                "scope": ev.scope,
                "expires_at": _as_utc(ev.expires_at),
                "reason": ev.reason,
            }
        )

    by_type: dict[str, int] = {}
    for ex in extractions:
        by_type[ex.extraction_type] = by_type.get(ex.extraction_type, 0) + 1
        timeline.append(
            {
                "id": ex.id,
                "kind": "extraction",
                "event_type": ex.extraction_type,
                "label": EXTRACTION_LABELS.get(ex.extraction_type, ex.extraction_type),
                "occurred_at": _as_utc(ex.created_at) or _utcnow(),
                "actor_nome": actor_names.get(ex.usuario_id or ""),
                "project_id": ex.project_id,
                "usuario_id": ex.usuario_id,
                "extraction_type": ex.extraction_type,
                "artifact_key": ex.artifact_key or None,
                "entitlement_source": ex.entitlement_source,
                "file_sha256_short": ex.file_sha256[:12],
                "file_size_bytes": ex.file_size_bytes,
                "drift_fields": list(ex.drift_fields or []),
            }
        )

    for idx, alert in enumerate(fraud_alerts):
        timeline.append(
            {
                "id": f"alert-{alert['signal_type']}-{idx}",
                "kind": "fraud_alert",
                "event_type": f"signal_{alert['signal_type']}",
                "label": f"Alerta antifraude: {alert['signal_label']}",
                "occurred_at": _as_utc(alert["last_seen_at"]) or _utcnow(),
                "signal_type": alert["signal_type"],
                "distinct_cnpjs_count": alert["distinct_cnpjs_count"],
            }
        )

    timeline.sort(key=lambda item: (item["occurred_at"], item["id"]))

    return {
        "company_id": company.id,
        "company_name": company.nome_empresa,
        "cnpj_masked": resolution.cnpj_masked,
        "cnpj_status": resolution.status,
        "cnpj_verified": resolution.status == "verified",
        "suspension_scope": company.suspension_scope,
        "suspended_at": _as_utc(company.suspended_at),
        "suspension_reason_public": company.suspension_reason_public,
        "base_free_total": summary.base_free_total,
        "extra_free_granted": summary.extra_free_granted,
        "free_slots_total": summary.free_slots_total,
        "free_slots_used": summary.free_slots_used,
        "free_slots_remaining": summary.free_slots_remaining,
        "consumed_project_ids": summary.consumed_project_ids,
        "designated_project_id": summary.designated_project_id,
        "has_active_access_window": summary.has_active_access_window,
        "active_access_window_expires_at": summary.active_access_window_expires_at,
        "has_beta_invite": summary.has_beta_invite,
        "projects_count": projects_count,
        "users": [
            {
                "id": u.id,
                "nome": u.nome,
                "email": u.email,
                "role": u.role,
                "platform_role": u.platform_role,
                "ativo": u.ativo,
                "suspension_scope": u.suspension_scope,
                "suspended_at": _as_utc(u.suspended_at),
                "suspension_reason_public": u.suspension_reason_public,
            }
            for u in users
        ],
        "grants": grants,
        "extractions_summary": {"total": len(extractions), "by_type": by_type},
        "fraud_alerts": fraud_alerts,
        "timeline": timeline,
    }


def _audit_entitlement(
    svc: Session,
    *,
    actor: Usuario,
    acao: str,
    entidade_id: str,
    ip: str,
    detalhes: dict[str, Any],
) -> None:
    record_audit_log(
        svc,
        integrador_id=actor.integrador_id,
        usuario_id=actor.id,
        acao=acao,
        entidade="entitlement_ledger",
        entidade_id=entidade_id,
        ip=ip,
        detalhes=detalhes,
        commit=False,
    )


def admin_create_grant(
    svc: Session,
    *,
    actor: Usuario,
    company_id: str,
    event_type: str,
    reason: str,
    expires_at: datetime | None,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    if event_type not in GRANT_EVENT_TYPES:
        raise HTTPException(status_code=422, detail="Tipo de concessão inválido.")
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    if event_type in {"grant_extra_free_project", "grant_access_window"} and resolution.status != "verified":
        raise _cnpj_error(resolution)

    exp_utc = _as_utc(expires_at)
    if event_type == "grant_access_window":
        if exp_utc is None or exp_utc <= _utcnow():
            raise HTTPException(
                status_code=422,
                detail="Informe uma data futura de encerramento para o período de uso liberado.",
            )
    elif exp_utc is not None and exp_utc <= _utcnow():
        raise HTTPException(status_code=422, detail="A data de validade precisa estar no futuro.")

    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else _unverified_key(company.id)
    lock_budget(svc, ledger_key, "entitlement")
    ev = EntitlementLedgerEvent(
        cnpj_hash=ledger_key,
        event_type=event_type,
        integrador_id=company.id,
        actor_usuario_id=actor.id,
        expires_at=exp_utc,
        reason=reason.strip(),
        metadata_json={"via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_GRANTED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": event_type,
            "target_integrador_id": company.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)


def admin_revoke_grant(
    svc: Session,
    *,
    actor: Usuario,
    grant_event_id: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    original = svc.get(EntitlementLedgerEvent, grant_event_id)
    if original is None or original.event_type not in GRANT_EVENT_TYPES or not original.integrador_id:
        raise HTTPException(status_code=404, detail="Concessão não encontrada.")
    lock_budget(svc, original.cnpj_hash, "entitlement")
    already = svc.scalar(
        select(EntitlementLedgerEvent.id).where(
            EntitlementLedgerEvent.event_type == "revoke_grant",
            EntitlementLedgerEvent.reference_event_id == original.id,
        )
    )
    if already is not None:
        raise HTTPException(status_code=409, detail="Esta concessão já foi revogada anteriormente.")
    ev = EntitlementLedgerEvent(
        cnpj_hash=original.cnpj_hash,
        event_type="revoke_grant",
        integrador_id=original.integrador_id,
        reference_event_id=original.id,
        actor_usuario_id=actor.id,
        reason=reason.strip(),
        metadata_json={"revoked_event_type": original.event_type},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_REVOKED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "revoke_grant",
            "reference_event_id": original.id,
            "target_integrador_id": original.integrador_id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, original.integrador_id)


def admin_suspend_company(
    svc: Session,
    *,
    actor: Usuario,
    company_id: str,
    scope: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    if company.id == actor.integrador_id:
        raise HTTPException(status_code=422, detail="Não é permitido suspender a própria empresa.")
    has_platform_admin = svc.scalar(
        select(Usuario.id).where(
            Usuario.integrador_id == company.id,
            Usuario.platform_role == "platform_admin",
            Usuario.ativo.is_(True),
        )
    )
    if has_platform_admin is not None:
        raise HTTPException(
            status_code=422,
            detail="Não é permitido suspender uma empresa com administrador da plataforma ativo.",
        )

    resolution = resolve_company_cnpj(svc, company)
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else _unverified_key(company.id)
    now = _utcnow()
    company.suspension_scope = scope
    company.suspended_at = now
    company.suspension_reason_public = reason.strip()

    if scope == "login":
        user_ids = svc.scalars(select(Usuario.id).where(Usuario.integrador_id == company.id)).all()
        for uid in user_ids:
            revoke_all_user_sessions(svc, usuario_id=uid, reason="company_suspended")

    ev = EntitlementLedgerEvent(
        cnpj_hash=ledger_key,
        event_type="suspend_company",
        integrador_id=company.id,
        actor_usuario_id=actor.id,
        scope=scope,
        reason=reason.strip(),
        metadata_json={"via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_COMPANY_SUSPENDED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "suspend_company",
            "entitlement_scope": scope,
            "target_integrador_id": company.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)


def admin_reactivate_company(
    svc: Session,
    *,
    actor: Usuario,
    company_id: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else _unverified_key(company.id)
    prev_scope = company.suspension_scope
    company.suspension_scope = None
    company.suspended_at = None
    company.suspension_reason_public = None

    ev = EntitlementLedgerEvent(
        cnpj_hash=ledger_key,
        event_type="reactivate_company",
        integrador_id=company.id,
        actor_usuario_id=actor.id,
        scope=prev_scope,
        reason=reason.strip(),
        metadata_json={"via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_COMPANY_REACTIVATED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "reactivate_company",
            "target_integrador_id": company.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)


def admin_suspend_user(
    svc: Session,
    *,
    actor: Usuario,
    usuario_id: str,
    scope: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    target = svc.get(Usuario, usuario_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    if target.id == actor.id or target.platform_role == "platform_admin":
        raise HTTPException(
            status_code=422,
            detail="Não é permitido suspender a própria conta nem um administrador da plataforma.",
        )
    company = svc.get(Integrador, target.integrador_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa do usuário não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else _unverified_key(company.id)
    target.suspension_scope = scope
    target.suspended_at = _utcnow()
    target.suspension_reason_public = reason.strip()

    if scope == "login":
        revoke_all_user_sessions(svc, usuario_id=target.id, reason="user_suspended")

    ev = EntitlementLedgerEvent(
        cnpj_hash=ledger_key,
        event_type="suspend_user",
        integrador_id=company.id,
        usuario_id=target.id,
        actor_usuario_id=actor.id,
        scope=scope,
        reason=reason.strip(),
        metadata_json={"via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_USER_SUSPENDED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "suspend_user",
            "entitlement_scope": scope,
            "target_integrador_id": company.id,
            "target_usuario_id": target.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)


def admin_reactivate_user(
    svc: Session,
    *,
    actor: Usuario,
    usuario_id: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    target = svc.get(Usuario, usuario_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    company = svc.get(Integrador, target.integrador_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa do usuário não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else _unverified_key(company.id)
    prev_scope = target.suspension_scope
    target.suspension_scope = None
    target.suspended_at = None
    target.suspension_reason_public = None

    ev = EntitlementLedgerEvent(
        cnpj_hash=ledger_key,
        event_type="reactivate_user",
        integrador_id=company.id,
        usuario_id=target.id,
        actor_usuario_id=actor.id,
        scope=prev_scope,
        reason=reason.strip(),
        metadata_json={"via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_USER_REACTIVATED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "reactivate_user",
            "target_integrador_id": company.id,
            "target_usuario_id": target.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)
