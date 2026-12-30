"""Prova de aceite pelo contrato HTTP real, sem cliente adaptado."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core import database
from app.core.auth import hash_password
from app.core.beta import beta
from app.main import app
from app.models.beta import BetaInvite
from app.models.integrador import Integrador, Usuario
from app.services.rate_limit_service import hash_security_identifier
from test_admin_panel import env, _create_project
from test_postgres_rls import engine

AUTH = "/api/v1/auth"
REG = dict(nome_empresa="Solar", nome_usuario="Pessoa", email="pessoa@example.org", password="FraseSolar2026!")
HEADERS = {"X-Declaracao": "documentos-versionados", "User-Agent": "Teste/1"}
ROOT = Path(__file__).resolve().parents[2]


def public_documents():
    source = ROOT / "frontend/src/legal/documents.json"
    assert source.is_file()
    docs = json.loads(source.read_text())
    assert set(docs) == {"terms", "privacy", "beta"}
    return docs


def confirmations():
    return [
        dict(document=name, version=doc["version"], accepted=True, sha256=sha256(
            "\n\n".join([doc["title"], *[s for section in doc["sections"] for s in section]]).encode()
        ).hexdigest())
        for name, doc in public_documents().items()
    ]


def test_privacy_covers_local_invoice_reading_and_matches_server():
    from app.services.legal_acceptance import CURRENT

    privacy = public_documents()["privacy"]
    disclosure = next((body for title, body in privacy["sections"] if "faturas" in title.lower()), "")
    assert "não enviamos" in disclosure.lower() and "IA externa" in disclosure
    assert "OpenAI" in disclosure and "OCR" in disclosure and "manual" in disclosure
    assert {item["document"]: (item["version"], item["sha256"]) for item in confirmations()} == CURRENT


def test_unpublished_privacy_digest_cannot_be_replayed(client, env):
    # A minuta anterior tinha a mesma versão e omitia o tratamento de faturas.
    docs = confirmations()
    privacy = next(item for item in docs if item["document"] == "privacy")
    privacy["sha256"] = "1c4bf68d7b79ba0b8f5d31bf2f9628a37ead851b9778546186f17e02d8870daa"
    result = client.post(AUTH + "/register", headers=HEADERS, json=dict(REG, acceptances=docs))
    assert result.status_code == 409
    with env.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM usuarios")) == 0
        assert conn.scalar(text("SELECT count(*) FROM legal_acceptances")) == 0


@pytest.fixture
def client(env, monkeypatch):
    monkeypatch.setattr(beta, "beta_closed", False)
    monkeypatch.setattr(beta, "auth_captcha_disabled_local", True)
    return TestClient(app, client=("198.51.100.8", 5000))


def receipts(engine, user):
    with engine.connect() as conn:
        return conn.execute(text("SELECT * FROM legal_acceptances WHERE usuario_id=:u"), {"u": user}).mappings().all()


def test_old_header_alone_never_creates_account(client, env):
    result = client.post(AUTH + "/register", headers={"X-Declaracao": "privacidade-v1"}, json=REG)
    assert result.status_code == 422
    assert REG["password"] not in result.text
    with Session(env) as db:
        assert db.scalar(select(func.count()).select_from(Integrador)) == 0
        assert db.scalar(select(func.count()).select_from(Usuario)) == 0


def test_invitation_and_receipts_are_atomic(client, env, monkeypatch):
    from app.services.beta_access import digest
    from app.models.beta import utcnow
    from datetime import timedelta

    old = legacy_user(env)
    with Session(env) as db:
        invite = BetaInvite(digest=digest("teste"), created_by=old, email=REG["email"],
                            email_hash=Usuario(email=REG["email"]).email_hash,
                            expires_at=utcnow() + timedelta(days=1))
        db.add(invite)
        db.commit()
    monkeypatch.setattr(beta, "beta_closed", True)
    payload = dict(REG, invite_code="teste", cnpj="11222333000181")
    docs = confirmations()
    for bad in [None, docs[:-1], [docs[0]] * 3, *[
        [dict(docs[0], **change), *docs[1:]] for change in (
            {"accepted": False}, {"accepted": "true"}, {"sha256": "a" * 64},
            {"version": "antiga"}, {"usuario_id": old},
        )
    ]]:
        data = dict(payload, acceptances=bad) if bad is not None else payload
        response = client.post(AUTH + "/register", headers=HEADERS, json=data)
        assert response.status_code in (409, 422)
        assert REG["password"] not in response.text
    with Session(env) as db:
        assert db.scalar(select(BetaInvite)).used_at is None
        assert db.scalar(select(func.count()).select_from(Usuario)) == 1
    payload["acceptances"] = docs
    with env.begin() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_beta BEFORE INSERT ON legal_acceptances
            WHEN NEW.document='beta' BEGIN SELECT RAISE(ABORT, 'failure'); END""")
    failed = TestClient(app, raise_server_exceptions=False).post(AUTH + "/register", headers=HEADERS, json=payload)
    assert failed.status_code >= 500
    with env.begin() as conn:
        assert conn.scalar(text("SELECT count(*) FROM legal_acceptances")) == 0
        assert conn.scalar(text("SELECT count(*) FROM usuarios")) == 1
        assert conn.scalar(text("SELECT used_at FROM beta_invites")) is None
        conn.exec_driver_sql("DROP TRIGGER fail_beta")
    response = client.post(AUTH + "/register", headers=HEADERS, json=payload)
    assert response.status_code == 201, response.text
    user = response.json()["user"]
    assert user["pending_legal"] == []
    rows = receipts(env, user["usuario_id"])
    assert len(rows) == 3
    assert {(r.document, r.version, r.sha256) for r in rows} == {
        (d["document"], d["version"], d["sha256"]) for d in docs
    }
    for r in rows:
        assert r.integrador_id == user["integrador_id"]
        assert datetime.fromisoformat(r.accepted_at).tzinfo
        assert r.ip_hash == hash_security_identifier("ip", "198.51.100.8")
        assert r.user_agent_summary == "Teste/1"
    assert client.get(AUTH + "/marketing").json() == {"marketing_email": False}


def legacy_user(engine):
    with Session(engine) as db:
        company = Integrador(nome_empresa="Anterior")
        db.add(company)
        db.flush()
        user = Usuario(integrador_id=company.id, nome="Anterior", email="old@example.org",
                       password_hash=hash_password(REG["password"]))
        db.add(user)
        db.commit()
        return user.id


def test_legacy_login_read_reaccept_and_version_history(client, env, monkeypatch):
    uid = legacy_user(env)
    login = {"email": "old@example.org", "password": REG["password"]}
    user = client.post(AUTH + "/login", json=login).json()["user"]
    assert set(user.get("pending_legal", [])) == {"terms", "privacy", "beta"}
    project = _create_project(client)
    path = "/api/v1/projects/" + project["id"]
    assert client.get(path).status_code == 200
    assert receipts(env, uid) == []
    docs = confirmations()
    confirm = AUTH + "/legal-acceptances"
    body = dict(usuario_id=uid, acceptances=docs)
    assert TestClient(app).post(confirm, headers=HEADERS, json=body).status_code == 401
    # O cookie identifica a conta, mas só uma origem autorizada pode registrar a escolha.
    origin = client.headers.pop("Origin")
    for headers in (HEADERS, {**HEADERS, "Origin": "https://externo.invalid"}):
        denied = client.post(confirm, headers=headers, json=body)
        assert denied.status_code == 403 and "CSRF" in denied.text
    assert receipts(env, uid) == []
    client.headers["Origin"] = origin
    assert client.post(confirm, headers=HEADERS, json=dict(body, usuario_id="outra")).status_code == 409
    assert client.post(confirm, headers=HEADERS, json=dict(body, acceptances=docs[:-1])).status_code == 409
    assert receipts(env, uid) == []
    assert client.post(confirm, headers=HEADERS, json=body).status_code == 200
    assert client.post(confirm, headers=HEADERS, json=body).status_code == 200
    assert client.get(AUTH + "/me").json()["user"]["pending_legal"] == []
    first = receipts(env, uid)
    assert len(first) == 3
    from app.services import legal_acceptance
    new = dict(document="beta", version="2027-01-01.1", sha256=sha256(b"novo texto").hexdigest(), accepted=True)
    monkeypatch.setitem(legal_acceptance.CURRENT, "beta", (new["version"], new["sha256"]))
    assert client.get(AUTH + "/me").json()["user"]["pending_legal"] == ["beta"]
    assert client.post(confirm, headers=HEADERS, json=body).status_code == 409
    assert client.post(confirm, headers=HEADERS, json=dict(body, acceptances=[new])).status_code == 200
    rows = receipts(env, uid)
    assert len(rows) == 4 and all(r in rows for r in first)
    assert any(r.sha256 == new["sha256"] and r.version == new["version"] for r in rows)
    assert client.post(AUTH + "/login", json=login).json()["user"]["pending_legal"] == []
    assert client.get(path).json()["id"] == project["id"]


def test_no_ddl_in_boot_or_implicit_acceptance(client, env):
    assert "legal_acceptances" not in database.Base.metadata.tables
    with env.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS legal_acceptances")
    legacy_user(env)
    login = client.post(AUTH + "/login", json={"email": "old@example.org", "password": REG["password"]})
    assert login.status_code == 200 and login.json()["user"]["pending_legal"] is None
    result = client.post(AUTH + "/register", headers=HEADERS, json=dict(REG, acceptances=confirmations()))
    assert result.status_code == 503
    with env.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM usuarios")) == 1


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL descartável")
def test_014_postgres_isolated_and_immutable(engine, monkeypatch):
    from uuid import uuid4
    from sqlalchemy.exc import DBAPIError

    migration = ROOT / "backend/migrations/sql/014_legal_acceptances.sql"
    with engine.begin() as conn:
        conn.execute(text(migration.read_text()))

    def local_db():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, database.get_db, local_db)
    monkeypatch.setattr(beta, "beta_closed", False)
    monkeypatch.setattr(beta, "auth_captcha_disabled_local", True)
    client = TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 5000))
    result = client.post(AUTH + "/register", headers=HEADERS, json=dict(REG, email=f"{uuid4()}@example.org", acceptances=confirmations()))
    assert result.status_code == 201, result.text
    user = result.json()["user"]
    assert user["pending_legal"] == []
    uid, company = user["usuario_id"], user["integrador_id"]
    for tenant, actor, count in [(company, uid, 3), (company, str(uuid4()), 0), (str(uuid4()), uid, 0)]:
        with Session(engine) as db:
            database.apply_postgres_rls_context(db, tenant, user_id=actor)
            assert db.scalar(text("SELECT count(*) FROM legal_acceptances")) == count
            assert not db.scalar(text("SELECT has_table_privilege(current_user, 'legal_acceptances', 'UPDATE,DELETE,TRUNCATE')"))
    for sql in ["UPDATE legal_acceptances SET version='falsa' WHERE false",
                "DELETE FROM legal_acceptances WHERE false", "TRUNCATE legal_acceptances"]:
        with engine.connect() as conn, pytest.raises(DBAPIError, match="imutáveis"):
            conn.execute(text(sql))


def test_confirmation_requires_explicit_declaration_header(client):
    result = client.post(AUTH + "/register", json=dict(REG, acceptances=confirmations()))
    assert result.status_code == 422
