from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.beta import PrivateRoute
from app.core.auth import CurrentIntegradorContext, clear_auth_cookies, get_current_integrador, verify_password_constant_time
from app.core.config import settings
from app.core.database import get_db
from app.models.integrador import Integrador, Usuario, UserSession
from app.services import privacy_rights
from app.services.rate_limit_service import consume_fixed_window

router = APIRouter(prefix="/auth/rights", route_class=PrivateRoute, tags=["Direitos do titular"])


class Proof(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario_id: str = Field(min_length=1, max_length=36)
    current_password: SecretStr = Field(min_length=1, max_length=256)


class Deletion(Proof):
    confirmation: Literal["EXCLUIR MINHA CONTA", "EXCLUIR CONTA E PROJETOS"]


@router.get("")
def preview(response: Response, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
            db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    user = db.get(Usuario, ctx.usuario_id)
    return {"scope": privacy_rights.scope(db, user), "usuario_id": user.id}


def _perform(body: Proof, ctx, db):
    if body.usuario_id != ctx.usuario_id:
        raise HTTPException(409, "A conta mudou. Atualize a página.")
    bind = db.get_bind()
    # Contador independente, inclusive se a transação dos dados for revertida.
    with Session(bind) as limiter, limiter.begin():
        checks = [
            consume_fixed_window(limiter, scope=f"rights:{key}", limit=limit,
                                 window_seconds=settings.auth_rate_limit_window_seconds)
            for key, limit in ((f"user:{ctx.usuario_id}", 5), (f"ip:{ctx.client_ip}", 30))
        ]
    for check in checks:
        if not check.allowed:
            raise HTTPException(429, "Aguarde antes de tentar novamente.", headers={"Retry-After": str(check.retry_after)})

    # Sessões, CRM e convites são exclusivos do serviço. Não reutilize o papel
    # RLS da requisição nem aceite identificador de empresa no corpo.
    try:
        with Session(bind) as service, service.begin():
            company = service.scalar(select(Integrador).where(
                Integrador.id == ctx.integrador_id, Integrador.ativo.is_(True),
            ).with_for_update())
            user = service.scalar(select(Usuario).where(
                Usuario.id == ctx.usuario_id, Usuario.integrador_id == ctx.integrador_id, Usuario.ativo.is_(True),
            ).with_for_update())
            session = service.scalar(select(UserSession.id).where(
                UserSession.id == ctx.session_id, UserSession.usuario_id == ctx.usuario_id,
                UserSession.integrador_id == ctx.integrador_id, UserSession.revoked_at.is_(None),
            ).with_for_update())
            if not (user and company and session):
                raise HTTPException(401, "Sessão encerrada.")
            if not verify_password_constant_time(body.current_password.get_secret_value(), user.password_hash):
                raise HTTPException(403, "Confira a senha atual.")
            if isinstance(body, Deletion):
                privacy_rights.erase(service, user, company, body.confirmation)
                return
            return privacy_rights.export_data(service, user, company)
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível confirmar a operação. Tente novamente.") from None


@router.post("/export")
def export_account(body: Proof, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
                   db: Session = Depends(get_db)):
    return Response(_perform(body, ctx, db), media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="meus-dados.zip"',
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.post("/delete", status_code=204)
def delete_account(body: Deletion, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
                   db: Session = Depends(get_db)):
    _perform(body, ctx, db)
    response = Response(status_code=204, headers={"Cache-Control": "private, no-store"})
    clear_auth_cookies(response)
    return response
