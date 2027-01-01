"""Exercita o comando completo em processos sem configuração herdada."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from uuid import uuid4

import pytest

from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/seed_homologacao.py"


@pytest.fixture
def seed():
    name = uuid4().hex
    folder = Path(f"/tmp/autosolar-172-{os.getuid()}-{name}")
    assert not folder.exists()

    def run(env):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--nome", name],
            env=env, capture_output=True, text=True, timeout=120,
        )

    yield folder, run
    if folder.is_dir() and not folder.is_symlink():
        shutil.rmtree(folder)


@pytest.mark.parametrize("env", [
    {}, {"APP_ENV": "production"}, {"APP_ENV": "staging"},
    *[{"APP_ENV": "test", key: "postgresql://sentinela.invalid/recusar"}
      for key in ("DATABASE_URL", "TEST_POSTGRES_URL", "AUTOSOLAR_TEST_POSTGRES_URL", "SUPABASE_URL")],
])
def test_refuses_before_creating_any_files(seed, env):
    folder, run = seed
    result = run(env)
    assert result.returncode != 0 and "Recusado" in result.stderr
    assert "sentinela" not in result.stderr + result.stdout
    assert not folder.exists()


def test_refuses_foreign_directory(seed):
    folder, run = seed
    folder.mkdir(mode=0o700)
    db = folder / "teste.db"
    db.write_bytes(b"sentinela")
    assert run({"APP_ENV": "test"}).returncode != 0
    assert db.read_bytes() == b"sentinela"


def test_recreate_and_repeat(seed):
    folder, run = seed
    previous = None
    for attempt in range(2):
        if attempt:
            shutil.rmtree(folder)
        result = run({"APP_ENV": "test"})
        assert result.returncode == 0, result.stderr
        assert folder.stat().st_mode & 0o077 == 0
        for file in ("jwt", "senha.txt"):
            assert (folder / file).read_text() not in result.stdout + result.stderr
        path = folder / "teste.db"
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT count(*) FROM integradores").fetchone() == (1,)
            assert db.execute("SELECT count(*) FROM usuarios").fetchone() == (1,)
            assert db.execute("SELECT count(*) FROM clientes").fetchone() == (len(CONCESSIONARIAS_CAD_RULES),)
            rows = db.execute("""
                SELECT p.utility_company, p.cliente_id, p.id, p.system_power_kwp
                FROM projects p JOIN clientes c ON c.id=p.cliente_id AND c.integrador_id=p.integrador_id
                JOIN usuarios u ON u.integrador_id=p.integrador_id AND u.id=p.updated_by
                WHERE p.system_power_kwp > 0 AND length(p.engineering_result)>2
                ORDER BY p.utility_company
            """).fetchall()
            assert [r[0] for r in rows] == sorted(CONCESSIONARIAS_CAD_RULES)
            assert len({r[1] for r in rows}) == len(rows)
            assert db.execute("SELECT count(*) FROM projects").fetchone() == (len(rows),)
            assert not db.execute("SELECT 1 FROM clientes WHERE nome LIKE 'Cliente fictício%'").fetchone()
        snapshot = [(r[0], r[3]) for r in rows]
        if previous:
            assert snapshot == previous
        previous = snapshot
        digest = hashlib.sha256(path.read_bytes()).digest()
        assert run({"APP_ENV": "test"}).returncode == 0
        assert hashlib.sha256(path.read_bytes()).digest() == digest
