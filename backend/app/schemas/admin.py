"""Schemas de resposta com lista branca estrita (LGPD) para o painel admin somente leitura."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AdminScalar = str | int | float | bool | None


class _StrictAdminModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AdminBreakdownItem(_StrictAdminModel):
    label: str
    count: int


class AdminOverviewTotals(_StrictAdminModel):
    companies: int
    active_companies: int
    users: int
    active_users: int
    projects: int
    companies_without_projects: int
    stale_projects_7d: int
    dossier_exports_total: int
    projects_with_dossier_export: int


class AdminOverviewSignups(_StrictAdminModel):
    companies_7d: int
    companies_30d: int
    users_7d: int
    users_30d: int
    projects_7d: int
    projects_30d: int


class AdminOverviewResponse(_StrictAdminModel):
    generated_at: datetime
    totals: AdminOverviewTotals
    signups: AdminOverviewSignups
    projects_by_utility: list[AdminBreakdownItem]
    projects_by_status: list[AdminBreakdownItem]
    projects_by_stage: list[AdminBreakdownItem]


class AdminCompanyItem(_StrictAdminModel):
    id: str
    nome_empresa: str
    cnpj_masked: str | None = None
    plano: str
    ativo: bool
    created_at: datetime
    members_count: int
    projects_count: int
    last_activity_at: datetime | None = None


class AdminCompanyListResponse(_StrictAdminModel):
    items: list[AdminCompanyItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    search_truncated: bool = False
    search_scan_limit: int | None = None


class AdminUserItem(_StrictAdminModel):
    id: str
    nome: str
    email: str
    integrador_id: str
    company_name: str
    role: str
    platform_role: str | None = None
    ativo: bool
    created_at: datetime
    last_session_at: datetime | None = None


class AdminUserListResponse(_StrictAdminModel):
    items: list[AdminUserItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    search_truncated: bool = False
    search_scan_limit: int | None = None


class AdminProjectFilterOptions(_StrictAdminModel):
    utilities: list[str]
    statuses: list[str]
    stages: list[str]


class AdminProjectItem(_StrictAdminModel):
    id: str
    code: str
    integrador_id: str
    company_name: str
    utility_company: str
    status: str
    stage: str
    is_stale_7d: bool
    created_at: datetime
    updated_at: datetime
    dossier_exports_count: int
    dossier_exported_at: datetime | None = None


class AdminProjectListResponse(_StrictAdminModel):
    items: list[AdminProjectItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    filters: AdminProjectFilterOptions
    search_truncated: bool = False
    search_scan_limit: int | None = None


class AdminAuditItem(_StrictAdminModel):
    id: str
    timestamp: datetime
    actor_user_id: str | None = None
    # Mantido no beta fechado para distinguir os 2 sócios operadores na auditoria global.
    actor_name: str | None = None
    acao: str
    entidade: str
    entidade_id: str | None = None
    resultado: Literal["registrado"] = "registrado"
    metadata: dict[str, AdminScalar] = Field(default_factory=dict)


class AdminAuditListResponse(_StrictAdminModel):
    items: list[AdminAuditItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    available_actions: list[str]
