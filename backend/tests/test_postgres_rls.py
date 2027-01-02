"""Executar somente em PostgreSQL descartável com AUTOSOLAR_TEST_POSTGRES_URL."""
import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from legal_fixtures import accepted_documents
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core import database
from app.main import app

pytestmark = pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL de teste não configurado")


@pytest.fixture
def engine(monkeypatch):
    engine = create_engine(database.normalize_database_url(os.environ["AUTOSOLAR_TEST_POSTGRES_URL"]),
                           pool_size=1, max_overflow=1)
    assert engine.dialect.name == "postgresql"
    monkeypatch.setattr(database, "engine", engine)
    try:
        database.init_db()
        root = Path(__file__).resolve().parents[1] / "migrations/sql"
        with engine.begin() as conn:
            for number in range(4, 20):
                scripts = list(root.glob(f"{number:03d}_*.sql"))
                assert len(scripts) == 1, f"Migração {number:03d} ausente ou duplicada"
                conn.execute(text(scripts[0].read_text()))
            conn.execute(text((root / "rls_autosolar.sql").read_text()))
        yield engine
    finally:
        engine.dispose()


def test_migration_repairs_membership_without_set(engine):
    policy = Path(__file__).resolve().parents[1] / "migrations/sql/rls_autosolar.sql"
    # A simulação e o reparo ficam na mesma transação, revertida ao sair.
    with engine.connect() as conn:
        if conn.dialect.server_version_info < (16,):
            pytest.skip("SET por associação existe a partir do PostgreSQL 16")
        if not conn.scalar(text("SELECT pg_has_role(current_user, 'autosolar_tenant', 'MEMBER WITH ADMIN OPTION')")):
            pytest.skip("A conexão de teste não administra o papel")
        conn.exec_driver_sql("GRANT autosolar_tenant TO CURRENT_USER WITH SET FALSE, INHERIT FALSE")
        can_set = text("""
            SELECT EXISTS (SELECT FROM pg_auth_members WHERE roleid = 'autosolar_tenant'::regrole
                           AND member = current_user::regrole AND set_option)
        """)
        assert not conn.scalar(can_set)
        conn.execute(text(policy.read_text(encoding="utf-8")))
        assert conn.scalar(can_set)
        conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
        assert conn.scalar(text("SELECT current_user")) == "autosolar_tenant"


def test_rls_postgres(engine, monkeypatch):
    database.init_db()

    def test_db():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    client = TestClient(app, base_url="https://testserver", client=(f"2001:db8::{uuid4().hex[:4]}", 50000))
    ids = []
    for _ in range(2):
        email = f"{uuid4()}@example.org"
        login = {"email": email, "password": "TesteSolar123"}
        registration = client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                                   json={"acceptances": accepted_documents(), **login, "nome_empresa": "Solar", "nome_usuario": "Teste"})
        assert registration.status_code == 201, registration.text
        tenant = registration.json()["user"]["integrador_id"]
        assert client.post("/api/v1/auth/login", json=login).status_code == 200
        assert client.post("/api/v1/auth/refresh").status_code == 200
        response = client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json={
            "client_name": "Cliente Solar", "installation_address": "Rua do Sol, 10",
            "utility_company": "CPFL Paulista", "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        })
        assert response.status_code == 201, response.text
        ids.append((tenant, response.json()["id"]))
        editor_path = f"/api/projetos/{ids[-1][1]}/diagrama/editor"
        manifest = client.get(editor_path).json()
        result = client.put(editor_path, headers={"X-Project-Version": str(response.json()["versao"])}, json={
            "revisao": 0, "variante": manifest["variante"],
            "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Estudo"}}},
        })
        assert result.status_code == 200 and result.json()["revisao"] == 1
        assert result.json()["project_versao"] == 2
        # A agregação de usos consulta o JSON de projetos sob o mesmo contexto RLS.
        kits = client.get("/api/v1/bom/kits", params={"alvo_kwp": 5, "ligacao": "Bifásico"})
        assert kits.status_code == 200 and kits.json() == []

    (a, pa), (b, pb) = ids
    with Session(engine) as db:
        database.apply_postgres_rls_context(db, a, "admin")
        for _ in range(2):
            assert db.scalar(text("SELECT current_user")) == "autosolar_tenant"
            assert db.scalars(text("SELECT id FROM projects")).all() == [pa]
            assert db.scalars(text("SELECT DISTINCT integrador_id FROM audit_logs")).all() == [a]
            assert db.scalars(text("SELECT id FROM integradores")).all() == [a]
            assert db.execute(text("DELETE FROM projects WHERE id=:id"), {"id": pb}).rowcount == 0
            assert db.scalars(text("SELECT project_id FROM project_mutation_receipts")).all() == [pa]
            db.commit()
        with pytest.raises(DBAPIError) as error:
            db.execute(text("UPDATE projects SET integrador_id=:b WHERE id=:pa"), {"b": b, "pa": pa})
        assert error.value.orig.sqlstate == "42501"
        db.rollback()
        with pytest.raises(DBAPIError) as error:
            db.execute(text("INSERT INTO projeto_acompanhamento (id,tenant_id,projeto_id) VALUES (:id,:a,:pb)"),
                       {"id": str(uuid4()), "a": a, "pb": pb})
        assert error.value.orig.sqlstate == "42501"
    with engine.begin() as conn:
        conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
        assert conn.scalar(text("SELECT count(*) FROM projects")) == 0
        assert conn.scalar(text("SELECT count(*) FROM project_mutation_receipts")) == 0
    with Session(engine) as db:
        database.apply_postgres_rls_context(db, b, "admin")
        assert db.scalars(text("SELECT id FROM projects")).all() == [pb]
        assert db.scalars(text("SELECT projeto_id FROM projeto_diagrama_overrides")).all() == [pb]
        assert db.scalars(text("SELECT project_id FROM project_mutation_receipts")).all() == [pb]
        assert db.execute(text("DELETE FROM project_mutation_receipts WHERE project_id=:pa"), {"pa": pa}).rowcount == 0
        with pytest.raises(DBAPIError) as error:
            db.execute(text("""INSERT INTO project_mutation_receipts
                (id, integrador_id, project_id, mutation_id, section, base_version, resulting_version, payload_sha256, changed_fields, created_at)
                VALUES (:id, :b, :pa, 'cross-tenant-1', 'cliente_uc', 1, 2, repeat('a', 64), '[]', now())"""),
                {"id": str(uuid4()), "b": b, "pa": pa})
        assert error.value.orig.sqlstate == "42501"
        db.rollback()
        assert db.execute(text("DELETE FROM projeto_diagrama_overrides WHERE projeto_id=:pa"), {"pa": pa}).rowcount == 0
        with pytest.raises(DBAPIError) as error:
            db.execute(text("""INSERT INTO projeto_diagrama_overrides
                (id, tenant_id, projeto_id, variante, revisao, schema_version, overrides, criado_em)
                VALUES (:id, :b, :pa, 'teste', 1, 1, '{}', now())"""), {"id": str(uuid4()), "b": b, "pa": pa})
        assert error.value.orig.sqlstate == "42501"

    with Session(engine) as db:
        database.apply_postgres_rls_context(db, a, "admin")
        db.execute(text("""INSERT INTO bom_kits(id,tenant_id,nome,nome_normalizado,descricao,favorito,config,resumo,atualizado_em,versao)
                        VALUES (:id,:a,'Kit','kit','',false,'{}','{}',now(),1)"""), {"id":str(uuid4()),"a":a})
        db.execute(text("INSERT INTO bom_presets(id,tenant_id,nome,config) VALUES (:id,:a,'P','{}')"),
                   {"id":str(uuid4()),"a":a})
        db.execute(text("""INSERT INTO bom_catalogo_itens(id,tenant_id,chave,categoria,subcategoria,fabricante,
                        modelo,unidade,especificacoes_json,preco_unitario)
                        VALUES (:id,:a,'cabo','Cabos','CC','','solar','m','{}',32)"""),
                   {"id":str(uuid4()),"a":a})
        db.commit()
    with Session(engine) as db:
        database.apply_postgres_rls_context(db, b, "admin")
        for table in ("bom_presets","bom_catalogo_itens","bom_kits"):
            assert db.scalar(text(f"SELECT count(*) FROM {table} WHERE tenant_id=:a"),{"a":a}) == 0
            assert db.execute(text(f"UPDATE {table} SET tenant_id=:b WHERE tenant_id=:a"),{"a":a,"b":b}).rowcount == 0
            assert db.execute(text(f"DELETE FROM {table} WHERE tenant_id=:a"),{"a":a}).rowcount == 0
        with pytest.raises(DBAPIError):
            db.execute(text("INSERT INTO bom_presets(id,tenant_id,nome,config) VALUES (:id,:a,'X','{}')"),
                       {"id":str(uuid4()),"a":a})
    client.close()


def test_security_scopes_and_grants(engine):
    from datetime import datetime, timedelta, timezone
    from app.models.integrador import Integrador, Usuario, UserSession
    from app.models.normas import NormaConcessionariaDocumento
    from app.models.equipment_document import EquipmentDocument

    tenant, first, second, doc, equipment = (str(uuid4()) for _ in range(5))
    with Session(engine) as db, db.begin():
        db.add(Integrador(id=tenant, nome_empresa="Teste RLS"))
        db.flush()
        for uid in (first, second):
            db.add(Usuario(id=uid, integrador_id=tenant, nome="Teste", email=f"{uid}@example.org", password_hash=""))
            db.flush()
            db.add(UserSession(usuario_id=uid, integrador_id=tenant, family_id=str(uuid4()),
                               current_refresh_jti_hash="", expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
        db.add(NormaConcessionariaDocumento(id=doc, categoria="teste", titulo="Global"))
        db.add(EquipmentDocument(id=equipment, category="module", brand="Teste", model_name="RLS"))
        for table in ("user_sessions", "used_refresh_tokens", "tenant_usage_events", "operation_locks",
                      "auth_rate_limits", "auth_security_events"):
            assert db.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(:tbl)"), {"tbl": table})
        for table in ("used_refresh_tokens", "auth_rate_limits", "auth_security_events"):
            assert not db.scalar(text("SELECT has_table_privilege('autosolar_tenant', :tbl, 'SELECT,INSERT,UPDATE,DELETE')"),
                                 {"tbl": table})

    for role in ("", "platform_editor"):
        with Session(engine) as db:
            database.apply_postgres_rls_context(db, tenant, "admin", role, first)
            assert db.scalars(text("SELECT usuario_id FROM user_sessions")).all() == [first]
            assert db.execute(text("UPDATE user_sessions SET revoked_at=now() WHERE usuario_id=:id"), {"id": second}).rowcount == 0
            assert db.execute(text("UPDATE equipment_documents SET brand='alterado' WHERE id=:id"), {"id": equipment}).rowcount == 0
            assert db.execute(text("DELETE FROM normas_concessionaria_documentos WHERE id=:id"), {"id": doc}).rowcount == 0
            assert db.execute(text("UPDATE normas_concessionaria_documentos SET titulo='Teste' WHERE id=:id"),
                              {"id": doc}).rowcount == int(bool(role))
            if not role:
                with pytest.raises(DBAPIError) as exc:
                    db.add(EquipmentDocument(category="module", brand="Teste", model_name="Global"))
                    db.flush()
                assert exc.value.orig.sqlstate == "42501"


def test_postgres_racing_sync_and_admin_cli(engine, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from fastapi import HTTPException
    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker
    from app.models.audit_log import AuditLog
    from app.models.integrador import Usuario, Integrador
    from app.services import quota_service as quotas
    from scripts import manage_platform_role as cli

    # Pool separado para garantir transações realmente independentes.
    parallel = create_engine(engine.url, pool_size=4)
    factory = sessionmaker(parallel)
    tenant = str(uuid4())
    emails = [f"{uuid4()}@example.org" for _ in range(2)]
    from app.core.auth import hash_password
    password = uuid4().hex
    monkeypatch.setattr(cli, "getpass", lambda _: password)
    monkeypatch.setattr("builtins.input", lambda prompt: prompt.split()[1])
    monkeypatch.setattr(cli, "SessionLocal", factory)
    monkeypatch.setattr(quotas, "GLOBAL_SYNC_LOCK_KEY", str(uuid4()))
    with factory.begin() as db:
        db.add(Integrador(id=tenant, nome_empresa="Bootstrap"))
        db.flush()
        for email in emails:
            db.add(Usuario(integrador_id=tenant, nome="Teste", email=email, password_hash=hash_password(password)))
        db.flush()
        assert db.scalars(select(Usuario.platform_role).where(Usuario.integrador_id == tenant)).all() == [None, None]

    def race(fn):
        gate = Barrier(2)
        def call(i):
            gate.wait(timeout=5)
            return fn(i)
        with ThreadPoolExecutor(2) as pool:
            return sorted(pool.map(call, range(2)))

    def sync(i):
        with factory() as db:
            database.apply_postgres_rls_context(db, tenant, "admin", "platform_admin")
            try:
                quotas.acquire_global_sync_lock(db, actor_id=str(uuid4()))
                return 200
            except HTTPException as exc:
                return exc.status_code

    try:
        assert race(sync) == [200, 409]
        assert race(lambda i: cli.main(["--email", emails[i], "--role", "platform_admin", "--bootstrap"])) == [0, 1]
        assert cli.main(["--email", emails[0], "--role", "platform_admin", "--bootstrap"]) == 1
        with factory() as db:
            admin = db.scalar(select(Usuario).where(Usuario.integrador_id == tenant, Usuario.platform_role == "platform_admin"))
            first = emails.index(admin.email)
            log = db.scalars(select(AuditLog).where(AuditLog.acao == "PLATFORM_ROLE_GRANTED")).one()
            assert log.detalhes["via"] == "cli_bootstrap"
            database.apply_postgres_rls_context(db, tenant)
            assert db.scalar(select(AuditLog.id).where(AuditLog.acao == "PLATFORM_ROLE_GRANTED")) is None
        assert cli.main(["--email", emails[1-first], "--role", "platform_admin", "--actor-email", emails[first]]) == 0
        assert race(lambda i: cli.main(["--email", emails[i], "--role", "none", "--actor-email", emails[1-i]])) == [0, 1]
        with factory() as db:
            assert len(db.scalars(select(Usuario).where(Usuario.integrador_id == tenant,
                                                       Usuario.platform_role == "platform_admin")).all()) == 1
    finally:
        with factory.begin() as db:
            db.execute(text("UPDATE usuarios SET platform_role=NULL WHERE integrador_id=:tid"), {"tid": tenant})
        parallel.dispose()


def test_boot_without_ddl(engine):
    # Simula papel sem privilégios de migração. Tudo é revertido ao sair.
    role = "runtime_" + uuid4().hex
    with engine.connect() as conn:
        conn.exec_driver_sql(f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEROLE NOINHERIT")
        conn.exec_driver_sql(f"GRANT autosolar_tenant TO {role}")
        conn.exec_driver_sql(f"GRANT SELECT ON usuarios, user_sessions, auth_rate_limits TO {role}")
        conn.exec_driver_sql(f"SET LOCAL ROLE {role}")
        database.verify_postgres_runtime(conn)
        assert conn.scalar(text("SELECT current_user")) == "autosolar_tenant"


@pytest.mark.parametrize("kind", ["project", "storage", "cad"])
def test_postgres_quota_races(engine, monkeypatch, tmp_path, kind):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from app.core.config import settings
    from app.services.storage_service import put_private_bytes
    from app.services.quota_service import enforce_operation_quota
    from fastapi import HTTPException

    parallel = create_engine(engine.url, pool_size=8)
    def test_db():
        with Session(parallel) as db:
            yield db
    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    monkeypatch.setattr(settings, "quota_free_max_projects", 1)
    monkeypatch.setattr(settings, "quota_free_max_files", 1)
    monkeypatch.setattr(settings, "quota_free_cad_daily", 1)
    client = TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 50000))
    res = client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                      json={"acceptances": accepted_documents(), "nome_empresa": "Teste", "nome_usuario": "Teste", "email": f"{uuid4()}@example.org",
                            "password": uuid4().hex})
    assert res.status_code == 201
    user = res.json()["user"]
    tenant, uid = user["integrador_id"], user["usuario_id"]
    barrier = Barrier(4)

    def attempt(i):
        with Session(parallel) as db:
            database.apply_postgres_rls_context(db, tenant, user_id=uid)
            barrier.wait(timeout=10)
            try:
                if kind == "project":
                    with_client = TestClient(app)
                    with_client.cookies.update(client.cookies)
                    return with_client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"},
                                            json={"client_name": "Teste", "installation_address": "Rua Solar, 10",
                                                  "utility_company": "CPFL Paulista", "consumption_history": [
                                                      {"month": "JAN/26", "kwh": 500}]}).status_code
                if kind == "storage":
                    put_private_bytes(db=db, storage_key=f"tenants/{tenant}/perfil/logo/{i}", raw_bytes=b"data")
                else:
                    enforce_operation_quota(db, integrador_id=tenant, usuario_id=uid, plano="free_dev", operation="cad")
                db.commit()
                return 201
            except HTTPException as exc:
                return exc.status_code
    try:
        with ThreadPoolExecutor(4) as pool:
            assert sorted(pool.map(attempt, range(4))) == [201, 429, 429, 429]
    finally:
        client.close()
        parallel.dispose()


def test_catalog_migration_reversible(engine):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    name = "009_catalogo_empresa.sql"
    with engine.connect() as conn:
        conn.execute(text((root / "down" / name).read_text()))
        columns = text("SELECT column_name FROM information_schema.columns WHERE table_name='bom_catalogo_itens'")
        assert "ativo" not in conn.scalars(columns).all()
        for _ in range(2):
            conn.execute(text((root / name).read_text()))
        assert {"ativo", "favorito", "observacao", "fornecedor"} <= set(conn.scalars(columns))
        assert conn.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid='bom_catalogo_itens'::regclass"))
        assert {"bom_read", "bom_write"} <= set(conn.scalars(text(
            "SELECT policyname FROM pg_policies WHERE tablename='bom_catalogo_itens'")))


def test_autosave_migration_reversible(engine):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    name = "010_project_autosave_concurrency.sql"
    with engine.connect() as conn:
        conn.execute(text((root / "down" / name).read_text(encoding="utf-8")))
        projects_cols = text("SELECT column_name FROM information_schema.columns WHERE table_name='projects'")
        assert "versao" not in conn.scalars(projects_cols).all()
        assert conn.scalar(text(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema='public' AND table_name='project_mutation_receipts'"
        )) == 0
        for _ in range(2):
            conn.execute(text((root / name).read_text(encoding="utf-8")))
        assert {
            "versao",
            "updated_by",
            "last_saved_section",
            "last_saved_fields",
            "draft_etapa",
            "draft_subetapa",
        } <= set(conn.scalars(projects_cols))
        rls_flags = conn.execute(text(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE oid='public.project_mutation_receipts'::regclass"
        )).one()
        assert rls_flags[0] and rls_flags[1]
        assert {
            "autosolar_access",
            "autosolar_scope",
            "autosolar_update",
            "autosolar_delete",
        } <= set(conn.scalars(text(
            "SELECT policyname FROM pg_policies "
            "WHERE schemaname='public' AND tablename='project_mutation_receipts'"
        )))


def test_postgres_012_entitlement_rls_append_only_and_reversible(engine):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    sql = (root / "012_entitlement_ledger_and_access.sql").read_text(encoding="utf-8")
    down = (root / "down" / "012_entitlement_ledger_and_access.sql").read_text(encoding="utf-8")
    tables = (
        "entitlement_ledger_events",
        "project_identity_snapshots",
        "extraction_ledger_events",
        "entitlement_consumption_signals",
    )

    with engine.connect() as conn:
        for _ in range(2):
            conn.execute(text(sql))
        assert conn.scalar(text(
            "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace "
            "AND relname = ANY(:tbls) AND relrowsecurity"
        ), {"tbls": list(tables)}) == 4
        conn.execute(text(down))
        # Idempotência: down/012 repetido em banco já sem 012 não pode falhar.
        conn.execute(text(down))
        for table in tables:
            assert conn.scalar(text("SELECT to_regclass(:table)"), {"table": "public." + table}) is None

        # verify_postgres_runtime não derruba a plataforma quando 012 está ausente.
        sp = conn.begin_nested()
        try:
            status_no_012 = database.verify_postgres_runtime(conn)
            assert status_no_012.entitlements_ready is False
        finally:
            sp.rollback()
            database.set_runtime_schema_status(None)

        conn.execute(text(sql))
        sp = conn.begin_nested()
        try:
            status_with_012 = database.verify_postgres_runtime(conn)
            assert status_with_012.crm_ready is True
            assert status_with_012.entitlements_ready is True
        finally:
            sp.rollback()
            database.set_runtime_schema_status(None)

        ev_id, dxf_ev_id, paid_ev_id, snap_id, ext_id, ext_pdf_id, ext_lib_id, sig_id, tenant_id, proj_id = (
            str(uuid4()) for _ in range(10)
        )
        conn.execute(
            text("""
                INSERT INTO public.entitlement_ledger_events
                  (id, cnpj_hash, event_type, integrador_id, project_id, reason, metadata_json, created_at)
                VALUES (:id, 'v1:' || repeat('a', 64), 'consume_free_project', :tid, :pid, 'Teste', '{}'::json, now())
            """),
            {"id": ev_id, "tid": tenant_id, "pid": proj_id},
        )
        conn.execute(
            text("""
                INSERT INTO public.entitlement_ledger_events
                  (id, cnpj_hash, event_type, integrador_id, project_id, reason, metadata_json, created_at)
                VALUES
                  (:dxf_id, 'v1:' || repeat('a', 64), 'grant_dxf_access', :tid, NULL, 'Teste DXF', '{}'::json, now()),
                  (:paid_id, 'v1:' || repeat('a', 64), 'paid_project_right', :tid, :pid, 'Teste pago', '{}'::json, now())
            """),
            {"dxf_id": dxf_ev_id, "paid_id": paid_ev_id, "tid": tenant_id, "pid": proj_id},
        )
        conn.execute(
            text("""
                INSERT INTO public.project_identity_snapshots
                  (id, project_id, integrador_id, cnpj_hash, uc_hash, holder_doc_hash, holder_name_hash,
                   utility_company_norm, address_hash, coords_hash, entitlement_event_id, captured_at)
                VALUES (:id, :pid, :tid, 'v1:' || repeat('a', 64), 'v1:' || repeat('b', 64), 'v1:' || repeat('c', 64),
                        'v1:' || repeat('d', 64), 'cpfl', 'v1:' || repeat('e', 64), '', :ev, now())
            """),
            {"id": snap_id, "pid": proj_id, "tid": tenant_id, "ev": ev_id},
        )
        conn.execute(
            text("""
                INSERT INTO public.extraction_ledger_events
                  (id, project_id, integrador_id, cnpj_hash, extraction_type, artifact_key, entitlement_source,
                   file_sha256, file_size_bytes, uc_hash, holder_doc_hash, holder_name_hash,
                   utility_company_norm, address_hash, coords_hash, drift_fields, created_at)
                VALUES
                  (:id, :pid, :tid, 'v1:' || repeat('a', 64), 'cad_dxf', 'unifilar', 'dxf_grant',
                   repeat('f', 64), 1024, 'v1:' || repeat('b', 64), 'v1:' || repeat('c', 64), 'v1:' || repeat('d', 64),
                   'cpfl', 'v1:' || repeat('e', 64), '', '[]'::json, now()),
                  (:pdf_id, :pid, :tid, 'v1:' || repeat('a', 64), 'cad_pdf', 'unifilar', 'free_project',
                   repeat('e', 64), 2048, 'v1:' || repeat('b', 64), 'v1:' || repeat('c', 64), 'v1:' || repeat('d', 64),
                   'cpfl', 'v1:' || repeat('e', 64), '', '[]'::json, now()),
                  (:lib_id, NULL, :tid, 'v1:' || repeat('a', 64), 'library_dxf', 'UNIVERSAL_ABNT:complete', 'paid_project',
                   repeat('d', 64), 512, '', '', '', '', '', '', '[]'::json, now())
            """),
            {"id": ext_id, "pdf_id": ext_pdf_id, "lib_id": ext_lib_id, "pid": proj_id, "tid": tenant_id},
        )
        conn.execute(
            text("""
                INSERT INTO public.entitlement_consumption_signals
                  (id, entitlement_event_id, cnpj_hash, integrador_id, project_id, signal_type, signal_hash, created_at)
                VALUES (:id, :ev, 'v1:' || repeat('a', 64), :tid, :pid, 'rt_registration', 'v1:' || repeat('9', 64), now())
            """),
            {"id": sig_id, "ev": ev_id, "tid": tenant_id, "pid": proj_id},
        )

        # Trigger append-only bloqueia UPDATE, DELETE e TRUNCATE ... CASCADE nas 4 tabelas com SQLSTATE 55000.
        mutations = (
            ("entitlement_ledger_events", "UPDATE public.entitlement_ledger_events SET reason='x' WHERE id=:id", ev_id),
            ("entitlement_ledger_events", "DELETE FROM public.entitlement_ledger_events WHERE id=:id", ev_id),
            ("entitlement_ledger_events", "TRUNCATE TABLE public.entitlement_ledger_events CASCADE", ev_id),
            ("project_identity_snapshots", "UPDATE public.project_identity_snapshots SET utility_company_norm='x' WHERE id=:id", snap_id),
            ("project_identity_snapshots", "DELETE FROM public.project_identity_snapshots WHERE id=:id", snap_id),
            ("project_identity_snapshots", "TRUNCATE TABLE public.project_identity_snapshots CASCADE", snap_id),
            ("extraction_ledger_events", "UPDATE public.extraction_ledger_events SET artifact_key='x' WHERE id=:id", ext_id),
            ("extraction_ledger_events", "DELETE FROM public.extraction_ledger_events WHERE id=:id", ext_id),
            ("extraction_ledger_events", "TRUNCATE TABLE public.extraction_ledger_events CASCADE", ext_id),
            ("entitlement_consumption_signals", "UPDATE public.entitlement_consumption_signals SET signal_type='responsible_email' WHERE id=:id", sig_id),
            ("entitlement_consumption_signals", "DELETE FROM public.entitlement_consumption_signals WHERE id=:id", sig_id),
            ("entitlement_consumption_signals", "TRUNCATE TABLE public.entitlement_consumption_signals CASCADE", sig_id),
        )
        for _tbl, stmt, row_id in mutations:
            with pytest.raises(DBAPIError) as err:
                with conn.begin_nested():
                    if ":id" in stmt:
                        conn.execute(text(stmt), {"id": row_id})
                    else:
                        conn.execute(text(stmt))
            assert err.value.orig.sqlstate == "55000"

        with pytest.raises(DBAPIError, match="Livro de concessões com eventos"):
            with conn.begin_nested():
                conn.execute(text(down))

        assert "entitlement_audit_isolation" in set(conn.scalars(text(
            "SELECT policyname FROM pg_policies WHERE schemaname='public' AND tablename='audit_logs'"
        )))
        conn.execute(
            text("""
                INSERT INTO public.integradores
                  (id, nome_empresa, cnpj, plano, ativo, created_at, updated_at)
                VALUES (:id, 'Teste 012', '', 'free_dev', true, now(), now())
            """),
            {"id": tenant_id},
        )
        conn.execute(
            text("""
                INSERT INTO public.audit_logs
                  (id, integrador_id, acao, entidade, timestamp, ip, detalhes)
                VALUES (:id, :tid, 'ENTITLEMENT_GRANTED', 'entitlement_ledger', now(), '', '{}')
            """),
            {"id": str(uuid4()), "tid": tenant_id},
        )
        assert conn.scalar(
            text("SELECT count(*) FROM public.audit_logs WHERE integrador_id=:tid AND entidade='entitlement_ledger'"),
            {"tid": tenant_id},
        ) == 1

        for table in tables:
            with pytest.raises(DBAPIError) as denied:
                with conn.begin_nested():
                    conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
                    conn.exec_driver_sql(f"SELECT * FROM public.{table}")
            assert denied.value.orig.sqlstate == "42501"
            sp = conn.begin_nested()
            try:
                conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON public.{table} TO autosolar_tenant")
                conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
                conn.execute(
                    text("SELECT set_config('app.current_integrador_id', :tid, true)"),
                    {"tid": tenant_id},
                )
                assert conn.scalar(text(f"SELECT count(*) FROM public.{table}")) == 0
                assert conn.scalar(
                    text("SELECT count(*) FROM public.audit_logs WHERE integrador_id=:tid AND entidade='entitlement_ledger'"),
                    {"tid": tenant_id},
                ) == 0
            finally:
                sp.rollback()
        # Rollback implícito ao sair de engine.connect() mantém o banco limpo para os demais testes.


def test_postgres_verify_runtime_degraded_without_011_and_012(engine):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    down_012 = (root / "down" / "012_entitlement_ledger_and_access.sql").read_text(encoding="utf-8")
    with engine.connect() as conn:
        try:
            # A 013 referencia fichas da 011. Simule a ausência em ordem inversa dentro do rollback.
            conn.execute(text((root / "down" / "013_beta_invites.sql").read_text(encoding="utf-8")))
            conn.execute(text(down_012))
            conn.execute(text("DROP TABLE IF EXISTS public.admin_crm_events, public.admin_crm_cards"))
            status = database.verify_postgres_runtime(conn)
            assert status.crm_ready is False
            assert status.entitlements_ready is False
        finally:
            database.set_runtime_schema_status(None)
        # Rollback automático ao sair mantém tabelas e dados dos outros testes intactos.


@pytest.mark.parametrize("fault", [
    "DROP TABLE public.beta_interest",
    "ALTER TABLE public.beta_invites DROP COLUMN revoked_at",
    "DROP POLICY beta_private ON public.beta_invites",
    "GRANT SELECT ON public.beta_interest TO autosolar_tenant",
])
def test_beta_runtime_degrades_on_incomplete_013(engine, fault):
    with engine.connect() as conn:
        try:
            healthy = database.refresh_postgres_schema_status(conn)
            assert healthy.beta_ready and healthy.crm_ready and healthy.entitlements_ready
            conn.exec_driver_sql(fault)
            degraded = database.verify_postgres_runtime(conn)
            assert not degraded.beta_ready
            assert degraded.crm_ready and degraded.entitlements_ready
        finally:
            conn.rollback()
            database.set_runtime_schema_status(None)


def test_migration_016_private_and_reversible_without_active_factors(engine):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    from app.services import second_factor
    from fastapi import HTTPException

    filename = "016_admin_mfa.sql"
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            conn.execute(text((root / filename).read_text()))
            assert not conn.scalar(text("SELECT has_table_privilege('autosolar_tenant','user_mfa','SELECT,INSERT,UPDATE,DELETE')"))
            assert conn.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid='user_mfa'::regclass"))
            conn.execute(text("DROP POLICY admin_audit_private ON public.audit_logs"))
            assert not database.refresh_postgres_schema_status(conn).mfa_ready
            conn.execute(text((root / filename).read_text()))
            conn.execute(text((root / 'down' / filename).read_text()))
            assert conn.scalar(text("SELECT to_regclass('public.transactional_emails') IS NOT NULL"))
            assert not database.refresh_postgres_schema_status(conn).mfa_ready
            with Session(conn) as db, pytest.raises(HTTPException) as error:
                second_factor.check_schema(db)
            assert error.value.status_code == 503 and "016" in error.value.detail
            conn.execute(text((root / filename).read_text()))
            assert database.refresh_postgres_schema_status(conn).mfa_ready
        finally:
            tx.rollback()


def test_postgres_mfa_login_export_and_erasure(engine, monkeypatch, tmp_path):
    from test_privacy_rights import ALL, PASSWORD, RIGHTS, account, assert_bundle, receipts
    from test_admin_mfa import LOGIN, enroll
    from app.core.config import settings
    from app.models.integrador import UserMfa

    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
    client, user, proof = account()
    _, key, codes = enroll(client, PASSWORD, monkeypatch)
    login = {"email": user["email"], "password": PASSWORD, "code": codes[0]}
    assert client.post(LOGIN, json=login).status_code == 200
    assert client.post(LOGIN, json=login).status_code == 401
    bundle = assert_bundle(client.post(RIGHTS + "/export", json=proof), user)
    assert key not in str(bundle) and all(code not in str(bundle) for code in codes)
    assert client.post(RIGHTS + "/delete", json=dict(proof, confirmation=ALL)).status_code == 204
    with Session(engine) as db:
        assert db.get(UserMfa, user["usuario_id"]) is None
        assert set(db.scalars(text("SELECT kind FROM transactional_emails WHERE subject_id=:uid"),
                              {"uid": user["usuario_id"]})) == {"created", "deleted"}
        assert len(receipts(db, user["usuario_id"])) == 3


def test_utility_pauses_tenant_can_read_but_not_change(engine):
    with engine.connect() as conn:
        conn.execute(text("INSERT INTO utility_pauses VALUES ('CPFL Paulista') ON CONFLICT DO NOTHING"))
        conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
        assert conn.scalar(text("SELECT count(*) FROM utility_pauses WHERE utility_key='CPFL Paulista'")) == 1
        assert not conn.scalar(text(
            "SELECT has_table_privilege(current_user, 'public.utility_pauses', 'INSERT,UPDATE,DELETE,TRUNCATE')"
        ))


def test_utility_patch_postgres_separate_role_and_atomic_audit(engine, monkeypatch):
    """O PATCH real precisa sair da conexão de tenant sem mudar sua role."""
    from app.api.v1 import admin_utilities
    from app.models.audit_log import AuditLog
    from app.models.normas import UtilityPause
    from test_admin_panel import _create_project, _register, _set_roles

    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    key = "CPFL Paulista"
    url = f"/api/admin/utility-flags/{key}"
    headers = {"X-Requested-With": "XMLHttpRequest"}
    identity = text("SELECT current_user, pg_backend_pid()")
    requests, writes = [], []
    rate_limit = admin_utilities.enforce_admin_rate_limit
    audit = admin_utilities.record_audit_log
    fail_audit = False

    def observe_request(db, **kwargs):
        requests.append(db.execute(identity).one())
        rate_limit(db, **kwargs)

    def observe_write(db, **kwargs):
        writes.append(db.execute(identity).one())
        entry = audit(db, **kwargs)
        if fail_audit:
            # A pausa já foi escrita. Force uma violação NOT NULL no INSERT real da auditoria.
            assert db.get(UtilityPause, key) is not None
            entry.acao = None
        return entry

    monkeypatch.setattr(admin_utilities, "enforce_admin_rate_limit", observe_request)
    monkeypatch.setattr(admin_utilities, "record_audit_log", observe_write)

    def client():
        return TestClient(app, base_url="https://testserver", client=(f"2001:db8::{uuid4().hex[:4]}", 50000))

    with client() as admin, client() as tenant:
        actor = _register(admin, empresa="Operação PG", email=f"{uuid4()}@example.org")["user"]
        _register(tenant, empresa="Integrador PG", email=f"{uuid4()}@example.org")
        uid = actor["usuario_id"]
        _set_roles(engine, uid, role="admin", platform_role="platform_admin")

        def events():
            with Session(engine) as db:
                return sorted(db.scalars(select(AuditLog.acao).where(
                    AuditLog.usuario_id == uid, AuditLog.integrador_id == actor["integrador_id"],
                    AuditLog.entidade == "concessionaria", AuditLog.entidade_id == key,
                )))

        try:
            project = _create_project(tenant, utility=key)
            path = f"/api/v1/projects/{project['id']}"
            assert tenant.get(path).status_code == 200
            assert admin.patch(url, headers=headers, json={"enabled": False}).status_code == 200
            blocked = tenant.get(path)
            assert blocked.status_code == 423 and key in blocked.json()["detail"]
            assert events() == ["ADMIN_UTILITY_DISABLED"]

            assert admin.patch(url, headers=headers, json={"enabled": True}).status_code == 200
            assert tenant.get(path).status_code == 200
            expected = ["ADMIN_UTILITY_DISABLED", "ADMIN_UTILITY_ENABLED"]
            assert events() == expected

            fail_audit = True
            with pytest.raises(IntegrityError) as error:
                admin.patch(url, headers=headers, json={"enabled": False})
            assert error.value.orig.sqlstate == "23502"
            assert error.value.orig.diag.table_name == "audit_logs"
            assert tenant.get(path).status_code == 200
            assert events() == expected
            assert len(requests) == len(writes) == 3
            for (role, pid), (writer, writer_pid) in zip(requests, writes, strict=True):
                assert role == "autosolar_tenant"
                assert writer != role and writer_pid != pid
        finally:
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM utility_pauses WHERE utility_key=:key"), {"key": key})
                conn.execute(text("UPDATE usuarios SET platform_role=NULL WHERE id=:uid"), {"uid": uid})


def test_project_review_postgres_api_and_rls(engine, monkeypatch):
    from app.models.project_review import ProjectReviewEvent
    from test_admin_panel import _create_project, _register

    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    headers = {"X-Requested-With": "XMLHttpRequest"}
    def client():
        return TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 5000))

    with client() as a, client() as b:
        owner = _register(a, empresa="Revisão A", email=f"{uuid4()}@example.org")["user"]
        outsider = _register(b, empresa="Revisão B", email=f"{uuid4()}@example.org")["user"]
        p = _create_project(a)
        url = f"/api/v1/projects/{p['id']}/review"
        v = {"version": p["versao"]}
        assert a.post(url + "/comments", json={**v, "body": "interno"}, headers=headers).status_code == 204
        for _ in range(2):
            assert a.post(url + "/approval", json=v, headers=headers).status_code == 204
        timeline = a.get(url).json()
        assert [e["kind"] for e in timeline["events"]] == ["approval", "comment", "CREATE_PROJECT"]
        assert timeline["events"][1]["body"] == "interno"
        assert b.get(url).status_code == 404
        assert b.post(url + "/approval", json=v, headers=headers).status_code == 404
        with Session(engine) as db:
            uid, tenant = outsider["usuario_id"], outsider["integrador_id"]
            database.apply_postgres_rls_context(db, tenant, user_id=uid)
            assert db.scalar(text("SELECT current_user")) == "autosolar_tenant"
            assert db.scalar(select(ProjectReviewEvent.id).where(ProjectReviewEvent.project_id == p["id"])) is None
            for cid, actor in [(tenant, uid), (owner["integrador_id"], owner["usuario_id"])]:
                db.add(ProjectReviewEvent(integrador_id=cid, usuario_id=actor, project_id=p["id"],
                                          kind="comment", version=p["versao"], body="indevido"))
                with pytest.raises(DBAPIError, match="row-level security"):
                    db.flush()
                db.rollback()


def test_statement_timeout_scoped_to_tenant_transaction(engine, monkeypatch):
    monkeypatch.setattr(database.settings, "db_tenant_statement_timeout_ms", 12345)
    with engine.connect() as conn:
        with conn.begin():
            conn.exec_driver_sql("SET LOCAL statement_timeout = 0")
            database._set_tenant(conn, "teste", "admin")
            assert conn.exec_driver_sql("SHOW statement_timeout").scalar_one() == "12345ms"
        with conn.begin():
            conn.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
            database._set_tenant(conn, "teste", "admin")
            assert conn.exec_driver_sql("SHOW statement_timeout").scalar_one() == "2s"


@pytest.fixture
def local_data_api_engine(request):
    # Antes de init_db, inclusive das migrations da fixture compartilhada.
    from sqlalchemy.engine import make_url

    url = make_url(database.normalize_database_url(os.environ["AUTOSOLAR_TEST_POSTGRES_URL"]))
    if url.host != "127.0.0.1" or url.query or url.database != "postgres":
        pytest.fail("Data API exige o PostgreSQL descartável local da suíte")
    return request.getfixturevalue("engine")


def test_data_api_denied(local_data_api_engine):
    """Dois papéis reais, banco local, Storage sintético. Tudo sofre rollback."""
    policy = Path(__file__).resolve().parents[1] / "security/data_api.sql"
    with local_data_api_engine.connect() as conn:
        run = conn.exec_driver_sql

        def denied(statement):
            with pytest.raises(DBAPIError) as error, conn.begin_nested():
                run(statement)
            assert error.value.orig.sqlstate == "42501", statement

        # Controle positivo: os papéis inicialmente conseguem ler e gravar.
        run("""
            CREATE ROLE anon NOLOGIN;
            CREATE ROLE authenticated NOLOGIN;
            CREATE SCHEMA storage;
            GRANT USAGE ON SCHEMA storage, public TO anon, authenticated;
            CREATE TABLE storage.buckets (id text PRIMARY KEY, public boolean NOT NULL);
            CREATE TABLE storage.objects (id text PRIMARY KEY, bucket_id text);
            INSERT INTO storage.buckets VALUES ('autosolar-private', false);
            INSERT INTO storage.objects VALUES ('fixture', 'autosolar-private');
            CREATE TABLE public.probe (id text);
            INSERT INTO public.probe VALUES ('fixture');
            CREATE VIEW public.probe_view AS SELECT * FROM public.probe;
            CREATE FUNCTION public.probe_read() RETURNS text LANGUAGE sql SECURITY DEFINER
                AS 'SELECT id FROM public.probe LIMIT 1';
            CREATE FUNCTION public.probe_write() RETURNS void LANGUAGE sql SECURITY DEFINER
                AS 'DELETE FROM public.probe';
            GRANT ALL ON ALL TABLES IN SCHEMA public, storage TO PUBLIC, anon, authenticated;
            GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO PUBLIC, anon, authenticated;
            GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO PUBLIC, anon, authenticated;
        """)
        for role in ("anon", "authenticated"):
            with conn.begin_nested() as control:
                run(f"SET LOCAL ROLE {role}")
                assert run("SELECT public.probe_read()").scalar_one() == "fixture"
                assert run("SELECT id FROM public.probe_view").scalar_one() == "fixture"
                assert run("SELECT id FROM storage.objects").scalar_one() == "fixture"
                assert run("DELETE FROM storage.objects").rowcount == 1
                run("SELECT public.probe_write()")
                assert run("SELECT count(*) FROM public.probe").scalar_one() == 0
                control.rollback()

        # A sentinela pública não pode passar silenciosamente.
        with pytest.raises(DBAPIError, match="Bucket público"), conn.begin_nested():
            run("UPDATE storage.buckets SET public = true")
            conn.execute(text(policy.read_text(encoding="utf-8")))
        for _ in range(2):
            conn.execute(text(policy.read_text(encoding="utf-8")))

        relations = run("""
            SELECT c.oid, format('%%I.%%I', n.nspname, c.relname), c.relkind,
                   c.relrowsecurity, c.relforcerowsecurity,
                   (SELECT quote_ident(attname) FROM pg_attribute WHERE attrelid=c.oid
                    AND attnum > 0 AND NOT attisdropped ORDER BY attnum LIMIT 1)
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname IN ('public','storage') AND c.relkind IN ('r','p','v')
        """).all()
        assert {'public.projects', 'public.probe_view', 'storage.objects', 'storage.buckets'} <= {
            row[1] for row in relations
        }
        for role in ("anon", "authenticated"):
            run(f"SET LOCAL ROLE {role}")
            assert run("SELECT current_user").scalar_one() == role
            for oid, name, kind, enabled, forced, col in relations:
                if kind != "v":
                    assert enabled and forced, name
                assert not run("""
                    SELECT has_table_privilege(%s::oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                        OR has_any_column_privilege(%s::oid, 'SELECT,INSERT,UPDATE,REFERENCES')
                """, (oid, oid)).scalar_one(), name
                denied(f"SELECT * FROM {name}")
                denied(f"INSERT INTO {name} DEFAULT VALUES")
                denied(f"UPDATE {name} SET {col} = DEFAULT")
                denied(f"DELETE FROM {name}")
            assert not run("""
                SELECT oid::regprocedure FROM pg_proc WHERE pronamespace='public'::regnamespace
                AND has_function_privilege(oid,'EXECUTE')
            """).all()
            denied("SELECT public.probe_read()")
            denied("SELECT public.probe_write()")
            denied("SELECT nextval('public.autosolar_project_code_seq')")
            run("RESET ROLE")
        assert run("SELECT id FROM public.probe").scalar_one() == "fixture"
        assert run("SELECT id FROM storage.objects").scalar_one() == "fixture"

        # Isole a segunda barreira: ACL reaberta e política permissiva simulada.
        for name in ("public.probe", "storage.objects", "storage.buckets"):
            run(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {name} TO anon, authenticated")
            run(f"CREATE POLICY wide_open ON {name} USING (true) WITH CHECK (true)")
            for role in ("anon", "authenticated"):
                run(f"SET LOCAL ROLE {role}")
                assert not run(f"SELECT * FROM {name}").all()
                assert run(f"UPDATE {name} SET id = 'changed'").rowcount == 0
                assert run(f"DELETE FROM {name}").rowcount == 0
                denied(f"INSERT INTO {name} (id) VALUES ('blocked')")
                run("RESET ROLE")
