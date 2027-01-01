"""Validadores e sanitizadores puros (sem I/O de banco) para o painel admin."""
from __future__ import annotations

import re
from typing import Any, Final, get_args
from urllib.parse import unquote

from fastapi import HTTPException

from app.core.config import settings
from app.core.permissions import VALID_PLATFORM_ROLES
from app.core.security_crypto import ANONYMIZED_PLACEHOLDER
from app.schemas.admin import AdminScalar
from app.schemas.admin_crm import CardFields, Stage
from app.schemas.normas import NORMA_CATEGORIA_LABELS, NORMA_STATUS_LABELS
from app.services.concessionarias_rules import (
    BY_CODE,
    CONCESSIONARIAS_CAD_RULES,
    LEGACY_UTILITY_ALIASES,
    resolve_utility_key,
)
from app.services.normas_seed import utility_key_to_slug

GLOBAL_AUDIT_ACTIONS: Final[tuple[str, ...]] = (
    "ADMIN_UTILITY_ENABLED", "ADMIN_UTILITY_DISABLED",
    "ADMIN_INVITE_CREATED", "ADMIN_INVITE_REVOKED", "ADMIN_DOWNLOAD_GLOBAL",
    "ADMIN_MFA_ENABLED", "ADMIN_MFA_RECOVERY",
    "CRM_CREATE", "CRM_EDIT", "CRM_MOVE", "CRM_NOTE", "CRM_LINK", "CRM_GRANT", "CRM_EXCEPTION", "CRM_ARCHIVE",
    "ENTITLEMENT_CNPJ_CORRECTED",
    "ENTITLEMENT_COMPANY_REACTIVATED",
    "ENTITLEMENT_COMPANY_SUSPENDED",
    "ENTITLEMENT_GRANTED",
    "ENTITLEMENT_REVOKED",
    "ENTITLEMENT_SNAPSHOT_CORRECTED",
    "ENTITLEMENT_USER_REACTIVATED",
    "ENTITLEMENT_USER_SUSPENDED",
    "GLOBAL_CATALOG_SYNC",
    "GLOBAL_NORMA_DOCUMENTO_ATUALIZADO",
    "GLOBAL_NORMA_DOCUMENTO_CRIADO",
    "GLOBAL_NORMA_DOCUMENTO_EXCLUIDO",
    "GLOBAL_NORMA_REGRAS_ATUALIZADAS",
    "PLATFORM_ROLE_CHANGED",
    "PLATFORM_ROLE_GRANTED",
    "PLATFORM_ROLE_REVOKED",
)

ALLOWED_GLOBAL_AUDIT_ENTITIES: Final[frozenset[str]] = frozenset(
    {
        "concessionaria",
        "normas_concessionaria_documentos",
        "normas_concessionaria_regras",
        "beta_invite",
        "crm_card",
        "entitlement_ledger",
        "equipment_library",
        "usuario",
    }
)

VALID_CONCESSIONARIA_IDS: Final[frozenset[str]] = frozenset(
    utility_key_to_slug(key) for key in CONCESSIONARIAS_CAD_RULES.keys()
)

DOSSIER_EXPORT_ACTIONS: Final[tuple[str, ...]] = (
    "DOWNLOAD_DOSSIER_ZIP",
    "DOWNLOAD_DOSSIER_UNIFIED_PDF",
)

CONCLUDED_PROJECT_STATUSES: Final[tuple[str, ...]] = (
    "concluido",
    "concluído",
    "homologado",
    "cancelado",
    "arquivado",
)

KNOWN_PROJECT_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "dimensionado",
        "em_revisao",
        "pronto",
        "protocolado",
        "homologado",
        "concluido",
        "cancelado",
        "arquivado",
    }
)

KNOWN_CRM_STAGES: Final[frozenset[str]] = frozenset(
    {
        "Dimensionado",
        "Contato",
        "Aceite",
        "Contrato",
        "Pagamento",
        "Instalação Agendada",
        "Instalado",
        "Concluído",
    }
)

KNOWN_PLANS: Final[frozenset[str]] = frozenset(
    {
        "free_dev",
        "beta",
        "starter",
        "pro",
        "enterprise",
    }
)

UTILITY_UNCATALOGED_LABEL: Final[str] = "Outras / não catalogada"
UTILITY_MISSING_LABEL: Final[str] = "Não informada"
STATUS_OTHER_LABEL: Final[str] = "outro_status"
STATUS_MISSING_LABEL: Final[str] = "nao_informado"
STAGE_OTHER_LABEL: Final[str] = "Outro"
PLAN_OTHER_LABEL: Final[str] = "outro"
DEFAULT_STAGE_LABEL: Final[str] = "Dimensionado"

_ALLOWED_AUDIT_SCOPES: Final[frozenset[str]] = frozenset({"global", "privado"})
_ALLOWED_AUDIT_VIAS: Final[frozenset[str]] = frozenset({"api", "cli", "cli_bootstrap"})
_UUID_RE: Final[re.Pattern[str]] = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_CONTROL_CHARS_RE: Final[re.Pattern[str]] = re.compile(r"[\x00-\x1f\x7f]")
_MAX_METADATA_INT: Final[int] = 100_000
_MAX_SEARCH_TERM_LEN: Final[int] = 120
_MAX_PAGE_SIZE: Final[int] = 100

_CANONICAL_UTILITY_ALIASES: dict[str, set[str]] = {}
for _key, _rule in CONCESSIONARIAS_CAD_RULES.items():
    _CANONICAL_UTILITY_ALIASES.setdefault(_key, set()).update(
        {_key, _rule.short_name, _rule.display_name}
    )
for _alias, _target in LEGACY_UTILITY_ALIASES.items():
    if _target in _CANONICAL_UTILITY_ALIASES:
        _CANONICAL_UTILITY_ALIASES[_target].add(_alias)
for _code, _target in BY_CODE.items():
    if _target in _CANONICAL_UTILITY_ALIASES:
        _CANONICAL_UTILITY_ALIASES[_target].add(_code)


def escape_like(term: str) -> str:
    """Escapa metacaracteres curinga do LIKE/ILIKE usando barra invertida."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def mask_cnpj_lgpd(raw: str | None) -> str | None:
    """Mascara CNPJ/CPF para exibição administrativa sem expor documento completo."""
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned == ANONYMIZED_PLACEHOLDER:
        return None
    digits = re.sub(r"\D+", "", cleaned)
    if not digits:
        return None
    if len(digits) == 14:
        return f"{digits[:2]}.***.***/****-{digits[-2:]}"
    if len(digits) == 11:
        return f"{digits[:3]}.***.***-{digits[-2:]}"
    return "***"


def normalize_admin_utility_label(raw: str | None) -> str:
    """Mapeia distribuidora para chave canônica do catálogo ou fallback fechado."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return UTILITY_MISSING_LABEL
    canonical = resolve_utility_key(cleaned)
    return canonical or UTILITY_UNCATALOGED_LABEL


def utility_filter_candidates(canonical_key: str) -> tuple[str, ...]:
    """Retorna a chave canônica e aliases conhecidos que mapeiam para ela."""
    candidates = _CANONICAL_UTILITY_ALIASES.get(canonical_key)
    if not candidates:
        return (canonical_key,)
    return tuple(sorted(candidates))


def matching_catalog_utility_values(search_term: str) -> tuple[str, ...]:
    """Retorna valores catalogados cujo nome/alias contém o termo, evitando sondar texto livre."""
    needle = search_term.strip().lower()
    if not needle:
        return ()
    matched: set[str] = set()
    for canonical, aliases in _CANONICAL_UTILITY_ALIASES.items():
        if any(needle in alias.lower() for alias in aliases):
            matched.update(aliases)
    return tuple(sorted(matched))


def normalize_admin_status_label(raw: str | None) -> str:
    cleaned = (raw or "").strip().lower()
    if not cleaned:
        return STATUS_MISSING_LABEL
    if cleaned == "concluído":
        return "concluido"
    if cleaned in KNOWN_PROJECT_STATUSES:
        return cleaned
    return STATUS_OTHER_LABEL


def normalize_admin_stage_label(raw: str | None) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return DEFAULT_STAGE_LABEL
    if cleaned in KNOWN_CRM_STAGES:
        return cleaned
    return STAGE_OTHER_LABEL


def normalize_admin_plan_label(raw: str | None) -> str:
    cleaned = (raw or "").strip().lower()
    if cleaned in KNOWN_PLANS:
        return cleaned
    return PLAN_OTHER_LABEL


def sanitize_audit_entity(raw: str | None) -> str:
    cleaned = (raw or "").strip()
    if cleaned in ALLOWED_GLOBAL_AUDIT_ENTITIES:
        return cleaned
    return "outro"


def sanitize_audit_entity_id(entidade: str | None, entidade_id: str | None) -> str | None:
    """Aceita apenas UUID para documentos/usuários e slug catalogado para regras."""
    if not isinstance(entidade_id, str):
        return None
    cleaned = entidade_id.strip()
    if not cleaned:
        return None
    entity = (entidade or "").strip()
    if entity in {"beta_invite", "normas_concessionaria_documentos", "usuario", "crm_card", "entitlement_ledger"}:
        return cleaned.lower() if _UUID_RE.fullmatch(cleaned) else None
    if entity == "concessionaria":
        return cleaned if cleaned in CONCESSIONARIAS_CAD_RULES else None
    if entity == "normas_concessionaria_regras":
        return cleaned if cleaned in VALID_CONCESSIONARIA_IDS else None
    return None


def _sanitize_audit_value(key: str, value: Any) -> tuple[bool, AdminScalar]:
    if key == "entitlement_event_type":
        allowed = {
            "consume_free_project", "designate_free_project",
            "grant_extra_free_project", "grant_access_window", "grant_dxf_access", "paid_project_right",
            "revoke_grant",
            "suspend_company", "reactivate_company", "suspend_user", "reactivate_user",
            "correct_company_cnpj", "correct_identity_snapshot", "correction_note",
        }
        if isinstance(value, str) and value in allowed:
            return True, value
        return False, None
    if key == "entitlement_scope":
        if isinstance(value, str) and value in {"login", "extraction"}:
            return True, value
        return False, None
    if key == "reference_event_id":
        if isinstance(value, str) and _UUID_RE.fullmatch(value.strip()):
            return True, value.strip().lower()
        return False, None
    if key in {"crm_stage", "crm_previous"}:
        if isinstance(value, str) and value in get_args(Stage):
            return True, value
        return False, None
    if key == "crm_fields":
        if isinstance(value, list) and 0 < len(value) <= len(CardFields.model_fields) and all(
            isinstance(field, str) and field in CardFields.model_fields for field in value
        ):
            return True, ", ".join(value)
        return False, None
    if key == "escopo":
        if isinstance(value, str) and value in _ALLOWED_AUDIT_SCOPES:
            return True, value
        return False, None

    if key in {"platform_role", "old_platform_role", "new_platform_role"}:
        if value is None:
            return True, None
        if isinstance(value, str) and value in VALID_PLATFORM_ROLES:
            return True, value
        return False, None

    if key == "categoria":
        if isinstance(value, str) and value in NORMA_CATEGORIA_LABELS:
            return True, value
        return False, None

    if key == "status":
        if isinstance(value, str) and value in NORMA_STATUS_LABELS:
            return True, value
        return False, None

    if key == "via":
        if isinstance(value, str) and value in _ALLOWED_AUDIT_VIAS:
            return True, value
        return False, None

    if key == "concessionaria":
        if isinstance(value, str):
            canonical = resolve_utility_key(value)
            if canonical:
                return True, canonical
        return False, None

    if key == "concessionaria_id":
        if value is None:
            return True, None
        if isinstance(value, str) and value in VALID_CONCESSIONARIA_IDS:
            return True, value
        return False, None

    if key in {"target_usuario_id", "target_integrador_id"}:
        if isinstance(value, str) and _UUID_RE.fullmatch(value.strip()):
            return True, value.strip().lower()
        return False, None

    if key in {"has_file", "new_upload"}:
        if type(value) is bool:
            return True, value
        return False, None

    if key in {"total_synced", "official_datasheets_count"}:
        if type(value) is int and 0 <= value <= _MAX_METADATA_INT:
            return True, value
        return False, None

    return False, None


def sanitize_audit_metadata(raw: dict[str, Any] | None) -> dict[str, AdminScalar]:
    """Filtra metadados da auditoria por allowlist de chaves e validação estrita por valor."""
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, AdminScalar] = {}
    for key, value in raw.items():
        if not isinstance(key, str):
            continue
        ok, safe_value = _sanitize_audit_value(key, value)
        if ok:
            cleaned[key] = safe_value
    return cleaned


def decode_admin_search_term(*, header_value: str | None, query_value: str | None) -> str:
    """Aceita busca apenas via X-Admin-Search (percent-encoded UTF-8), rejeitando ?search= na query string."""
    if query_value is not None:
        raise HTTPException(
            status_code=422,
            detail="Envie o termo de busca no cabeçalho X-Admin-Search, não na query string.",
        )
    raw = unquote(header_value) if header_value is not None else ""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if _CONTROL_CHARS_RE.search(cleaned):
        raise HTTPException(status_code=422, detail="Termo de busca contém caracteres inválidos.")
    if len(cleaned) > _MAX_SEARCH_TERM_LEN:
        raise HTTPException(
            status_code=422,
            detail=f"Termo de busca excede o limite de {_MAX_SEARCH_TERM_LEN} caracteres.",
        )
    return cleaned


def validate_pagination_bounds(page: int, page_size: int) -> None:
    """Impede varreduras profundas via page/offset elevados."""
    max_page = max(1, int(settings.admin_max_page))
    max_offset = max(0, int(settings.admin_max_offset))
    if page < 1 or page > max_page:
        raise HTTPException(
            status_code=422,
            detail=f"Página fora do limite permitido (1 a {max_page}).",
        )
    if page_size < 1 or page_size > _MAX_PAGE_SIZE:
        raise HTTPException(
            status_code=422,
            detail=f"Tamanho de página fora do limite permitido (1 a {_MAX_PAGE_SIZE}).",
        )
    offset = (page - 1) * page_size
    if offset > max_offset:
        raise HTTPException(
            status_code=422,
            detail=f"Deslocamento máximo excedido (máximo {max_offset} registros).",
        )
