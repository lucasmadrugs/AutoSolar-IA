"""Serviço de consultas agregadas somente leitura para o painel admin do beta fechado."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Final

from fastapi import HTTPException
from sqlalchemy import and_, case, exists, func, or_, select, text, union_all
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext
from app.core.config import settings
from app.core.security_crypto import email_lookup
from app.models.audit_log import AuditLog
from app.models.integrador import Integrador, UserSession, Usuario
from app.models.project import Project
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.schemas.admin import (
    AdminAuditItem,
    AdminAuditListResponse,
    AdminBreakdownItem,
    AdminCompanyItem,
    AdminCompanyListResponse,
    AdminOverviewResponse,
    AdminOverviewSignups,
    AdminOverviewTotals,
    AdminProjectFilterOptions,
    AdminProjectItem,
    AdminProjectListResponse,
    AdminUserItem,
    AdminUserListResponse,
)
from app.services.admin_validators import (
    CONCLUDED_PROJECT_STATUSES,
    DEFAULT_STAGE_LABEL,
    DOSSIER_EXPORT_ACTIONS,
    GLOBAL_AUDIT_ACTIONS,
    KNOWN_CRM_STAGES,
    KNOWN_PROJECT_STATUSES,
    escape_like,
    mask_cnpj_lgpd,
    matching_catalog_utility_values,
    normalize_admin_plan_label,
    normalize_admin_stage_label,
    normalize_admin_status_label,
    normalize_admin_utility_label,
    sanitize_audit_entity,
    sanitize_audit_entity_id,
    sanitize_audit_metadata,
    utility_filter_candidates,
)
from app.services.concessionarias_rules import resolve_utility_key
from app.services.rate_limit_service import consume_fixed_window

_STALE_DAYS: Final[int] = 7


@dataclass(frozen=True)
class BoundedSearchResult:
    matched_ids: list[str]
    truncated: bool
    scan_limit: int | None


@contextmanager
def open_admin_read_session(request_db: Session) -> Generator[Session, None, None]:
    """Abre sessão administrativa estritamente READ ONLY no PostgreSQL após validação de platform_admin."""
    bind = request_db.get_bind()
    if bind.dialect.name == "postgresql":
        svc_db = Session(bind=bind, autoflush=False, expire_on_commit=False)
        try:
            svc_db.execute(text("SET TRANSACTION READ ONLY"))
            yield svc_db
        finally:
            svc_db.rollback()
            svc_db.close()
    else:
        yield request_db


def enforce_admin_rate_limit(
    request_db: Session,
    *,
    ctx: CurrentIntegradorContext,
    is_search: bool,
) -> None:
    """Aplica janela fixa em auth_rate_limits (fora da role autosolar_tenant e fora de READ ONLY)."""
    window = max(1, int(settings.admin_rate_limit_window_seconds))
    read_limit = max(1, int(settings.admin_read_rate_limit))
    search_limit = max(1, int(settings.admin_search_rate_limit))

    bind = request_db.get_bind()
    use_service_session = bind.dialect.name == "postgresql"
    rl_db = Session(bind=bind, autoflush=False, expire_on_commit=False) if use_service_session else request_db
    denied_retry_after: int | None = None
    denied_detail = ""
    try:
        read_decision = consume_fixed_window(
            rl_db,
            scope=f"admin_read:{ctx.usuario_id}",
            limit=read_limit,
            window_seconds=window,
        )
        if not read_decision.allowed:
            denied_retry_after = read_decision.retry_after
            denied_detail = "Limite de consultas administrativas atingido. Aguarde antes de tentar novamente."
        elif is_search:
            search_decision = consume_fixed_window(
                rl_db,
                scope=f"admin_search:{ctx.usuario_id}",
                limit=search_limit,
                window_seconds=window,
            )
            if not search_decision.allowed:
                denied_retry_after = search_decision.retry_after
                denied_detail = "Limite de buscas administrativas atingido. Aguarde antes de tentar novamente."
        rl_db.commit()
    except Exception:
        rl_db.rollback()
        raise
    finally:
        if use_service_session:
            rl_db.close()

    if denied_retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail=denied_detail,
            headers={"Retry-After": str(denied_retry_after)},
        )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            return None
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        value = datetime.fromisoformat(normalized)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _total_pages(total: int, page_size: int) -> int:
    if total <= 0:
        return 0
    return math.ceil(total / page_size)


def _stage_expr():
    return func.coalesce(ProjetoAcompanhamento.etapa_atual, DEFAULT_STAGE_LABEL)


def _not_concluded_expr(stage_expr):
    return and_(
        or_(
            ProjetoAcompanhamento.concluido.is_(None),
            ProjetoAcompanhamento.concluido.is_(False),
        ),
        func.lower(Project.status).notin_(CONCLUDED_PROJECT_STATUSES),
        func.lower(stage_expr) != "concluído",
    )


def _order_clause(column: Any, sort_dir: str, tie_breaker: Any, *, nullable: bool = False):
    clauses = []
    if nullable:
        clauses.append(case((column.is_(None), 1), else_=0).asc())
    if sort_dir == "asc":
        clauses.append(column.asc())
        clauses.append(tie_breaker.asc())
    else:
        clauses.append(column.desc())
        clauses.append(tie_breaker.desc())
    return clauses


def _find_matching_company_ids(db: Session, term: str) -> BoundedSearchResult:
    """Busca em nome_empresa criptografado com teto duro de linhas decifradas e resultados."""
    max_scan = max(1, int(settings.admin_search_max_scan_rows))
    max_matches = max(1, int(settings.admin_search_max_matches))
    needle = term.lower()

    rows = db.execute(
        select(Integrador.id, Integrador.nome_empresa)
        .order_by(Integrador.created_at.desc(), Integrador.id.desc())
        .limit(max_scan)
    ).all()

    matched: list[str] = []
    truncated = False
    for company_id, company_name in rows:
        if needle in (company_name or "").lower():
            if len(matched) >= max_matches:
                truncated = True
                break
            matched.append(company_id)

    if not truncated and len(rows) == max_scan:
        has_more = (
            db.scalar(
                select(Integrador.id)
                .order_by(Integrador.created_at.desc(), Integrador.id.desc())
                .offset(max_scan)
                .limit(1)
            )
            is not None
        )
        truncated = has_more

    return BoundedSearchResult(matched_ids=matched, truncated=truncated, scan_limit=max_scan)


def _find_matching_user_ids(db: Session, term: str) -> BoundedSearchResult:
    """Prioriza índice cego HMAC para e-mail exato; caso contrário aplica varredura com teto duro."""
    cleaned = term.strip()
    if "@" in cleaned and " " not in cleaned:
        exact_id = db.scalar(
            select(Usuario.id).where(Usuario.email_hash == email_lookup(cleaned)).limit(1)
        )
        if exact_id is not None:
            return BoundedSearchResult(matched_ids=[exact_id], truncated=False, scan_limit=None)

    max_scan = max(1, int(settings.admin_search_max_scan_rows))
    max_matches = max(1, int(settings.admin_search_max_matches))
    needle = cleaned.lower()

    rows = db.execute(
        select(Usuario.id, Usuario.nome, Usuario.email)
        .order_by(Usuario.created_at.desc(), Usuario.id.desc())
        .limit(max_scan)
    ).all()

    matched: list[str] = []
    truncated = False
    for user_id, user_name, user_email in rows:
        if needle in (user_name or "").lower() or needle in (user_email or "").lower():
            if len(matched) >= max_matches:
                truncated = True
                break
            matched.append(user_id)

    if not truncated and len(rows) == max_scan:
        has_more = (
            db.scalar(
                select(Usuario.id)
                .order_by(Usuario.created_at.desc(), Usuario.id.desc())
                .offset(max_scan)
                .limit(1)
            )
            is not None
        )
        truncated = has_more

    return BoundedSearchResult(matched_ids=matched, truncated=truncated, scan_limit=max_scan)


def _aggregate_breakdown(rows: list[Any], normalizer) -> list[AdminBreakdownItem]:
    totals: dict[str, int] = defaultdict(int)
    for raw_label, cnt in rows:
        safe_label = normalizer(raw_label)
        totals[safe_label] += int(cnt or 0)
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return [AdminBreakdownItem(label=label, count=count) for label, count in ordered]


def _company_last_activity_subquery():
    activity_union = union_all(
        select(Project.integrador_id.label("integrador_id"), Project.updated_at.label("ts")),
        select(UserSession.integrador_id.label("integrador_id"), UserSession.last_used_at.label("ts")),
        select(AuditLog.integrador_id.label("integrador_id"), AuditLog.timestamp.label("ts")).where(
            AuditLog.entidade.notin_(("crm_card", "entitlement_ledger"))
        ),
    ).subquery("admin_company_activity_union")
    return (
        select(
            activity_union.c.integrador_id,
            func.max(activity_union.c.ts).label("last_activity_at"),
        )
        .group_by(activity_union.c.integrador_id)
        .subquery("admin_company_last_activity")
    )


def _dossier_export_subquery():
    return (
        select(
            AuditLog.entidade_id.label("project_id"),
            func.count(AuditLog.id).label("dossier_exports_count"),
            func.max(AuditLog.timestamp).label("dossier_exported_at"),
        )
        .where(
            AuditLog.entidade == "dossie",
            AuditLog.acao.in_(DOSSIER_EXPORT_ACTIONS),
            AuditLog.entidade_id.is_not(None),
        )
        .group_by(AuditLog.entidade_id)
        .subquery("admin_project_dossier_exports")
    )


def get_admin_overview(db: Session) -> AdminOverviewResponse:
    now = _utcnow()
    cutoff_7d = now - timedelta(days=_STALE_DAYS)
    cutoff_30d = now - timedelta(days=30)

    companies = int(db.scalar(select(func.count(Integrador.id))) or 0)
    active_companies = int(
        db.scalar(select(func.count(Integrador.id)).where(Integrador.ativo.is_(True))) or 0
    )
    users = int(db.scalar(select(func.count(Usuario.id))) or 0)
    active_users = int(db.scalar(select(func.count(Usuario.id)).where(Usuario.ativo.is_(True))) or 0)
    projects = int(db.scalar(select(func.count(Project.id))) or 0)

    companies_without_projects = int(
        db.scalar(
            select(func.count(Integrador.id)).where(
                ~exists(select(1).where(Project.integrador_id == Integrador.id))
            )
        )
        or 0
    )

    stage = _stage_expr()
    stale_projects_7d = int(
        db.scalar(
            select(func.count(Project.id))
            .select_from(Project)
            .outerjoin(
                ProjetoAcompanhamento,
                and_(
                    ProjetoAcompanhamento.projeto_id == Project.id,
                    ProjetoAcompanhamento.tenant_id == Project.integrador_id,
                ),
            )
            .where(Project.updated_at < cutoff_7d, _not_concluded_expr(stage))
        )
        or 0
    )

    dossier_filter = (
        AuditLog.entidade == "dossie",
        AuditLog.acao.in_(DOSSIER_EXPORT_ACTIONS),
    )
    dossier_exports_total = int(
        db.scalar(select(func.count(AuditLog.id)).where(*dossier_filter)) or 0
    )
    projects_with_dossier_export = int(
        db.scalar(
            select(func.count(func.distinct(AuditLog.entidade_id))).where(
                *dossier_filter,
                AuditLog.entidade_id.is_not(None),
            )
        )
        or 0
    )

    signups = AdminOverviewSignups(
        companies_7d=int(
            db.scalar(select(func.count(Integrador.id)).where(Integrador.created_at >= cutoff_7d)) or 0
        ),
        companies_30d=int(
            db.scalar(select(func.count(Integrador.id)).where(Integrador.created_at >= cutoff_30d)) or 0
        ),
        users_7d=int(
            db.scalar(select(func.count(Usuario.id)).where(Usuario.created_at >= cutoff_7d)) or 0
        ),
        users_30d=int(
            db.scalar(select(func.count(Usuario.id)).where(Usuario.created_at >= cutoff_30d)) or 0
        ),
        projects_7d=int(
            db.scalar(select(func.count(Project.id)).where(Project.created_at >= cutoff_7d)) or 0
        ),
        projects_30d=int(
            db.scalar(select(func.count(Project.id)).where(Project.created_at >= cutoff_30d)) or 0
        ),
    )

    utility_rows = db.execute(
        select(Project.utility_company, func.count(Project.id).label("cnt")).group_by(
            Project.utility_company
        )
    ).all()
    status_rows = db.execute(
        select(Project.status, func.count(Project.id).label("cnt")).group_by(Project.status)
    ).all()
    stage_rows = db.execute(
        select(stage.label("stage_label"), func.count(Project.id).label("cnt"))
        .select_from(Project)
        .outerjoin(
            ProjetoAcompanhamento,
            and_(
                ProjetoAcompanhamento.projeto_id == Project.id,
                ProjetoAcompanhamento.tenant_id == Project.integrador_id,
            ),
        )
        .group_by(stage)
    ).all()

    return AdminOverviewResponse(
        generated_at=now,
        totals=AdminOverviewTotals(
            companies=companies,
            active_companies=active_companies,
            users=users,
            active_users=active_users,
            projects=projects,
            companies_without_projects=companies_without_projects,
            stale_projects_7d=stale_projects_7d,
            dossier_exports_total=dossier_exports_total,
            projects_with_dossier_export=projects_with_dossier_export,
        ),
        signups=signups,
        projects_by_utility=_aggregate_breakdown(utility_rows, normalize_admin_utility_label),
        projects_by_status=_aggregate_breakdown(status_rows, normalize_admin_status_label),
        projects_by_stage=_aggregate_breakdown(stage_rows, normalize_admin_stage_label),
    )


def list_admin_companies(
    db: Session,
    *,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> AdminCompanyListResponse:
    clean_search = (search or "").strip()
    search_truncated = False
    search_scan_limit: int | None = None
    filters = []
    if clean_search:
        company_search = _find_matching_company_ids(db, clean_search)
        search_truncated = company_search.truncated
        search_scan_limit = company_search.scan_limit
        if not company_search.matched_ids:
            return AdminCompanyListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                search_truncated=search_truncated,
                search_scan_limit=search_scan_limit,
            )
        filters.append(Integrador.id.in_(company_search.matched_ids))

    members_sq = (
        select(Usuario.integrador_id, func.count(Usuario.id).label("members_count"))
        .group_by(Usuario.integrador_id)
        .subquery("admin_company_members")
    )
    projects_sq = (
        select(Project.integrador_id, func.count(Project.id).label("projects_count"))
        .group_by(Project.integrador_id)
        .subquery("admin_company_projects")
    )
    activity_sq = _company_last_activity_subquery()

    members_col = func.coalesce(members_sq.c.members_count, 0)
    projects_col = func.coalesce(projects_sq.c.projects_count, 0)
    last_activity_col = activity_sq.c.last_activity_at

    sort_map = {
        "created_at": (Integrador.created_at, False),
        "plano": (Integrador.plano, False),
        "ativo": (Integrador.ativo, False),
        "members_count": (members_col, False),
        "projects_count": (projects_col, False),
        "last_activity_at": (last_activity_col, True),
    }
    sort_col, nullable = sort_map[sort_by]

    total = int(db.scalar(select(func.count(Integrador.id)).where(*filters)) or 0)
    if total == 0:
        return AdminCompanyListResponse(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0,
            search_truncated=search_truncated,
            search_scan_limit=search_scan_limit,
        )

    stmt = (
        select(
            Integrador.id,
            Integrador.nome_empresa,
            Integrador.cnpj,
            Integrador.plano,
            Integrador.ativo,
            Integrador.created_at,
            members_col.label("members_count"),
            projects_col.label("projects_count"),
            last_activity_col.label("last_activity_at"),
        )
        .outerjoin(members_sq, members_sq.c.integrador_id == Integrador.id)
        .outerjoin(projects_sq, projects_sq.c.integrador_id == Integrador.id)
        .outerjoin(activity_sq, activity_sq.c.integrador_id == Integrador.id)
        .where(*filters)
        .order_by(*_order_clause(sort_col, sort_dir, Integrador.id, nullable=nullable))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = [
        AdminCompanyItem(
            id=row.id,
            nome_empresa=row.nome_empresa,
            cnpj_masked=mask_cnpj_lgpd(row.cnpj),
            plano=normalize_admin_plan_label(row.plano),
            ativo=bool(row.ativo),
            created_at=_as_utc_datetime(row.created_at) or _utcnow(),
            members_count=int(row.members_count or 0),
            projects_count=int(row.projects_count or 0),
            last_activity_at=_as_utc_datetime(row.last_activity_at),
        )
        for row in db.execute(stmt).all()
    ]
    return AdminCompanyListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_total_pages(total, page_size),
        search_truncated=search_truncated,
        search_scan_limit=search_scan_limit,
    )


def list_admin_users(
    db: Session,
    *,
    search: str | None = None,
    platform_role: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> AdminUserListResponse:
    filters = []
    search_truncated = False
    search_scan_limit: int | None = None
    clean_search = (search or "").strip()
    if clean_search:
        user_search = _find_matching_user_ids(db, clean_search)
        search_truncated = user_search.truncated
        search_scan_limit = user_search.scan_limit
        if not user_search.matched_ids:
            return AdminUserListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                search_truncated=search_truncated,
                search_scan_limit=search_scan_limit,
            )
        filters.append(Usuario.id.in_(user_search.matched_ids))

    if platform_role:
        clean_role = platform_role.strip().lower()
        if clean_role == "none":
            filters.append(Usuario.platform_role.is_(None))
        elif clean_role != "all":
            filters.append(Usuario.platform_role == clean_role)

    last_session_sq = (
        select(
            UserSession.usuario_id,
            func.max(UserSession.created_at).label("last_session_at"),
        )
        .group_by(UserSession.usuario_id)
        .subquery("admin_user_last_session")
    )
    last_session_col = last_session_sq.c.last_session_at

    sort_map = {
        "created_at": (Usuario.created_at, False),
        "role": (Usuario.role, False),
        "platform_role": (Usuario.platform_role, True),
        "ativo": (Usuario.ativo, False),
        "last_session_at": (last_session_col, True),
    }
    sort_col, nullable = sort_map[sort_by]

    total = int(db.scalar(select(func.count(Usuario.id)).where(*filters)) or 0)
    if total == 0:
        return AdminUserListResponse(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0,
            search_truncated=search_truncated,
            search_scan_limit=search_scan_limit,
        )

    stmt = (
        select(
            Usuario.id,
            Usuario.nome,
            Usuario.email,
            Usuario.integrador_id,
            Usuario.role,
            Usuario.platform_role,
            Usuario.ativo,
            Usuario.created_at,
            Integrador.nome_empresa.label("company_name"),
            last_session_col.label("last_session_at"),
        )
        .join(Integrador, Integrador.id == Usuario.integrador_id)
        .outerjoin(last_session_sq, last_session_sq.c.usuario_id == Usuario.id)
        .where(*filters)
        .order_by(*_order_clause(sort_col, sort_dir, Usuario.id, nullable=nullable))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = [
        AdminUserItem(
            id=row.id,
            nome=row.nome,
            email=row.email,
            integrador_id=row.integrador_id,
            company_name=row.company_name,
            role=row.role,
            platform_role=row.platform_role,
            ativo=bool(row.ativo),
            created_at=_as_utc_datetime(row.created_at) or _utcnow(),
            last_session_at=_as_utc_datetime(row.last_session_at),
        )
        for row in db.execute(stmt).all()
    ]
    return AdminUserListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_total_pages(total, page_size),
        search_truncated=search_truncated,
        search_scan_limit=search_scan_limit,
    )


def _project_filter_options(db: Session, stage_expr) -> AdminProjectFilterOptions:
    raw_utilities = db.scalars(
        select(Project.utility_company).distinct().where(Project.utility_company != "")
    ).all()
    utilities = sorted({resolved for u in raw_utilities if (resolved := resolve_utility_key(u))})

    raw_statuses = db.scalars(select(Project.status).distinct().where(Project.status != "")).all()
    statuses = sorted(
        {
            norm
            for s in raw_statuses
            if (norm := normalize_admin_status_label(s)) in KNOWN_PROJECT_STATUSES
        }
    )

    raw_stages = db.scalars(
        select(stage_expr.label("stage_label"))
        .select_from(Project)
        .outerjoin(
            ProjetoAcompanhamento,
            and_(
                ProjetoAcompanhamento.projeto_id == Project.id,
                ProjetoAcompanhamento.tenant_id == Project.integrador_id,
            ),
        )
        .distinct()
    ).all()
    stages = sorted({str(st).strip() for st in raw_stages if st and str(st).strip() in KNOWN_CRM_STAGES})
    return AdminProjectFilterOptions(utilities=utilities, statuses=statuses, stages=stages)


def list_admin_projects(
    db: Session,
    *,
    search: str | None = None,
    utility: str | None = None,
    status_filter: str | None = None,
    stage_filter: str | None = None,
    stale_only: bool = False,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "updated_at",
    sort_dir: str = "desc",
) -> AdminProjectListResponse:
    now = _utcnow()
    cutoff_7d = now - timedelta(days=_STALE_DAYS)
    stage_expr = _stage_expr()
    filter_options = _project_filter_options(db, stage_expr)

    filters = []
    search_truncated = False
    search_scan_limit: int | None = None

    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{escape_like(clean_search)}%"
        company_search = _find_matching_company_ids(db, clean_search)
        search_truncated = company_search.truncated
        search_scan_limit = company_search.scan_limit
        search_clauses = [Project.code.ilike(pattern, escape="\\")]
        catalog_matches = matching_catalog_utility_values(clean_search)
        if catalog_matches:
            search_clauses.append(Project.utility_company.in_(catalog_matches))
        if company_search.matched_ids:
            search_clauses.append(Project.integrador_id.in_(company_search.matched_ids))
        filters.append(or_(*search_clauses))

    if utility and utility.strip() and utility.strip().upper() != "ALL":
        canonical = resolve_utility_key(utility)
        if not canonical:
            return AdminProjectListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                filters=filter_options,
                search_truncated=search_truncated,
                search_scan_limit=search_scan_limit,
            )
        filters.append(Project.utility_company.in_(utility_filter_candidates(canonical)))

    if status_filter and status_filter.strip() and status_filter.strip().upper() != "ALL":
        norm_status = status_filter.strip().lower()
        if norm_status == "concluído":
            norm_status = "concluido"
        if norm_status not in KNOWN_PROJECT_STATUSES:
            return AdminProjectListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                filters=filter_options,
                search_truncated=search_truncated,
                search_scan_limit=search_scan_limit,
            )
        if norm_status == "concluido":
            filters.append(func.lower(Project.status).in_(("concluido", "concluído")))
        else:
            filters.append(func.lower(Project.status) == norm_status)

    if stage_filter and stage_filter.strip() and stage_filter.strip().upper() != "ALL":
        clean_stage = stage_filter.strip()
        if clean_stage not in KNOWN_CRM_STAGES:
            return AdminProjectListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                filters=filter_options,
                search_truncated=search_truncated,
                search_scan_limit=search_scan_limit,
            )
        filters.append(stage_expr == clean_stage)

    if stale_only:
        filters.append(Project.updated_at < cutoff_7d)
        filters.append(_not_concluded_expr(stage_expr))

    dossier_sq = _dossier_export_subquery()
    dossier_count_col = func.coalesce(dossier_sq.c.dossier_exports_count, 0)
    dossier_last_col = dossier_sq.c.dossier_exported_at

    sort_map = {
        "created_at": (Project.created_at, False),
        "updated_at": (Project.updated_at, False),
        "code": (Project.code, False),
        "utility_company": (Project.utility_company, False),
        "status": (Project.status, False),
        "stage": (stage_expr, False),
        "dossier_exported_at": (dossier_last_col, True),
    }
    sort_col, nullable = sort_map[sort_by]

    count_stmt = (
        select(func.count(Project.id))
        .select_from(Project)
        .outerjoin(
            ProjetoAcompanhamento,
            and_(
                ProjetoAcompanhamento.projeto_id == Project.id,
                ProjetoAcompanhamento.tenant_id == Project.integrador_id,
            ),
        )
        .where(*filters)
    )
    total = int(db.scalar(count_stmt) or 0)
    if total == 0:
        return AdminProjectListResponse(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0,
            filters=filter_options,
            search_truncated=search_truncated,
            search_scan_limit=search_scan_limit,
        )

    stmt = (
        select(
            Project.id,
            Project.code,
            Project.integrador_id,
            Integrador.nome_empresa.label("company_name"),
            Project.utility_company,
            Project.status,
            stage_expr.label("stage"),
            ProjetoAcompanhamento.concluido.label("crm_concluido"),
            Project.created_at,
            Project.updated_at,
            dossier_count_col.label("dossier_exports_count"),
            dossier_last_col.label("dossier_exported_at"),
        )
        .select_from(Project)
        .join(Integrador, Integrador.id == Project.integrador_id)
        .outerjoin(
            ProjetoAcompanhamento,
            and_(
                ProjetoAcompanhamento.projeto_id == Project.id,
                ProjetoAcompanhamento.tenant_id == Project.integrador_id,
            ),
        )
        .outerjoin(dossier_sq, dossier_sq.c.project_id == Project.id)
        .where(*filters)
        .order_by(*_order_clause(sort_col, sort_dir, Project.id, nullable=nullable))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items: list[AdminProjectItem] = []
    for row in db.execute(stmt).all():
        updated_utc = _as_utc_datetime(row.updated_at) or now
        created_utc = _as_utc_datetime(row.created_at) or now
        raw_stage = str(row.stage or DEFAULT_STAGE_LABEL)
        is_concluded = (
            bool(row.crm_concluido)
            or (row.status or "").strip().lower() in CONCLUDED_PROJECT_STATUSES
            or raw_stage.strip().lower() == "concluído"
        )
        items.append(
            AdminProjectItem(
                id=row.id,
                code=row.code,
                integrador_id=row.integrador_id,
                company_name=row.company_name,
                utility_company=normalize_admin_utility_label(row.utility_company),
                status=normalize_admin_status_label(row.status),
                stage=normalize_admin_stage_label(raw_stage),
                is_stale_7d=(not is_concluded and updated_utc < cutoff_7d),
                created_at=created_utc,
                updated_at=updated_utc,
                dossier_exports_count=int(row.dossier_exports_count or 0),
                dossier_exported_at=_as_utc_datetime(row.dossier_exported_at),
            )
        )

    return AdminProjectListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_total_pages(total, page_size),
        filters=filter_options,
        search_truncated=search_truncated,
        search_scan_limit=search_scan_limit,
    )


def list_admin_audit(
    db: Session,
    *,
    search: str | None = None,
    action: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "timestamp",
    sort_dir: str = "desc",
) -> AdminAuditListResponse:
    filters = [AuditLog.acao.in_(GLOBAL_AUDIT_ACTIONS)]

    clean_action = (action or "").strip()
    if clean_action and clean_action.upper() != "ALL":
        if clean_action not in GLOBAL_AUDIT_ACTIONS:
            return AdminAuditListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
                available_actions=list(GLOBAL_AUDIT_ACTIONS),
            )
        filters.append(AuditLog.acao == clean_action)

    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{escape_like(clean_search)}%"
        filters.append(
            or_(
                AuditLog.acao.ilike(pattern, escape="\\"),
                AuditLog.entidade.ilike(pattern, escape="\\"),
                AuditLog.entidade_id == clean_search,
            )
        )

    sort_map = {
        "timestamp": (AuditLog.timestamp, False),
        "acao": (AuditLog.acao, False),
        "entidade": (AuditLog.entidade, False),
    }
    sort_col, nullable = sort_map[sort_by]

    total = int(db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0)
    if total == 0:
        return AdminAuditListResponse(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0,
            available_actions=list(GLOBAL_AUDIT_ACTIONS),
        )

    stmt = (
        select(
            AuditLog.id,
            AuditLog.timestamp,
            AuditLog.usuario_id,
            AuditLog.acao,
            AuditLog.entidade,
            AuditLog.entidade_id,
            AuditLog.detalhes,
            Usuario.nome.label("actor_name"),
        )
        .select_from(AuditLog)
        .outerjoin(Usuario, Usuario.id == AuditLog.usuario_id)
        .where(*filters)
        .order_by(*_order_clause(sort_col, sort_dir, AuditLog.id, nullable=nullable))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = [
        AdminAuditItem(
            id=row.id,
            timestamp=_as_utc_datetime(row.timestamp) or _utcnow(),
            actor_user_id=row.usuario_id,
            actor_name=row.actor_name,
            acao=row.acao,
            entidade=sanitize_audit_entity(row.entidade),
            entidade_id=sanitize_audit_entity_id(row.entidade, row.entidade_id),
            resultado="registrado",
            metadata=sanitize_audit_metadata(row.detalhes),
        )
        for row in db.execute(stmt).all()
    ]
    return AdminAuditListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_total_pages(total, page_size),
        available_actions=list(GLOBAL_AUDIT_ACTIONS),
    )
