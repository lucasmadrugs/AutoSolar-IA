"""Controles operacionais. Nenhuma conexão de rede, mesmo nos casos de recusa."""
import runpy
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


def test_supabase_sql_refuses_before_connect(monkeypatch):
    cli = runpy.run_path(str(ROOT / "scripts/conectar_supabase.py"))
    connect = Mock(side_effect=AssertionError("Tentou abrir conexão"))
    monkeypatch.setattr(cli["psycopg"], "connect", connect)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(RuntimeError, match="backup"):
        cli["apply_sql_migrations"](REMOTE)
    connect.assert_not_called()


def test_ddl_requires_current_backup_and_typed_target(monkeypatch):
    from datetime import datetime, timezone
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
    client, engine = local_api
    failed = Mock(side_effect=RuntimeError("detalhe interno"))
    monkeypatch.setattr(engine, "connect", failed)
    assert client.get("/live").status_code == 200
    failed.assert_not_called()
    result = client.get("/health")
    assert result.status_code == 503 and "detalhe interno" not in result.text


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
