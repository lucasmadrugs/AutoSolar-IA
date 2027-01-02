"""Planos reproduzíveis com pytest -s, sem depender do relógio para aprovar."""
import os
from pathlib import Path
from statistics import median

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.core import database

SQL = Path(__file__).resolve().parents[1] / "migrations/sql"
MIGRATION = "019_project_lookup.sql"

# Recorte da listagem de projects.py, preservando largura, join e ordenação.
LIST = """
    SELECT p.*, a.etapa_atual, a.data_instalacao FROM projects p
    LEFT JOIN projeto_acompanhamento a ON a.projeto_id = p.id
    WHERE p.integrador_id = 'empresa-7'
"""
QUERIES = {
    "lista": LIST + " ORDER BY p.created_at DESC",
    "filtro": LIST + " AND p.utility_company IN ('rede-3','rede-4') ORDER BY p.created_at DESC",
    "id": "SELECT * FROM projects WHERE id = md5('307') AND integrador_id = 'empresa-7'",
}


def measure(conn):
    results = {}
    for name, query in QUERIES.items():
        rows = conn.exec_driver_sql(query).all()
        samples = [conn.exec_driver_sql("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query).scalar_one()[0]
                   for _ in range(5)]
        plan = samples[-1]["Plan"]
        blocks = plan["Local Hit Blocks"] + plan["Local Read Blocks"]
        print(name, len(rows), median(s["Execution Time"] for s in samples), blocks, list(nodes(plan)))
        results[name] = rows, blocks, list(nodes(plan))
    return results


def nodes(plan):
    yield plan.get("Index Name", plan["Node Type"])
    for child in plan.get("Plans", []):
        yield from nodes(child)


def test_project_lookup_postgres():
    url = os.getenv("AUTOSOLAR_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("PostgreSQL descartável não configurado")
    target = make_url(database.normalize_database_url(url))
    assert target.host == "127.0.0.1" and not target.query and target.get_backend_name() == "postgresql"
    engine = create_engine(target)
    with engine.connect() as conn:
        conn.exec_driver_sql("""
            SET LOCAL search_path = pg_temp, pg_catalog;
            CREATE TEMP TABLE projects (
                id varchar(36) PRIMARY KEY, integrador_id varchar(36), utility_company varchar(60),
                created_at timestamptz, payload text
            );
            CREATE TEMP TABLE projeto_acompanhamento (
                projeto_id varchar(36) UNIQUE, etapa_atual text, data_instalacao date
            );
            INSERT INTO projects SELECT md5(i::text), 'empresa-' || (mod(i,100)),
                'rede-' || (mod(i / 100,20)), now() - i * interval '1 minute', repeat('x', 512)
                FROM generate_series(1, 50000) AS i;
            INSERT INTO projeto_acompanhamento SELECT md5(i::text), 'teste', current_date
                FROM generate_series(1, 50000, 2) AS i;
            CREATE INDEX ix_projects_integrador_id ON projects(integrador_id);
            CREATE INDEX ix_projects_utility_company ON projects(utility_company);
            ANALYZE projects;
            ANALYZE projeto_acompanhamento;
        """)
        before = measure(conn)
        for _ in range(2):
            conn.exec_driver_sql((SQL / MIGRATION).read_text().replace("public.", "pg_temp."))
        after = measure(conn)
        for name in QUERIES:
            assert before[name][0] == after[name][0]
        assert len(after["filtro"][0]) == 50
        assert "ix_projects_integrador_utility" in after["filtro"][2]
        assert after["filtro"][1] < before["filtro"][1]
        for _ in range(2):
            conn.exec_driver_sql((SQL / "down" / MIGRATION).read_text().replace("public.", "pg_temp."))
        assert conn.exec_driver_sql("SELECT to_regclass('pg_temp.ix_projects_integrador_utility')").scalar_one() is None
    engine.dispose()


def test_pool_and_connect_timeout_postgres_only(monkeypatch):
    monkeypatch.setattr(database, "create_engine", lambda url, **options: options)
    settings = database.settings
    monkeypatch.setattr(settings, "database_url", "postgresql://127.0.0.1/test")
    monkeypatch.setattr(settings, "db_pool_size", 3)
    monkeypatch.setattr(settings, "db_max_overflow", 0)
    monkeypatch.setattr(settings, "db_pool_timeout_seconds", 8)
    monkeypatch.setattr(settings, "db_connect_timeout_seconds", 6)
    options = database._build_engine()
    assert options["pool_size"] == 3 and options["max_overflow"] == 0
    assert options["pool_timeout"] == 8 and options["pool_pre_ping"]
    assert options["connect_args"] == {"connect_timeout": 6}
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    options = database._build_engine()
    assert "pool_size" not in options and options["connect_args"] == {"check_same_thread": False}
