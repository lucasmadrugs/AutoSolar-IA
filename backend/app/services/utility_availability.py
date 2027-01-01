"""Pausas globais persistentes. A ausência de uma pausa preserva a disponibilidade anterior."""
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.normas import UtilityPause
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES, resolve_utility_key


def paused_keys(db: Session) -> set[str]:
    return set(db.scalars(select(UtilityPause.utility_key)))


def require_available(db: Session, utility: str | None) -> None:
    key = resolve_utility_key(utility)
    if key and db.scalar(select(UtilityPause.utility_key).where(UtilityPause.utility_key == key)):
        raise HTTPException(423, f"{key} está temporariamente indisponível. Tente novamente mais tarde.",
                            headers={"Cache-Control": "no-store"})


def change_availability(db: Session, key: str, enabled: bool) -> bool:
    if key not in CONCESSIONARIAS_CAD_RULES:
        raise HTTPException(404, "Concessionária não encontrada.")
    if enabled:
        statement = delete(UtilityPause).where(UtilityPause.utility_key == key)
    else:
        insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
        statement = insert(UtilityPause).values(utility_key=key).on_conflict_do_nothing()
    # O psycopg pode omitir rowcount no INSERT. RETURNING distingue a mudança do no-op.
    return db.scalar(statement.returning(UtilityPause.utility_key)) is not None
