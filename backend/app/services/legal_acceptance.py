"""Recibos da migration manual 014. Fora de Base.metadata, inclusive em SQLite."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.auth import extract_client_ip
from app.services.rate_limit_service import hash_security_identifier
from app.services.session_service import _summarize_user_agent

# SHA-256 UTF-8 do título e dos pares subtítulo/parágrafo unidos por duas quebras LF.
# A suíte confronta estes valores com o conteúdo público de frontend/src/legal.
CURRENT = {
    "terms": ("2026-12-30.1", "59c690ed3564c2b9f707e959c3c00411d712b8baef1f992d17cc59b47f58701b"),
    "privacy": ("2026-12-30.1", "1c4bf68d7b79ba0b8f5d31bf2f9628a37ead851b9778546186f17e02d8870daa"),
    "beta": ("2026-12-30.1", "298d2195b7e8fc51d96055dc2b7b1a39e5945a619053efa18a903cf07b2ab5cb"),
}
STALE = "Confira as versões vigentes. Atualize a página e confirme cada documento pendente."
UNAVAILABLE = "Registro de aceite indisponível. Tente novamente mais tarde."


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document: Literal["terms", "privacy", "beta"]
    version: str = Field(min_length=1, max_length=32)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    accepted: StrictBool


class Renewal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario_id: str = Field(min_length=1, max_length=36)
    acceptances: list[Confirmation] = Field(min_length=1, max_length=3)


def validate(items: list[Confirmation], required: list[str]) -> None:
    names = {item.document for item in items}
    if len(names) != len(items) or not names.issuperset(required) or any(
        not item.accepted or CURRENT.get(item.document) != (item.version, item.sha256) for item in items
    ):
        raise HTTPException(409, STALE)


def pending(db: Session, user: str, company: str) -> list[str] | None:
    if not inspect(db.connection()).has_table("legal_acceptances"):
        return None
    rows = db.execute(text("""
        SELECT document, version, sha256 FROM legal_acceptances
        WHERE usuario_id=:user AND integrador_id=:company
    """), {"user": user, "company": company})
    recorded = {(r.document, r.version, r.sha256) for r in rows}
    return [name for name, (version, digest) in CURRENT.items() if (name, version, digest) not in recorded]


def record(db: Session, request: Request, user: str, company: str, items: list[Confirmation]) -> None:
    missing = pending(db, user, company)
    if missing is None:
        raise HTTPException(503, UNAVAILABLE)
    validate(items, missing)
    if not missing:
        return
    evidence = {
        "user": user, "company": company, "now": datetime.now(timezone.utc).isoformat(),
        "ip": hash_security_identifier("ip", extract_client_ip(request)),
        "agent": _summarize_user_agent(request),
    }
    for name in missing:
        version, digest = CURRENT[name]
        db.execute(text("""
            INSERT INTO legal_acceptances
                (usuario_id, integrador_id, document, version, sha256, accepted_at, ip_hash, user_agent_summary)
            VALUES (:user, :company, :name, :version, :digest, :now, :ip, :agent)
            ON CONFLICT (usuario_id, document, version) DO NOTHING
        """), {**evidence, "name": name, "version": version, "digest": digest})
    # Reenvio concorrente é idempotente. Um hash diferente sob a mesma versão nunca é sucesso.
    if pending(db, user, company) != []:
        raise HTTPException(409, STALE)
