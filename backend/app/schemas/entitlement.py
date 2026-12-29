from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CnpjStatus = Literal["verified", "missing", "divergent", "invalid"]
SuspensionScope = Literal["login", "extraction"]
EntitlementSource = Literal["free_project", "extra_free_project", "access_window", "dxf_grant", "paid_project"]
GrantEventType = Literal["grant_extra_free_project", "grant_access_window", "grant_dxf_access"]
GrantStatus = Literal["active", "consumed", "expired", "revoked"]
ExtractionType = Literal[
    "cad_pdf",
    "cad_dxf",
    "cad_svg",
    "library_dxf",
    "homologation_document",
    "dossier_zip",
    "dossier_unified_pdf",
    "module_conference_pdf",
]
FraudSignalType = Literal["rt_registration", "responsible_phone", "responsible_email"]


class ProjectEntitlementStatusResponse(BaseModel):
    project_id: str
    cnpj_status: CnpjStatus
    cnpj_verified: bool
    cnpj_locked: bool = False
    base_free_total: int = 1
    extra_free_granted: int = 0
    free_slots_total: int = 1
    free_slots_used: int = 0
    free_slots_remaining: int = 0
    has_active_access_window: bool = False
    active_access_window_expires_at: datetime | None = None
    has_active_dxf_grant: bool = False
    active_dxf_grant_expires_at: datetime | None = None
    has_paid_project_right: bool = False
    can_extract_dxf: bool = False
    is_consumed_project: bool = False
    is_designated_project: bool = False
    designated_project_id: str | None = None
    can_designate_here: bool = False
    can_extract_now: bool = False
    requires_free_confirmation: bool = False
    preview_watermark_required: bool = True
    missing_identity_fields: list[str] = Field(default_factory=list)
    identity_snapshot_exists: bool = False
    identity_drift_fields: list[str] = Field(default_factory=list)
    identity_drift_blocked: bool = False
    suspension_scope: SuspensionScope | None = None
    suspension_reason_public: str | None = None
    blocked_code: str | None = None
    blocked_message: str | None = None


class DesignateProjectResponse(BaseModel):
    status: str = "ok"
    designated_project_id: str
    entitlement: ProjectEntitlementStatusResponse


class FraudAlertCompanyRef(BaseModel):
    company_id: str | None = None
    company_name: str
    cnpj_masked: str | None = None
    cnpj_hash_short: str
    deleted: bool = False


class FraudAlertItem(BaseModel):
    signal_type: FraudSignalType
    signal_label: str
    distinct_cnpjs_count: int
    other_company_ids: list[str] = Field(default_factory=list)
    other_companies: list[FraudAlertCompanyRef] = Field(default_factory=list)
    last_seen_at: datetime | None = None


class AdminEntitlementCompanyItem(BaseModel):
    company_id: str
    company_name: str
    cnpj_masked: str | None = None
    cnpj_hash: str | None = None
    cnpj_status: CnpjStatus
    cnpj_verified: bool
    cnpj_locked: bool = False
    free_slots_total: int
    free_slots_used: int
    free_slots_remaining: int
    has_active_access_window: bool
    active_access_window_expires_at: datetime | None = None
    has_active_dxf_grant: bool = False
    active_dxf_grant_expires_at: datetime | None = None
    suspension_scope: SuspensionScope | None = None
    fraud_alerts_count: int = 0
    extractions_count: int = 0
    projects_count: int = 0


class AdminEntitlementCompanyListResponse(BaseModel):
    items: list[AdminEntitlementCompanyItem]
    total: int
    page: int
    page_size: int
    search_truncated: bool = False


class AdminEntitlementUserItem(BaseModel):
    id: str
    nome: str
    email: str
    role: str
    platform_role: str | None = None
    ativo: bool
    suspension_scope: SuspensionScope | None = None
    suspended_at: datetime | None = None
    suspension_reason_public: str | None = None


class AdminEntitlementGrantItem(BaseModel):
    id: str
    event_type: GrantEventType
    status: GrantStatus = "active"
    expires_at: datetime | None = None
    reason: str
    actor_usuario_id: str | None = None
    actor_nome: str | None = None
    created_at: datetime
    revoked: bool = False
    revoked_at: datetime | None = None
    revoked_by_nome: str | None = None
    consumed_project_id: str | None = None


class AdminEntitlementTimelineItem(BaseModel):
    id: str
    kind: Literal["ledger", "extraction", "fraud_alert"]
    event_type: str
    label: str
    occurred_at: datetime
    actor_nome: str | None = None
    project_id: str | None = None
    usuario_id: str | None = None
    reference_event_id: str | None = None
    scope: SuspensionScope | None = None
    expires_at: datetime | None = None
    reason: str | None = None
    public_reason: str | None = None
    extraction_type: ExtractionType | None = None
    artifact_key: str | None = None
    entitlement_source: EntitlementSource | None = None
    file_sha256_short: str | None = None
    file_size_bytes: int | None = None
    drift_fields: list[str] = Field(default_factory=list)
    signal_type: FraudSignalType | None = None
    distinct_cnpjs_count: int | None = None


class AdminEntitlementExtractionSummary(BaseModel):
    total: int = 0
    by_type: dict[str, int] = Field(default_factory=dict)


class AdminEntitlementCompanyDetail(BaseModel):
    company_id: str | None = None
    company_name: str
    cnpj_masked: str | None = None
    cnpj_hash: str | None = None
    cnpj_status: CnpjStatus
    cnpj_verified: bool
    cnpj_locked: bool = False
    company_deleted: bool = False
    suspension_scope: SuspensionScope | None = None
    suspended_at: datetime | None = None
    suspension_reason_public: str | None = None
    base_free_total: int = 1
    extra_free_granted: int = 0
    free_slots_total: int = 1
    free_slots_used: int = 0
    free_slots_remaining: int = 0
    consumed_project_ids: list[str] = Field(default_factory=list)
    designated_project_id: str | None = None
    has_active_access_window: bool = False
    active_access_window_expires_at: datetime | None = None
    has_active_dxf_grant: bool = False
    active_dxf_grant_expires_at: datetime | None = None
    projects_count: int = 0
    users: list[AdminEntitlementUserItem] = Field(default_factory=list)
    grants: list[AdminEntitlementGrantItem] = Field(default_factory=list)
    extractions_summary: AdminEntitlementExtractionSummary = Field(default_factory=AdminEntitlementExtractionSummary)
    fraud_alerts: list[FraudAlertItem] = Field(default_factory=list)
    timeline: list[AdminEntitlementTimelineItem] = Field(default_factory=list)


def _require_clean_reason(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < 3:
        raise ValueError("Informe um motivo com pelo menos 3 caracteres.")
    return cleaned


class AdminCreateGrantRequest(BaseModel):
    event_type: GrantEventType
    reason: str = Field(..., min_length=3, max_length=500)
    expires_at: datetime | None = None

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)


class AdminRevokeGrantRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)


class AdminSuspendRequest(BaseModel):
    scope: SuspensionScope
    reason: str = Field(..., min_length=3, max_length=500)
    public_reason: str | None = Field(default=None, max_length=300)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)

    @field_validator("public_reason")
    @classmethod
    def _strip_public_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminReactivateRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)


class AdminCorrectCnpjRequest(BaseModel):
    new_cnpj: str = Field(..., min_length=14, max_length=24)
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)


class AdminCorrectSnapshotRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return _require_clean_reason(value)


class AdminEntitlementMutationResponse(BaseModel):
    event_id: str
    event_type: str
    detail: AdminEntitlementCompanyDetail
