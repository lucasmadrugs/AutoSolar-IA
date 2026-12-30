"""Livro de concessões por CNPJ, trava de identidade com deriva acumulada, extrações e sinais antifraude."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Final

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import is_entitlements_schema_ready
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

logger = logging.getLogger(__name__)
_HMAC_FALLBACK_WARNED = False

BASE_FREE_PROJECTS_PER_CNPJ: Final[int] = 1
GRANT_EVENT_TYPES: Final[frozenset[str]] = frozenset(
    {"grant_extra_free_project", "grant_access_window", "grant_dxf_access"}
)
CONSUMPTION_OR_DESIGNATION_TYPES: Final[frozenset[str]] = frozenset(
    {"designate_free_project", "consume_free_project"}
)
CNPJ_LOCKING_EVENT_TYPES: Final[frozenset[str]] = frozenset(
    {
        "designate_free_project",
        "consume_free_project",
        "grant_extra_free_project",
        "grant_access_window",
        "grant_dxf_access",
        "paid_project_right",
    }
)
DEFAULT_PUBLIC_SUSPENSION_LOGIN: Final[str] = (
    "Acesso temporariamente suspenso pelo administrador da plataforma. Entre em contato com o suporte."
)
DEFAULT_PUBLIC_SUSPENSION_EXTRACTION: Final[str] = (
    "Extração de arquivos temporariamente suspensa. Seus projetos e rascunhos continuam preservados."
)
SIGNAL_LABELS: Final[dict[str, str]] = {
    "rt_registration": "Mesmo registro do RT",
    "responsible_phone": "Mesmo telefone do responsável",
    "responsible_email": "Mesmo e-mail do responsável",
}
EVENT_LABELS: Final[dict[str, str]] = {
    "consume_free_project": "Projeto grátis consumido",
    "designate_free_project": "Projeto grátis designado (pré-extração)",
    "grant_extra_free_project": "Projeto grátis extra concedido",
    "grant_access_window": "Período de uso liberado",
    "grant_dxf_access": "Acesso a editáveis (DXF/Excel/Word) concedido",
    "paid_project_right": "Direito de projeto pago registrado",
    "revoke_grant": "Concessão revogada",
    "suspend_company": "Empresa suspensa",
    "reactivate_company": "Empresa reativada",
    "suspend_user": "Usuário suspenso",
    "reactivate_user": "Usuário reativado",
    "correct_company_cnpj": "CNPJ corrigido pelo administrador",
    "correct_identity_snapshot": "Foto de identidade corrigida pelo administrador",
    "correction_note": "Nota de correção",
}
EXTRACTION_LABELS: Final[dict[str, str]] = {
    "cad_pdf": "Diagrama unifilar PDF",
    "cad_dxf": "Diagrama unifilar DXF",
    "cad_svg": "Diagrama unifilar SVG",
    "library_dxf": "Modelo DXF da Biblioteca",
    "homologation_document": "Documento de homologação",
    "dossier_zip": "Dossiê ZIP",
    "dossier_unified_pdf": "Dossiê PDF unificado",
    "module_conference_pdf": "Resumo de conferência da concessionária",
}
DRIFT_FIELD_LABELS: Final[dict[str, str]] = {
    "uc": "número da UC",
    "holder_doc": "documento do titular",
    "holder_name": "nome do titular",
    "utility_company": "concessionária",
    "address": "endereço da instalação",
    "coords": "coordenadas",
}
PREVIEW_WATERMARK_TEXT: Final[str] = "PRÉVIA · AUTOSOLAR IA · SEM EXTRAÇÃO"
PREVIEW_PDF_ONLY_WATERMARK_TEXT: Final[str] = "PRÉVIA PDF · EDITÁVEIS (DXF/EXCEL) SOB CONCESSÃO"
_MAX_PREVIEW_EDGE_PX: Final[int] = 1867  # página CSS px; render pdfium 72dpi devolve ~1400px reais
_BR_UFS: Final[frozenset[str]] = frozenset(
    {
        "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
        "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
        "SP", "SE", "TO",
    }
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _strip_accents(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", value) if not unicodedata.combining(ch))


# ==================== HASH HMAC VERSIONADO E INDEPENDENTE ====================


def validate_entitlement_hmac_config() -> None:
    """Exige ENTITLEMENT_HMAC_KEY dedicada em produção (nunca deriva silenciosamente da Fernet)."""
    raw = (settings.entitlement_hmac_key or "").strip()
    if not raw and (settings.app_env == "production" or settings.cookie_secure):
        raise ValueError(
            "Defina ENTITLEMENT_HMAC_KEY independente da LGPD_ENCRYPTION_KEY em produção antes de usar o livro de concessões."
        )


def _active_hmac_version_and_key() -> tuple[str, bytes]:
    global _HMAC_FALLBACK_WARNED
    version = re.sub(r"[^a-zA-Z0-9_-]+", "", (settings.entitlement_hmac_key_version or "v1").strip()) or "v1"
    raw = (settings.entitlement_hmac_key or "").strip()
    if raw:
        return version, raw.encode("utf-8")
    validate_entitlement_hmac_config()
    if not _HMAC_FALLBACK_WARNED:
        logger.warning(
            "ENTITLEMENT_HMAC_KEY ausente em ambiente local/teste; usando rótulo %s-devfallback derivado da chave local.",
            version,
        )
        _HMAC_FALLBACK_WARNED = True
    return f"{version}-devfallback", _resolve_fernet_key_bytes()


def _hmac_keyring() -> tuple[str, dict[str, bytes]]:
    active_ver, active_key = _active_hmac_version_and_key()
    ring: dict[str, bytes] = {active_ver: active_key}
    raw_legacy = (settings.entitlement_hmac_legacy_keys or "").strip()
    if raw_legacy:
        for entry in raw_legacy.split(","):
            piece = entry.strip()
            if ":" not in piece:
                continue
            ver, secret = piece.split(":", 1)
            ver_clean = re.sub(r"[^a-zA-Z0-9_-]+", "", ver.strip())
            secret_clean = secret.strip()
            if ver_clean and secret_clean and ver_clean not in ring:
                ring[ver_clean] = secret_clean.encode("utf-8")
    return active_ver, ring


def _compute_versioned_hmac(domain: str, value: str, *, key_version: str | None = None) -> str:
    if not value:
        return ""
    active_ver, ring = _hmac_keyring()
    chosen_ver = key_version if (key_version and key_version in ring) else active_ver
    base_key = ring[chosen_ver]
    derived = hashlib.sha256(f"{domain}::".encode("utf-8") + base_key).digest()
    digest = hmac.new(derived, value.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{chosen_ver}:{digest}"


def _extract_hash_version(stored_hash: str | None) -> str | None:
    if not stored_hash or ":" not in stored_hash:
        return None
    ver, digest = stored_hash.split(":", 1)
    if ver and len(digest) == 64:
        return ver
    return None


def hash_entitlement_cnpj(cnpj: str, *, key_version: str | None = None) -> str:
    digits = normalize_cpf_cnpj(cnpj)
    if not digits:
        return ""
    return _compute_versioned_hmac("entitlement-cnpj-v1", digits, key_version=key_version)


def candidate_cnpj_hashes(cnpj: str) -> list[str]:
    digits = normalize_cpf_cnpj(cnpj)
    if not digits:
        return []
    active_ver, ring = _hmac_keyring()
    candidates: list[str] = []
    ordered_versions = [active_ver, *[v for v in ring if v != active_ver]]
    for ver in ordered_versions:
        h = _compute_versioned_hmac("entitlement-cnpj-v1", digits, key_version=ver)
        if h and h not in candidates:
            candidates.append(h)
        # Compatibilidade com hashes antigos sem prefixo de versão gravados com a mesma chave.
        legacy_raw = h.split(":", 1)[1]
        if legacy_raw not in candidates:
            candidates.append(legacy_raw)
    return candidates


def hash_identity_field(kind: str, value: str, *, key_version: str | None = None) -> str:
    if not value:
        return ""
    return _compute_versioned_hmac(f"entitlement-identity-{kind}-v1", value, key_version=key_version)


def hash_fraud_signal(signal_type: str, value: str, *, key_version: str | None = None) -> str:
    if not value:
        return ""
    return _compute_versioned_hmac(f"entitlement-signal-{signal_type}-v1", value, key_version=key_version)


def _detail_payload(code: str, message: str, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"code": code, "message": message}
    payload.update(extra)
    return payload


def require_entitlements_schema_ready(db: Session) -> None:
    if not is_entitlements_schema_ready(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_detail_payload(
                "ENTITLEMENTS_MIGRATION_PENDING",
                "Módulo de concessões temporariamente indisponível enquanto a migração 012 é concluída.",
            ),
        )


# ==================== VALIDAÇÃO DE CNPJ (DÍGITO VERIFICADOR) E TRAVA ====================


def is_valid_cnpj(value: str | None) -> bool:
    """Valida CNPJ pelos dois dígitos verificadores oficiais (módulo 11)."""
    digits_str = normalize_cpf_cnpj(value)
    if len(digits_str) != 14 or len(set(digits_str)) < 2:
        return False
    digits = [int(ch) for ch in digits_str]
    for pos in (12, 13):
        weights = [*range(pos - 7, 1, -1), *range(9, 1, -1)]
        remainder = sum(d * w for d, w in zip(digits, weights)) % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if digits[pos] != expected:
            return False
    return True


def format_cnpj(digits: str) -> str:
    clean = normalize_cpf_cnpj(digits)
    if len(clean) != 14:
        return digits
    return f"{clean[:2]}.{clean[2:5]}.{clean[5:8]}/{clean[8:12]}-{clean[12:]}"


@dataclass(frozen=True)
class CompanyCnpjResolution:
    status: str  # verified | missing | divergent | invalid
    cnpj: str
    cnpj_hash: str
    cnpj_masked: str | None
    candidate_hashes: tuple[str, ...] = ()


def resolve_company_cnpj(db: Session, integrador: Integrador) -> CompanyCnpjResolution:
    profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador.id))
    raw_values = (integrador.cnpj, profile.cnpj if profile else "")
    normalized = {normalize_cpf_cnpj(raw) for raw in raw_values}
    normalized.discard("")
    if not normalized:
        return CompanyCnpjResolution("missing", "", "", None, ())
    if len(normalized) > 1:
        return CompanyCnpjResolution("divergent", "", "", None, ())
    cnpj = next(iter(normalized))
    if not is_valid_cnpj(cnpj):
        return CompanyCnpjResolution("invalid", "", "", mask_cnpj_lgpd(cnpj), ())
    hashes = tuple(candidate_cnpj_hashes(cnpj))
    return CompanyCnpjResolution("verified", cnpj, hashes[0], mask_cnpj_lgpd(cnpj), hashes)


def _cnpj_error(resolution: CompanyCnpjResolution) -> HTTPException:
    if resolution.status == "divergent":
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=_detail_payload(
                "CNPJ_DIVERGENT",
                "O CNPJ do cadastro da empresa está diferente do CNPJ do perfil técnico. Alinhe os dois para extrair arquivos.",
            ),
        )
    if resolution.status == "invalid":
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=_detail_payload(
                "CNPJ_INVALID",
                "O CNPJ cadastrado para a integradora é inválido (dígito verificador incorreto). Corrija antes de continuar.",
            ),
        )
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=_detail_payload(
            "CNPJ_REQUIRED",
            "Cadastre o CNPJ válido da integradora no perfil da empresa antes de usar ou extrair arquivos.",
        ),
    )


def is_company_cnpj_locked(svc: Session, integrador_id: str) -> bool:
    if not integrador_id or not is_entitlements_schema_ready(svc):
        return False
    found_event = svc.scalar(
        select(EntitlementLedgerEvent.id)
        .where(
            EntitlementLedgerEvent.integrador_id == integrador_id,
            EntitlementLedgerEvent.event_type.in_(CNPJ_LOCKING_EVENT_TYPES),
        )
        .limit(1)
    )
    if found_event is not None:
        return True
    found_extraction = svc.scalar(
        select(ExtractionLedgerEvent.id)
        .where(ExtractionLedgerEvent.integrador_id == integrador_id)
        .limit(1)
    )
    return found_extraction is not None


def ensure_company_cnpj_editable(db: Session, *, integrador_id: str, new_cnpj: str) -> None:
    """Impede troca de CNPJ pelo tenant após designação, concessão ou extração."""
    if not is_entitlements_schema_ready(db):
        return
    with Session(db.get_bind(), autoflush=False) as svc:
        if not is_company_cnpj_locked(svc, integrador_id):
            return
        company = svc.get(Integrador, integrador_id)
        if company is None:
            return
        current_digits = normalize_cpf_cnpj(company.cnpj)
        profile = svc.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id))
        if not current_digits and profile is not None:
            current_digits = normalize_cpf_cnpj(profile.cnpj)
        new_digits = normalize_cpf_cnpj(new_cnpj)
        if current_digits and new_digits != current_digits:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=_detail_payload(
                    "CNPJ_LOCKED",
                    "O CNPJ desta integradora já foi vinculado a uma designação, concessão ou extração e não pode ser alterado pela conta. "
                    "Se houver erro de digitação, solicite a correção ao administrador da plataforma.",
                ),
            )


# ==================== IDENTIDADE DO PROJETO E DERIVA EM 5 DIMENSÕES ====================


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


def _read_raw_identity(project: Project) -> dict[str, str]:
    canonical = project.canonical_data if isinstance(project.canonical_data, dict) else {}
    return {
        "uc": _normalize_uc(project.uc_number or str(canonical.get("uc_number") or canonical.get("uc") or "")),
        "holder_doc": normalize_cpf_cnpj(
            project.client_document or str(canonical.get("client_document") or canonical.get("titular_documento") or "")
        ),
        "holder_name": _normalize_text(
            project.client_name or str(canonical.get("client_name") or canonical.get("titular_nome") or "")
        ),
        "utility_company": (
            resolve_utility_key(project.utility_company or str(canonical.get("utility_company") or ""))
            or (project.utility_company or str(canonical.get("utility_company") or "")).strip().lower()
        )[:80],
        "address": _normalize_text(
            project.installation_address or str(canonical.get("installation_address") or canonical.get("endereco") or "")
        ),
        "coords": _extract_coords_norm(project),
    }


def missing_identity_fields(project: Project) -> list[str]:
    """Identidade mínima para gravar a foto e consumir o projeto grátis: UC + titular + (CPF/CNPJ ou endereço)."""
    raw = _read_raw_identity(project)
    missing: list[str] = []
    if not raw["uc"]:
        missing.append("uc")
    if not raw["holder_doc"] and not raw["holder_name"]:
        missing.append("holder")
    if not raw["holder_doc"] and not raw["address"]:
        missing.append("holder_doc_or_address")
    return missing


def _snapshot_key_version(snapshot: ProjectIdentitySnapshot) -> str | None:
    for val in (snapshot.uc_hash, snapshot.holder_doc_hash, snapshot.holder_name_hash, snapshot.address_hash):
        ver = _extract_hash_version(val)
        if ver:
            return ver
    return None


def compute_project_identity(project: Project, *, key_version: str | None = None) -> ProjectIdentityDigest:
    raw = _read_raw_identity(project)
    return ProjectIdentityDigest(
        uc_hash=hash_identity_field("uc", raw["uc"], key_version=key_version),
        holder_doc_hash=hash_identity_field("holder_doc", raw["holder_doc"], key_version=key_version),
        holder_name_hash=hash_identity_field("holder_name", raw["holder_name"], key_version=key_version),
        utility_company_norm=raw["utility_company"],
        address_hash=hash_identity_field("address", raw["address"], key_version=key_version),
        coords_hash=hash_identity_field("coords", raw["coords"], key_version=key_version),
    )


def get_active_identity_snapshot(svc: Session, project_id: str) -> ProjectIdentitySnapshot | None:
    return svc.scalar(
        select(ProjectIdentitySnapshot)
        .where(ProjectIdentitySnapshot.project_id == project_id)
        .order_by(ProjectIdentitySnapshot.captured_at.desc(), ProjectIdentitySnapshot.id.desc())
        .limit(1)
    )


def evaluate_identity_drift(
    snapshot: ProjectIdentitySnapshot,
    current: ProjectIdentityDigest,
) -> tuple[list[str], bool]:
    """Compara 5 dimensões contra a foto ativa (incluindo complementação vazio->preenchido).

    - 1 dimensão alterada ou complementada: permitido e registrado (ex.: incluir coordenadas ou corrigir UC).
    - 2 ou mais dimensões alteradas/complementadas (em um passo ou acumuladas): bloqueio.
    """
    drift_fields: list[str] = []
    changed_dimensions: set[str] = set()

    if current.uc_hash != snapshot.uc_hash:
        drift_fields.append("uc")
        changed_dimensions.add("uc")

    if snapshot.holder_doc_hash:
        if current.holder_doc_hash != snapshot.holder_doc_hash:
            drift_fields.append("holder_doc")
            changed_dimensions.add("holder")
        elif snapshot.holder_name_hash and current.holder_name_hash != snapshot.holder_name_hash:
            # Apenas informativo quando o CPF/CNPJ permanece idêntico.
            drift_fields.append("holder_name")
    else:
        if current.holder_doc_hash:
            drift_fields.append("holder_doc")
            changed_dimensions.add("holder")
        elif current.holder_name_hash != snapshot.holder_name_hash:
            drift_fields.append("holder_name")
            changed_dimensions.add("holder")

    if current.utility_company_norm != snapshot.utility_company_norm:
        drift_fields.append("utility_company")
        changed_dimensions.add("utility_company")

    if current.address_hash != snapshot.address_hash:
        drift_fields.append("address")
        changed_dimensions.add("address")

    if current.coords_hash != snapshot.coords_hash:
        drift_fields.append("coords")
        changed_dimensions.add("coords")

    blocked = len(changed_dimensions) >= 2
    return drift_fields, blocked


# ==================== RESUMO DE DIREITOS, CONCESSÕES E SUSPENSÕES ====================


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
    has_active_dxf_grant: bool
    active_dxf_grant_expires_at: datetime | None
    paid_project_ids: frozenset[str]
    has_company_paid_right: bool
    revoked_event_ids: frozenset[str]
    next_extra_grant_id: str | None
    grant_status_by_id: dict[str, str]
    grant_consumed_project_by_id: dict[str, str]


def _empty_summary() -> CompanyEntitlementSummary:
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
        has_active_dxf_grant=False,
        active_dxf_grant_expires_at=None,
        paid_project_ids=frozenset(),
        has_company_paid_right=False,
        revoked_event_ids=frozenset(),
        next_extra_grant_id=None,
        grant_status_by_id={},
        grant_consumed_project_by_id={},
    )


def get_company_entitlement_summary(
    svc: Session,
    cnpj_hash_or_hashes: str | list[str] | tuple[str, ...],
    *,
    integrador_id: str | None = None,
    now: datetime | None = None,
) -> CompanyEntitlementSummary:
    ref_now = _as_utc(now) or _utcnow()
    if isinstance(cnpj_hash_or_hashes, str):
        hashes = [cnpj_hash_or_hashes] if cnpj_hash_or_hashes else []
    else:
        hashes = [h for h in cnpj_hash_or_hashes if h]
    if not hashes and not integrador_id:
        return _empty_summary()

    hashes_set = set(hashes)
    clauses = []
    if hashes:
        clauses.append(EntitlementLedgerEvent.cnpj_hash.in_(hashes))
    if integrador_id:
        clauses.append(EntitlementLedgerEvent.integrador_id == integrador_id)
    events = svc.scalars(
        select(EntitlementLedgerEvent)
        .where(or_(*clauses))
        .order_by(EntitlementLedgerEvent.created_at.asc(), EntitlementLedgerEvent.id.asc())
    ).all()

    revoked_ids = frozenset(
        ev.reference_event_id for ev in events if ev.event_type == "revoke_grant" and ev.reference_event_id
    )
    extra_grants: dict[str, EntitlementLedgerEvent] = {}
    window_grants: dict[str, EntitlementLedgerEvent] = {}
    dxf_grants: dict[str, EntitlementLedgerEvent] = {}
    paid_project_ids: set[str] = set()
    has_company_paid_right = False
    consumed_by_grant: dict[str, str] = {}
    consumed_events: list[EntitlementLedgerEvent] = []
    consumed_sources: dict[str, str] = {}
    consumed_ids: list[str] = []
    last_designated: str | None = None
    active_window = False
    max_window_exp: datetime | None = None
    active_dxf_grant = False
    max_dxf_exp: datetime | None = None
    base_used = False

    for ev in events:
        matches_cnpj = bool(hashes_set and ev.cnpj_hash in hashes_set)
        # Concessões e direitos pagos pertencem estritamente ao CNPJ verificado (nunca migram via integrador_id).
        if ev.event_type == "grant_extra_free_project" and matches_cnpj:
            extra_grants[ev.id] = ev
        elif ev.event_type == "grant_access_window" and matches_cnpj:
            window_grants[ev.id] = ev
        elif ev.event_type == "grant_dxf_access" and matches_cnpj:
            dxf_grants[ev.id] = ev
        elif ev.event_type == "paid_project_right" and matches_cnpj and ev.id not in revoked_ids:
            exp = _as_utc(ev.expires_at)
            if exp is None or exp > ref_now:
                if ev.project_id:
                    paid_project_ids.add(ev.project_id)
                else:
                    has_company_paid_right = True
        elif ev.event_type == "designate_free_project" and ev.project_id:
            last_designated = ev.project_id
        elif ev.event_type == "consume_free_project":
            consumed_events.append(ev)
            if ev.reference_event_id and ev.reference_event_id in extra_grants:
                consumed_by_grant[ev.reference_event_id] = ev.project_id or ""
                if ev.project_id and ev.project_id not in consumed_sources:
                    consumed_sources[ev.project_id] = "extra_free_project"
                    consumed_ids.append(ev.project_id)
            else:
                src = "free_project" if not base_used else "extra_free_project"
                base_used = True
                if src == "extra_free_project":
                    # Compatibilidade com consumos legados sem reference_event_id: vincula ao mais antigo livre.
                    for gid, gev in extra_grants.items():
                        if gid not in consumed_by_grant and gid not in revoked_ids:
                            consumed_by_grant[gid] = ev.project_id or ""
                            break
                if ev.project_id and ev.project_id not in consumed_sources:
                    consumed_sources[ev.project_id] = src
                    consumed_ids.append(ev.project_id)
                elif not ev.project_id:
                    consumed_ids.append("")

    grant_status_by_id: dict[str, str] = {}
    available_extra: list[EntitlementLedgerEvent] = []
    active_or_consumed_extra = 0
    for gid, gev in extra_grants.items():
        exp = _as_utc(gev.expires_at)
        if gid in consumed_by_grant:
            grant_status_by_id[gid] = "consumed"
            active_or_consumed_extra += 1
        elif gid in revoked_ids:
            grant_status_by_id[gid] = "revoked"
        elif exp is not None and exp <= ref_now:
            grant_status_by_id[gid] = "expired"
        else:
            grant_status_by_id[gid] = "active"
            active_or_consumed_extra += 1
            available_extra.append(gev)

    available_extra.sort(
        key=lambda e: (_as_utc(e.expires_at) or datetime(9999, 12, 31, tzinfo=timezone.utc), _as_utc(e.created_at) or ref_now, e.id)
    )
    next_extra_grant_id = available_extra[0].id if available_extra else None

    for gid, gev in window_grants.items():
        exp = _as_utc(gev.expires_at)
        if gid in revoked_ids:
            grant_status_by_id[gid] = "revoked"
        elif exp is not None and exp <= ref_now:
            grant_status_by_id[gid] = "expired"
        else:
            grant_status_by_id[gid] = "active"
            active_window = True
            if exp is not None and (max_window_exp is None or exp > max_window_exp):
                max_window_exp = exp

    for gid, gev in dxf_grants.items():
        exp = _as_utc(gev.expires_at)
        if gid in revoked_ids:
            grant_status_by_id[gid] = "revoked"
        elif exp is not None and exp <= ref_now:
            grant_status_by_id[gid] = "expired"
        else:
            grant_status_by_id[gid] = "active"
            active_dxf_grant = True
            if exp is not None and (max_dxf_exp is None or exp > max_dxf_exp):
                max_dxf_exp = exp

    base_remaining = 0 if base_used else BASE_FREE_PROJECTS_PER_CNPJ
    remaining = (base_remaining + len(available_extra)) if hashes else 0
    total = BASE_FREE_PROJECTS_PER_CNPJ + active_or_consumed_extra
    used = len(consumed_events)
    pending_designated = (
        last_designated
        if remaining > 0 and last_designated and last_designated not in consumed_sources
        else None
    )
    return CompanyEntitlementSummary(
        base_free_total=BASE_FREE_PROJECTS_PER_CNPJ,
        extra_free_granted=active_or_consumed_extra,
        free_slots_total=total,
        free_slots_used=used,
        free_slots_remaining=remaining,
        consumed_project_ids=[pid for pid in consumed_ids if pid],
        consumed_sources=consumed_sources,
        designated_project_id=pending_designated,
        has_active_access_window=active_window,
        active_access_window_expires_at=max_window_exp,
        has_active_dxf_grant=active_dxf_grant,
        active_dxf_grant_expires_at=max_dxf_exp,
        paid_project_ids=frozenset(paid_project_ids),
        has_company_paid_right=has_company_paid_right,
        revoked_event_ids=revoked_ids,
        next_extra_grant_id=next_extra_grant_id,
        grant_status_by_id=grant_status_by_id,
        grant_consumed_project_by_id=consumed_by_grant,
    )


def get_cnpj_suspension_state(
    svc: Session,
    cnpj_hashes: list[str] | tuple[str, ...],
) -> tuple[str | None, datetime | None, str | None]:
    """Suspensão vinculada ao CNPJ no livro imutável (persiste mesmo se a empresa for recadastrada)."""
    hashes = [h for h in cnpj_hashes if h]
    if not hashes:
        return None, None, None
    latest = svc.scalar(
        select(EntitlementLedgerEvent)
        .where(
            EntitlementLedgerEvent.cnpj_hash.in_(hashes),
            EntitlementLedgerEvent.event_type.in_(("suspend_company", "reactivate_company")),
        )
        .order_by(EntitlementLedgerEvent.created_at.desc(), EntitlementLedgerEvent.id.desc())
        .limit(1)
    )
    if latest is None or latest.event_type == "reactivate_company":
        return None, None, None
    return latest.scope, _as_utc(latest.created_at), latest.public_reason


def _default_public_reason(scope: str | None) -> str:
    return DEFAULT_PUBLIC_SUSPENSION_LOGIN if scope == "login" else DEFAULT_PUBLIC_SUSPENSION_EXTRACTION


def _get_effective_suspension_with_session(
    svc: Session,
    integrador: Integrador | None,
    usuario: Usuario | None,
    *,
    for_login: bool = False,
) -> tuple[str | None, str | None]:
    """Avalia suspensão usando a sessão já aberta (evita conexões aninhadas no pool)."""
    if not is_entitlements_schema_ready(svc):
        return None, None
    company_row = svc.get(Integrador, integrador.id) if integrador is not None else None
    user_row = svc.get(Usuario, usuario.id) if usuario is not None else None
    candidates: list[tuple[str | None, str | None]] = []
    if company_row is not None:
        candidates.append((company_row.suspension_scope, company_row.suspension_reason_public))
        res = resolve_company_cnpj(svc, company_row)
        if res.status == "verified":
            cnpj_scope, _, cnpj_pub = get_cnpj_suspension_state(svc, res.candidate_hashes)
            candidates.append((cnpj_scope, cnpj_pub))
    if user_row is not None:
        candidates.append((user_row.suspension_scope, user_row.suspension_reason_public))

    for scope, pub_reason in candidates:
        if scope == "login":
            return scope, pub_reason or DEFAULT_PUBLIC_SUSPENSION_LOGIN
    if not for_login:
        for scope, pub_reason in candidates:
            if scope == "extraction":
                return scope, pub_reason or DEFAULT_PUBLIC_SUSPENSION_EXTRACTION
    return None, None


def get_effective_suspension(
    db: Session,
    integrador: Integrador | None,
    usuario: Usuario | None,
    *,
    for_login: bool = False,
) -> tuple[str | None, str | None]:
    """Retorna (scope, public_reason) verificando usuário, empresa e livro por CNPJ.

    Degrada graciosamente quando a migration 012 ainda não foi aplicada.
    """
    if not is_entitlements_schema_ready(db):
        return None, None
    with Session(db.get_bind(), autoflush=False) as svc:
        return _get_effective_suspension_with_session(svc, integrador, usuario, for_login=for_login)


def _raise_suspended(scope: str, reason_public: str | None) -> None:
    message = reason_public or _default_public_reason(scope)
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
    """Prévia JSON é livre, mas recebe marca/degradação até o projeto possuir direito.

    Fail-closed: sem a migração 012 aplicada, nunca entrega prévia limpa.
    """
    if not is_entitlements_schema_ready(db):
        return True
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        if company is None:
            return True
        susp_scope, _ = _get_effective_suspension_with_session(svc, company, None, for_login=False)
        if susp_scope is not None:
            return True
        resolution = resolve_company_cnpj(svc, company)
        summary = get_company_entitlement_summary(
            svc, resolution.candidate_hashes, integrador_id=company.id
        )
        snapshot = get_active_identity_snapshot(svc, project.id)
        if snapshot is not None:
            current = compute_project_identity(project, key_version=_snapshot_key_version(snapshot))
            _, drift_blocked = evaluate_identity_drift(snapshot, current)
            if drift_blocked:
                return True
        if project.id in summary.consumed_sources:
            return False
        if resolution.status == "verified" and (
            summary.has_active_access_window
            or project.id in summary.paid_project_ids
            or summary.has_company_paid_right
        ):
            return False
        return True


def should_watermark_diagram_preview(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
) -> tuple[bool, str]:
    """Determina se a prévia do diagrama deve ser rasterizada (PNG) e qual texto queimar.

    Fail-closed: sem 012, retorna (True, PREVIEW_WATERMARK_TEXT).
    Em projeto PDF-only, mantém rasterizado indicando que DXF editável exige projeto pago ou concessão.
    """
    if not is_entitlements_schema_ready(db):
        return True, PREVIEW_WATERMARK_TEXT
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        if company is None:
            return True, PREVIEW_WATERMARK_TEXT
        susp_scope, _ = _get_effective_suspension_with_session(svc, company, None, for_login=False)
        if susp_scope is not None:
            return True, PREVIEW_WATERMARK_TEXT
        resolution = resolve_company_cnpj(svc, company)
        summary = get_company_entitlement_summary(
            svc, resolution.candidate_hashes, integrador_id=company.id
        )
        snapshot = get_active_identity_snapshot(svc, project.id)
        if snapshot is not None:
            current = compute_project_identity(project, key_version=_snapshot_key_version(snapshot))
            _, drift_blocked = evaluate_identity_drift(snapshot, current)
            if drift_blocked:
                return True, PREVIEW_WATERMARK_TEXT
        if resolution.status == "verified" and (
            summary.has_active_dxf_grant
            or project.id in summary.paid_project_ids
            or summary.has_company_paid_right
        ):
            return False, ""
        if project.id in summary.consumed_sources or (
            resolution.status == "verified" and summary.has_active_access_window
        ):
            return True, PREVIEW_PDF_ONLY_WATERMARK_TEXT
        return True, PREVIEW_WATERMARK_TEXT


def should_watermark_library_preview(
    db: Session,
    *,
    integrador: Integrador,
) -> bool:
    """Biblioteca de diagramas: prévia SVG limpa só com direito pago ou concessão DXF."""
    if not is_entitlements_schema_ready(db):
        return True
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        if company is None:
            return True
        susp_scope, _ = _get_effective_suspension_with_session(svc, company, None, for_login=False)
        if susp_scope is not None:
            return True
        resolution = resolve_company_cnpj(svc, company)
        if resolution.status != "verified":
            return True
        summary = get_company_entitlement_summary(
            svc, resolution.candidate_hashes, integrador_id=company.id
        )
        return not (
            summary.has_active_dxf_grant
            or summary.has_company_paid_right
            or bool(summary.paid_project_ids)
        )


def _build_project_status_with_session(
    svc: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario | None,
) -> dict[str, Any]:
    company = svc.get(Integrador, integrador.id) or integrador
    user_row = svc.get(Usuario, usuario.id) if usuario is not None else None
    susp_scope, susp_reason = _get_effective_suspension_with_session(svc, company, user_row, for_login=False)
    resolution = resolve_company_cnpj(svc, company)
    cnpj_locked = is_company_cnpj_locked(svc, company.id)
    summary = get_company_entitlement_summary(
        svc, resolution.candidate_hashes, integrador_id=company.id
    )
    snapshot = get_active_identity_snapshot(svc, project.id)
    drift_fields: list[str] = []
    drift_blocked = False
    if snapshot is not None:
        current = compute_project_identity(project, key_version=_snapshot_key_version(snapshot))
        drift_fields, drift_blocked = evaluate_identity_drift(snapshot, current)

    missing_id = missing_identity_fields(project)
    is_consumed = project.id in summary.consumed_sources
    is_designated = summary.designated_project_id == project.id
    has_paid_right = resolution.status == "verified" and (
        project.id in summary.paid_project_ids or summary.has_company_paid_right
    )
    has_dxf_grant = resolution.status == "verified" and summary.has_active_dxf_grant
    can_extract_dxf = susp_scope is None and not drift_blocked and (has_paid_right or has_dxf_grant)
    preview_watermark = not (
        is_consumed or (resolution.status == "verified" and summary.has_active_access_window) or has_paid_right
    )
    can_designate = (
        resolution.status == "verified"
        and not is_consumed
        and not summary.has_active_access_window
        and not has_paid_right
        and summary.free_slots_remaining > 0
    )

    blocked_code: str | None = None
    blocked_message: str | None = None
    requires_confirm = False
    can_extract = False

    if susp_scope is not None:
        blocked_code = "ACCOUNT_SUSPENDED"
        blocked_message = susp_reason or _default_public_reason(susp_scope)
    elif resolution.status != "verified":
        exc = _cnpj_error(resolution)
        blocked_code = exc.detail["code"]
        blocked_message = exc.detail["message"]
    elif drift_blocked:
        blocked_code = "IDENTITY_DRIFT_BLOCKED"
        blocked_message = (
            "Dois ou mais dados de identidade deste projeto (UC, titular, endereço, coordenadas ou concessionária) "
            "divergem da foto registrada na primeira extração. Para um novo cliente ou instalação, crie um novo projeto. "
            "Se for correção legítima, solicite revisão ao suporte."
        )
    elif has_paid_right or is_consumed or summary.has_active_access_window:
        can_extract = True
    elif summary.free_slots_remaining > 0:
        if missing_id:
            blocked_code = "IDENTITY_INCOMPLETE"
            blocked_message = (
                "Preencha o número da UC, o titular e o CPF/CNPJ ou endereço da instalação na etapa Cliente e UC "
                "antes de baixar o primeiro arquivo técnico em PDF e vincular seu projeto grátis."
            )
        else:
            can_extract = True
            requires_confirm = True
    else:
        blocked_code = "FREE_QUOTA_EXHAUSTED"
        blocked_message = (
            "O projeto grátis deste CNPJ já foi utilizado em outro projeto. "
            "Rascunhos, proposta comercial e prévias com marca d'água continuam livres; para extrair novos "
            "arquivos técnicos, solicite uma concessão ao suporte."
        )

    return {
        "project_id": project.id,
        "cnpj_status": resolution.status,
        "cnpj_verified": resolution.status == "verified",
        "cnpj_locked": cnpj_locked,
        "base_free_total": summary.base_free_total,
        "extra_free_granted": summary.extra_free_granted,
        "free_slots_total": summary.free_slots_total,
        "free_slots_used": summary.free_slots_used,
        "free_slots_remaining": summary.free_slots_remaining,
        "has_active_access_window": summary.has_active_access_window,
        "active_access_window_expires_at": summary.active_access_window_expires_at,
        "has_active_dxf_grant": has_dxf_grant,
        "active_dxf_grant_expires_at": summary.active_dxf_grant_expires_at if has_dxf_grant else None,
        "has_paid_project_right": has_paid_right,
        "can_extract_dxf": can_extract_dxf,
        "is_consumed_project": is_consumed,
        "is_designated_project": is_designated,
        "designated_project_id": summary.designated_project_id,
        "can_designate_here": can_designate,
        "can_extract_now": can_extract,
        "requires_free_confirmation": requires_confirm,
        "preview_watermark_required": preview_watermark,
        "missing_identity_fields": missing_id,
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
        susp_scope, susp_reason = _get_effective_suspension_with_session(svc, company, user_row, for_login=False)
        if susp_scope is not None:
            _raise_suspended(susp_scope, susp_reason)
        resolution = resolve_company_cnpj(svc, company)
        if resolution.status != "verified":
            raise _cnpj_error(resolution)

        lock_budget(svc, resolution.cnpj_hash, "entitlement")
        summary = get_company_entitlement_summary(
            svc, resolution.candidate_hashes, integrador_id=company.id
        )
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
    consumed_grant_id: str | None
    current_identity: ProjectIdentityDigest
    drift_fields: list[str]
    existing_snapshot_id: str | None
    identity_complete: bool
    allow_dxf: bool = False


def _raise_drift_blocked(drift_fields: list[str]) -> None:
    labels = [DRIFT_FIELD_LABELS.get(f, f) for f in drift_fields]
    joined = ", ".join(labels)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload(
            "IDENTITY_DRIFT_BLOCKED",
            f"O projeto grátis já foi vinculado a outra instalação ({joined} diferem da foto original). "
            "Permite-se corrigir ou complementar até um campo de identidade; para um novo cliente ou instalação, crie um novo projeto. "
            "Seu rascunho continua editável aqui.",
            drift_fields=drift_fields,
        ),
    )


def _raise_identity_incomplete(missing_fields: list[str]) -> None:
    label_map = {
        "uc": "número da UC",
        "holder": "nome ou CPF/CNPJ do titular",
        "holder_doc_or_address": "CPF/CNPJ do titular ou endereço da instalação",
    }
    labels = [label_map.get(f, f) for f in missing_fields]
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=_detail_payload(
            "IDENTITY_INCOMPLETE",
            f"Antes de baixar o primeiro arquivo técnico em PDF e vincular o projeto grátis, preencha: {', '.join(labels)}.",
            missing_fields=missing_fields,
        ),
    )


def _raise_dxf_requires_grant() -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload(
            "DXF_REQUIRES_GRANT",
            "No projeto grátis, os diagramas e documentos saem somente em PDF. "
            "Arquivos editáveis (.DXF, .SVG, planilhas Excel .XLSX/.XLSM e documentos Word .DOCX) "
            "exigem projeto pago ou concessão de acesso a editáveis pelo administrador — "
            "solicite liberação ao suporte. Seu direito do projeto grátis não foi consumido.",
        ),
    )


def _raise_confirm_free(project_id: str, designated_project_id: str | None, is_extra: bool) -> None:
    switching = bool(designated_project_id and designated_project_id != project_id)
    pdf_note = (
        " No projeto grátis, os diagramas e documentos saem somente em PDF "
        "(DXF, Excel do memorial e formulários editáveis ficam reservados para projetos pagos ou concessão do administrador)."
    )
    if is_extra:
        msg = (
            "Você tem um projeto grátis extra disponível para este CNPJ. "
            "Deseja usá-lo neste projeto? Após o primeiro arquivo em PDF baixado, o direito fica vinculado a este projeto."
            + pdf_note
        )
    elif switching:
        msg = (
            "Este CNPJ ainda tem o primeiro projeto grátis disponível (atualmente indicado em outro projeto ainda não extraído). "
            "Deseja trocar e usar seu projeto grátis neste projeto? Após a primeira extração, a escolha não pode mais ser trocada."
            + pdf_note
        )
    else:
        msg = (
            "Deseja usar o primeiro projeto grátis do seu CNPJ neste projeto? "
            "Após confirmar e baixar o primeiro arquivo técnico em PDF, corrigir e baixar novamente neste projeto será livre, "
            "mas o direito não poderá ser transferido para outro projeto."
            + pdf_note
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
    requires_dxf: bool = False,
) -> ExtractionPreflight:
    susp_scope, susp_reason = _get_effective_suspension_with_session(svc, company, user_row, for_login=False)
    if susp_scope is not None:
        _raise_suspended(susp_scope, susp_reason)
    resolution = resolve_company_cnpj(svc, company)
    if resolution.status != "verified":
        raise _cnpj_error(resolution)

    snapshot = get_active_identity_snapshot(svc, project.id)
    snap_ver = _snapshot_key_version(snapshot) if snapshot is not None else None
    current = compute_project_identity(project, key_version=snap_ver)
    missing_id = missing_identity_fields(project)
    drift_fields: list[str] = []
    if snapshot is not None:
        drift_fields, blocked = evaluate_identity_drift(snapshot, current)
        if blocked:
            _raise_drift_blocked(drift_fields)

    summary = get_company_entitlement_summary(
        svc, resolution.candidate_hashes, integrador_id=company.id
    )
    has_paid = (project.id in summary.paid_project_ids) or summary.has_company_paid_right
    allow_dxf = has_paid or summary.has_active_dxf_grant

    if requires_dxf:
        if has_paid:
            return ExtractionPreflight(
                cnpj_hash=resolution.cnpj_hash,
                entitlement_source="paid_project",
                will_consume=False,
                consumed_grant_id=None,
                current_identity=current,
                drift_fields=drift_fields,
                existing_snapshot_id=snapshot.id if snapshot else None,
                identity_complete=not missing_id,
                allow_dxf=True,
            )
        if summary.has_active_dxf_grant:
            return ExtractionPreflight(
                cnpj_hash=resolution.cnpj_hash,
                entitlement_source="dxf_grant",
                will_consume=False,
                consumed_grant_id=None,
                current_identity=current,
                drift_fields=drift_fields,
                existing_snapshot_id=snapshot.id if snapshot else None,
                identity_complete=not missing_id,
                allow_dxf=True,
            )
        _raise_dxf_requires_grant()

    if has_paid:
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source="paid_project",
            will_consume=False,
            consumed_grant_id=None,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
            identity_complete=not missing_id,
            allow_dxf=True,
        )
    if project.id in summary.consumed_sources:
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source=summary.consumed_sources[project.id],
            will_consume=False,
            consumed_grant_id=None,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
            identity_complete=not missing_id,
            allow_dxf=allow_dxf,
        )
    if summary.has_active_access_window:
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source="access_window",
            will_consume=False,
            consumed_grant_id=None,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
            identity_complete=not missing_id,
            allow_dxf=allow_dxf,
        )
    if summary.free_slots_remaining > 0:
        if missing_id:
            _raise_identity_incomplete(missing_id)
        is_extra = summary.free_slots_used > 0 and summary.next_extra_grant_id is not None
        if not confirm_free_project:
            _raise_confirm_free(project.id, summary.designated_project_id, is_extra)
        return ExtractionPreflight(
            cnpj_hash=resolution.cnpj_hash,
            entitlement_source="extra_free_project" if is_extra else "free_project",
            will_consume=True,
            consumed_grant_id=summary.next_extra_grant_id if is_extra else None,
            current_identity=current,
            drift_fields=drift_fields,
            existing_snapshot_id=snapshot.id if snapshot else None,
            identity_complete=True,
            allow_dxf=allow_dxf,
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_detail_payload(
            "FREE_QUOTA_EXHAUSTED",
            "O projeto grátis deste CNPJ já foi utilizado em outro projeto. "
            "Você pode continuar editando rascunhos, proposta comercial e prévias com marca d'água.",
        ),
    )


def preflight_extraction_entitlement(
    db: Session,
    *,
    project: Project,
    integrador: Integrador,
    usuario: Usuario,
    confirm_free_project: bool = False,
    requires_dxf: bool = False,
) -> ExtractionPreflight:
    """Valida direito/suspensão/identidade/deriva ANTES de gerar o arquivo, sem consumir nada."""
    if integrador is None or usuario is None:
        raise HTTPException(status_code=403, detail="Empresa ou usuário inválido.")
    require_entitlements_schema_ready(db)
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id) or integrador
        user_row = svc.get(Usuario, usuario.id) or usuario
        return _evaluate_extraction_gate(
            svc,
            project=project,
            company=company,
            user_row=user_row,
            confirm_free_project=confirm_free_project,
            requires_dxf=requires_dxf,
        )


def _evaluate_library_dxf_gate(
    svc: Session,
    *,
    company: Integrador,
    user_row: Usuario,
) -> tuple[str, str]:
    susp_scope, susp_reason = _get_effective_suspension_with_session(svc, company, user_row, for_login=False)
    if susp_scope is not None:
        _raise_suspended(susp_scope, susp_reason)
    resolution = resolve_company_cnpj(svc, company)
    if resolution.status != "verified":
        raise _cnpj_error(resolution)
    summary = get_company_entitlement_summary(
        svc, resolution.candidate_hashes, integrador_id=company.id
    )
    if summary.has_company_paid_right or summary.paid_project_ids:
        return resolution.cnpj_hash, "paid_project"
    if summary.has_active_dxf_grant:
        return resolution.cnpj_hash, "dxf_grant"
    _raise_dxf_requires_grant()
    raise AssertionError("unreachable")


def preflight_library_dxf_entitlement(
    db: Session,
    *,
    integrador: Integrador,
    usuario: Usuario,
) -> tuple[str, str]:
    """Valida acesso DXF na Biblioteca sem consumir projeto grátis nem gravar foto."""
    if integrador is None or usuario is None:
        raise HTTPException(status_code=403, detail="Empresa ou usuário inválido.")
    require_entitlements_schema_ready(db)
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id) or integrador
        user_row = svc.get(Usuario, usuario.id) or usuario
        return _evaluate_library_dxf_gate(svc, company=company, user_row=user_row)


# ==================== SINAIS ANTIFRAUDE NORMALIZADOS ====================


def normalize_br_phone(raw: str | None) -> str:
    """Normaliza telefone BR: remove +55/0 inicial e uniformiza celular com 9 dígitos."""
    digits = re.sub(r"\D+", "", raw or "").lstrip("0")
    if not digits:
        return ""
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if len(digits) == 10 and digits[2] in "6789":
        digits = f"{digits[:2]}9{digits[2:]}"
    if len(digits) < 10 or len(digits) > 11:
        return ""
    return digits


def normalize_rt_registration(raw: str | None) -> str:
    """Normaliza registro de RT preservando conselho, UF e removendo zeros à esquerda."""
    text = _strip_accents((raw or "").upper())
    if not text:
        return ""
    council_match = re.search(r"\b(CREA|CRT|CFT|CAU)\b", text)
    council = council_match.group(1) if council_match else ""
    uf = ""
    for candidate in re.findall(r"\b([A-Z]{2})\b", text):
        if candidate in _BR_UFS:
            uf = candidate
            break
    digits_groups = re.findall(r"\d+", text)
    num = "".join(digits_groups).lstrip("0")
    if len(num) < 4:
        return ""
    if council or uf:
        return f"{council or 'REG'}:{uf or 'BR'}:{num}"
    return f"NUM:{num}"


def normalize_signal_email(raw: str | None) -> str:
    """Normaliza e-mail (minúsculo, remove +tag e pontos no Gmail/Googlemail)."""
    cleaned = (raw or "").strip().lower()
    if "@" not in cleaned:
        return ""
    local, domain = cleaned.split("@", 1)
    if not local or not domain or "." not in domain:
        return ""
    if domain == "googlemail.com":
        domain = "gmail.com"
    if "+" in local:
        local = local.split("+", 1)[0]
    if domain == "gmail.com":
        local = local.replace(".", "")
    if not local:
        return ""
    return f"{local}@{domain}"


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
        reg = normalize_rt_registration(profile.registration_number)
        if reg:
            signals.add(("rt_registration", hash_fraud_signal("rt_registration", reg)))
        rnp_digits = re.sub(r"\D+", "", profile.rnp or "").lstrip("0")
        if len(rnp_digits) >= 6:
            signals.add(("rt_registration", hash_fraud_signal("rt_registration", f"RNP:{rnp_digits}")))
        phone = normalize_br_phone(profile.phone)
        if phone:
            signals.add(("responsible_phone", hash_fraud_signal("responsible_phone", phone)))

    art_cfg = project.art_config if isinstance(project.art_config, dict) else {}
    for key in ("rt_registro", "registration_number", "crea", "crt"):
        reg = normalize_rt_registration(str(art_cfg.get(key) or ""))
        if reg:
            signals.add(("rt_registration", hash_fraud_signal("rt_registration", reg)))
    if rt_email := normalize_signal_email(str(art_cfg.get("rt_email") or "")):
        signals.add(("responsible_email", hash_fraud_signal("responsible_email", rt_email)))

    hom_cfg = project.homologation_config if isinstance(project.homologation_config, dict) else {}
    forms = hom_cfg.get("official_forms") if isinstance(hom_cfg.get("official_forms"), dict) else {}
    if app_email := normalize_signal_email(str(forms.get("applicant_email") or "")):
        signals.add(("responsible_email", hash_fraud_signal("responsible_email", app_email)))

    # E-mail do responsável/conta (com remoção de +alias e pontos no Gmail para detectar reuso de caixa postal).
    if acct_email := normalize_signal_email(user_row.email):
        signals.add(("responsible_email", hash_fraud_signal("responsible_email", acct_email)))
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
    requires_dxf: bool = False,
) -> ExtractionLedgerEvent:
    """Confirma atomicamente (sob lock por CNPJ) consumo, foto não vazia, sinais e evento de extração."""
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
            requires_dxf=requires_dxf,
        )

        consume_event_id: str | None = None
        if recheck.will_consume:
            consume_event = EntitlementLedgerEvent(
                cnpj_hash=recheck.cnpj_hash,
                event_type="consume_free_project",
                integrador_id=company.id,
                usuario_id=user_row.id,
                project_id=project.id,
                reference_event_id=recheck.consumed_grant_id,
                actor_usuario_id=user_row.id,
                reason=f"Consumo confirmado na extração ({extraction_type}).",
                metadata_json={
                    "extraction_type": extraction_type,
                    "entitlement_source": recheck.entitlement_source,
                    "grant_event_id": recheck.consumed_grant_id,
                },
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

        if recheck.existing_snapshot_id is None and recheck.identity_complete:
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
        from app.services.generation_control import confirm_generation

        svc.add(extraction_event)
        confirm_generation(db, svc)
        svc.commit()
        svc.refresh(extraction_event)
        return extraction_event


def record_library_dxf_extraction(
    db: Session,
    *,
    integrador: Integrador,
    usuario: Usuario,
    cnpj_hash: str,
    artifact_key: str,
    payload_bytes: bytes,
) -> ExtractionLedgerEvent:
    """Registra download de DXF da Biblioteca no livro de extrações com recheck sob lock."""
    if integrador is None or usuario is None:
        raise HTTPException(status_code=403, detail="Empresa ou usuário inválido.")
    with Session(db.get_bind(), autoflush=False) as svc:
        company = svc.get(Integrador, integrador.id)
        user_row = svc.get(Usuario, usuario.id)
        if company is None or user_row is None:
            raise HTTPException(status_code=403, detail="Empresa ou usuário inválido.")
        lock_budget(svc, cnpj_hash, "entitlement")
        checked_hash, source = _evaluate_library_dxf_gate(svc, company=company, user_row=user_row)
        extraction_event = ExtractionLedgerEvent(
            project_id=None,
            integrador_id=company.id,
            usuario_id=user_row.id,
            cnpj_hash=checked_hash,
            extraction_type="library_dxf",
            artifact_key=(artifact_key or "")[:120],
            entitlement_source=source,
            file_sha256=hashlib.sha256(payload_bytes).hexdigest(),
            file_size_bytes=len(payload_bytes),
            uc_hash="",
            holder_doc_hash="",
            holder_name_hash="",
            utility_company_norm="",
            address_hash="",
            coords_hash="",
            drift_fields=[],
        )
        svc.add(extraction_event)
        svc.commit()
        svc.refresh(extraction_event)
        return extraction_event


def confirm_header_enabled(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "sim"}


# ==================== MARCA D'ÁGUA QUEIMADA E DEGRADAÇÃO DE PRÉVIA ====================


def _svg_dimensions(svg: str) -> tuple[float, float]:
    vb_match = re.search(
        r'viewBox=["\']\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*["\']',
        svg,
        re.IGNORECASE,
    )
    if vb_match:
        vw, vh = float(vb_match.group(3)), float(vb_match.group(4))
        if vw > 0 and vh > 0:
            return vw, vh
    w_match = re.search(r'\bwidth=["\']\s*([\d.]+)', svg, re.IGNORECASE)
    h_match = re.search(r'\bheight=["\']\s*([\d.]+)', svg, re.IGNORECASE)
    vw = float(w_match.group(1)) if w_match else 1200.0
    vh = float(h_match.group(1)) if h_match else 800.0
    if vw <= 0 or vh <= 0:
        return 1200.0, 800.0
    return vw, vh


def render_burned_watermark_preview_data_uri(
    svg: str,
    *,
    watermark_text: str = PREVIEW_WATERMARK_TEXT,
) -> str:
    """Rasteriza o SVG em PNG de resolução limitada (~1400 px no lado maior) com marca d'água queimada nos pixels.

    Não devolve vetor limpo nem grupo SVG removível.
    """
    import pypdfium2
    import weasyprint
    from PIL import Image, ImageDraw, ImageFont

    if not svg:
        return ""
    if svg.startswith("data:image/png;base64,"):
        return svg

    vw, vh = _svg_dimensions(svg)
    scale_to_fit = _MAX_PREVIEW_EDGE_PX / max(vw, vh)
    page_w = max(320, int(round(vw * scale_to_fit)))
    page_h = max(240, int(round(vh * scale_to_fit)))

    # Garante SVG limpo de scripts/referências externas antes de rasterizar.
    svg_clean = re.sub(r"<script\b[^>]*>.*?</script>", "", svg, flags=re.IGNORECASE | re.DOTALL)
    html = (
        f"<!doctype html><html><head><meta charset='utf-8'/>"
        f"<style>@page{{size:{page_w}px {page_h}px;margin:0;}}"
        f"html,body{{margin:0;padding:0;width:{page_w}px;height:{page_h}px;overflow:hidden;background:#fff;}}"
        f"svg{{width:100%;height:100%;display:block;}}</style></head>"
        f"<body>{svg_clean}</body></html>"
    )
    pdf_bytes = weasyprint.HTML(string=html).write_pdf()
    pdf_doc = pypdfium2.PdfDocument(pdf_bytes)
    try:
        img = pdf_doc[0].render(scale=1.0).to_pil().convert("RGBA")
    finally:
        pdf_doc.close()

    overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
    grid_draw = ImageDraw.Draw(overlay)
    w, h = img.size
    step = max(70, min(w, h) // 6)
    for offset in range(-h, w + h, step):
        grid_draw.line([(offset, 0), (offset + h, h)], fill=(180, 83, 9, 28), width=1)
        grid_draw.line([(offset, h), (offset + h, 0)], fill=(15, 23, 42, 18), width=1)

    font_size = max(16, min(w, h) // 18)
    try:
        font = ImageFont.load_default(size=font_size)
    except TypeError:
        font = ImageFont.load_default()

    tile_w = max(360, font_size * max(22, len(watermark_text) // 2 + 6))
    tile_h = max(140, font_size * 6)
    tile = Image.new("RGBA", (tile_w, tile_h), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(tile)
    tdraw.text((16, tile_h // 2 - font_size // 2), watermark_text, fill=(180, 83, 9, 108), font=font)
    rot = tile.rotate(24, expand=True)

    step_y = max(90, rot.height // 2 + 24)
    step_x = max(180, rot.width // 2 + 40)
    row = 0
    for y in range(-rot.height, h + rot.height, step_y):
        x_start = -rot.width + (step_x // 2 if row % 2 else 0)
        for x in range(x_start, w + rot.width, step_x):
            overlay.alpha_composite(rot, (x, y))
        row += 1

    burned = Image.alpha_composite(img, overlay).convert("RGB")
    buf = io.BytesIO()
    burned.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def degrade_art_draft_for_preview(draft: Any) -> Any:
    """Degrada profundamente a prévia de ART/TRT enquanto o projeto não tem direito.

    Preserva activity_description (texto editável do próprio usuário) para não sobrescrever rascunho no autosave.
    """
    draft.preview_watermark_applied = True
    draft.structured_json = {
        "preview_only": True,
        "notice": "PRÉVIA — espelho estruturado completo liberado após vincular o direito deste projeto.",
    }
    draft.technical_observations = "PRÉVIA — observações técnicas completas liberadas após vincular o direito deste projeto."
    return draft


def degrade_homologation_for_preview(dossier: Any) -> Any:
    """Degrada profundamente a prévia de homologação sem impedir navegação ou salvamento de rascunho."""
    notice = "PRÉVIA — detalhamento liberado após vincular o direito deste projeto."
    dossier.preview_watermark_applied = True
    calc = getattr(dossier, "calculations", None)
    if calc is not None:
        calc.dc_formula_text = "PRÉVIA — memória detalhada liberada após vincular o direito do projeto."
        calc.ac_formula_text = "PRÉVIA — memória detalhada liberada após vincular o direito do projeto."
        calc.dps_specification = "PRÉVIA"
        calc.grounding_specification = "PRÉVIA"
        calc.ac_breaker_specification = "PRÉVIA"
        calc.irradiation_detail = None
    dossier.entregaveis = {}
    dossier.official_forms = None
    dossier.official_forms_draft = None
    if isinstance(getattr(dossier, "form_options", None), dict):
        dossier.form_options = {
            "declarations": dossier.form_options.get("declarations", {}),
            "filenames": {},
        }
    else:
        dossier.form_options = None
    dossier.package_files = []
    dossier.applicable_norms = []
    checklist = getattr(dossier, "checklist", None)
    if isinstance(checklist, list):
        for item in checklist:
            item.detail = notice
            item.recommendation = None
    return dossier


# ==================== ALERTAS ANTIFRAUDE COM IDENTIFICAÇÃO DA OUTRA EMPRESA ====================


def _build_company_refs(
    svc: Session,
    rows: list[EntitlementConsumptionSignal],
    *,
    exclude_company_id: str | None = None,
    exclude_cnpj_hashes: set[str] | tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    excluded_hashes = set(exclude_cnpj_hashes)
    by_company: dict[str, str] = {}
    for row in rows:
        if exclude_company_id and row.integrador_id == exclude_company_id:
            continue
        if excluded_hashes and row.cnpj_hash in excluded_hashes:
            continue
        by_company.setdefault(row.integrador_id, row.cnpj_hash)
    if not by_company:
        return []
    existing = {
        c.id: c
        for c in svc.scalars(select(Integrador).where(Integrador.id.in_(list(by_company.keys())))).all()
    }
    refs: list[dict[str, Any]] = []
    for cid in sorted(by_company.keys()):
        comp = existing.get(cid)
        chash = by_company[cid]
        if comp is not None:
            refs.append(
                {
                    "company_id": comp.id,
                    "company_name": comp.nome_empresa,
                    "cnpj_masked": mask_cnpj_lgpd(comp.cnpj),
                    "cnpj_hash_short": chash[-12:],
                    "deleted": False,
                }
            )
        else:
            refs.append(
                {
                    "company_id": None,
                    "company_name": "Empresa removida",
                    "cnpj_masked": None,
                    "cnpj_hash_short": chash[-12:],
                    "deleted": True,
                }
            )
    return refs[:20]


def get_fraud_alerts_for_company(
    svc: Session,
    integrador_id: str | None,
    *,
    cnpj_hashes: list[str] | tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Retorna sinais compartilhados entre CNPJs distintos, deduplicados por signal_type."""
    if not is_entitlements_schema_ready(svc):
        return []
    clauses = []
    if integrador_id:
        clauses.append(EntitlementConsumptionSignal.integrador_id == integrador_id)
    if cnpj_hashes:
        clauses.append(EntitlementConsumptionSignal.cnpj_hash.in_(list(cnpj_hashes)))
    if not clauses:
        return []
    own_rows = svc.scalars(select(EntitlementConsumptionSignal).where(or_(*clauses))).all()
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

    rows_by_type: dict[str, list[EntitlementConsumptionSignal]] = {}
    for (sig_type, _sig_hash), rows in by_pair.items():
        if len({r.cnpj_hash for r in rows}) < 2:
            continue
        rows_by_type.setdefault(sig_type, []).extend(rows)

    excluded_hashes = set(cnpj_hashes)
    alerts: list[dict[str, Any]] = []
    for sig_type, rows in sorted(rows_by_type.items()):
        distinct_cnpjs = {r.cnpj_hash for r in rows}
        other_refs = _build_company_refs(
            svc,
            rows,
            exclude_company_id=integrador_id,
            exclude_cnpj_hashes=excluded_hashes,
        )
        last_seen = max((_as_utc(r.created_at) for r in rows if r.created_at is not None), default=None)
        alerts.append(
            {
                "signal_type": sig_type,
                "signal_label": SIGNAL_LABELS.get(sig_type, sig_type),
                "distinct_cnpjs_count": len(distinct_cnpjs),
                "other_company_ids": [r["company_id"] for r in other_refs if r["company_id"]],
                "other_companies": other_refs,
                "last_seen_at": last_seen,
            }
        )
    return alerts


def get_fraud_alert_counts_for_companies(svc: Session, integrador_ids: list[str]) -> dict[str, int]:
    """Calcula em lote a contagem de tipos de sinais antifraude distintos por empresa sem N+1."""
    clean_ids = [cid for cid in integrador_ids if cid]
    if not clean_ids or not is_entitlements_schema_ready(svc):
        return {cid: 0 for cid in clean_ids}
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
    alert_types_by_company: dict[str, set[str]] = {cid: set() for cid in clean_ids}
    for row in own_rows:
        pair = (row.signal_type, row.signal_hash)
        if len(cnpjs_by_pair.get(pair, set())) >= 2:
            alert_types_by_company.setdefault(row.integrador_id, set()).add(row.signal_type)
    return {cid: len(alert_types_by_company.get(cid, set())) for cid in clean_ids}


# ==================== CONSULTAS E MUTAÇÕES ADMIN ====================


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
        summary = get_company_entitlement_summary(
            svc, resolution.candidate_hashes, integrador_id=company.id
        )
        cnpj_susp_scope, _, _ = get_cnpj_suspension_state(svc, resolution.candidate_hashes)
        items.append(
            {
                "company_id": company.id,
                "company_name": company.nome_empresa,
                "cnpj_masked": resolution.cnpj_masked,
                "cnpj_hash": resolution.cnpj_hash or None,
                "cnpj_status": resolution.status,
                "cnpj_verified": resolution.status == "verified",
                "cnpj_locked": is_company_cnpj_locked(svc, company.id),
                "free_slots_total": summary.free_slots_total,
                "free_slots_used": summary.free_slots_used,
                "free_slots_remaining": summary.free_slots_remaining,
                "has_active_access_window": summary.has_active_access_window,
                "active_access_window_expires_at": summary.active_access_window_expires_at,
                "has_active_dxf_grant": summary.has_active_dxf_grant,
                "active_dxf_grant_expires_at": summary.active_dxf_grant_expires_at,
                "suspension_scope": company.suspension_scope or cnpj_susp_scope,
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


def _assemble_detail(
    svc: Session,
    *,
    company: Integrador | None,
    cnpj_hashes: list[str],
    cnpj_masked: str | None,
    cnpj_status: str,
) -> dict[str, Any]:
    company_id = company.id if company is not None else None
    summary = get_company_entitlement_summary(svc, cnpj_hashes, integrador_id=company_id)
    cnpj_susp_scope, cnpj_susp_at, cnpj_susp_pub = get_cnpj_suspension_state(svc, cnpj_hashes)

    ev_clauses = []
    if cnpj_hashes:
        ev_clauses.append(EntitlementLedgerEvent.cnpj_hash.in_(cnpj_hashes))
    if company_id:
        ev_clauses.append(EntitlementLedgerEvent.integrador_id == company_id)
    ledger_events = (
        svc.scalars(
            select(EntitlementLedgerEvent)
            .where(or_(*ev_clauses))
            .order_by(EntitlementLedgerEvent.created_at.asc(), EntitlementLedgerEvent.id.asc())
        ).all()
        if ev_clauses
        else []
    )

    ext_clauses = []
    if cnpj_hashes:
        ext_clauses.append(ExtractionLedgerEvent.cnpj_hash.in_(cnpj_hashes))
    if company_id:
        ext_clauses.append(ExtractionLedgerEvent.integrador_id == company_id)
    extractions = (
        svc.scalars(
            select(ExtractionLedgerEvent)
            .where(or_(*ext_clauses))
            .order_by(ExtractionLedgerEvent.created_at.asc(), ExtractionLedgerEvent.id.asc())
        ).all()
        if ext_clauses
        else []
    )

    users = (
        svc.scalars(
            select(Usuario)
            .where(Usuario.integrador_id == company_id)
            .order_by(Usuario.created_at.asc(), Usuario.id.asc())
        ).all()
        if company_id
        else []
    )
    projects_count = (
        int(svc.scalar(select(func.count(Project.id)).where(Project.integrador_id == company_id)) or 0)
        if company_id
        else 0
    )
    fraud_alerts = get_fraud_alerts_for_company(svc, company_id, cnpj_hashes=cnpj_hashes)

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
                    "status": summary.grant_status_by_id.get(ev.id, "active"),
                    "expires_at": _as_utc(ev.expires_at),
                    "reason": ev.reason,
                    "actor_usuario_id": ev.actor_usuario_id,
                    "actor_nome": actor_nome,
                    "created_at": occurred,
                    "revoked": rev is not None,
                    "revoked_at": _as_utc(rev.created_at) if rev else None,
                    "revoked_by_nome": actor_names.get(rev.actor_usuario_id or "") if rev else None,
                    "consumed_project_id": summary.grant_consumed_project_by_id.get(ev.id) or None,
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
                "public_reason": ev.public_reason,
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

    susp_scope = (company.suspension_scope if company is not None else None) or cnpj_susp_scope
    susp_at = (_as_utc(company.suspended_at) if company is not None else None) or cnpj_susp_at
    susp_pub = (company.suspension_reason_public if company is not None else None) or cnpj_susp_pub

    return {
        "company_id": company_id,
        "company_name": company.nome_empresa if company is not None else "Histórico sem empresa cadastrada",
        "cnpj_masked": cnpj_masked,
        "cnpj_hash": cnpj_hashes[0] if cnpj_hashes else None,
        "cnpj_status": cnpj_status,
        "cnpj_verified": cnpj_status == "verified",
        "cnpj_locked": is_company_cnpj_locked(svc, company_id) if company_id else bool(summary.consumed_project_ids),
        "company_deleted": company is None,
        "suspension_scope": susp_scope,
        "suspended_at": susp_at,
        "suspension_reason_public": susp_pub,
        "base_free_total": summary.base_free_total,
        "extra_free_granted": summary.extra_free_granted,
        "free_slots_total": summary.free_slots_total,
        "free_slots_used": summary.free_slots_used,
        "free_slots_remaining": summary.free_slots_remaining,
        "consumed_project_ids": summary.consumed_project_ids,
        "designated_project_id": summary.designated_project_id,
        "has_active_access_window": summary.has_active_access_window,
        "active_access_window_expires_at": summary.active_access_window_expires_at,
        "has_active_dxf_grant": summary.has_active_dxf_grant,
        "active_dxf_grant_expires_at": summary.active_dxf_grant_expires_at,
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


def get_admin_entitlement_company_detail(svc: Session, company_id: str) -> dict[str, Any]:
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    resolution = resolve_company_cnpj(svc, company)
    return _assemble_detail(
        svc,
        company=company,
        cnpj_hashes=list(resolution.candidate_hashes),
        cnpj_masked=resolution.cnpj_masked,
        cnpj_status=resolution.status,
    )


def get_admin_entitlement_by_cnpj_hash(svc: Session, cnpj_hash: str) -> dict[str, Any]:
    clean = (cnpj_hash or "").strip()
    if not clean:
        raise HTTPException(status_code=422, detail="Hash de CNPJ inválido.")
    any_event = svc.scalar(
        select(EntitlementLedgerEvent.id).where(EntitlementLedgerEvent.cnpj_hash == clean).limit(1)
    )
    company: Integrador | None = None
    last_ev = svc.scalar(
        select(EntitlementLedgerEvent)
        .where(EntitlementLedgerEvent.cnpj_hash == clean, EntitlementLedgerEvent.integrador_id.is_not(None))
        .order_by(EntitlementLedgerEvent.created_at.desc(), EntitlementLedgerEvent.id.desc())
        .limit(1)
    )
    if last_ev is not None and last_ev.integrador_id:
        company = svc.get(Integrador, last_ev.integrador_id)
    if company is None and any_event is None:
        raise HTTPException(status_code=404, detail="Nenhum histórico encontrado para este CNPJ.")
    if company is not None:
        resolution = resolve_company_cnpj(svc, company)
        hashes = list(dict.fromkeys([clean, *resolution.candidate_hashes]))
        return _assemble_detail(
            svc,
            company=company,
            cnpj_hashes=hashes,
            cnpj_masked=resolution.cnpj_masked,
            cnpj_status=resolution.status,
        )
    return _assemble_detail(
        svc,
        company=None,
        cnpj_hashes=[clean],
        cnpj_masked=None,
        cnpj_status="verified",
    )


def get_admin_entitlement_by_raw_cnpj(svc: Session, raw_cnpj: str) -> dict[str, Any]:
    if not is_valid_cnpj(raw_cnpj):
        raise HTTPException(status_code=422, detail="CNPJ inválido (verifique os 14 dígitos e os DVs).")
    hashes = candidate_cnpj_hashes(raw_cnpj)
    masked = mask_cnpj_lgpd(raw_cnpj)
    last_ev = svc.scalar(
        select(EntitlementLedgerEvent)
        .where(EntitlementLedgerEvent.cnpj_hash.in_(hashes), EntitlementLedgerEvent.integrador_id.is_not(None))
        .order_by(EntitlementLedgerEvent.created_at.desc(), EntitlementLedgerEvent.id.desc())
        .limit(1)
    )
    company = svc.get(Integrador, last_ev.integrador_id) if (last_ev and last_ev.integrador_id) else None
    if company is None and not svc.scalar(
        select(EntitlementLedgerEvent.id).where(EntitlementLedgerEvent.cnpj_hash.in_(hashes)).limit(1)
    ):
        raise HTTPException(status_code=404, detail="Nenhum histórico encontrado para este CNPJ.")
    return _assemble_detail(
        svc,
        company=company,
        cnpj_hashes=hashes,
        cnpj_masked=masked,
        cnpj_status="verified",
    )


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
    # Nenhuma concessão pode nascer órfã sem CNPJ verificado.
    if resolution.status != "verified":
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

    lock_budget(svc, resolution.cnpj_hash, "entitlement")
    ev = EntitlementLedgerEvent(
        cnpj_hash=resolution.cnpj_hash,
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
    if original.event_type == "grant_extra_free_project":
        summary = get_company_entitlement_summary(
            svc, [original.cnpj_hash], integrador_id=original.integrador_id
        )
        if summary.grant_status_by_id.get(original.id) == "consumed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=_detail_payload(
                    "GRANT_ALREADY_CONSUMED",
                    "Este projeto grátis extra já foi consumido e não pode ser revogado retroativamente. "
                    "Se precisar interromper novas extrações, suspenda a empresa ou o usuário com motivo registrado.",
                ),
            )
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
    if svc.get(Integrador, original.integrador_id) is None:
        return ev, get_admin_entitlement_by_cnpj_hash(svc, original.cnpj_hash)
    return ev, get_admin_entitlement_company_detail(svc, original.integrador_id)


def _find_companies_for_cnpj_hashes(svc: Session, cnpj_hashes: list[str]) -> list[Integrador]:
    if not cnpj_hashes:
        return []
    target = set(cnpj_hashes)
    matches: list[Integrador] = []
    for comp in svc.scalars(select(Integrador)).all():
        digits = normalize_cpf_cnpj(comp.cnpj)
        if digits and any(h in target for h in candidate_cnpj_hashes(digits)):
            matches.append(comp)
    return matches


def admin_suspend_company(
    svc: Session,
    *,
    actor: Usuario,
    company_id: str,
    scope: str,
    reason: str,
    public_reason: str | None,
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
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else f"unverified:{company.id}"
    public_msg = (public_reason or "").strip() or _default_public_reason(scope)
    now = _utcnow()
    company.suspension_scope = scope
    company.suspended_at = now
    company.suspension_reason_public = public_msg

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
        public_reason=public_msg,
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
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else f"unverified:{company.id}"
    prev_scope = company.suspension_scope or (
        get_cnpj_suspension_state(svc, resolution.candidate_hashes)[0] if resolution.status == "verified" else None
    )
    company.suspension_scope = None
    company.suspended_at = None
    company.suspension_reason_public = None
    if resolution.status == "verified":
        for peer in _find_companies_for_cnpj_hashes(svc, list(resolution.candidate_hashes)):
            peer.suspension_scope = None
            peer.suspended_at = None
            peer.suspension_reason_public = None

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
    public_reason: str | None,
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
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else f"unverified:{company.id}"
    public_msg = (public_reason or "").strip() or _default_public_reason(scope)
    target.suspension_scope = scope
    target.suspended_at = _utcnow()
    target.suspension_reason_public = public_msg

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
        public_reason=public_msg,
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
    ledger_key = resolution.cnpj_hash if resolution.status == "verified" else f"unverified:{company.id}"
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


def admin_correct_company_cnpj(
    svc: Session,
    *,
    actor: Usuario,
    company_id: str,
    new_cnpj: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    if not is_valid_cnpj(new_cnpj):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="CNPJ inválido (verifique os 14 dígitos e os dígitos verificadores).",
        )
    company = svc.get(Integrador, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa não encontrada.")
    prev_digits = normalize_cpf_cnpj(company.cnpj)
    new_digits = normalize_cpf_cnpj(new_cnpj)
    formatted = format_cnpj(new_digits)
    prev_hash = hash_entitlement_cnpj(prev_digits) if prev_digits else ""
    new_hash = hash_entitlement_cnpj(new_digits)

    lock_budget(svc, new_hash, "entitlement")
    company.cnpj = formatted
    profile = svc.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == company.id))
    if profile is not None:
        profile.cnpj = formatted

    ev = EntitlementLedgerEvent(
        cnpj_hash=new_hash,
        event_type="correct_company_cnpj",
        integrador_id=company.id,
        actor_usuario_id=actor.id,
        reason=reason.strip(),
        metadata_json={"previous_cnpj_hash": prev_hash, "new_cnpj_hash": new_hash, "via": "api"},
    )
    svc.add(ev)
    svc.flush()
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_CNPJ_CORRECTED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "correct_company_cnpj",
            "target_integrador_id": company.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)


def admin_correct_identity_snapshot(
    svc: Session,
    *,
    actor: Usuario,
    project_id: str,
    reason: str,
    ip: str,
) -> tuple[EntitlementLedgerEvent, dict[str, Any]]:
    project = svc.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    company = svc.get(Integrador, project.integrador_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Empresa do projeto não encontrada.")
    missing_id = missing_identity_fields(project)
    if missing_id:
        _raise_identity_incomplete(missing_id)
    resolution = resolve_company_cnpj(svc, company)
    if resolution.status != "verified":
        raise _cnpj_error(resolution)

    lock_budget(svc, resolution.cnpj_hash, "entitlement")
    prev_snapshot = get_active_identity_snapshot(svc, project.id)
    current = compute_project_identity(project)
    ev = EntitlementLedgerEvent(
        cnpj_hash=resolution.cnpj_hash,
        event_type="correct_identity_snapshot",
        integrador_id=company.id,
        project_id=project.id,
        actor_usuario_id=actor.id,
        reason=reason.strip(),
        metadata_json={"supersedes_snapshot_id": prev_snapshot.id if prev_snapshot else None, "via": "api"},
    )
    svc.add(ev)
    svc.flush()
    svc.add(
        ProjectIdentitySnapshot(
            project_id=project.id,
            integrador_id=company.id,
            cnpj_hash=resolution.cnpj_hash,
            uc_hash=current.uc_hash,
            holder_doc_hash=current.holder_doc_hash,
            holder_name_hash=current.holder_name_hash,
            utility_company_norm=current.utility_company_norm,
            address_hash=current.address_hash,
            coords_hash=current.coords_hash,
            entitlement_event_id=ev.id,
            supersedes_snapshot_id=prev_snapshot.id if prev_snapshot else None,
            captured_by_usuario_id=actor.id,
        )
    )
    _audit_entitlement(
        svc,
        actor=actor,
        acao="ENTITLEMENT_SNAPSHOT_CORRECTED",
        entidade_id=ev.id,
        ip=ip,
        detalhes={
            "entitlement_event_type": "correct_identity_snapshot",
            "target_integrador_id": company.id,
            "via": "api",
        },
    )
    svc.commit()
    return ev, get_admin_entitlement_company_detail(svc, company.id)
