"""Painel Admin de concessões, suspensões reversíveis, correções e histórico do livro por empresa/CNPJ."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, extract_client_ip, require_platform_admin
from app.core.config import settings
from app.core.database import get_db
from app.models.integrador import Usuario
from app.schemas.entitlement import (
    AdminCorrectCnpjRequest,
    AdminCorrectSnapshotRequest,
    AdminCreateGrantRequest,
    AdminEntitlementCompanyDetail,
    AdminEntitlementCompanyListResponse,
    AdminEntitlementMutationResponse,
    AdminReactivateRequest,
    AdminRevokeGrantRequest,
    AdminSuspendRequest,
)
from app.services.admin_service import enforce_admin_rate_limit
from app.services.admin_validators import decode_admin_search_term, validate_pagination_bounds
from app.services.entitlement_service import (
    admin_correct_company_cnpj,
    admin_correct_identity_snapshot,
    admin_create_grant,
    admin_reactivate_company,
    admin_reactivate_user,
    admin_revoke_grant,
    admin_suspend_company,
    admin_suspend_user,
    get_admin_entitlement_by_cnpj_hash,
    get_admin_entitlement_by_raw_cnpj,
    get_admin_entitlement_company_detail,
    list_admin_entitlement_companies,
    require_entitlements_schema_ready,
)


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def sanitized(request: Request):
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Confira os campos informados (tipo, escopo, validade, CNPJ e motivo obrigatório).",
                ) from None

        return sanitized


def require_admin_csrf(request: Request) -> None:
    """Proteção CSRF explícita para ações administrativas de escrita (v1 reversível)."""
    allowed = {origin.rstrip("/").lower() for origin in settings.cors_origins_list if origin.strip()}
    origin = (request.headers.get("origin") or "").rstrip("/").lower()
    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if sec_fetch_site != "same-origin":
        if origin and origin not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origem não autorizada.")
        if sec_fetch_site == "cross-site" and origin not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requisição cross-site bloqueada.")
    if not (request.headers.get("x-requested-with") or "").strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cabeçalho de proteção CSRF ausente (X-Requested-With).",
        )


router = APIRouter(
    prefix="/admin/entitlements",
    tags=["Admin · Concessões e Acesso"],
    route_class=PrivateRoute,
    dependencies=[Depends(require_platform_admin)],
)


def _open_service_session(db: Session) -> Session:
    return Session(db.get_bind(), autoflush=False)


def _load_actor(svc: Session, ctx: CurrentIntegradorContext) -> Usuario:
    actor = svc.get(Usuario, ctx.usuario_id)
    if actor is None or not actor.ativo or actor.platform_role != "platform_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso exclusivo de administrador.")
    return actor


@router.get("/companies", response_model=AdminEntitlementCompanyListResponse)
def list_companies(
    search: str | None = Query(None, include_in_schema=False),
    x_admin_search: str | None = Header(None, alias="X-Admin-Search", max_length=720),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementCompanyListResponse:
    require_entitlements_schema_ready(db)
    validate_pagination_bounds(page, page_size)
    term = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(term))
    with _open_service_session(db) as svc:
        return AdminEntitlementCompanyListResponse(
            **list_admin_entitlement_companies(svc, search=term, page=page, page_size=page_size)
        )


@router.get("/companies/{company_id}", response_model=AdminEntitlementCompanyDetail)
def get_company_detail(
    company_id: UUID,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementCompanyDetail:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        return AdminEntitlementCompanyDetail(**get_admin_entitlement_company_detail(svc, str(company_id)))


@router.get("/ledger/{cnpj_hash}", response_model=AdminEntitlementCompanyDetail)
def get_ledger_by_hash(
    cnpj_hash: str,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementCompanyDetail:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        return AdminEntitlementCompanyDetail(**get_admin_entitlement_by_cnpj_hash(svc, cnpj_hash))


@router.get("/by-cnpj", response_model=AdminEntitlementCompanyDetail)
def get_ledger_by_cnpj_header(
    x_admin_cnpj: str | None = Header(None, alias="X-Admin-Cnpj", max_length=32),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementCompanyDetail:
    """Consulta histórico por CNPJ via cabeçalho (evita CNPJ em URL/query string/logs)."""
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=True)
    if not (x_admin_cnpj or "").strip():
        raise HTTPException(status_code=422, detail="Informe o CNPJ no cabeçalho X-Admin-Cnpj.")
    with _open_service_session(db) as svc:
        return AdminEntitlementCompanyDetail(**get_admin_entitlement_by_raw_cnpj(svc, x_admin_cnpj))


@router.post(
    "/companies/{company_id}/grants",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def create_grant(
    company_id: UUID,
    payload: AdminCreateGrantRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_create_grant(
            svc,
            actor=actor,
            company_id=str(company_id),
            event_type=payload.event_type,
            reason=payload.reason,
            expires_at=payload.expires_at,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/grants/{event_id}/revoke",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def revoke_grant(
    event_id: UUID,
    payload: AdminRevokeGrantRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_revoke_grant(
            svc,
            actor=actor,
            grant_event_id=str(event_id),
            reason=payload.reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/companies/{company_id}/suspend",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def suspend_company(
    company_id: UUID,
    payload: AdminSuspendRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_suspend_company(
            svc,
            actor=actor,
            company_id=str(company_id),
            scope=payload.scope,
            reason=payload.reason,
            public_reason=payload.public_reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/companies/{company_id}/reactivate",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def reactivate_company(
    company_id: UUID,
    payload: AdminReactivateRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_reactivate_company(
            svc,
            actor=actor,
            company_id=str(company_id),
            reason=payload.reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/companies/{company_id}/correct-cnpj",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def correct_company_cnpj(
    company_id: UUID,
    payload: AdminCorrectCnpjRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_correct_company_cnpj(
            svc,
            actor=actor,
            company_id=str(company_id),
            new_cnpj=payload.new_cnpj,
            reason=payload.reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/projects/{project_id}/correct-snapshot",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def correct_project_snapshot(
    project_id: UUID,
    payload: AdminCorrectSnapshotRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_correct_identity_snapshot(
            svc,
            actor=actor,
            project_id=str(project_id),
            reason=payload.reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/users/{user_id}/suspend",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def suspend_user(
    user_id: UUID,
    payload: AdminSuspendRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_suspend_user(
            svc,
            actor=actor,
            usuario_id=str(user_id),
            scope=payload.scope,
            reason=payload.reason,
            public_reason=payload.public_reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )


@router.post(
    "/users/{user_id}/reactivate",
    response_model=AdminEntitlementMutationResponse,
    dependencies=[Depends(require_admin_csrf)],
)
def reactivate_user(
    user_id: UUID,
    payload: AdminReactivateRequest,
    request: Request,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
) -> AdminEntitlementMutationResponse:
    require_entitlements_schema_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with _open_service_session(db) as svc:
        actor = _load_actor(svc, ctx)
        ev, detail = admin_reactivate_user(
            svc,
            actor=actor,
            usuario_id=str(user_id),
            reason=payload.reason,
            ip=extract_client_ip(request),
        )
        return AdminEntitlementMutationResponse(
            event_id=ev.id,
            event_type=ev.event_type,
            detail=AdminEntitlementCompanyDetail(**detail),
        )
