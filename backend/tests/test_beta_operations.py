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
