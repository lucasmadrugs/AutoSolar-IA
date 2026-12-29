"""Helper exclusivo de testes: concede janela legítima no livro de concessões para fixtures existentes."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.security_crypto import normalize_cpf_cnpj
from app.models.entitlement import EntitlementLedgerEvent
from app.models.integrador import Integrador
from app.models.technical_profile import TechnicalProfile
from app.services.entitlement_service import hash_entitlement_cnpj

DEFAULT_TEST_CNPJ = "12.345.678/0001-90"


def _grant_in_session(session: Session, integrador_id: str, cnpj: str) -> str:
    company = session.get(Integrador, integrador_id)
    if company is None:
        raise ValueError(f"Integrador não encontrado para fixture de teste: {integrador_id}")
    profile = session.scalar(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    )
    company_digits = normalize_cpf_cnpj(company.cnpj)
    profile_digits = normalize_cpf_cnpj(profile.cnpj if profile else "")
    chosen = company_digits or profile_digits or normalize_cpf_cnpj(cnpj)
    if len(chosen) != 14 or len(set(chosen)) == 1:
        chosen = normalize_cpf_cnpj(cnpj)
    formatted = f"{chosen[:2]}.{chosen[2:5]}.{chosen[5:8]}/{chosen[8:12]}-{chosen[12:]}"
    if normalize_cpf_cnpj(company.cnpj) != chosen:
        company.cnpj = formatted
    if profile is not None and normalize_cpf_cnpj(profile.cnpj) != chosen:
        profile.cnpj = formatted
    cnpj_hash = hash_entitlement_cnpj(chosen)
    existing = session.scalar(
        select(EntitlementLedgerEvent.id).where(
            EntitlementLedgerEvent.cnpj_hash == cnpj_hash,
            EntitlementLedgerEvent.event_type == "grant_access_window",
            EntitlementLedgerEvent.integrador_id == integrador_id,
        )
    )
    if existing is None:
        session.add(
            EntitlementLedgerEvent(
                cnpj_hash=cnpj_hash,
                event_type="grant_access_window",
                integrador_id=integrador_id,
                expires_at=datetime(2099, 12, 31, 23, 59, tzinfo=timezone.utc),
                reason="Janela sintética exclusiva de teste automatizado.",
                metadata_json={"fixture": True},
            )
        )
    session.commit()
    return cnpj_hash


def grant_test_access_window(
    db_or_engine: Session | Engine,
    integrador_id: str,
    cnpj: str = DEFAULT_TEST_CNPJ,
) -> str:
    """Insere grant_access_window legítimo no livro (sem bypass no código de produção)."""
    if isinstance(db_or_engine, Engine):
        with Session(db_or_engine, autoflush=False) as session:
            return _grant_in_session(session, integrador_id, cnpj)
    return _grant_in_session(db_or_engine, integrador_id, cnpj)
