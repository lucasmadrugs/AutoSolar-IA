"""Controles operacionais. Nenhuma conexão de rede, mesmo nos casos de recusa."""
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import make_url

from app.core import database

ROOT = Path(__file__).resolve().parents[2]
REMOTE = "postgresql://db.example.invalid/test"


@pytest.mark.parametrize("target", [REMOTE, "postgresql://127.0.0.1/test?host=db.example.invalid"])
def test_init_refuses_before_connect(monkeypatch, target):
    engine = Mock(url=make_url(target))
    engine.begin.side_effect = AssertionError("Tentou abrir conexão")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(RuntimeError, match="backup"):
        database.init_db()
    engine.begin.assert_not_called()


@pytest.mark.parametrize(("variable", "value"), [
    ("PGHOST", "other.example.invalid"),
    ("PGPORT", "6543"),
    ("PGDATABASE", "other_db"),
    ("PGHOSTADDR", "192.0.2.1"),
    ("PGSERVICE", "other_service"),
])
def test_libpq_override_refused_before_prompt_or_connect(monkeypatch, variable, value):
    # Mesmo que o operador esteja pronto para confirmar o alvo nominal.
    prompt = Mock(side_effect=[
        datetime.now(timezone.utc).date().isoformat(),
        "APLICAR DDL db.example.invalid:5432/test",
    ])
    engine = Mock(url=make_url(REMOTE))
    engine.begin.side_effect = AssertionError("Tentou abrir conexão")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", prompt)
    monkeypatch.setenv(variable, value)
    with pytest.raises(RuntimeError, match="DDL bloqueado"):
        database.init_db()
    prompt.assert_not_called()
    engine.begin.assert_not_called()


def test_supabase_sql_refuses_before_connect(monkeypatch):
    cli = runpy.run_path(str(ROOT / "scripts/conectar_supabase.py"))
    connect = Mock(side_effect=AssertionError("Tentou abrir conexão"))
    monkeypatch.setattr(cli["psycopg"], "connect", connect)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(RuntimeError, match="backup"):
        cli["apply_sql_migrations"](REMOTE)
    connect.assert_not_called()


def test_ddl_requires_current_backup_and_typed_target(monkeypatch):
    from app.core.ddl_guard import ddl_guard

    today = datetime.now(timezone.utc).date().isoformat()
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    for answers in (["2000-01-01"], [today, "sim"]):
        feed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda _: next(feed))
        with pytest.raises(RuntimeError, match="backup"), ddl_guard(REMOTE):
            pytest.fail("Autorização incompleta")
    feed = iter([today, "APLICAR DDL db.example.invalid:5432/test"])
    with ddl_guard(REMOTE), ddl_guard(make_url(REMOTE)):
        pass
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(RuntimeError, match="backup"), ddl_guard(REMOTE):
        pytest.fail("Confirmação reutilizada")


def test_sqlite_and_literal_loopback_need_no_prompt():
    from app.core.ddl_guard import ddl_guard

    with ddl_guard("sqlite:///:memory:"), ddl_guard("postgresql://127.0.0.1/test"):
        pass


@pytest.fixture
def local_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.main import app

    engine = create_engine(f"sqlite:///{tmp_path / 'schema.db'}")
    database.Base.metadata.create_all(engine)

    def override():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, override)
    yield TestClient(app, raise_server_exceptions=False), engine
    engine.dispose()


@pytest.mark.parametrize("table", ["admin_crm_cards", "entitlement_ledger_events", "beta_invites", "beta_interest"])
def test_readiness_tracks_missing_schema_and_recovery(local_api, table):
    client, engine = local_api
    assert client.get("/health").json() == {"status": "ok"}
    with engine.begin() as conn:
        conn.exec_driver_sql(f"DROP TABLE {table}")
    for url in ("/health", "/ready"):
        result = client.get(url)
        assert result.status_code == 503
        assert result.json() == {"status": "unavailable"}
    assert client.get("/live").json() == {"status": "ok"}
    database.Base.metadata.create_all(engine)
    assert client.get("/ready").status_code == 200


def test_beta_missing_is_named_and_does_not_write(local_api):
    from sqlalchemy import text

    client, engine = local_api
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE beta_interest")
    data = dict(name="Solar", contact="Teste", city="Campinas", uf="SP",
                email="teste@example.org", utilities=["CPFL"], consent=True)
    result = client.post("/api/v1/auth/waitlist", json=data)
    assert result.status_code == 503 and "013" in result.text
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM admin_crm_cards")) == 0


def test_liveness_without_database(local_api, monkeypatch):
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session

    client, _ = local_api
    # Bloqueia também um acesso fora da dependência sobrescrita pela fixture.
    session = Mock(side_effect=AssertionError("Sessão em /live"))
    connect = Mock(side_effect=AssertionError("Conexão em /live"))
    monkeypatch.setattr(Session, "__init__", session)
    monkeypatch.setattr(Engine, "connect", connect)
    result = client.get("/live")
    session.assert_not_called()
    connect.assert_not_called()
    assert result.status_code == 200
    assert result.json() == {"status": "ok"}
    assert "no-store" in result.headers["cache-control"]
    assert "set-cookie" not in result.headers


@pytest.mark.parametrize("path", ["/health", "/ready"])
def test_probe_read_only_and_sanitized_on_connection_failure(local_api, monkeypatch, path):
    from sqlalchemy import event

    client, engine = local_api

    @event.listens_for(engine, "checkout")
    def only_reads(connection, *_):
        connection.execute("PRAGMA query_only = ON")

    healthy = client.get(path)
    assert healthy.status_code == 200
    assert healthy.json() == {"status": "ok"}
    assert "no-store" in healthy.headers["cache-control"]

    failed = Mock(side_effect=RuntimeError("detalhe interno"))
    monkeypatch.setattr(engine, "connect", failed)
    result = client.get(path)
    failed.assert_called()
    assert result.status_code == 503
    assert result.json() == {"status": "unavailable"}
    assert "detalhe interno" not in result.text
    assert "no-store" in result.headers["cache-control"]
    assert "set-cookie" not in result.headers


def test_boot_never_creates_or_seeds_sqlite(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, inspect
    from sqlalchemy.orm import sessionmaker
    import app.main as main

    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(engine))
    monkeypatch.setattr(main, "SessionLocal", database.SessionLocal, raising=False)
    with TestClient(main.app) as client:
        assert client.get("/live").status_code == 200
        assert not inspect(engine).get_table_names()
        assert client.get("/health").status_code == 503
    engine.dispose()


@pytest.mark.parametrize("env, origin", [
    ("development", "*"), ("test", "null"), ("test", "https://*.example.org"),
    ("staging", "http://demo.example.org"), ("production", "https://demo.example.org:"),
    ("test", "https://app.example.org/path"), ("test", "https://app.example.org@fake.example.org"),
])
def test_only_explicit_origins_in_every_environment(env, origin):
    from app.core.config import Settings

    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(_env_file=None, app_env=env, cors_origins=origin)


def test_preflight_only_allows_exact_frontend(local_api):
    from app.core.config import settings

    client, _ = local_api
    allowed = settings.cors_origins_list[0]
    for origin in (allowed, "https://fake.example.org", "null", "https://app.example.org.evil.invalid"):
        response = client.options("/api/v1/projects", headers={
            "Origin": origin, "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type,x-project-version,x-mutation-id",
        })
        if origin == allowed:
            assert response.status_code == 200
            assert response.headers["access-control-allow-origin"] == allowed
            assert response.headers["access-control-allow-credentials"] == "true"
        else:
            assert response.status_code == 400
            assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("cookie", ["autosolar_access_token", "autosolar_refresh_token"])
def test_cookie_writes_require_one_explicit_trusted_origin(local_api, cookie, method):
    from app.core.config import settings

    client, _ = local_api
    client.headers.pop("origin", None)
    client.cookies.set(cookie, "synthetic")
    allowed = settings.cors_origins_list[0]
    path = "/api/v1/auth/logout"
    for headers in ({}, {"Origin": "null"}, {"Origin": "https://evil.invalid"},
                    {"Origin": "https://evil.invalid", "Sec-Fetch-Site": "same-origin"},
                    [("Origin", allowed), ("Origin", "https://evil.invalid")]):
        result = client.request(method, path, headers=headers)
        assert result.status_code == 403 and "CSRF" in result.text
        assert "set-cookie" not in result.headers
    assert client.get("/live").status_code == 200
    assert client.request(method, path, headers={"Origin": allowed}).status_code != 403


def test_bearer_only_has_no_cookie_csrf_requirement(local_api):
    client, _ = local_api
    client.headers.pop("origin", None)
    response = client.post("/api/v1/projects", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401


def test_login_rejects_untrusted_origin_before_setting_cookie(local_api):
    client, _ = local_api
    response = client.post("/api/v1/auth/login", headers={"Origin": "https://evil.invalid"}, json={})
    assert response.status_code == 403 and "CSRF" in response.text


def test_inventory_covers_excluded_backend_settings():
    from app.core.config import Settings

    inventory = ROOT / "docs/seguranca/inventario-segredos.md"
    assert inventory.is_file()
    text = inventory.read_text(encoding="utf-8")
    for name, field in Settings.model_fields.items():
        if field.exclude:
            assert field.repr is False
            assert f"`{name.upper()}`" in text
