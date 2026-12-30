from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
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
from app.api.v1.beta import PrivateRoute
from app.services import email_outbox, legal_acceptance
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
    ChangePasswordRequest,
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
    "Solicitação recebida. Se você já possui uma conta, entre ou solicite a recuperação de senha."
)


def _is_tenant_profile_complete(db: Session, integrador_id: str) -> bool:
    profile = db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()
    return _is_profile_complete(profile)


def _build_user_info(
    db: Session,
    usuario: Usuario,
    integrador: Integrador,
    *,
    profile_complete: bool,
) -> AuthUserInfo:
    from app.core.permissions import permissions_for_platform_role

    role = usuario.platform_role
    if settings.admin_2fa_required and role == "platform_admin":
        from app.services.second_factor import effective_role
        with Session(db.get_bind()) as service:
            role = effective_role(service, usuario)
    return AuthUserInfo(
        admin_mfa_pending=role != usuario.platform_role,
        pending_legal=legal_acceptance.pending(db, usuario.id, integrador.id),
        usuario_id=usuario.id,
        nome=usuario.nome,
        email=usuario.email,
        role=usuario.role,
        platform_role=role,
        platform_permissions=sorted(permissions_for_platform_role(role)),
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


legal_router = APIRouter(route_class=PrivateRoute)


@legal_router.post("/register", response_model=None, status_code=status.HTTP_201_CREATED)
def register_integrador(
    payload: RegisterIntegradorRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    x_declaracao: Literal["privacidade-v1", "documentos-versionados"] = Header(...),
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

    from app.core.database import is_entitlements_schema_ready
    from app.services.entitlement_service import (
        DEFAULT_PUBLIC_SUSPENSION_LOGIN,
        candidate_cnpj_hashes,
        get_cnpj_suspension_state,
        is_valid_cnpj,
    )

    if is_entitlements_schema_ready(db) and is_valid_cnpj(payload.cnpj):
        with Session(db.get_bind(), autoflush=False) as svc:
            cnpj_scope, _, cnpj_pub = get_cnpj_suspension_state(svc, candidate_cnpj_hashes(payload.cnpj))
            if cnpj_scope == "login":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={
                        "code": "ACCOUNT_SUSPENDED",
                        "message": cnpj_pub or DEFAULT_PUBLIC_SUSPENSION_LOGIN,
                        "suspension_scope": "login",
                    },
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
    email_outbox.account_created(db, usuario)
    if not settings.auth_register_uniform_response:
        from app.services.session_service import create_session_and_issue_cookies
        create_session_and_issue_cookies(db, response, usuario=usuario, request=request)
    apply_postgres_rls_context(db, integrador.id, user_role=usuario.role, user_id=usuario.id)

    profile = TechnicalProfile(
        integrador_id=integrador.id,
        company_name=integrador.nome_empresa,
        cnpj=integrador.cnpj,
        engineer_name=usuario.nome,
    )
    db.add(profile)
    db.flush()
    legal_acceptance.record(db, request, usuario.id, integrador.id, payload.acceptances)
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

    db.commit()
    return AuthSessionResponse(
        authenticated=True,
        user=_build_user_info(db, usuario, integrador, profile_complete=_is_profile_complete(profile)),
    )


@legal_router.post("/legal-acceptances")
def confirm_documents(
    payload: legal_acceptance.Renewal,
    request: Request,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
    x_declaracao: Literal["documentos-versionados"] = Header(...),
) -> dict[str, bool]:
    # Não atribuir uma confirmação à conta de outra aba após troca de sessão.
    if payload.usuario_id != ctx.usuario_id:
        raise HTTPException(409, "A conta mudou. Atualize a página antes de confirmar.")
    legal_acceptance.record(db, request, ctx.usuario_id, ctx.integrador_id, payload.acceptances)
    db.commit()
    return {"accepted": True}


router.include_router(legal_router)


login_router = APIRouter(route_class=PrivateRoute)


@login_router.post("/login", response_model=AuthSessionResponse)
def login_integrador(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Autentica o integrador e grava Access + Refresh tokens exclusivamente em cookies HttpOnly seguros."""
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

    from app.services.entitlement_service import get_effective_suspension

    susp_scope, susp_reason = get_effective_suspension(db, integrador, usuario, for_login=True)
    if susp_scope == "login":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=susp_reason or "Acesso temporariamente suspenso pelo administrador da plataforma.",
        )

    from app.services.session_service import create_session_and_issue_cookies

    from app.models.integrador import UserMfa
    from app.services import second_factor as mfa

    # Serializa com ativação, trocas de senha e consumo concorrente de códigos.
    previous_hash = usuario.password_hash
    usuario = mfa.lock_user(db, usuario.id)
    if previous_hash != usuario.password_hash:
        raise HTTPException(401, "Entre novamente.")
    factor = db.get(UserMfa, usuario.id)
    method = None
    if factor and factor.secret:
        window = consume_fixed_window(db, scope=f"mfa_login:{usuario.id}", limit=10, window_seconds=300)
        if not window.allowed:
            db.commit()
            raise HTTPException(429, "Aguarde antes de tentar um novo código.")
        method = mfa.consume(factor, payload.code.get_secret_value())
        if not method:
            record_login_failure(db, client_ip=client_ip, normalized_email=normalized_email)
            db.commit()
            raise HTTPException(401, "Informe um código válido do autenticador ou de recuperação.")
    clear_login_failures(db, client_ip=client_ip, normalized_email=normalized_email)
    session_row = create_session_and_issue_cookies(db, response, usuario=usuario, request=request)
    if method == "recovery":
        factor.recovery_session = session_row.id
        mfa.log(db, usuario, "ADMIN_MFA_RECOVERY")
    db.commit()

    apply_postgres_rls_context(
        db,
        integrador.id,
        user_id=usuario.id,
        user_role=usuario.role,
        platform_role=usuario.platform_role,
    )
    record_audit_log(
        db,
        integrador_id=integrador.id,
        usuario_id=usuario.id,
        acao="LOGIN",
        entidade="usuario",
        entidade_id=usuario.id,
        ip=client_ip,
        detalhes={"role": usuario.role, "session_id": session_row.id},
    )

    return AuthSessionResponse(
        authenticated=True,
        user=_build_user_info(
            db,
            usuario,
            integrador,
            profile_complete=_is_tenant_profile_complete(db, integrador.id),
        ),
    )


router.include_router(login_router)


@router.post("/refresh", response_model=AuthSessionResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Rotaciona os tokens JWT usando o Refresh Token em cookie HttpOnly com detecção de reuso."""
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
        peek = decode_token_payload(refresh_token, expected_type="refresh")
    except HTTPException:
        db.commit()
        raise

    sub = str(peek.get("sub") or "")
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

    from app.services.session_service import rotate_refresh_session

    usuario, integrador, _ = rotate_refresh_session(
        db,
        response,
        raw_refresh_token=refresh_token,
        request=request,
        client_ip=client_ip,
    )
    apply_postgres_rls_context(
        db,
        integrador.id,
        user_id=usuario.id,
        user_role=usuario.role,
        platform_role=usuario.platform_role,
    )
    return AuthSessionResponse(
        authenticated=True,
        user=_build_user_info(
            db,
            usuario,
            integrador,
            profile_complete=_is_tenant_profile_complete(db, integrador.id),
        ),
    )


@router.post("/logout")
def logout_integrador(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Revoga a sessão no banco e remove os cookies HttpOnly, invalidando qualquer refresh copiado."""
    from app.core.auth import ACCESS_COOKIE_NAME
    from app.services.session_service import revoke_session_by_id

    for cookie_name, expected_type in (
        (REFRESH_COOKIE_NAME, "refresh"),
        (ACCESS_COOKIE_NAME, "access"),
    ):
        raw = request.cookies.get(cookie_name)
        if not raw:
            continue
        try:
            payload = decode_token_payload(raw, expected_type=expected_type)
            sid = str(payload.get("sid") or "")
            sub = str(payload.get("sub") or "")
            if sid:
                revoke_session_by_id(db, session_id=sid, usuario_id=sub or None, reason="logout")
                db.commit()
                break
        except HTTPException:
            continue

    clear_auth_cookies(response)
    return {"logged_out": True}


@router.post("/change-password", response_model=AuthSessionResponse)
def change_password(
    payload: "ChangePasswordRequest",
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> AuthSessionResponse:
    """Altera a senha do usuário autenticado, revoga TODAS as sessões anteriores e inicia uma sessão nova."""
    import time
    from app.services.session_service import create_session_and_issue_cookies, revoke_all_user_sessions

    # Os contadores são exclusivos do serviço e sobrevivem à rejeição da senha.
    with Session(db.get_bind()) as limiter, limiter.begin():
        decisions = [
            consume_fixed_window(limiter, scope=f"change_password:{key}", limit=limit,
                                 window_seconds=settings.auth_rate_limit_window_seconds)
            for key, limit in ((f"user:{ctx.usuario_id}", 5), (f"ip:{ctx.client_ip}", 30))
        ]
    for decision in decisions:
        if not decision.allowed:
            raise HTTPException(status_code=429, detail="Aguarde antes de tentar novamente.",
                                headers={"Retry-After": str(decision.retry_after)})

    usuario = db.execute(select(Usuario).where(Usuario.id == ctx.usuario_id)).scalar_one_or_none()
    if usuario is None or not verify_password_constant_time(payload.current_password, usuario.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Senha atual incorreta.")

    password_error = validate_password_policy(payload.new_password, email=usuario.email)
    if password_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=password_error)

    from app.services.second_factor import lock_user

    previous_hash = usuario.password_hash
    new_hash = hash_password(payload.new_password)
    # Revalidar sob a mesma trava da ativação de 2FA antes de emitir outra sessão.
    with Session(db.get_bind()) as service, service.begin():
        locked = lock_user(service, ctx.usuario_id, ctx.session_id)
        if locked.password_hash != previous_hash:
            raise HTTPException(401, "Sessão encerrada. Entre novamente.")
        locked.password_hash = new_hash
        locked.password_changed_at = max(locked.password_changed_at + 1, int(time.time()))
        revoke_all_user_sessions(service, usuario_id=locked.id, reason="password_change")
        create_session_and_issue_cookies(service, response, usuario=locked, request=request)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="PASSWORD_CHANGED",
        entidade="usuario",
        entidade_id=ctx.usuario_id,
        ip=ctx.client_ip,
    )
    integrador = db.execute(select(Integrador).where(Integrador.id == ctx.integrador_id)).scalar_one()
    return AuthSessionResponse(
        authenticated=True,
        user=_build_user_info(
            db,
            usuario,
            integrador,
            profile_complete=_is_tenant_profile_complete(db, integrador.id),
        ),
    )


@router.get("/sessions")
def get_active_sessions(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[dict]:
    """Lista todas as sessões ativas do usuário autenticado."""
    from app.services.session_service import list_active_sessions

    return list_active_sessions(db, usuario_id=ctx.usuario_id, current_session_id=ctx.session_id)


@router.delete("/sessions/{session_id}")
def revoke_single_session(
    session_id: str,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict[str, bool]:
    """Revoga uma sessão ativa específica pertencente ao usuário autenticado."""
    from app.services.session_service import revoke_session_by_id

    revoked = revoke_session_by_id(
        db,
        session_id=session_id,
        usuario_id=ctx.usuario_id,
        reason="user_revoked",
    )
    if not revoked:
        raise HTTPException(status_code=404, detail="Sessão não encontrada ou já encerrada.")
    db.commit()
    if session_id == ctx.session_id:
        clear_auth_cookies(response)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="SESSION_REVOKED",
        entidade="user_session",
        entidade_id=session_id,
        ip=ctx.client_ip,
    )
    return {"revoked": True}


@router.delete("/sessions")
def revoke_other_sessions(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict[str, int]:
    """Encerra todas as demais sessões ativas do usuário autenticado, mantendo apenas a atual."""
    from app.services.session_service import revoke_all_user_sessions

    count = revoke_all_user_sessions(
        db,
        usuario_id=ctx.usuario_id,
        reason="user_revoked_others",
        except_session_id=ctx.session_id,
    )
    db.commit()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="OTHER_SESSIONS_REVOKED",
        entidade="usuario",
        entidade_id=ctx.usuario_id,
        ip=ctx.client_ip,
        detalhes={"revoked_count": count},
    )
    return {"revoked_count": count}


@router.get("/me", response_model=AuthSessionResponse)
def get_current_session(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> AuthSessionResponse:
    """Retorna os dados do integrador e usuário atualmente autenticados."""
    return AuthSessionResponse(
        authenticated=True,
        user=AuthUserInfo(
            admin_mfa_pending=ctx.admin_mfa_pending,
            pending_legal=legal_acceptance.pending(db, ctx.usuario_id, ctx.integrador_id),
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
