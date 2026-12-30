"""Ensaio real, sem URL do ambiente, migrations ou objetos de clientes."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile

import psycopg
from psycopg import sql
import pytest
from cryptography.fernet import Fernet

from scripts import backup_restore as ops


def synthetic_runtime(db):
    """Projeção sintética dos objetos inspecionados pelo startup, sem executar migrations."""
    from app.core.database import Base, MANUAL_MIGRATION_TABLES, ENTITLEMENT_TABLES
    from app.models import beta  # noqa: F401

    for table in sorted(MANUAL_MIGRATION_TABLES):
        model = Base.metadata.tables[table]
        for column in model.columns:
            db.execute(sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} text").format(
                sql.Identifier(table), sql.Identifier(column.name)))
        key = next(iter(model.primary_key.columns)).name
        db.execute(sql.SQL("UPDATE {} SET {}='sample' WHERE {} IS NULL").format(
            sql.Identifier(table), sql.Identifier(key), sql.Identifier(key)))
        db.execute(sql.SQL("ALTER TABLE {} ADD PRIMARY KEY ({})").format(sql.Identifier(table), sql.Identifier(key)))
        policy = ("entitlement_isolation" if table in ENTITLEMENT_TABLES else
                  "crm_isolation" if table.startswith("admin_crm") else "beta_private")
        db.execute(sql.SQL("CREATE POLICY {} ON {} AS RESTRICTIVE TO autosolar_tenant USING(false) WITH CHECK(false)")
                   .format(sql.Identifier(policy), sql.Identifier(table)))
    db.execute("""
        ALTER TABLE integradores ADD suspension_scope text, ADD suspended_at timestamptz, ADD suspension_reason_public text;
        ALTER TABLE usuarios ADD suspension_scope text, ADD suspended_at timestamptz, ADD suspension_reason_public text;
        ALTER TABLE beta_invites ADD UNIQUE(digest), ADD UNIQUE(company_id);
        CREATE POLICY admin_audit_private ON audit_logs AS RESTRICTIVE FOR SELECT TO autosolar_tenant USING(false);
        CREATE POLICY crm_audit_isolation ON audit_logs AS RESTRICTIVE TO autosolar_tenant USING(false);
        CREATE POLICY entitlement_audit_isolation ON audit_logs AS RESTRICTIVE TO autosolar_tenant USING(false);
        CREATE FUNCTION deny_change() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'immutable'; END$$;
    """)
    for table in ENTITLEMENT_TABLES:
        for kind, event in (("append_only", "UPDATE OR DELETE"), ("no_truncate", "TRUNCATE")):
            db.execute(sql.SQL("CREATE TRIGGER {} BEFORE {} ON {} EXECUTE FUNCTION deny_change()").format(
                sql.Identifier(f"trg_{table}_{kind}"), sql.SQL(event), sql.Identifier(table)))


@pytest.fixture(scope="module")
def lab():
    with pytest.MonkeyPatch.context() as patch, tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name in list(os.environ):
            if name.startswith(("PG", "SUPABASE_", "S3_", "AWS_")) or "DATABASE" in name or "POSTGRES" in name:
                patch.delenv(name)
        patch.setenv("DATABASE_URL", f"sqlite:///{root}/unused.sqlite")
        patch.setenv("STORAGE_BACKEND", "local_private")
        patch.setenv("PRIVATE_STORAGE_DIR", str(root / "local"))
        if os.getuid() == 0:
            pytest.skip("initdb requer usuário sem privilégios")
        if not shutil.which("initdb"):
            bins = sorted(Path("/usr/lib/postgresql").glob("*/bin/initdb"))
            if not bins and os.environ.get("GITHUB_ACTIONS"):
                pytest.fail("Runner sem PostgreSQL local para o ensaio")
            if not bins:
                pytest.skip("Requer PostgreSQL local com initdb e usuário sem privilégios")
            patch.setenv("PATH", f"{bins[-1].parent}:{os.environ['PATH']}")
        from app.core.config import settings
        from app.core.security_crypto import encrypt_sensitive

        patch.setattr(settings, "lgpd_encryption_key", Fernet.generate_key().decode())
        patch.setattr("sys.stdin.isatty", lambda: True)

        def confirm(prompt):
            if "UTC" in prompt:
                return datetime.now(timezone.utc).date().isoformat()
            target = 'clone' if (root / 'pg' / 'data').exists() else 'pg'
            return f"APLICAR DDL {root / target}:5432/postgres"

        patch.setattr("builtins.input", confirm)
        with ops.disposable(root / "pg") as host:
            with psycopg.connect(host=str(host), port=5432, user="postgres", dbname="postgres") as db:
                assert db.execute("SELECT inet_server_addr(), current_setting('data_directory')").fetchone() == (
                    None, str(host / "data"))
                db.execute("""
                    CREATE TABLE audit_logs(acao text);
                    CREATE TABLE integradores(id text primary key);
                    CREATE TABLE usuarios(id text, integrador_id text references integradores);
                    CREATE TABLE clientes(id text, integrador_id text);
                    CREATE TABLE projects(id text, integrador_id text, homologation_config json);
                    CREATE TABLE propostas(project_id text, integrador_id text);
                    CREATE TABLE project_attachments(project_id text, integrador_id text, storage_key text, file_url text);
                    CREATE TABLE technical_profiles(integrador_id text, logo_url text, signature_url text);
                    CREATE TABLE equipment_documents(datasheet_url text, inmetro_url text);
                    CREATE TABLE bom_catalogo_itens(datasheet_url text);
                    CREATE TABLE normas_concessionaria_documentos(storage_key text);
                    CREATE TABLE admin_crm_cards(id text, owner_id text);
                    CREATE TABLE admin_crm_events(card_id text, author_id text);
                    CREATE TABLE entitlement_ledger_events(id text, event_type text);
                    CREATE TABLE project_identity_snapshots(project_id text, entitlement_event_id text);
                    CREATE TABLE entitlement_consumption_signals(entitlement_event_id text);
                    CREATE TABLE extraction_ledger_events(file_size_bytes integer);
                    CREATE TABLE beta_invites(created_by text, company_id text, used_at timestamptz);
                    CREATE TABLE user_mfa(usuario_id text);
                    CREATE TABLE beta_interest(card_id text);
                    INSERT INTO integradores VALUES ('demo');
                    INSERT INTO usuarios VALUES ('admin','demo');
                    INSERT INTO clientes VALUES ('client','demo');
                    INSERT INTO propostas VALUES ('proj','demo');
                    INSERT INTO project_attachments VALUES ('proj','demo','tenants/demo/projetos/proj/art/a.pdf','');
                    INSERT INTO admin_crm_cards VALUES ('card','admin');
                    INSERT INTO admin_crm_events VALUES ('card','admin');
                    INSERT INTO entitlement_ledger_events VALUES ('grant','grant_access_window');
                    INSERT INTO project_identity_snapshots VALUES ('proj','grant');
                    INSERT INTO entitlement_consumption_signals VALUES ('grant');
                    INSERT INTO extraction_ledger_events VALUES (42);
                    INSERT INTO beta_invites VALUES ('admin','demo',now());
                    INSERT INTO beta_interest VALUES ('card');
                    DO $$ DECLARE t text; BEGIN
                      FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public' LOOP
                        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
                        EXECUTE format('CREATE POLICY isolation ON %I AS RESTRICTIVE TO autosolar_tenant USING(false)',t);
                      END LOOP;
                    END $$;
                """)
                synthetic_runtime(db)
                db.execute("""
                    CREATE ROLE reader LOGIN BYPASSRLS;
                    GRANT SELECT ON ALL TABLES IN SCHEMA public TO reader;
                    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
                """)
                config = {"guided_flow": {"uploads": {"art": {"storage_key": "tenants/demo/projetos/proj/art/b.pdf"}}}}
                db.execute("INSERT INTO projects VALUES ('proj','demo',%s)", (json.dumps(encrypt_sensitive(json.dumps(config))),))
                db.execute("INSERT INTO technical_profiles VALUES ('demo',%s,NULL)",
                           (encrypt_sensitive('/api/v1/storage/asset?key=tenants%2Fdemo%2Fperfil%2Flogo%2Fc.png'),))
            from app.services.storage_service import FILE_PREFIX, get_fernet
            for key in ("projetos/proj/art/a.pdf", "projetos/proj/art/b.pdf", "perfil/logo/c.png"):
                obj = root / "storage/tenants/demo" / key
                obj.parent.mkdir(parents=True, exist_ok=True)
                obj.write_bytes(FILE_PREFIX + get_fernet().encrypt(b"synthetic"))
            yield root


@pytest.fixture
def bundle(lab, tmp_path):
    return ops.backup(lab / "pg", "postgres", lab / "storage", tmp_path / "vault", "lab", 3)


def test_joint_restore_real_postgres_rls_counts_and_business_queries(bundle, lab):
    path, checksum = bundle
    manifest = json.loads((path / "manifest.json").read_text())
    assert manifest["tables"]["beta_interest"] == manifest["tables"]["admin_crm_events"] == 1
    assert manifest["tables"]["entitlement_consumption_signals"] == 1
    assert manifest["storage"]["files"] == 3 and "tenants/" not in str(manifest)
    report = ops.restore(path, checksum, lab / "clone")
    assert report["checks"] >= 14 and report["files"] == 3
    assert report["ready"] == ["011", "012", "013", "015"]
    assert not (lab / "clone").exists()


def test_truncated_dump_rejected_before_cluster_and_on_restore(bundle, lab):
    path, checksum = bundle
    dump = path / "public.dump"
    dump.write_bytes(dump.read_bytes()[:100])
    with pytest.raises(ops.Failure, match="DUMP_HASH"):
        ops.restore(path, checksum, lab / "clone")
    manifest = path / "manifest.json"
    data = json.loads(manifest.read_text())
    data["dump"] = {"bytes": 100, "sha256": hashlib.sha256(dump.read_bytes()).hexdigest()}
    manifest.write_text(json.dumps(data))
    with pytest.raises(ops.Failure, match="PG_RESTORE"):
        ops.restore(path, hashlib.sha256(manifest.read_bytes()).hexdigest(), lab / "clone")
    assert not (lab / "clone").exists()


@pytest.mark.parametrize("variable", ["PGHOST", "PGPORT", "PGDATABASE", "PGSERVICE", "PGHOSTADDR", "PGOPTIONS"])
def test_no_connection_with_pg_override(variable, monkeypatch, tmp_path):
    monkeypatch.setenv(variable, "invalid")
    with pytest.raises(ops.Failure, match="PG_ENV"):
        with ops.disposable(tmp_path / "db"):
            pytest.fail()
    assert not (tmp_path / "db").exists()


def test_orphans_both_directions_no_identifiers(lab, tmp_path):
    objects = tmp_path / "objects"
    shutil.copytree(lab / "storage", objects)
    (objects / "tenants/demo/perfil/logo/c.png").rename(objects / "unknown")
    path, checksum = ops.backup(lab / "pg", "postgres", objects, tmp_path / "vault", "lab", 2)
    with pytest.raises(ops.Failure, match="^ORPHANS:missing=1,extra=1$"):
        ops.restore(path, checksum, lab / "clone")
    assert not (lab / "clone").exists()


def test_retention_only_own_completed_bundles_and_readonly(lab, tmp_path):
    vault = tmp_path / "vault"
    other = vault / "unrelated"
    other.mkdir(parents=True)
    vault.chmod(0o700)
    with ops.connect(lab / "pg", readonly=True) as db:
        assert db.execute("SHOW transaction_read_only").fetchone() == ("on",)
    for _ in range(3):
        ops.backup(lab / "pg", "postgres", lab / "storage", vault, "lab", 2)
    assert other.exists() and len(list(vault.glob("*/manifest.json"))) == 2


def test_no_symlink_or_partial_backup(lab, tmp_path):
    (tmp_path / "objects").mkdir()
    (tmp_path / "objects/bad").symlink_to(lab / "storage", target_is_directory=True)
    with pytest.raises(ops.Failure, match="INVALID_FILE"):
        ops.backup(lab / "pg", "postgres", tmp_path / "objects", tmp_path / "vault", "lab", 2)
    assert not list((tmp_path / "vault").glob("*/manifest.json"))


def test_refuse_override_in_socket_path(tmp_path):
    with pytest.raises(ops.Failure, match="SOCKET"):
        ops.backup(Path("/tmp/a,other"), "postgres", tmp_path, tmp_path, "lab", 2)


def test_invalid_manifest_no_cluster(bundle, lab):
    path, _ = bundle
    with pytest.raises(ops.Failure, match="MANIFEST_HASH"):
        ops.restore(path, "0" * 64, lab / "clone")
    assert not (lab / "clone").exists()


def test_security_and_business_fail_closed(lab):
    with ops.connect(lab / "pg") as db:
        db.execute("ALTER TABLE beta_invites DISABLE ROW LEVEL SECURITY")
        with pytest.raises(ops.Failure, match="RLS:beta_invites"):
            ops.inspect_database(db)
        db.rollback()
        db.execute("DELETE FROM admin_crm_cards")
        with pytest.raises(ops.Failure, match="BUSINESS:admin_crm_events"):
            ops.inspect_database(db)
        db.rollback()
        db.execute("DROP TABLE extraction_ledger_events")
        with pytest.raises(ops.Failure, match="TABLE_MISSING:extraction_ledger_events"):
            ops.inspect_database(db)
        db.rollback()


def test_restore_checks_runtime_structure(lab, bundle):
    with ops.connect(lab / "pg") as db:
        db.execute("ALTER TABLE beta_invites DROP CONSTRAINT beta_invites_digest_key")
        try:
            folder = bundle[0].parent
            db.commit()
            path, checksum = ops.backup(lab / "pg", "postgres", lab / "storage", folder, "lab", 3)
            with pytest.raises(ops.Failure, match="SCHEMA_013"):
                ops.restore(path, checksum, lab / "clone")
        finally:
            db.execute("ALTER TABLE beta_invites ADD UNIQUE(digest)")


def test_refuse_invalid_encrypted_object(lab, tmp_path):
    objects = tmp_path / "objects"
    shutil.copytree(lab / "storage", objects)
    (objects / "tenants/demo/perfil/logo/c.png").write_bytes(b"autosolar:fernet:v1:broken")
    path, checksum = ops.backup(lab / "pg", "postgres", objects, tmp_path / "vault", "lab", 2)
    with pytest.raises(ops.Failure, match="STORAGE_DECRYPT"):
        ops.restore(path, checksum, lab / "clone")


def test_beta_source_refuses_privileged_role(lab, tmp_path):
    with pytest.raises(ops.Failure, match="READONLY_ROLE"):
        ops.backup(lab / "pg", "postgres", lab / "storage", tmp_path / "vault", "beta", 2)
    assert not list((tmp_path / "vault").iterdir())
    path, _ = ops.backup(lab / "pg", "reader", lab / "storage", tmp_path / "vault", "beta", 2)
    assert path.name.startswith("autosolar-beta-")


def test_ddl_guard_denies_wrong_target_before_init(lab, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: datetime.now(timezone.utc).date().isoformat()
                        if "UTC" in prompt else "APLICAR DDL outro:5432/postgres")
    with pytest.raises(RuntimeError, match="DDL bloqueado"):
        with ops.disposable(lab / "clone"):
            pytest.fail()
    assert not (lab / "clone").exists()


def test_failure_signal_without_raw_error(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setattr("sys.argv", ["ops", "backup", "--socket", "/invalid", "--role", "demo",
                                    "--origin", "lab", "--storage", "source", "--vault", "vault"])
    def fail(*args):
        raise OSError("sensitive details")

    monkeypatch.setattr(ops, "backup", fail)
    previous = os.umask(0o077)
    try:
        assert ops.main() == 1
    finally:
        os.umask(previous)
    assert json.loads(capsys.readouterr().err) == {
        "event": "BACKUP_FAILED", "operation": "backup", "reason": "OSError"}
