"""Executar somente em PostgreSQL descartável com AUTOSOLAR_TEST_POSTGRES_URL."""
import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core import database
from app.main import app

pytestmark = pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL de teste não configurado")


@pytest.fixture
def engine(monkeypatch):
    engine = create_engine(database.normalize_database_url(os.environ["AUTOSOLAR_TEST_POSTGRES_URL"]),
                           pool_size=1, max_overflow=0)
    assert engine.dialect.name == "postgresql"
    monkeypatch.setattr(database, "engine", engine)
    try:
        database.init_db()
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
    client = TestClient(app, base_url="https://testserver")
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
        editor_path = f"/api/projetos/{ids[-1][1]}/diagrama/editor"
        manifest = client.get(editor_path).json()
        result = client.put(editor_path, json={
            "revisao": 0, "variante": manifest["variante"],
            "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Estudo"}}},
        })
        assert result.status_code == 200 and result.json()["revisao"] == 1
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
        assert db.scalars(text("SELECT projeto_id FROM projeto_diagrama_overrides")).all() == [pb]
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
