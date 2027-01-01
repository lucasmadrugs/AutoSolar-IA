"""Inventário, download privado e restauração aditiva de dados da conta."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, Header, HTTPException, Response, UploadFile
from pydantic import SecretStr
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.v1.beta import PrivateRoute
from app.api.v1.catalog import PUBLISHED_PARAMETERS, validate_published
from app.api.v1.privacy_rights import Proof
from app.api.v1.projects import create_in_transaction
from app.core.auth import CurrentIntegradorContext, get_current_integrador, verify_password_constant_time
from app.core.database import get_db
from app.models.integrador import Usuario
from app.services import account_backup as backup, upload_scan
from app.services.rate_limit_service import consume_fixed_window

router = APIRouter(prefix="/profile/backup", route_class=PrivateRoute, tags=["Backup e Dados"])
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def _verify(db, ctx, uid, password):
    if uid != ctx.usuario_id:
        raise HTTPException(409, "A conta mudou. Atualize a página.")
    with Session(db.get_bind()) as limiter, limiter.begin():
        window = consume_fixed_window(limiter, scope=f"backup:{uid}", limit=12, window_seconds=300)
    if not window.allowed:
        raise HTTPException(429, "Aguarde antes de tentar novamente.",
                            headers={"Retry-After": str(window.retry_after)})
    user = db.get(Usuario, uid, populate_existing=True)
    if not user or not user.ativo or user.integrador_id != ctx.integrador_id or not verify_password_constant_time(
        password.get_secret_value(), user.password_hash
    ):
        raise HTTPException(403, "Confira a senha atual.")


@router.get("")
def inventory(response: Response, db: DB, ctx: Tenant):
    response.headers.update(PRIVATE)
    return {"usuario_id": ctx.usuario_id, **backup.inventory(db, ctx)}


@router.post("/export/{fmt}")
def export(fmt: Literal["json", "csv"], body: Proof, db: DB, ctx: Tenant):
    _verify(db, ctx, body.usuario_id, body.current_password)
    raw = backup.export_data(db, ctx, fmt, PUBLISHED_PARAMETERS)
    return Response(raw, media_type="application/json" if fmt == "json" else "text/csv",
                    headers={**PRIVATE, "Content-Disposition": f'attachment; filename="autosolar-dados.{fmt}"'})


@router.post("/restore")
async def restore(response: Response, file: UploadFile, db: DB, ctx: Tenant,
                  usuario_id: Annotated[str, Form(max_length=36)],
                  current_password: Annotated[SecretStr, Form(min_length=1, max_length=256)],
                  confirmation: Annotated[Literal["RESTAURAR DADOS"], Form()],
                  x_declaracao: Annotated[Literal["dados-cliente-v1"], Header()]):
    response.headers.update(PRIVATE)
    await run_in_threadpool(_verify, db, ctx, usuario_id, current_password)
    name = file.filename or ""
    if (not name.lower().endswith(".json") or len(name) > 200 or any(c in name for c in "/\\:\x00")
            or ".." in name or file.content_type not in ("application/json", "application/octet-stream")):
        raise HTTPException(422, "Selecione o arquivo JSON original.")
    raw = await file.read(backup.LIMIT + 1)
    if len(raw) > backup.LIMIT:
        raise HTTPException(413, "O arquivo excede o limite de 4 MiB.")
    await upload_scan.require_clean(raw)

    def create_draft(payload, client):
        create_in_transaction(payload, Response(), db, ctx, x_declaracao, restore_client=client)

    try:
        return await run_in_threadpool(backup.restore, db, ctx, raw, create_draft, validate_published)
    except SQLAlchemyError:
        raise HTTPException(409, "Não foi possível confirmar a restauração. Confira os dados atuais.") from None
