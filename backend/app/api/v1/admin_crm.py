"""Escrita isolada do CRM. As demais rotas do painel continuam GET-only."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.auth import CurrentIntegradorContext, require_platform_admin
from app.core.database import get_db
from app.schemas.admin_crm import CardFields, Mutation, Stage
from app.services import admin_crm
from app.services.admin_service import enforce_admin_rate_limit, open_admin_read_session
from app.services.admin_validators import decode_admin_search_term, validate_pagination_bounds


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def sanitized(request):
            try:
                return await handler(request)
            except RequestValidationError:
                # O FastAPI normalmente devolve o valor rejeitado, inclusive dados de contato.
                raise HTTPException(422, "Confira os campos da ficha, a data e o motivo informado.") from None

        return sanitized


router = APIRouter(
    prefix="/admin/crm",
    tags=["Admin · Integradoras"],
    route_class=PrivateRoute,
    dependencies=[Depends(require_platform_admin)],
)


def _require_crm_ready(db: Session) -> None:
    from app.core.database import is_crm_schema_ready

    if not is_crm_schema_ready(db):
        raise HTTPException(
            503,
            "CRM temporariamente indisponível enquanto a migração 011 é concluída.",
        )


@router.get("")
def list_cards(
    search: str | None = Query(None, include_in_schema=False),
    x_admin_search: str | None = Header(None, alias="X-Admin-Search", max_length=720),
    stage: Stage | None = None,
    archived: bool = False,
    direction: Literal["asc", "desc"] = "asc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    _require_crm_ready(db)
    validate_pagination_bounds(page, page_size)
    term = decode_admin_search_term(header_value=x_admin_search, query_value=search)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=bool(term))
    with open_admin_read_session(db) as read_db:
        return admin_crm.listing(
            read_db,
            search=term,
            stage=stage,
            archived=archived,
            direction=direction,
            page=page,
            page_size=page_size,
        )


@router.get("/{card_id}")
def get_card(
    card_id: UUID,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    _require_crm_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with open_admin_read_session(db) as read_db:
        return admin_crm.detail(read_db, admin_crm.load_card(read_db, card_id))


def _write(db, ctx, payload, card_id=None):
    _require_crm_ready(db)
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    # Sessão privilegiada curta, somente após autorização. Não mudar a role da sessão do tenant.
    try:
        with Session(db.get_bind(), autoflush=False) as service, service.begin():
            return admin_crm.save(service, ctx, payload, card_id)
    except StaleDataError:
        raise HTTPException(409, "Ficha alterada. Recarregue antes de salvar.") from None


@router.post("", status_code=201)
def create_card(
    payload: CardFields,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return _write(db, ctx, payload)


@router.patch("/{card_id}")
def change_card(
    card_id: UUID,
    payload: Mutation,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return _write(db, ctx, payload, card_id)
