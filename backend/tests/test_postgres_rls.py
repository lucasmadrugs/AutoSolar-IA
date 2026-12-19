"""Executar somente em PostgreSQL descartável com AUTOSOLAR_TEST_POSTGRES_URL."""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core import database
from app.main import app


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL de teste não configurado")
def test_rls_postgres(monkeypatch):
    engine = create_engine(database.normalize_database_url(os.environ["AUTOSOLAR_TEST_POSTGRES_URL"]),
                           pool_size=1, max_overflow=0)
    assert engine.dialect.name == "postgresql"
    monkeypatch.setattr(database, "engine", engine)
    database.init_db()
    database.init_db()

    def test_db():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    client = TestClient(app)
    ids = []
    for _ in range(2):
        email = f"{uuid4()}@example.org"
        login = {"email": email, "password": "TesteSolar123"}
        registration = client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                                   json={**login, "nome_empresa": "Solar", "nome_usuario": "Teste"})
        assert registration.status_code == 201, registration.text
        tenant = registration.json()["user"]["integrador_id"]
        assert client.post("/api/v1/auth/login", json=login).status_code == 200
        assert client.post("/api/v1/auth/refresh").status_code == 200
        response = client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json={
            "client_name": "Cliente Solar", "installation_address": "Rua do Sol, 10",
            "utility_company": "CPFL", "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        })
        assert response.status_code == 201, response.text
        ids.append((tenant, response.json()["id"]))

    (a, pa), (b, pb) = ids
    with Session(engine) as db:
        database.apply_postgres_rls_context(db, a, "admin")
        for _ in range(2):
            assert db.scalar(text("SELECT current_user")) == "autosolar_tenant"
            assert db.scalars(text("SELECT id FROM projects")).all() == [pa]
            assert db.scalars(text("SELECT DISTINCT integrador_id FROM audit_logs")).all() == [a]
            assert db.scalars(text("SELECT id FROM integradores")).all() == [a]
            assert db.execute(text("DELETE FROM projects WHERE id=:id"), {"id": pb}).rowcount == 0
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
    with Session(engine) as db:
        database.apply_postgres_rls_context(db, b, "admin")
        assert db.scalars(text("SELECT id FROM projects")).all() == [pb]
    client.close()
    engine.dispose()
