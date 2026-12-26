"""Serviço de consultas agregadas somente leitura para o painel admin do beta fechado."""
from __future__ import annotations

import math
import re
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Final

from sqlalchemy import and_, case, exists, func, or_, select, text, union_all
from sqlalchemy.orm import Session

from app.core.security_crypto import ANONYMIZED_PLACEHOLDER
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
    AdminScalar,
    AdminUserItem,
    AdminUserListResponse,
)

GLOBAL_AUDIT_ACTIONS: Final[tuple[str, ...]] = (
    "GLOBAL_CATALOG_SYNC",
    "GLOBAL_NORMA_DOCUMENTO_ATUALIZADO",
    "GLOBAL_NORMA_DOCUMENTO_CRIADO",
    "GLOBAL_NORMA_DOCUMENTO_EXCLUIDO",
    "GLOBAL_NORMA_REGRAS_ATUALIZADAS",
    "PLATFORM_ROLE_CHANGED",
    "PLATFORM_ROLE_GRANTED",
    "PLATFORM_ROLE_REVOKED",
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

ALLOWED_AUDIT_METADATA_KEYS: Final[frozenset[str]] = frozenset(
    {
        "escopo",
        "platform_role",
        "concessionaria",
        "concessionaria_id",
        "categoria",
        "has_file",
        "new_upload",
        "status",
        "total_synced",
        "official_datasheets_count",
        "target_usuario_id",
        "target_integrador_id",
        "old_platform_role",
        "new_platform_role",
        "via",
    }
)

_MAX_METADATA_STR_LEN = 160
_DEFAULT_STAGE_LABEL = "Dimensionado"
_STALE_DAYS = 7
_SCAN_BATCH_SIZE = 200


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
        parsed = datetime.fromisoformat(normalized)
        value = parsed
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _total_pages(total: int, page_size: int) -> int:
    if total <= 0:
        return 0
    return math.ceil(total / page_size)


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


def sanitize_audit_metadata(raw: dict[str, Any] | None) -> dict[str, AdminScalar]:
    """Filtra metadados da auditoria por lista branca explícita e valores escalares curtos."""
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, AdminScalar] = {}
    for key, value in raw.items():
        if key not in ALLOWED_AUDIT_METADATA_KEYS:
            continue
        if value is None or isinstance(value, (bool, int, float)):
            cleaned[key] = value
        elif isinstance(value, str):
            cleaned[key] = value[:_MAX_METADATA_STR_LEN]
    return cleaned


def _stage_expr():
    return func.coalesce(ProjetoAcompanhamento.etapa_atual, _DEFAULT_STAGE_LABEL)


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


def _find_matching_company_ids(db: Session, term: str) -> list[str]:
    needle = term.lower()
    matched: list[str] = []
    stmt = select(Integrador.id, Integrador.nome_empresa).execution_options(yield_per=_SCAN_BATCH_SIZE)
    for company_id, company_name in db.execute(stmt):
        if needle in (company_name or "").lower():
            matched.append(company_id)
    return matched


def _find_matching_user_ids(db: Session, term: str) -> list[str]:
    needle = term.lower()
    matched: list[str] = []
    stmt = select(Usuario.id, Usuario.nome, Usuario.email).execution_options(yield_per=_SCAN_BATCH_SIZE)
    for user_id, user_name, user_email in db.execute(stmt):
        if needle in (user_name or "").lower() or needle in (user_email or "").lower():
            matched.append(user_id)
    return matched


def _company_last_activity_subquery():
    activity_union = union_all(
        select(Project.integrador_id.label("integrador_id"), Project.updated_at.label("ts")),
        select(UserSession.integrador_id.label("integrador_id"), UserSession.last_used_at.label("ts")),
        select(AuditLog.integrador_id.label("integrador_id"), AuditLog.timestamp.label("ts")),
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
        select(Project.utility_company, func.count(Project.id).label("cnt"))
        .group_by(Project.utility_company)
        .order_by(func.count(Project.id).desc(), Project.utility_company.asc())
    ).all()
    status_rows = db.execute(
        select(Project.status, func.count(Project.id).label("cnt"))
        .group_by(Project.status)
        .order_by(func.count(Project.id).desc(), Project.status.asc())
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
        .order_by(func.count(Project.id).desc(), stage.asc())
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
        projects_by_utility=[
            AdminBreakdownItem(label=str(label or "Não informada"), count=int(cnt))
            for label, cnt in utility_rows
        ],
        projects_by_status=[
            AdminBreakdownItem(label=str(label or "Não informado"), count=int(cnt))
            for label, cnt in status_rows
        ],
        projects_by_stage=[
            AdminBreakdownItem(label=str(label or _DEFAULT_STAGE_LABEL), count=int(cnt))
            for label, cnt in stage_rows
        ],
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
    filters = []
    if clean_search:
        matching_ids = _find_matching_company_ids(db, clean_search)
        if not matching_ids:
            return AdminCompanyListResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)
        filters.append(Integrador.id.in_(matching_ids))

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
        return AdminCompanyListResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)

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
            plano=row.plano,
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
    clean_search = (search or "").strip()
    if clean_search:
        matching_ids = _find_matching_user_ids(db, clean_search)
        if not matching_ids:
            return AdminUserListResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)
        filters.append(Usuario.id.in_(matching_ids))

    if platform_role:
        clean_role = platform_role.strip().lower()
        if clean_role == "none":
            filters.append(Usuario.platform_role.is_(None))
        elif clean_role != "all":
            filters.append(Usuario.platform_role == clean_role)

    last_login_sq = (
        select(
            UserSession.usuario_id,
            func.max(UserSession.created_at).label("last_login_at"),
        )
        .group_by(UserSession.usuario_id)
        .subquery("admin_user_last_login")
    )
    last_login_col = last_login_sq.c.last_login_at

    sort_map = {
        "created_at": (Usuario.created_at, False),
        "role": (Usuario.role, False),
        "platform_role": (Usuario.platform_role, True),
        "ativo": (Usuario.ativo, False),
        "last_login_at": (last_login_col, True),
    }
    sort_col, nullable = sort_map[sort_by]

    total = int(db.scalar(select(func.count(Usuario.id)).where(*filters)) or 0)
    if total == 0:
        return AdminUserListResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)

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
            last_login_col.label("last_login_at"),
        )
        .join(Integrador, Integrador.id == Usuario.integrador_id)
        .outerjoin(last_login_sq, last_login_sq.c.usuario_id == Usuario.id)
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
            last_login_at=_as_utc_datetime(row.last_login_at),
        )
        for row in db.execute(stmt).all()
    ]
    return AdminUserListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_total_pages(total, page_size),
    )


def _project_filter_options(db: Session, stage_expr) -> AdminProjectFilterOptions:
    utilities = sorted(
        {
            str(u)
            for u in db.scalars(
                select(Project.utility_company).distinct().where(Project.utility_company != "")
            ).all()
            if u
        }
    )
    statuses = sorted(
        {
            str(s)
            for s in db.scalars(select(Project.status).distinct().where(Project.status != "")).all()
            if s
        }
    )
    stages = sorted(
        {
            str(st)
            for st in db.scalars(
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
            if st
        }
    )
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
    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{escape_like(clean_search)}%"
        matching_company_ids = _find_matching_company_ids(db, clean_search)
        search_clauses = [
            Project.code.ilike(pattern, escape="\\"),
            Project.utility_company.ilike(pattern, escape="\\"),
        ]
        if matching_company_ids:
            search_clauses.append(Project.integrador_id.in_(matching_company_ids))
        filters.append(or_(*search_clauses))

    if utility and utility.strip() and utility.strip().upper() != "ALL":
        filters.append(Project.utility_company == utility.strip())
    if status_filter and status_filter.strip() and status_filter.strip().upper() != "ALL":
        filters.append(Project.status == status_filter.strip())
    if stage_filter and stage_filter.strip() and stage_filter.strip().upper() != "ALL":
        filters.append(stage_expr == stage_filter.strip())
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
        stage_label = str(row.stage or _DEFAULT_STAGE_LABEL)
        is_concluded = (
            bool(row.crm_concluido)
            or (row.status or "").strip().lower() in CONCLUDED_PROJECT_STATUSES
            or stage_label.strip().lower() == "concluído"
        )
        items.append(
            AdminProjectItem(
                id=row.id,
                code=row.code,
                integrador_id=row.integrador_id,
                company_name=row.company_name,
                utility_company=row.utility_company,
                status=row.status,
                stage=stage_label,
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
                AuditLog.entidade_id.ilike(pattern, escape="\\"),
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
            Usuario.email.label("actor_email"),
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
            actor_email=row.actor_email,
            acao=row.acao,
            entidade=row.entidade,
            entidade_id=row.entidade_id,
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
