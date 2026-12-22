from __future__ import annotations

from typing import Literal

from fastapi import Header
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi.responses import JSONResponse

from app.core.auth import (
    REFRESH_COOKIE_NAME,
    CurrentIntegradorContext,
    clear_auth_cookies,
    decode_token_payload,
    extract_client_ip,
    get_current_integrador,
    hash_password,
    issue_auth_cookies,
    verify_password_constant_time,
)
from app.api.v1.profile import _is_profile_complete
from app.core.config import settings
from app.core.database import apply_postgres_rls_context, get_db
from app.core.password_policy import validate_password_policy
from app.core.security_crypto import email_lookup
from app.models.integrador import Integrador, Usuario
from app.models.technical_profile import TechnicalProfile
from app.schemas.security import (
    AuthSessionResponse,
    AuthUserInfo,
    LoginRequest,
    MarketingPreference,
    RegisterIntegradorRequest,
)
from app.api.v1.recovery import router as recovery_router
from app.models.audit_log import AuditLog
from app.services.audit_service import record_audit_log
from app.services.rate_limit_service import (
    check_login_guard,
    clear_login_failures,
    consume_fixed_window,
    record_login_failure,
    record_security_event,
    verify_captcha_token,
)

router = APIRouter(prefix="/auth", tags=["Autenticação Multi-Tenant (JWT HttpOnly)"])
router.include_router(recovery_router)

REGISTER_GENERIC_ERROR = (
    "Não foi possível concluir o cadastro com os dados informados. "
    "Revise os campos ou utilize a recuperação de senha."
)
REGISTER_UNIFORM_NOTICE = (
    "Se os dados informados estiverem aptos para cadastro, você receberá as instruções de acesso."
)


def _is_tenant_profile_complete(db: Session, integrador_id: str) -> bool:
    profile = db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()
    return _is_profile_complete(profile)


def _build_user_info(
    usuario: Usuario,
    integrador: Integrador,
    *,
    profile_complete: bool,
) -> AuthUserInfo:
    from app.core.permissions import permissions_for_platform_role

    return AuthUserInfo(
        usuario_id=usuario.id,
        nome=usuario.nome,
        email=usuario.email,
        role=usuario.role,
        platform_role=usuario.platform_role,
        platform_permissions=sorted(permissions_for_platform_role(usuario.platform_role)),
        integrador_id=integrador.id,
        nome_empresa=integrador.nome_empresa,
        cnpj=integrador.cnpj,
        plano=integrador.plano,
        profile_complete=profile_complete,
    )


def _record_marketing(db: Session, company: str, user: str, enabled: bool) -> None:
    record_audit_log(
        db, integrador_id=company, usuario_id=user, entidade="usuario", entidade_id=user,
        acao="MARKETING_EMAIL_OPT_IN" if enabled else "MARKETING_EMAIL_OPT_OUT",
        detalhes={"versao": "1", "finalidade": "Novidades e ofertas por e-mail"},
        commit=False,
    )


@router.get("/marketing")
def get_marketing(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> MarketingPreference:
    latest = db.scalar(
        select(AuditLog.acao).where(
            AuditLog.usuario_id == ctx.usuario_id,
            AuditLog.integrador_id == ctx.integrador_id,
            AuditLog.acao.in_(["MARKETING_EMAIL_OPT_IN", "MARKETING_EMAIL_OPT_OUT"]),
        ).order_by(AuditLog.timestamp.desc()).limit(1)
    )
    return MarketingPreference(marketing_email=latest == "MARKETING_EMAIL_OPT_IN")


@router.put("/marketing")
def update_marketing(
    payload: MarketingPreference,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> MarketingPreference:
    _record_marketing(db, ctx.integrador_id, ctx.usuario_id, payload.marketing_email)
    db.commit()
    return payload


@router.post("/register", response_model=None, status_code=status.HTTP_201_CREATED)
def register_integrador(
    payload: RegisterIntegradorRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    x_declaracao: Literal["privacidade-v1"] = Header(...),
) -> AuthSessionResponse | JSONResponse:
    """Cria uma nova organização integradora, seu usuário administrador e Perfil Técnico isolado."""
    client_ip = extract_client_ip(request)
    ip_decision = consume_fixed_window(
        db,
        scope=f"register_ip:{client_ip}",
        limit=settings.auth_register_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not ip_decision.allowed:
        record_security_event(
            db,
            event_type="REGISTER_RATE_LIMITED",
            client_ip=client_ip,
            details={"scope": "ip", "hits": ip_decision.hits, "retry_after": ip_decision.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de cadastro. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(ip_decision.retry_after)},
        )

    if settings.auth_captcha_provider != "none" and settings.auth_captcha_secret:
        if not verify_captcha_token(payload.captcha_token, client_ip):
            record_security_event(
                db,
                event_type="REGISTER_CHALLENGE_FAILED",
                client_ip=client_ip,
                details={"provider": settings.auth_captcha_provider},
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Verificação anti-bot obrigatória para concluir o cadastro.",
                headers={"X-Auth-Challenge-Required": "1"},
            )

    normalized_email = payload.email.strip().lower()
    password_error = validate_password_policy(payload.password, email=normalized_email)
    if password_error:
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=password_error)

    existing = db.execute(select(Usuario).where(Usuario.email_hash == email_lookup(normalized_email))).scalar_one_or_none()
    if existing is not None:
        # Custo computacional equivalente ao cadastro real para evitar enumeração por tempo.
        hash_password(payload.password)
        record_security_event(
            db,
            event_type="REGISTER_DUPLICATE_ATTEMPT",
            client_ip=client_ip,
            subject=normalized_email,
            details={"uniform_response": settings.auth_register_uniform_response},
            commit=True,
        )
        if settings.auth_register_uniform_response:
            return JSONResponse(
                status_code=status.HTTP_202_ACCEPTED,
                content={"accepted": True, "message": REGISTER_UNIFORM_NOTICE},
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=REGISTER_GENERIC_ERROR,
        )

    integrador = Integrador(
        nome_empresa=payload.nome_empresa.strip(),
        cnpj=payload.cnpj.strip(),
        plano="free_dev",
        ativo=True,
    )
    db.add(integrador)
    db.flush()

    usuario = Usuario(
        integrador_id=integrador.id,
        nome=payload.nome_usuario.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="admin",
        platform_role=None,
        ativo=True,
    )
    db.add(usuario)
    db.flush()
    apply_postgres_rls_context(db, integrador.id, user_role=usuario.role, platform_role=None)

    profile = TechnicalProfile(
        integrador_id=integrador.id,
        company_name=integrador.nome_empresa,
        cnpj=integrador.cnpj,
        engineer_name=usuario.nome,
    )
    db.add(profile)
    db.flush()
    record_audit_log(
        db, integrador_id=integrador.id, usuario_id=usuario.id, entidade="usuario",
        entidade_id=usuario.id, acao="PRIVACY_NOTICE_READ",
        detalhes={"declaracao": x_declaracao, "termos": "minuta-0.1-sem-aceite"},
        commit=False,
    )
    if payload.marketing_email:
        _record_marketing(db, integrador.id, usuario.id, True)
    record_audit_log(
        db,
        integrador_id=integrador.id,
        usuario_id=usuario.id,
        acao="REGISTER_INTEGRADOR",
        commit=False,
        entidade="integrador",
        entidade_id=integrador.id,
        ip=client_ip,
        detalhes={"empresa": integrador.nome_empresa},
    )

    if settings.auth_register_uniform_response:
        db.commit()
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"accepted": True, "message": REGISTER_UNIFORM_NOTICE},
        )

    access_token, _ = issue_auth_cookies(response, usuario=usuario)
    result = AuthSessionResponse(
        authenticated=True,
        access_token=access_token,
        user=_build_user_info(usuario, integrador, profile_complete=_is_profile_complete(profile)),
    )
    db.commit()
    return result


@router.post("/login", response_model=AuthSessionResponse)
def login_integrador(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Autentica o integrador e grava Access + Refresh tokens em cookies HttpOnly seguros."""
    client_ip = extract_client_ip(request)
    normalized_email = payload.email.strip().lower()

    guard = check_login_guard(
        db,
        client_ip=client_ip,
        normalized_email=normalized_email,
        captcha_token=payload.captcha_token,
    )
    if not guard.allowed:
        record_security_event(
            db,
            event_type="LOGIN_CHALLENGE_REQUIRED" if guard.challenge_required else "LOGIN_RATE_LIMITED",
            client_ip=client_ip,
            subject=normalized_email,
            details={"hits": guard.hits, "retry_after": guard.retry_after},
            commit=True,
        )
        headers = {"Retry-After": str(guard.retry_after)}
        if guard.challenge_required:
            headers["X-Auth-Challenge-Required"] = "1"
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de login. Aguarde antes de tentar novamente.",
            headers=headers,
        )

    usuario = db.execute(select(Usuario).where(Usuario.email_hash == email_lookup(normalized_email))).scalar_one_or_none()
    password_ok = verify_password_constant_time(payload.password, usuario.password_hash if usuario is not None else None)
    integrador = (
        db.execute(select(Integrador).where(Integrador.id == usuario.integrador_id)).scalar_one_or_none()
        if usuario is not None
        else None
    )

    if usuario is None or not password_ok or not usuario.ativo or integrador is None or not integrador.ativo:
        failure = record_login_failure(db, client_ip=client_ip, normalized_email=normalized_email)
        record_security_event(
            db,
            event_type="LOGIN_FAILED",
            client_ip=client_ip,
            subject=normalized_email,
            integrador_id=usuario.integrador_id if usuario is not None else None,
            details={"hits": failure.hits, "backoff_seconds": failure.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    clear_login_failures(db, client_ip=client_ip, normalized_email=normalized_email)
    apply_postgres_rls_context(
        db,
        integrador.id,
        user_role=usuario.role,
        platform_role=usuario.platform_role,
    )
    access_token, _ = issue_auth_cookies(response, usuario=usuario)
    record_audit_log(
        db,
        integrador_id=integrador.id,
        usuario_id=usuario.id,
        acao="LOGIN",
        entidade="usuario",
        entidade_id=usuario.id,
        ip=client_ip,
        detalhes={"role": usuario.role},
    )

    return AuthSessionResponse(
        authenticated=True,
        access_token=access_token,
        user=_build_user_info(
            usuario,
            integrador,
            profile_complete=_is_tenant_profile_complete(db, integrador.id),
        ),
    )


@router.post("/refresh", response_model=AuthSessionResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Renova os tokens JWT usando o Refresh Token salvo em cookie HttpOnly."""
    client_ip = extract_client_ip(request)
    ip_decision = consume_fixed_window(
        db,
        scope=f"refresh_ip:{client_ip}",
        limit=settings.auth_refresh_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not ip_decision.allowed:
        record_security_event(
            db,
            event_type="REFRESH_RATE_LIMITED",
            client_ip=client_ip,
            details={"scope": "ip", "hits": ip_decision.hits, "retry_after": ip_decision.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas renovações de sessão. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(ip_decision.retry_after)},
        )

    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token ausente. Faça login novamente.",
        )
    try:
        payload = decode_token_payload(refresh_token, expected_type="refresh")
    except HTTPException:
        db.commit()
        raise

    sub = str(payload.get("sub") or "")
    user_decision = consume_fixed_window(
        db,
        scope=f"refresh_user:{sub}",
        limit=settings.auth_refresh_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not user_decision.allowed:
        record_security_event(
            db,
            event_type="REFRESH_RATE_LIMITED",
            client_ip=client_ip,
            subject=sub,
            details={"scope": "user", "hits": user_decision.hits, "retry_after": user_decision.retry_after},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas renovações de sessão. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(user_decision.retry_after)},
        )

    usuario = db.execute(select(Usuario).where(Usuario.id == sub)).scalar_one_or_none()
    if usuario is None or not usuario.ativo or payload.get("pwd", 0) != usuario.password_changed_at:
        clear_auth_cookies(response)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")

    integrador = db.execute(
        select(Integrador).where(Integrador.id == usuario.integrador_id)
    ).scalar_one_or_none()
    if integrador is None or not integrador.ativo:
        clear_auth_cookies(response)
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Integrador inativo.")

    db.commit()
    apply_postgres_rls_context(
        db,
        integrador.id,
        user_role=usuario.role,
        platform_role=usuario.platform_role,
    )
    access_token, _ = issue_auth_cookies(response, usuario=usuario)
    return AuthSessionResponse(
        authenticated=True,
        access_token=access_token,
        user=_build_user_info(
            usuario,
            integrador,
            profile_complete=_is_tenant_profile_complete(db, integrador.id),
        ),
    )


@router.post("/logout")
def logout_integrador(response: Response) -> dict[str, bool]:
    """Encerra a sessão removendo os cookies HttpOnly."""
    clear_auth_cookies(response)
    return {"logged_out": True}


@router.get("/me", response_model=AuthSessionResponse)
def get_current_session(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> AuthSessionResponse:
    """Retorna os dados do integrador e usuário atualmente autenticados."""
    return AuthSessionResponse(
        authenticated=True,
        access_token=None,
        user=AuthUserInfo(
            usuario_id=ctx.usuario_id,
            nome=ctx.usuario_nome,
            email=ctx.usuario_email,
            role=ctx.role,
            platform_role=ctx.platform_role,
            platform_permissions=sorted(ctx.platform_permissions),
            integrador_id=ctx.integrador_id,
            nome_empresa=ctx.integrador_nome,
            cnpj=ctx.integrador_cnpj,
            plano=ctx.plano,
            profile_complete=_is_tenant_profile_complete(db, ctx.integrador_id),
        ),
    )
