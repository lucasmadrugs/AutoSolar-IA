"""Endpoints restritos à administração da plataforma (exige permissão platform_role:manage)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, require_platform_permission
from app.api.v1.beta import PrivateRoute
from app.core.database import get_db
from app.services.second_factor import throttle
from app.core.permissions import (
    PERM_PLATFORM_ROLE_MANAGE,
    permissions_for_platform_role,
    set_user_platform_role,
)
from app.models.integrador import Usuario
from app.schemas.security import PlatformRoleUpdateRequest, PlatformRoleUpdateResponse

router = APIRouter(route_class=PrivateRoute, prefix="/platform", tags=["Administração da Plataforma"])


@router.put(
    "/users/{usuario_id}/role",
    response_model=PlatformRoleUpdateResponse,
)
def update_user_platform_role(
    usuario_id: str,
    payload: PlatformRoleUpdateRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(require_platform_permission(PERM_PLATFORM_ROLE_MANAGE)),
) -> PlatformRoleUpdateResponse:
    """
    Concede, altera ou revoga o papel de plataforma de outro usuário.
    Requer permissão `platform_role:manage` (exclusiva de `platform_admin`),
    impede auto-alteração e bloqueia remoção do último `platform_admin` ativo.
    """
    # Em PostgreSQL com RLS ativo na sessão de request (autosolar_tenant só tem SELECT em usuarios do próprio tenant),
    # utiliza uma sessão administrativa de serviço somente após a permissão `platform_role:manage` ter sido validada.
    use_service_session = db.get_bind().dialect.name == "postgresql"
    throttle(db, ctx.usuario_id)
    work_db = Session(db.get_bind()) if use_service_session else db
    try:
        target = work_db.execute(select(Usuario).where(Usuario.id == usuario_id)).scalar_one_or_none()
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

        old_role, new_role = set_user_platform_role(
            work_db,
            target_user=target,
            new_role=payload.platform_role,
            actor_user_id=ctx.usuario_id,
            actor_integrador_id=ctx.integrador_id,
            actor_ip=ctx.client_ip,
            via="api",
            actor_session_id=ctx.session_id,
            current_password=payload.current_password.get_secret_value(),
            code=payload.code.get_secret_value(),
            confirmation=payload.confirmation,
            allow_self_change=False,
        )
        work_db.expire_on_commit = False
        work_db.commit()
        return PlatformRoleUpdateResponse(
            usuario_id=target.id,
            integrador_id=target.integrador_id,
            old_platform_role=old_role,
            new_platform_role=new_role,
            platform_permissions=sorted(permissions_for_platform_role(new_role)),
        )
    except HTTPException:
        work_db.rollback()
        raise
    finally:
        if use_service_session:
            work_db.close()
