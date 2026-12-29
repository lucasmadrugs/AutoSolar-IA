"""Painel administrativo interno e convites do beta fechado (/api/admin/*)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.api.v1.beta import admin as invites_router
from app.core.auth import CurrentIntegradorContext, require_platform_admin
from app.core.database import get_db
from app.schemas.admin import (
    AdminAuditListResponse,
    AdminCompanyListResponse,
    AdminOverviewResponse,
    AdminProjectListResponse,
    AdminUserListResponse,
)
from app.services.admin_service import (
    enforce_admin_rate_limit,
    get_admin_overview,
    list_admin_audit,
    list_admin_companies,
    list_admin_projects,
    list_admin_users,
    open_admin_read_session,
)
from app.services.admin_validators import (
    decode_admin_search_term,
    validate_pagination_bounds,
)

# Cache-Control: private, no-store é garantido para toda resposta /api/admin/* (sucesso e erros)
# pelo middleware ASGI SecurityHeaders.
router = APIRouter(
    prefix="/admin",
    tags=["Painel Admin (Beta)"],
    dependencies=[Depends(require_platform_admin)],
)


@router.get("/overview", response_model=AdminOverviewResponse)
def get_overview(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
) -> AdminOverviewResponse:
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with open_admin_read_session(db) as read_db:
        return get_admin_overview(read_db)


@router.get("/companies", response_model=AdminCompanyListResponse)
def get_companies(
    search: str | None = Query(default=None, include_in_schema=False),
    x_admin_search: str | None = Header(default=None, alias="X-Admin-Search", max_length=720),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal[
        "created_at",
        "plano",
        "ativo",
        "members_count",
        "projects_count",
        "last_activity_at",
    ] = Query(default="created_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
) -> AdminCompanyListResponse:
    validate_pagination_bounds(page, page_size)
    resolved_search = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(resolved_search))
    with open_admin_read_session(db) as read_db:
        return list_admin_companies(
            read_db,
            search=resolved_search or None,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )


@router.get("/users", response_model=AdminUserListResponse)
def get_users(
    search: str | None = Query(default=None, include_in_schema=False),
    x_admin_search: str | None = Header(default=None, alias="X-Admin-Search", max_length=720),
    platform_role: Literal[
        "all",
        "none",
        "platform_admin",
        "platform_editor",
        "platform_support",
        "platform_billing",
    ] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal[
        "created_at",
        "role",
        "platform_role",
        "ativo",
        "last_session_at",
    ] = Query(default="created_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
) -> AdminUserListResponse:
    validate_pagination_bounds(page, page_size)
    resolved_search = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(resolved_search))
    with open_admin_read_session(db) as read_db:
        return list_admin_users(
            read_db,
            search=resolved_search or None,
            platform_role=platform_role,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )


@router.get("/projects", response_model=AdminProjectListResponse)
def get_projects(
    search: str | None = Query(default=None, include_in_schema=False),
    x_admin_search: str | None = Header(default=None, alias="X-Admin-Search", max_length=720),
    utility: str | None = Query(default=None, max_length=80),
    status: str | None = Query(default=None, max_length=40),
    stage: str | None = Query(default=None, max_length=60),
    stale_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal[
        "created_at",
        "updated_at",
        "code",
        "utility_company",
        "status",
        "stage",
        "dossier_exported_at",
    ] = Query(default="updated_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
) -> AdminProjectListResponse:
    validate_pagination_bounds(page, page_size)
    resolved_search = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(resolved_search))
    with open_admin_read_session(db) as read_db:
        return list_admin_projects(
            read_db,
            search=resolved_search or None,
            utility=utility,
            status_filter=status,
            stage_filter=stage,
            stale_only=stale_only,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )


@router.get("/audit", response_model=AdminAuditListResponse)
def get_audit(
    search: str | None = Query(default=None, include_in_schema=False),
    x_admin_search: str | None = Header(default=None, alias="X-Admin-Search", max_length=720),
    action: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal["timestamp", "acao", "entidade"] = Query(default="timestamp"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
) -> AdminAuditListResponse:
    validate_pagination_bounds(page, page_size)
    resolved_search = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(resolved_search))
    with open_admin_read_session(db) as read_db:
        return list_admin_audit(
            read_db,
            search=resolved_search or None,
            action=action,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )

router.include_router(invites_router)
