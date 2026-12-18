from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def normalize_database_url(url: str) -> str:
    """Normaliza URIs padrão do Supabase/Postgres (`postgres://` ou `postgresql://`) para SQLAlchemy + psycopg3."""
    clean = (url or "").strip()
    if clean.startswith("postgres://"):
        return "postgresql+psycopg://" + clean.removeprefix("postgres://")
    if clean.startswith("postgresql://") and "+psycopg" not in clean.split("://", 1)[0]:
        return "postgresql+psycopg://" + clean.removeprefix("postgresql://")
    return clean


def _build_engine():
    url = normalize_database_url(settings.database_url)
    if url.startswith("sqlite"):
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    # Configuração pronta para PostgreSQL (Supabase Free/Pro, Neon Free ou AWS RDS)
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


def apply_postgres_rls_context(db: Session, integrador_id: str, user_role: str = "") -> None:
    """
    Aplica o contexto de sessão do PostgreSQL para políticas Row-Level Security (RLS).
    Em SQLite (desenvolvimento gratuito local), o isolamento é garantido pelas consultas filtradas no ORM.
    """
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        db.execute(
            text("SELECT set_config('app.current_integrador_id', :tid, true)"),
            {"tid": integrador_id},
        )
        if user_role:
            db.execute(
                text("SELECT set_config('app.current_user_role', :role, true)"),
                {"role": user_role},
            )


def init_db() -> None:
    """Cria todas as tabelas e realiza migrações leves idempotentes em bancos já existentes."""
    from app.models import (  # noqa: F401
        attachment,
        audit_log,
        cliente,
        equipment_document,
        integrador,
        normas,
        project,
        projeto_acompanhamento,
        proposta,
        technical_profile,
    )

    # No PostgreSQL, a migration cria o CRM e ativa o RLS na mesma transação.
    tables_to_create = None
    if engine.dialect.name == "postgresql":
        tables_to_create = [
            table for table in Base.metadata.sorted_tables if table.name != "projeto_acompanhamento"
        ]
    Base.metadata.create_all(bind=engine, tables=tables_to_create)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    bool_false = "FALSE" if engine.dialect.name == "postgresql" else "0"

    with engine.begin() as conn:
        if "projects" in tables:
            cols = {col["name"] for col in inspector.get_columns("projects")}
            if "proposal_config" not in cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN proposal_config JSON DEFAULT '{}' NOT NULL"))
            if "art_config" not in cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN art_config JSON DEFAULT '{}' NOT NULL"))
            if "homologation_config" not in cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN homologation_config JSON DEFAULT '{}' NOT NULL"))
            if "integrador_id" not in cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN integrador_id VARCHAR(36)"))
            if "cliente_id" not in cols:
                conn.execute(text("ALTER TABLE projects ADD COLUMN cliente_id VARCHAR(36)"))
            if "anonimizado_lgpd" not in cols:
                conn.execute(text(f"ALTER TABLE projects ADD COLUMN anonimizado_lgpd BOOLEAN DEFAULT {bool_false} NOT NULL"))

        if "technical_profiles" in tables:
            cols = {col["name"] for col in inspector.get_columns("technical_profiles")}
            if "integrador_id" not in cols:
                conn.execute(text("ALTER TABLE technical_profiles ADD COLUMN integrador_id VARCHAR(36)"))
            if "proposal_branding" not in cols:
                conn.execute(
                    text("ALTER TABLE technical_profiles ADD COLUMN proposal_branding JSON DEFAULT '{}' NOT NULL")
                )

        if "project_attachments" in tables:
            cols = {col["name"] for col in inspector.get_columns("project_attachments")}
            if "integrador_id" not in cols:
                conn.execute(text("ALTER TABLE project_attachments ADD COLUMN integrador_id VARCHAR(36)"))
            if "storage_provider" not in cols:
                conn.execute(text("ALTER TABLE project_attachments ADD COLUMN storage_provider VARCHAR(32) DEFAULT 'local_private' NOT NULL"))
            if "storage_key" not in cols:
                conn.execute(text("ALTER TABLE project_attachments ADD COLUMN storage_key VARCHAR(500) DEFAULT '' NOT NULL"))

        if "equipment_documents" in tables:
            cols = {col["name"] for col in inspector.get_columns("equipment_documents")}
            if "integrador_id" not in cols:
                conn.execute(text("ALTER TABLE equipment_documents ADD COLUMN integrador_id VARCHAR(36)"))
            if "specs_json" not in cols:
                conn.execute(text("ALTER TABLE equipment_documents ADD COLUMN specs_json JSON DEFAULT '{}' NOT NULL"))
            if "suppliers_json" not in cols:
                conn.execute(text("ALTER TABLE equipment_documents ADD COLUMN suppliers_json JSON DEFAULT '[]' NOT NULL"))
            if "is_popular" not in cols:
                conn.execute(text(f"ALTER TABLE equipment_documents ADD COLUMN is_popular BOOLEAN DEFAULT {bool_false} NOT NULL"))
            if "popularity_rank" not in cols:
                conn.execute(text("ALTER TABLE equipment_documents ADD COLUMN popularity_rank INTEGER DEFAULT 999 NOT NULL"))
            if "datasheet_source_type" not in cols:
                conn.execute(
                    text("ALTER TABLE equipment_documents ADD COLUMN datasheet_source_type VARCHAR(32) DEFAULT 'reference' NOT NULL")
                )
            if "official_source_url" not in cols:
                conn.execute(text("ALTER TABLE equipment_documents ADD COLUMN official_source_url VARCHAR(500)"))
