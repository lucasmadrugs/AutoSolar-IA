"""Admissão no beta e vínculo atômico do convite com a empresa criada."""

import hashlib
import re

from fastapi import HTTPException
from sqlalchemy import event, select, update
from sqlalchemy.orm import Session

from app.core.beta import BETA_QUOTA_KEY, beta, captcha_required
from app.core.config import settings
from app.core.database import is_beta_schema_ready, is_crm_schema_ready, is_entitlements_schema_ready
from app.core.password_policy import validate_password_policy
from app.core.security_crypto import email_lookup, hash_cpf_cnpj
from app.models.beta import BetaInvite, utcnow
from app.models.integrador import Integrador, Usuario
from app.services.rate_limit_service import consume_fixed_window, record_security_event, verify_captcha_token

INVALID = "Não foi possível concluir o cadastro. Confira o convite, o e-mail convidado e o CNPJ ou solicite outro convite."


def digest(code: str) -> str:
    return hashlib.sha256(code.strip().encode()).hexdigest()


def check_cnpj(value: str) -> str:
    raw = value.strip()
    digits = re.sub(r"[./-]", "", raw)
    if (
        not re.fullmatch(r"[0-9]{14}|[0-9]{2}\.[0-9]{3}\.[0-9]{3}/[0-9]{4}-[0-9]{2}", raw)
        or len(set(digits)) == 1
    ):
        raise HTTPException(400, "Informe um CNPJ válido, com os dois dígitos verificadores.")
    for size in (12, 13):
        total = sum(int(digits[i]) * ((size - i - 1) % 8 + 2) for i in range(size))
        remainder = total % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if int(digits[size]) != expected:
            raise HTTPException(400, "Informe um CNPJ válido, com os dois dígitos verificadores.")
    return digits


def limit_attempt(db: Session, scope: str, ip: str, email: str) -> None:
    for key, limit in (
        (f"{scope}:ip:{ip}", settings.auth_register_ip_limit),
        (f"{scope}:email:{email}", beta.auth_register_email_limit),
    ):
        result = consume_fixed_window(db, scope=key, limit=limit)
        if not result.allowed:
            kind = "REGISTER_RATE_LIMITED" if scope == "beta_register" else "BETA_RATE_LIMITED"
            record_security_event(
                db, event_type=kind, client_ip=ip, subject=email, details={"scope": scope}, commit=True
            )
            raise HTTPException(
                429,
                "Muitas tentativas. Aguarde para tentar novamente.",
                headers={"Retry-After": str(result.retry_after)},
            )
    # A tentativa persiste mesmo se o cadastro for recusado ou sua transação falhar.
    db.commit()


def pending(now):
    return (BetaInvite.used_at.is_(None), BetaInvite.revoked_at.is_(None), BetaInvite.expires_at > now)


def require_beta(db: Session, *, crm: bool = False) -> None:
    if not is_beta_schema_ready(db):
        raise HTTPException(503, "Convites do beta indisponíveis. Verifique a migração 013.")
    if crm and not is_crm_schema_ready(db):
        raise HTTPException(503, "CRM indisponível. Verifique a migração 011.")


def guard_registration(db: Session, payload, ip: str) -> None:
    if beta.beta_closed or payload.invite_code:
        require_beta(db)
        if not is_entitlements_schema_ready(db):
            raise HTTPException(503, "Concessões indisponíveis. Verifique a migração 012.")
    email = payload.email.strip().lower()
    limit_attempt(db, "beta_register", ip, email)
    protected = captcha_required()
    if protected and not (payload.captcha_token or "").strip():
        raise HTTPException(
            429,
            "Verificação anti-bot obrigatória para concluir o cadastro.",
            headers={"X-Auth-Challenge-Required": "1"},
        )
    invited = beta.beta_closed or bool(payload.invite_code)
    if not invited and settings.app_env in ("development", "test"):
        return

    if invited:
        if not payload.invite_code:
            raise HTTPException(400, INVALID)
        cnpj = check_cnpj(payload.cnpj)
        password_error = validate_password_policy(payload.password, email=email)
        if password_error:
            raise HTTPException(400, password_error)
        lookup = email_lookup(email)
        criteria = (
            BetaInvite.digest == digest(payload.invite_code),
            BetaInvite.email_hash == lookup,
            (BetaInvite.cnpj_hash.is_(None) | (BetaInvite.cnpj_hash == hash_cpf_cnpj(cnpj))),
        )
        invitation = db.scalar(
            select(BetaInvite.id).where(
                *criteria,
                *pending(utcnow()),
                ~select(Usuario.id).where(Usuario.email_hash == lookup).exists(),
            )
        )
        if not invitation:
            # O caminho aceito valida o token uma única vez na rota de cadastro.
            # Uma tentativa com token inválido não pode distinguir códigos existentes.
            if protected and not verify_captcha_token(payload.captcha_token, ip):
                raise HTTPException(
                    429,
                    "Verificação anti-bot obrigatória para concluir o cadastro.",
                    headers={"X-Auth-Challenge-Required": "1"},
                )
            raise HTTPException(400, INVALID)
        payload.cnpj = cnpj

    # Escuta apenas a sessão deste cadastro. O primeiro flush cria a empresa antes
    # da troca para o papel do tenant. Qualquer rollback também desfaz o consumo.
    def set_quota(session, flush_context, instances):
        for company in session.new:
            if isinstance(company, Integrador):
                company.plano = BETA_QUOTA_KEY

    def consume(session, flush_context):
        for company in session.new:
            if not isinstance(company, Integrador):
                continue
            now = utcnow()
            used = session.execute(
                update(BetaInvite)
                .where(BetaInvite.id == invitation, *criteria, *pending(now))
                .values(used_at=now, company_id=company.id)
            )
            if used.rowcount != 1:
                raise HTTPException(400, INVALID)

    event.listen(db, "before_flush", set_quota)
    if invited:
        event.listen(db, "after_flush", consume)
