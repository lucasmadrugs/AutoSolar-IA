from __future__ import annotations

from collections.abc import Generator

from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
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
            hide_parameters=True,
            future=True,
        )
    # Configuração pronta para PostgreSQL (Supabase Free/Pro, Neon Free ou AWS RDS)
    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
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


def _set_tenant(connection, tenant: str, role: str, platform_role: str = "", user_id: str = "") -> None:
    connection.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
    connection.execute(text(
        "SELECT set_config('app.current_integrador_id', :tenant, true), "
        "set_config('app.current_user_role', :role, true), "
        "set_config('app.current_user_id', :user_id, true), "
        "set_config('app.current_platform_role', :platform_role, true)"
    ), {"tenant": tenant, "role": role, "user_id": user_id, "platform_role": platform_role or ""})


def _restore_tenant(db, transaction, connection) -> None:
    if not transaction.nested:
        _set_tenant(connection, *db.info["autosolar_scope"])


def apply_postgres_rls_context(
    db: Session,
    integrador_id: str,
    user_role: str = "",
    platform_role: str | None = None,
    user_id: str = "",
) -> None:
    """Reaplica o contexto após commit/rollback sem deixar estado no pool."""
    if db.get_bind().dialect.name != "postgresql":
        return
    if not integrador_id:
        raise ValueError("Integrador obrigatório")
    scope = (integrador_id, user_role, platform_role or "", user_id)
    if "autosolar_scope" not in db.info:
        db.info["autosolar_scope"] = scope
        event.listen(db, "after_begin", _restore_tenant)
        if db.in_transaction():
            _set_tenant(db.connection(), *scope)
    elif db.info["autosolar_scope"] != scope:
        raise ValueError("Contexto de integradora não pode mudar na mesma sessão")


def init_db() -> None:
    """Cria todas as tabelas e realiza migrações leves idempotentes em bancos já existentes."""
    from app.models import (  # noqa: F401
        attachment,
        audit_log,
        bom,
        cliente,
        entitlement,
        equipment_document,
        integrador,
        normas,
        project,
        project_mutation,
        projeto_acompanhamento,
        proposta,
        technical_profile,
    )

    from app.core.encryption_migration import migrate_sensitive_data
    from app.core.security_crypto import get_fernet

    get_fernet()  # Valide a configuração antes de modificar o esquema.

    with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            # SQLite não inicia uma transação para DDL por padrão.
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        if conn.dialect.name == "postgresql":
            conn.exec_driver_sql("SELECT pg_advisory_xact_lock(70420183)")
        Base.metadata.create_all(bind=conn)
        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        bool_false = "FALSE" if conn.dialect.name == "postgresql" else "0"
        if "integradores" in tables:
            columns = {c["name"] for c in inspector.get_columns("integradores")}
            for name, definition in (
                ("suspension_scope", "VARCHAR(24)"),
                ("suspended_at", "DATETIME"),
                ("suspension_reason_public", "TEXT"),
            ):
                if name not in columns:
                    conn.execute(text(f"ALTER TABLE integradores ADD COLUMN {name} {definition}"))
        if "usuarios" in tables:
            columns = {c["name"] for c in inspector.get_columns("usuarios")}
            for name, definition in (
                ("reset_digest", "VARCHAR(64)"),
                ("reset_expiry", "INTEGER"),
                ("password_changed_at", "INTEGER NOT NULL DEFAULT 0"),
                ("platform_role", "VARCHAR(32)"),
                ("suspension_scope", "VARCHAR(24)"),
                ("suspended_at", "DATETIME"),
                ("suspension_reason_public", "TEXT"),
            ):
                if name not in columns:
                    conn.execute(text(f"ALTER TABLE usuarios ADD COLUMN {name} {definition}"))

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
            for col_name, col_def in (
                ("uc_number", "TEXT DEFAULT '' NOT NULL"),
                ("consumer_class", "VARCHAR(80) DEFAULT '' NOT NULL"),
                ("subgroup", "VARCHAR(60) DEFAULT '' NOT NULL"),
                ("grid_voltage", "VARCHAR(30) DEFAULT '' NOT NULL"),
                ("canonical_data", "JSON DEFAULT '{}' NOT NULL"),
                ("engineering_result", "JSON DEFAULT '{}' NOT NULL"),
                ("versao", "INTEGER DEFAULT 1 NOT NULL"),
                ("updated_by", "VARCHAR(36)"),
                ("last_saved_section", "VARCHAR(48)"),
                ("last_saved_fields", "JSON DEFAULT '[]' NOT NULL"),
                ("draft_etapa", "VARCHAR(48)"),
                ("draft_subetapa", "VARCHAR(80)"),
            ):
                if col_name not in cols:
                    conn.execute(text(f"ALTER TABLE projects ADD COLUMN {col_name} {col_def}"))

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

        if conn.dialect.name == "sqlite" and "bom_catalogo_itens" in tables:
            cols = {col["name"] for col in inspector.get_columns("bom_catalogo_itens")}
            for name, definition in (
                ("ativo", "BOOLEAN DEFAULT 1 NOT NULL"), ("favorito", "BOOLEAN DEFAULT 0 NOT NULL"),
                ("observacao", "VARCHAR(400)"), ("fornecedor", "VARCHAR(120)"),
            ):
                if name not in cols:
                    conn.exec_driver_sql(f"ALTER TABLE bom_catalogo_itens ADD COLUMN {name} {definition}")
        if conn.dialect.name == "sqlite":
            for tbl in (
                "entitlement_ledger_events",
                "project_identity_snapshots",
                "extraction_ledger_events",
                "entitlement_consumption_signals",
            ):
                conn.exec_driver_sql(
                    f"CREATE TRIGGER IF NOT EXISTS trg_{tbl}_no_update "
                    f"BEFORE UPDATE ON {tbl} BEGIN "
                    f"SELECT RAISE(ABORT, 'Tabela append-only: UPDATE proibido em {tbl}'); END"
                )
                conn.exec_driver_sql(
                    f"CREATE TRIGGER IF NOT EXISTS trg_{tbl}_no_delete "
                    f"BEFORE DELETE ON {tbl} BEGIN "
                    f"SELECT RAISE(ABORT, 'Tabela append-only: DELETE proibido em {tbl}'); END"
                )
        migrate_sensitive_data(conn, Base.metadata)
        if conn.dialect.name == "postgresql":
            policy = Path(__file__).resolve().parents[2] / "migrations/sql/rls_autosolar.sql"
            conn.execute(text(policy.read_text(encoding="utf-8")))
            conn.execute(text((policy.parents[1] / "add_projeto_bom_detalhado.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "009_catalogo_empresa.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "010_project_autosave_concurrency.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "011_admin_crm.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "012_entitlement_ledger_and_access.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parents[1] / "add_projeto_diagrama_overrides.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "008_canonical_energisa_source.sql").read_text(encoding="utf-8")))


def verify_postgres_runtime(connection) -> None:
    """Pré-voo sem DDL. O papel de serviço precisa poder assumir autosolar_tenant."""
    from app.core.security_crypto import get_fernet

    get_fernet()
    connection.exec_driver_sql("SELECT platform_role, suspension_scope, suspended_at, suspension_reason_public FROM usuarios LIMIT 0")
    connection.exec_driver_sql("SELECT id FROM user_sessions LIMIT 0")
    connection.exec_driver_sql("SELECT bucket FROM auth_rate_limits LIMIT 0")
    connection.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
    connection.exec_driver_sql("SELECT suspension_scope, suspended_at, suspension_reason_public FROM integradores LIMIT 0")
    connection.exec_driver_sql("SELECT ativo, favorito, observacao, fornecedor FROM bom_catalogo_itens LIMIT 0")
    connection.exec_driver_sql("SELECT id FROM tenant_usage_events LIMIT 0")
    connection.exec_driver_sql("SELECT lock_key FROM operation_locks LIMIT 0")
    connection.exec_driver_sql(
        "SELECT uc_number, consumer_class, subgroup, grid_voltage, canonical_data, engineering_result, "
        "versao, updated_by, last_saved_section, last_saved_fields, draft_etapa, draft_subetapa FROM projects LIMIT 0"
    )
    connection.exec_driver_sql(
        "SELECT id, mutation_id, resulting_version, changed_fields FROM project_mutation_receipts LIMIT 0"
    )
    ready = connection.scalar(text("""
        SELECT bool_and(relrowsecurity) AND count(*)=13 FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('user_sessions', 'used_refresh_tokens', 'auth_rate_limits', 'auth_security_events',
                          'operation_locks', 'tenant_usage_events', 'equipment_documents',
                          'normas_concessionaria_documentos', 'project_mutation_receipts',
                          'entitlement_ledger_events', 'project_identity_snapshots',
                          'extraction_ledger_events', 'entitlement_consumption_signals')
    """))
    if not ready:
        raise RuntimeError("Esquema incompleto ou RLS desativada. Revise as migrações (incluindo 012) antes do deploy.")
    ready = connection.scalar(text("""
        SELECT count(*) = 2 FROM pg_policies
        WHERE schemaname = 'public' AND permissive = 'RESTRICTIVE'
          AND ((tablename = 'user_sessions' AND policyname = 'autosolar_scope'
                AND qual LIKE '%app.current_user_id%')
            OR (tablename = 'normas_concessionaria_documentos' AND policyname = 'autosolar_delete'
                AND qual LIKE '%platform_admin%' AND qual NOT LIKE '%platform_editor%'))
    """))
    if not ready:
        raise RuntimeError("Políticas RLS desatualizadas. Aplique 004–012 e rls_autosolar.sql antes do deploy.")
