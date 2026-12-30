"""Cadastro local do autenticador, sempre vinculado à sessão atual."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.orm import Session

from app.api.v1.beta import PrivateRoute
from app.core.auth import CurrentIntegradorContext, get_current_integrador, clear_auth_cookies
from app.core.config import settings
from app.core.database import get_db
from app.models.integrador import UserMfa, Usuario
from app.services import second_factor as mfa


class Code(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: SecretStr = Field(max_length=64)


class Setup(Code):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    code: SecretStr = Field(default=SecretStr(""), max_length=64)


router = APIRouter(prefix="/auth/2fa", route_class=PrivateRoute)


@router.get("")
def status(response: Response, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
           db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    with Session(db.get_bind()) as svc:
        mfa.check_schema(svc)
        factor = svc.get(UserMfa, ctx.usuario_id)
        return {"enabled": bool(factor and factor.secret),
                "required": settings.admin_2fa_required and svc.get(Usuario, ctx.usuario_id).platform_role == "platform_admin",
                "remaining": len(factor.recovery) if factor else 0,
                "recovered": mfa.recently_recovered(svc, factor, ctx.session_id)}


@router.post("/start")
def start(payload: Setup, response: Response, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
          db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    mfa.throttle(db, ctx.usuario_id)
    with Session(db.get_bind()) as svc, svc.begin():
        user = mfa.lock_user(svc, ctx.usuario_id, ctx.session_id)
        return mfa.start(svc, user, ctx.session_id, payload.current_password.get_secret_value(),
                         payload.code.get_secret_value())


@router.post("/confirm")
def confirm(payload: Code, response: Response, ctx: CurrentIntegradorContext = Depends(get_current_integrador),
            db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    mfa.throttle(db, ctx.usuario_id)
    with Session(db.get_bind()) as svc, svc.begin():
        user = mfa.lock_user(svc, ctx.usuario_id, ctx.session_id)
        result = mfa.activate(svc, user, ctx.session_id, payload.code.get_secret_value())
    clear_auth_cookies(response)
    return result
