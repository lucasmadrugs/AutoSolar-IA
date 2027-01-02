"""Revisão da versão salva, independente do autosave e da aprovação da distribuidora."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy import and_, literal, or_, select, text, union_all
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.api.v1.beta import PrivateRoute
from app.core.auth import CurrentIntegradorContext, get_current_integrador, get_owned_project_or_403
from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.models.integrador import Usuario
from app.models.project_review import ProjectReviewEvent as Review
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/projects/{project_id}/review", tags=["Revisão interna"], route_class=PrivateRoute)


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: StrictInt = Field(gt=0)


class Comment(Version):
    body: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")


class Event(BaseModel):
    id: str
    kind: Literal["comment", "approval", "CREATE_PROJECT", "UPDATE_PROJECT", "DUPLICATE_PROJECT",
                  "UPDATE_PROJECT_CRM", "DOWNLOAD_PROPOSAL_PDF"]
    author: str
    created_at: datetime
    version: int | None
    body: str | None


class Timeline(BaseModel):
    version: int
    latest_approval: Event | None
    events: list[Event]
    next_cursor: str | None


def _project(db, project_id, ctx, *, lock=False):
    project = get_owned_project_or_403(db, project_id, ctx, lock=lock)
    if project.anonimizado_lgpd:
        raise HTTPException(409, "Projeto anonimizado. Revisão interna indisponível.")
    return project


def _event(row) -> Event:
    at = row.created_at
    return Event(id=row.id, kind=row.kind, author=row.nome or "Conta indisponível",
                 created_at=at if at.tzinfo else at.replace(tzinfo=timezone.utc),
                 version=row.version, body=row.body)


@router.get("")
def timeline(
    project_id: str, response: Response, before: UUID | None = None, limit: int = Query(30, ge=1, le=50),
    db: Session = Depends(get_db), ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Timeline:
    response.headers["Cache-Control"] = "private, no-store"
    project = _project(db, project_id, ctx)
    tenant = ctx.integrador_id
    reviews = select(Review.id, Review.kind, Review.usuario_id, Review.created_at, Review.version, Review.body).where(
        Review.integrador_id == tenant, Review.project_id == project.id,
    )
    # Lista fechada. Não devolvemos IP, detalhes nem eventos de segurança da auditoria.
    history = select(AuditLog.id, AuditLog.acao, AuditLog.usuario_id, AuditLog.timestamp, literal(None), literal(None)).where(
        AuditLog.integrador_id == tenant, AuditLog.entidade_id == project.id,
        or_(
            and_(AuditLog.entidade == "projeto", AuditLog.acao.in_(
                ["CREATE_PROJECT", "UPDATE_PROJECT", "DUPLICATE_PROJECT", "UPDATE_PROJECT_CRM"])),
            and_(AuditLog.entidade == "proposta", AuditLog.acao == "DOWNLOAD_PROPOSAL_PDF"),
        ),
    )
    events = union_all(reviews, history).subquery()
    c = events.c
    page = select(events, Usuario.nome).outerjoin(
        Usuario, and_(Usuario.id == c.usuario_id, Usuario.integrador_id == tenant),
    )
    if before:
        cursor = db.scalar(select(c.created_at).where(c.id == str(before)))
        if cursor is None:
            raise HTTPException(400, "Atualize a linha do tempo para continuar.")
        page = page.where(or_(c.created_at < cursor, and_(c.created_at == cursor, c.id < str(before))))
    rows = db.execute(page.order_by(c.created_at.desc(), c.id.desc()).limit(limit + 1)).all()
    approval = db.execute(reviews.outerjoin(
        Usuario, and_(Usuario.id == Review.usuario_id, Usuario.integrador_id == tenant),
    ).add_columns(Usuario.nome).where(Review.kind == "approval").order_by(Review.version.desc()).limit(1)).first()
    return Timeline(
        version=project.versao, latest_approval=_event(approval) if approval else None,
        events=[_event(row) for row in rows[:limit]],
        next_cursor=rows[limit - 1].id if len(rows) > limit else None,
    )


def _record(db, project_id, ctx, payload: Version):
    project = _project(db, project_id, ctx, lock=True)
    if project.versao != payload.version:
        raise HTTPException(409, "O projeto mudou. Recarregue e confira a versão salva antes de continuar.")
    comment = isinstance(payload, Comment)
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(Review).values(
        integrador_id=ctx.integrador_id, project_id=project.id, usuario_id=ctx.usuario_id,
        version=project.versao, kind="comment" if comment else "approval", body=payload.body if comment else None,
    )
    # A primeira aprovação da versão prevalece, inclusive em tentativas simultâneas.
    if not comment:
        stmt = stmt.on_conflict_do_nothing(index_elements=[Review.project_id, Review.version],
                                           index_where=text("kind = 'approval'"))
    if db.scalar(stmt.returning(Review.id)):
        record_audit_log(
            db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
            acao="PROJECT_INTERNAL_COMMENT" if comment else "PROJECT_INTERNAL_APPROVAL",
            entidade="projeto", entidade_id=project.id, detalhes={"versao": project.versao},
            ip=ctx.client_ip, commit=False,
        )
    db.commit()


@router.post("/comments", status_code=204)
def comment(
    project_id: str, payload: Comment, db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    _record(db, project_id, ctx, payload)


@router.post("/approval", status_code=204)
def approve(
    project_id: str, payload: Version, db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
):
    _record(db, project_id, ctx, payload)
