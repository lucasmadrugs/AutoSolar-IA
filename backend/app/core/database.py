from __future__ import annotations

import logging
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings
from app.core.ddl_guard import ddl_guard

logger = logging.getLogger(__name__)

# Tabelas das migrations 011 a 013 e 016: aplicação exclusivamente manual em PostgreSQL após backup fresco.
MANUAL_MIGRATION_TABLES: frozenset[str] = frozenset(
    {
        "user_mfa",
        "admin_crm_cards",
        "admin_crm_events",
        "beta_invites",
        "beta_interest",
        "entitlement_ledger_events",
        "project_identity_snapshots",
        "extraction_ledger_events",
        "entitlement_consumption_signals",
    }
)

ENTITLEMENT_TABLES: tuple[str, ...] = (
    "entitlement_ledger_events",
    "project_identity_snapshots",
    "extraction_ledger_events",
    "entitlement_consumption_signals",
)
BETA_TABLES = ("beta_invites", "beta_interest")
CRM_TABLES: tuple[str, ...] = ("admin_crm_cards", "admin_crm_events")


@dataclass(frozen=True)
class RuntimeSchemaStatus:
    crm_ready: bool = True
    entitlements_ready: bool = True
    crm_reason: str | None = None
    entitlements_reason: str | None = None
    beta_ready: bool = True
    mfa_ready: bool = True


_runtime_schema_status: RuntimeSchemaStatus | None = None


def get_runtime_schema_status() -> RuntimeSchemaStatus:
    return _runtime_schema_status or RuntimeSchemaStatus()


def set_runtime_schema_status(status: RuntimeSchemaStatus | None) -> None:
    global _runtime_schema_status
    _runtime_schema_status = status


def _probe_crm_postgres(connection) -> tuple[bool, str | None]:
    tbls = list(CRM_TABLES)
    rls_ok = connection.scalar(
        text(
            "SELECT count(*) = 2 AND COALESCE(bool_and(relrowsecurity), false) FROM pg_class "
            "WHERE relnamespace = 'public'::regnamespace AND relname = ANY(:tbls)"
        ),
        {"tbls": tbls},
    )
    if not rls_ok:
        return False, "Tabelas da migration 011 (CRM) ausentes ou sem RLS."
    policies_ok = connection.scalar(
        text(
            "SELECT count(*) = 3 FROM pg_policies "
            "WHERE schemaname = 'public' AND permissive = 'RESTRICTIVE' "
            "AND ((tablename = ANY(:tbls) AND policyname = 'crm_isolation') "
            "  OR (tablename = 'audit_logs' AND policyname = 'crm_audit_isolation'))"
        ),
        {"tbls": tbls},
    )
    if not policies_ok:
        return False, "Políticas restritivas da migration 011 (CRM) ausentes."
    return True, None


def _probe_entitlements_postgres(connection) -> tuple[bool, str | None]:
    tbls = list(ENTITLEMENT_TABLES)
    cols_ok = connection.scalar(
        text(
            "SELECT count(*) = 6 FROM information_schema.columns "
            "WHERE table_schema = 'public' "
            "AND table_name IN ('integradores', 'usuarios') "
            "AND column_name IN ('suspension_scope', 'suspended_at', 'suspension_reason_public')"
        )
    )
    if not cols_ok:
        return False, "Colunas de suspensão da migration 012 ausentes em integradores/usuarios."
    rls_ok = connection.scalar(
        text(
            "SELECT count(*) = 4 AND COALESCE(bool_and(relrowsecurity), false) FROM pg_class "
            "WHERE relnamespace = 'public'::regnamespace AND relname = ANY(:tbls)"
        ),
        {"tbls": tbls},
    )
    if not rls_ok:
        return False, "Tabelas da migration 012 (concessões) ausentes ou sem RLS."
    triggers_ok = connection.scalar(
        text(
            "SELECT count(*) = 8 FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE c.relnamespace = 'public'::regnamespace "
            "AND c.relname = ANY(:tbls) "
            "AND NOT t.tgisinternal AND t.tgenabled IN ('O', 'A') "
            "AND (t.tgname = 'trg_' || c.relname || '_append_only' "
            "  OR t.tgname = 'trg_' || c.relname || '_no_truncate')"
        ),
        {"tbls": tbls},
    )
    if not triggers_ok:
        return False, "Triggers append-only/no-truncate da migration 012 ausentes."
    policies_ok = connection.scalar(
        text(
            "SELECT count(*) = 5 FROM pg_policies "
            "WHERE schemaname = 'public' AND permissive = 'RESTRICTIVE' "
            "AND ((tablename = ANY(:tbls) AND policyname = 'entitlement_isolation') "
            "  OR (tablename = 'audit_logs' AND policyname = 'entitlement_audit_isolation'))"
        ),
        {"tbls": tbls},
    )
    if not policies_ok:
        return False, "Políticas restritivas da migration 012 ausentes."
    privs_leaked = connection.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM unnest(CAST(:tbls AS text[])) AS tbl "
            "WHERE has_table_privilege('autosolar_tenant', 'public.' || tbl, "
            "'SELECT,INSERT,UPDATE,DELETE,TRUNCATE'))"
        ),
        {"tbls": tbls},
    )
    if privs_leaked:
        return False, "Role autosolar_tenant possui privilégios indevidos nas tabelas da migration 012."
    return True, None


def _manual_tables_ready(connection) -> set[str]:
    """Uma leitura de catálogo para colunas, chaves e isolamento das tabelas manuais."""
    from app.models import admin_crm, beta, entitlement  # noqa: F401

    names = list(MANUAL_MIGRATION_TABLES)
    rows = connection.execute(text("""
        SELECT c.relname, array_agg(a.attname::text) AS columns
        FROM pg_class c JOIN pg_attribute a ON a.attrelid=c.oid
        WHERE c.relnamespace='public'::regnamespace AND c.relname=ANY(:tables)
          AND a.attnum > 0 AND NOT a.attisdropped AND c.relrowsecurity
          AND NOT has_table_privilege('autosolar_tenant', c.oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
          AND EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid=c.oid AND i.indisprimary AND i.indisvalid)
        GROUP BY c.relname
    """), {"tables": names})
    return {name for name, cols in rows if set(Base.metadata.tables[name].columns.keys()) <= set(cols)}


def _probe_beta_postgres(connection) -> bool:
    return bool(connection.scalar(text("""
        SELECT count(*)=2 AND (
            SELECT count(DISTINCT a.attname)=2 FROM pg_index i
            JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=i.indkey[0]
            WHERE i.indrelid=to_regclass('public.beta_invites') AND i.indisunique AND i.indisvalid
              AND i.indnkeyatts=1 AND i.indpred IS NULL AND a.attname IN ('digest','company_id')
        )
        FROM pg_policies WHERE schemaname='public' AND tablename=ANY(:tables)
          AND permissive='RESTRICTIVE' AND policyname='beta_private' AND cmd='ALL'
          AND 'autosolar_tenant'=ANY(roles) AND qual='false' AND with_check='false'
    """), {"tables": list(BETA_TABLES)}))


def _sqlite_ready(connection, names) -> bool:
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    return all(
        name in tables and set(Base.metadata.tables[name].columns.keys()) <=
        {c["name"] for c in inspector.get_columns(name)}
        for name in names
    )


def is_beta_schema_ready(db: Session) -> bool:
    if db.get_bind().dialect.name != "postgresql":
        return _sqlite_ready(db.connection(), BETA_TABLES)
    if _runtime_schema_status is not None:
        return _runtime_schema_status.beta_ready
    return refresh_postgres_schema_status(db.connection()).beta_ready


def check_readiness(db: Session) -> bool:
    conn = db.connection()
    if conn.dialect.name == "postgresql":
        status = verify_postgres_runtime(conn)
        return status.crm_ready and status.entitlements_ready and status.beta_ready and status.mfa_ready
    return _sqlite_ready(conn, MANUAL_MIGRATION_TABLES) and is_entitlements_schema_ready(db)


def refresh_postgres_schema_status(connection) -> RuntimeSchemaStatus:
    """Inspeciona (somente leitura, sem DDL) o estado das migrations manuais 011 a 013 e 016 no PostgreSQL."""
    crm_ok, crm_reason = _probe_crm_postgres(connection)
    ent_ok, ent_reason = _probe_entitlements_postgres(connection)
    ready = _manual_tables_ready(connection)
    if not set(CRM_TABLES) <= ready:
        crm_ok, crm_reason = False, "Estrutura ou permissões incompletas na 011."
    if not set(ENTITLEMENT_TABLES) <= ready:
        ent_ok, ent_reason = False, "Estrutura ou permissões incompletas na 012."
    beta_ok = set(BETA_TABLES) <= ready and _probe_beta_postgres(connection)
    if not beta_ok:
        logger.warning("Convites em modo degradado (migration 013 pendente).")
    if not crm_ok:
        logger.warning("CRM em modo degradado (migration 011 pendente): %s", crm_reason)
    if not ent_ok:
        logger.warning("Concessões em modo degradado (migration 012 pendente): %s", ent_reason)
    mfa_ok = "user_mfa" in ready and bool(connection.scalar(text("""
        SELECT EXISTS (SELECT FROM pg_policies WHERE schemaname='public' AND tablename='audit_logs'
          AND policyname='admin_audit_private' AND permissive='RESTRICTIVE' AND cmd='SELECT'
          AND 'autosolar_tenant' = ANY(roles))
    """)))
    if not mfa_ok:
        logger.warning("Autenticação degradada. Confira a migração 016.")
    status = RuntimeSchemaStatus(
        crm_ready=bool(crm_ok),
        beta_ready=beta_ok,
        mfa_ready=mfa_ok,
        entitlements_ready=bool(ent_ok),
        crm_reason=crm_reason,
        entitlements_reason=ent_reason,
    )
    set_runtime_schema_status(status)
    return status


def is_crm_schema_ready(db: Session) -> bool:
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        tables = set(inspect(db.connection()).get_table_names())
        return set(CRM_TABLES).issubset(tables)
    if _runtime_schema_status is not None:
        return _runtime_schema_status.crm_ready
    with bind.connect() as conn:
        return refresh_postgres_schema_status(conn).crm_ready


def is_entitlements_schema_ready(db: Session) -> bool:
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        insp = inspect(db.connection())
        tables = set(insp.get_table_names())
        if not set(ENTITLEMENT_TABLES).issubset(tables):
            return False
        for tbl in ("integradores", "usuarios"):
            if tbl not in tables:
                return False
            cols = {c["name"] for c in insp.get_columns(tbl)}
            if not {"suspension_scope", "suspended_at", "suspension_reason_public"}.issubset(cols):
                return False
        return True
    if _runtime_schema_status is not None:
        return _runtime_schema_status.entitlements_ready
    with bind.connect() as conn:
        return refresh_postgres_schema_status(conn).entitlements_ready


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
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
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
        "set_config('app.current_platform_role', :platform_role, true), "
        # Limite local à transação, preservando eventual limite menor do servidor.
        "set_config('statement_timeout', least(nullif(extract(epoch from "
        "current_setting('statement_timeout')::interval) * 1000, 0)::bigint, :limit_ms)::text, true)"
    ), {"tenant": tenant, "role": role, "user_id": user_id, "platform_role": platform_role or "",
         "limit_ms": settings.db_tenant_statement_timeout_ms})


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
    """Cria tabelas base e aplica migrações leves idempotentes.

    Em PostgreSQL, as migrations 011 (CRM), 012 (concessões), 013 (beta) e 016 (2FA)
    devem ser aplicadas manualmente após backup fresco.
    """
    from app.models import (  # noqa: F401
        attachment,
        audit_log,
        beta,
        bom,
        cliente,
        entitlement,
        equipment_document,
        integrador,
        normas,
        project,
        project_mutation,
        project_review,
        projeto_acompanhamento,
        proposta,
        technical_profile,
    )

    from app.core.encryption_migration import migrate_sensitive_data
    from app.core.security_crypto import get_fernet

    get_fernet()  # Valide a configuração antes de modificar o esquema.

    with ddl_guard(engine.url), engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            # SQLite não inicia uma transação para DDL por padrão.
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            Base.metadata.create_all(bind=conn)
        if conn.dialect.name == "postgresql":
            conn.exec_driver_sql("SELECT pg_advisory_xact_lock(70420183)")
            # 017 e 018 têm políticas próprias para a role de tenant.
            manual = MANUAL_MIGRATION_TABLES | {"utility_pauses", "project_review_events"}
            core_tables = [t for t in Base.metadata.sorted_tables if t.name not in manual]
            Base.metadata.create_all(bind=conn, tables=core_tables)
        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        bool_false = "FALSE" if conn.dialect.name == "postgresql" else "0"
        if conn.dialect.name == "sqlite" and "integradores" in tables:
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
            user_cols = [
                ("reset_digest", "VARCHAR(64)"),
                ("reset_expiry", "INTEGER"),
                ("password_changed_at", "INTEGER NOT NULL DEFAULT 0"),
                ("platform_role", "VARCHAR(32)"),
            ]
            if conn.dialect.name == "sqlite":
                user_cols.extend(
                    [
                        ("suspension_scope", "VARCHAR(24)"),
                        ("suspended_at", "DATETIME"),
                        ("suspension_reason_public", "TEXT"),
                    ]
                )
            for name, definition in user_cols:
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
            for tbl in ENTITLEMENT_TABLES:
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
            conn.execute(text((policy.parents[1] / "add_projeto_diagrama_overrides.sql").read_text(encoding="utf-8")))
            conn.execute(text((policy.parent / "008_canonical_energisa_source.sql").read_text(encoding="utf-8")))


def verify_postgres_runtime(connection) -> RuntimeSchemaStatus:
    """Pré-voo sem DDL. Falha apenas em esquema base; 011 (CRM), 012 (concessões) e 013 (beta) degradam graciosamente."""
    from app.core.security_crypto import get_fernet

    get_fernet()
    connection.exec_driver_sql("SELECT platform_role FROM usuarios LIMIT 0")
    connection.exec_driver_sql("SELECT id FROM user_sessions LIMIT 0")
    connection.exec_driver_sql("SELECT bucket FROM auth_rate_limits LIMIT 0")
    status = refresh_postgres_schema_status(connection)
    connection.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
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
        SELECT bool_and(relrowsecurity) AND count(*)=9 FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('user_sessions', 'used_refresh_tokens', 'auth_rate_limits', 'auth_security_events',
                          'operation_locks', 'tenant_usage_events', 'equipment_documents',
                          'normas_concessionaria_documentos', 'project_mutation_receipts')
    """))
    if not ready:
        raise RuntimeError("Esquema incompleto ou RLS desativada. Revise as migrações antes do deploy.")
    ready = connection.scalar(text("""
        SELECT count(*) = 2 FROM pg_policies
        WHERE schemaname = 'public' AND permissive = 'RESTRICTIVE'
          AND ((tablename = 'user_sessions' AND policyname = 'autosolar_scope'
                AND qual LIKE '%app.current_user_id%')
            OR (tablename = 'normas_concessionaria_documentos' AND policyname = 'autosolar_delete'
                AND qual LIKE '%platform_admin%' AND qual NOT LIKE '%platform_editor%'))
    """))
    if not ready:
        raise RuntimeError("Políticas RLS desatualizadas. Aplique 004–010 e rls_autosolar.sql antes do deploy.")
    return status
