from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _build_engine():
    url = settings.database_url
    if url.startswith("sqlite"):
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    # Configuração pronta para PostgreSQL / produção
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        future=True,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    """Base declarativa SQLAlchemy 2.0 compatível com SQLite e PostgreSQL."""


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Cria as tabelas iniciais e garante colunas incrementais quando não gerenciadas via Alembic."""
    from app.models import attachment, equipment_document, project, technical_profile  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Migração leve idempotente para colunas incrementais em bancos já inicializados
    inspector = inspect(engine)
    if "projects" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("projects")}
        with engine.begin() as conn:
            if "proposal_config" not in existing_cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN proposal_config JSON DEFAULT '{}' NOT NULL"))
            if "art_config" not in existing_cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN art_config JSON DEFAULT '{}' NOT NULL"))
            if "homologation_config" not in existing_cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN homologation_config JSON DEFAULT '{}' NOT NULL"))
