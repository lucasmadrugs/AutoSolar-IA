"""Convites internos e captação consentida na ficha de prospecção existente."""

from datetime import timedelta, timezone
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import Field, StrictBool
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, extract_client_ip, require_platform_admin
from app.core.beta import beta, captcha_required
from app.core.config import settings
from app.core.database import get_db
from app.core.security_crypto import email_lookup, hash_cpf_cnpj
from app.models.admin_crm import CrmCard
from app.models.beta import BetaInterest, BetaInvite, utcnow
from app.models.integrador import Usuario
from app.schemas.admin_crm import CardFields, Short, Strict
from app.services import admin_crm, email_outbox, rate_limit_service
from app.services.audit_service import record_audit_log
from app.services.admin_service import enforce_admin_rate_limit
from app.services.beta_access import check_cnpj, digest, limit_attempt, pending, require_beta


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def sanitized(request):
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422, "Confira os campos informados.") from None

        return sanitized


public = APIRouter(route_class=PrivateRoute)
admin = APIRouter(prefix="/invites", route_class=PrivateRoute)
PURPOSE = "Contato sobre participação no beta fechado do AutoSolar IA"
EMAIL = r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$"


class Invitation(Strict):
    email: str = Field(min_length=5, max_length=200, pattern=EMAIL)
    cnpj: str = Field("", max_length=24)
    days: int = Field(default_factory=lambda: beta.beta_invite_days, ge=1, le=365, strict=True)
    card_id: UUID | None = None


class Interest(Strict):
    name: Short
    contact: str = Field(min_length=2, max_length=140)
    city: str = Field(min_length=2, max_length=120)
    uf: str = Field(
        pattern=r"^(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)$"
    )
    utilities: list[Short] = Field(min_length=1, max_length=60)
    email: str = Field(min_length=5, max_length=200, pattern=EMAIL)
    consent: StrictBool
    captcha_token: str | None = Field(None, max_length=4096)


@public.get("/beta")
def public_settings():
    protected = captcha_required()
    return {
        "closed": beta.beta_closed,
        "provider": settings.auth_captcha_provider if protected else "none",
        "siteKey": beta.auth_captcha_site_key.strip() if protected else "",
    }


@public.post("/waitlist", status_code=202)
def waitlist(payload: Interest, request: Request, db: Session = Depends(get_db)):
    require_beta(db, crm=True)
    ip = extract_client_ip(request)
    email = payload.email.lower()
    limit_attempt(db, "beta_waitlist", ip, email)
    if not payload.consent:
        raise HTTPException(422, "É necessário autorizar o contato sobre o beta.")
    if captcha_required() and not rate_limit_service.verify_captcha_token(payload.captcha_token, ip):
        raise HTTPException(429, "Conclua a verificação anti-bot para enviar o pedido.")
    key = email_lookup(email)
    if not db.get(BetaInterest, key):
        owner = db.scalar(
            select(Usuario.id)
            .where(Usuario.ativo.is_(True), Usuario.platform_role == "platform_admin")
            .order_by(Usuario.created_at, Usuario.id)
            .limit(1)
        )
        if not owner:
            raise HTTPException(503, "Lista de espera temporariamente indisponível.")
        fields = CardFields(
            name=payload.name,
            city=payload.city,
            uf=payload.uf,
            contact=payload.contact,
            utilities=payload.utilities,
            email=email,
            owner_id=owner,
            source="landing",
        )
        card = CrmCard(stage="prospectada", archived=False)
        admin_crm.set_fields(db, card, fields)
        db.add(card)
        db.flush()
        db.add(BetaInterest(email_hash=key, card_id=card.id, purpose=PURPOSE))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.get(BetaInterest, key):
                raise
    return {"accepted": True}


def admin_session(
    ctx: CurrentIntegradorContext = Depends(require_platform_admin), db: Session = Depends(get_db)
):
    enforce_admin_rate_limit(db, ctx=ctx, is_search=False)
    with Session(db.get_bind(), autoflush=False) as service:
        require_beta(service, crm=True)
        yield service


@admin.post("", status_code=201)
def issue(
    payload: Invitation,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(admin_session),
):
    email = payload.email.lower()
    limit_attempt(db, "beta_invite", ctx.client_ip, email)
    bound = hash_cpf_cnpj(check_cnpj(payload.cnpj)) if payload.cnpj else None
    if payload.card_id:
        card = admin_crm.load_card(db, payload.card_id, lock=True)
        if card.archived or card.company_id:
            raise HTTPException(409, "Escolha uma ficha ativa ainda sem empresa vinculada.")
        if card.data.get("email") and card.data["email"].lower() != email:
            raise HTTPException(409, "Confira o e-mail da ficha antes de gerar o convite.")
    code = secrets.token_urlsafe(32)
    invite = BetaInvite(
        digest=digest(code),
        created_by=ctx.usuario_id,
        email=email,
        email_hash=email_lookup(email),
        cnpj_hash=bound,
        card_id=str(payload.card_id) if payload.card_id else None,
        expires_at=utcnow() + timedelta(days=payload.days),
    )
    db.add(invite)
    db.flush()
    record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                     acao="ADMIN_INVITE_CREATED", entidade="beta_invite", entidade_id=invite.id, commit=False)
    result = {"id": invite.id, "code": code, "expires_at": invite.expires_at}
    result["email_status"] = email_outbox.invitation(db, invite, code)
    db.commit()
    return result


def as_utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


@admin.get("")
def invitations(page: int = Query(1, ge=1), db: Session = Depends(admin_session)):
    rows = db.execute(
        select(BetaInvite, Usuario.nome, CrmCard.name, BetaInterest.consented_at)
        .join(Usuario, Usuario.id == BetaInvite.created_by)
        .outerjoin(CrmCard, CrmCard.id == BetaInvite.card_id)
        .outerjoin(BetaInterest, BetaInterest.card_id == CrmCard.id)
        .order_by(BetaInvite.created_at.desc(), BetaInvite.id)
        .offset((page - 1) * 25)
        .limit(26)
    ).all()
    now = utcnow()
    items = []
    for invite, creator, prospect, consent in rows[:25]:
        state = (
            "usado"
            if invite.used_at
            else "revogado"
            if invite.revoked_at
            else "expirado"
            if as_utc(invite.expires_at) <= now
            else "pendente"
        )
        items.append(
            dict(
                id=invite.id,
                email=invite.email,
                status=state,
                creator=creator,
                created_at=as_utc(invite.created_at),
                expires_at=as_utc(invite.expires_at),
                used_at=as_utc(invite.used_at),
                company_id=invite.company_id,
                prospect=prospect,
                card_id=invite.card_id,
                consented_at=as_utc(consent),
                bound=bool(invite.cnpj_hash),
            )
        )
    return {"items": items, "more": len(rows) > 25, "default_days": beta.beta_invite_days}


@admin.post("/{invite_id}/revoke")
def revoke(
    invite_id: UUID,
    ctx: CurrentIntegradorContext = Depends(require_platform_admin),
    db: Session = Depends(admin_session),
):
    now = utcnow()
    changed = db.execute(
        update(BetaInvite)
        .where(BetaInvite.id == str(invite_id), *pending(now))
        .values(revoked_at=now, revoked_by=ctx.usuario_id)
    )
    if not changed.rowcount:
        raise HTTPException(409, "Este convite não está mais pendente.")
    record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                     acao="ADMIN_INVITE_REVOKED", entidade="beta_invite", entidade_id=str(invite_id), commit=False)
    db.commit()
    return {"status": "revogado"}
