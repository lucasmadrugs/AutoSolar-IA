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
from app.services.entitlement_service import (
    format_cnpj,
    hash_entitlement_cnpj,
    is_valid_cnpj,
)

DEFAULT_TEST_CNPJ = "12.345.678/0001-95"


def _grant_in_session(session: Session, integrador_id: str, cnpj: str, *, include_dxf: bool = True) -> str:
    company = session.get(Integrador, integrador_id)
    if company is None:
        raise ValueError(f"Integrador não encontrado para fixture de teste: {integrador_id}")
    profile = session.scalar(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    )
    company_digits = normalize_cpf_cnpj(company.cnpj)
    profile_digits = normalize_cpf_cnpj(profile.cnpj if profile else "")
    chosen = ""
    for candidate in (company_digits, profile_digits, normalize_cpf_cnpj(cnpj), normalize_cpf_cnpj(DEFAULT_TEST_CNPJ)):
        if is_valid_cnpj(candidate):
            chosen = candidate
            break
    if not chosen:
        raise ValueError(f"CNPJ de fixture inválido: {cnpj}")
    formatted = format_cnpj(chosen)
    if normalize_cpf_cnpj(company.cnpj) != chosen:
        company.cnpj = formatted
    if profile is not None and normalize_cpf_cnpj(profile.cnpj) != chosen:
        profile.cnpj = formatted
    cnpj_hash = hash_entitlement_cnpj(chosen)
    existing_win = session.scalar(
        select(EntitlementLedgerEvent.id).where(
            EntitlementLedgerEvent.cnpj_hash == cnpj_hash,
            EntitlementLedgerEvent.event_type == "grant_access_window",
            EntitlementLedgerEvent.integrador_id == integrador_id,
        )
    )
    if existing_win is None:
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
    if include_dxf:
        existing_dxf = session.scalar(
            select(EntitlementLedgerEvent.id).where(
                EntitlementLedgerEvent.cnpj_hash == cnpj_hash,
                EntitlementLedgerEvent.event_type == "grant_dxf_access",
                EntitlementLedgerEvent.integrador_id == integrador_id,
            )
        )
        if existing_dxf is None:
            session.add(
                EntitlementLedgerEvent(
                    cnpj_hash=cnpj_hash,
                    event_type="grant_dxf_access",
                    integrador_id=integrador_id,
                    expires_at=datetime(2099, 12, 31, 23, 59, tzinfo=timezone.utc),
                    reason="Concessão DXF sintética exclusiva de teste automatizado.",
                    metadata_json={"fixture": True},
                )
            )
    session.commit()
    return cnpj_hash


def grant_test_access_window(
    db_or_engine: Session | Engine,
    integrador_id: str,
    cnpj: str = DEFAULT_TEST_CNPJ,
    *,
    include_dxf: bool = True,
) -> str:
    """Insere grant_access_window (e opcionalmente grant_dxf_access) legítimo no livro."""
    if isinstance(db_or_engine, Engine):
        with Session(db_or_engine, autoflush=False) as session:
            return _grant_in_session(session, integrador_id, cnpj, include_dxf=include_dxf)
    return _grant_in_session(db_or_engine, integrador_id, cnpj, include_dxf=include_dxf)
