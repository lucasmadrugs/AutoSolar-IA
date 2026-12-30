"""Beta fechado. SQLite descartável, salvo a prova da 013 no Postgres efêmero do CI."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from pathlib import Path
from secrets import token_hex
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from legal_fixtures import accepted_documents
import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.orm import Session

from app.core import database
from app.core.beta import beta
from app.core.config import settings
from app.main import app
from app.models.admin_crm import CrmCard
from app.models.beta import BetaInterest, BetaInvite, utcnow
from app.models.integrador import Integrador, Usuario
from app.services.quota_service import enforce_operation_quota
from test_admin_panel import env, _register, _set_roles, _create_project, _assert_no_store_headers
from test_postgres_rls import engine

AUTH = "/api/v1/auth"
ROOT = "/api/admin/invites"
EMAIL = "convidada@example.org"
CNPJ = "11.222.333/0001-81"
BODY = dict(
    acceptances=accepted_documents(),
    nome_usuario="Teste", nome_empresa="Solar fictícia", password="ExemploSolar2026!", email=EMAIL, cnpj=CNPJ
)


@pytest.fixture
def admin(env, monkeypatch):
    monkeypatch.setattr(beta, "auth_captcha_disabled_local", True)
    monkeypatch.setattr(beta, "beta_closed", False)
    client = TestClient(app)
    uid = _register(client, empresa="Admin", email="admin@example.org")["user"]["usuario_id"]
    _set_roles(env, uid, platform_role="platform_admin")
    monkeypatch.setattr(beta, "beta_closed", True)
    return client


def register(code="", **fields):
    with TestClient(app, raise_server_exceptions=False) as c:
        return c.post(
            AUTH + "/register",
            json={**BODY, "invite_code": code, **fields},
            headers={"X-Declaracao": "privacidade-v1"},
        )


def issue(admin, **fields):
    result = admin.post(ROOT, json={"email": EMAIL, **fields})
    assert result.status_code == 201, result.text
    _assert_no_store_headers(result)
    return result.json()


def rejected(result):
    assert result.status_code == 400, result.text
    assert "convite" in result.json()["detail"]
    return result.json()


def test_closed_registration_denies_missing_invite_and_existing_email(admin):
    assert rejected(register()) == rejected(register(email="admin@example.org"))


def test_weak_password_cannot_probe_invite(admin):
    code = issue(admin)["code"]
    bad = register("wrong", password="12345678")
    good = register(code, password="12345678")
    assert bad.status_code == good.status_code == 400
    assert bad.json() == good.json()


def test_local_captcha_requires_explicit_opt_out(admin, monkeypatch):
    monkeypatch.setattr(beta, "auth_captcha_disabled_local", False)
    assert register().status_code == 503
    assert admin.post(AUTH + "/login", json=BODY).status_code == 503


def test_single_use_invite_only_hash_and_company_link(admin, env):
    invite = issue(admin, cnpj=CNPJ)
    code = invite["code"]
    assert code not in admin.get(ROOT).text
    with Session(env) as db:
        item = db.get(BetaInvite, invite["id"])
        assert item.digest != code and len(item.digest) == 64
        assert 13 < (item.expires_at - item.created_at).total_seconds() / 86400 <= 14.01
    result = register(code, email=EMAIL.upper(), plano="enterprise")
    assert result.status_code == 201, result.text
    assert result.json()["user"]["plano"] == "beta_convite"
    rejected(register(code))
    item = admin.get(ROOT).json()["items"][0]
    assert item["status"] == "usado" and item["used_at"] and item["creator"]
    assert item["company_id"] == result.json()["user"]["integrador_id"]
    assert admin.post(f"{ROOT}/{invite['id']}/revoke").status_code == 409


def test_expired_revoked_mismatched_and_unknown_invites_are_indistinguishable(admin, env):
    first = issue(admin, days=1)
    expected = rejected(register("unknown"))
    assert rejected(register(first["code"], email="outra@example.org")) == expected
    with Session(env) as db:
        db.get(BetaInvite, first["id"]).expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    assert rejected(register(first["code"])) == expected
    second = issue(admin)
    assert admin.post(f"{ROOT}/{second['id']}/revoke").status_code == 200
    assert rejected(register(second["code"])) == expected
    assert {i["status"] for i in admin.get(ROOT).json()["items"]} == {"revogado", "expirado"}


def test_cnpj_required_dv_and_expected_match(admin):
    code = issue(admin, cnpj=CNPJ)["code"]
    for doc in ("", "00000000000000", "11222333000180", "04.252.011/0001-10"):
        result = register(code, cnpj=doc)
        assert result.status_code == 400 and "CNPJ" in result.text
    assert register(code, cnpj="11222333000181").status_code == 201


def test_one_winner_when_invite_redeemed_concurrently(admin):
    code = issue(admin)["code"]

    def attempt(_):
        c = TestClient(app, raise_server_exceptions=False)
        return c.post(
            AUTH + "/register", json=dict(BODY, invite_code=code), headers={"X-Declaracao": "privacidade-v1"}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(attempt, range(2))) == [201, 400]


def test_account_failure_rolls_back_invite(admin):
    code = issue(admin)["code"]

    def fail(*args):
        raise RuntimeError("Falha sintética")

    event.listen(Usuario, "before_insert", fail)
    try:
        assert register(code).status_code == 500
    finally:
        event.remove(Usuario, "before_insert", fail)
    assert register(code).status_code == 201


def test_production_missing_captcha_denies_registration_and_login(admin, monkeypatch):
    # Atenda ao pré-requisito do livro de concessões para isolar a falta de captcha.
    monkeypatch.setattr(settings, "entitlement_hmac_key", token_hex(32))
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "auth_captcha_provider", "none")
    assert register().status_code == 503
    assert admin.post(AUTH + "/login", json=BODY).status_code == 503
    assert admin.get(AUTH + "/beta").status_code == 503


def test_captcha_even_first_login_and_single_verification_per_signup(admin, monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "auth_captcha_provider", "turnstile")
    monkeypatch.setattr(settings, "auth_captcha_secret", "fixture")
    monkeypatch.setattr(beta, "auth_captcha_site_key", "public")
    calls = []

    def verify(url, data, timeout):
        calls.append(data["response"])
        return httpx.Response(
            200, json={"success": data["response"] == "ok"}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx, "post", verify)
    code = issue(admin)["code"]
    assert register(code, captcha_token="erro").status_code == 429
    assert register(code, captcha_token="ok").status_code == 201
    assert calls == ["erro", "ok"]
    assert admin.post(AUTH + "/login", json=BODY).status_code == 429
    assert admin.post(AUTH + "/login", json=dict(BODY, captcha_token="ok")).status_code == 200


def test_beta_quota_contained_old_company_intact(admin, env, monkeypatch):
    monkeypatch.setattr(beta, "beta_max_projects", 1)
    monkeypatch.setattr(beta, "beta_pdf_daily", 1)
    quotas = "/api/v1/security/quotas"
    original = admin.get(quotas).json()
    client = TestClient(app)
    user = _register_with_invite(client, issue(admin)["code"])
    current = client.get(quotas).json()
    assert current["projects"]["limit"] == current["operations_24h"]["pdf"]["limit"] == 1
    _create_project(client)
    result = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json=dict(
            client_name="Teste",
            installation_address="Teste local",
            utility_company="CPFL Paulista",
            connection_type="Bifásico",
            consumption_history=[{"month": "JAN/26", "kwh": 520}],
        ),
    )
    assert result.status_code == 429 and "administração" in result.text, result.text
    with Session(env) as db:
        kwargs = dict(
            integrador_id=user["integrador_id"],
            usuario_id=user["usuario_id"],
            plano=user["plano"],
            operation="pdf",
        )
        enforce_operation_quota(db, **kwargs)
        with pytest.raises(HTTPException) as denied:
            enforce_operation_quota(db, **kwargs)
        assert denied.value.status_code == 429
    assert (
        admin.get(quotas).json() == original
        and original["projects"]["limit"] == settings.quota_free_max_projects
    )


def test_legacy_beta_label_does_not_change_limits_or_login(admin, env):
    old = admin.get(AUTH + "/me").json()["user"]
    original = admin.get("/api/v1/security/quotas").json()
    with Session(env) as db:
        db.get(Integrador, old["integrador_id"]).plano = "beta"
        db.commit()
    with TestClient(app) as existing:
        login = existing.post(
            AUTH + "/login", json={"email": "admin@example.org", "password": "SolarAdmin2026!"}
        )
        assert login.status_code == 200
        assert existing.get("/api/v1/security/quotas").json() == dict(original, plano="beta")


def _register_with_invite(client, code):
    res = client.post(
        AUTH + "/register", headers={"X-Declaracao": "privacidade-v1"}, json=dict(BODY, invite_code=code)
    )
    assert res.status_code == 201, res.text
    return res.json()["user"]


def test_waitlist_consent_and_crm_invitation_no_new_account(admin, env):
    c = TestClient(app)
    data = dict(
        email=EMAIL,
        contact="Contato teste",
        name="Integradora teste",
        city="Campinas",
        uf="SP",
        utilities=["CPFL Paulista"],
        consent=True,
    )
    assert c.post(AUTH + "/waitlist", json=dict(data, consent=False)).status_code == 422
    for _ in range(2):
        assert c.post(AUTH + "/waitlist", json=data).status_code == 202
    with Session(env) as db:
        assert db.scalar(select(func.count(Integrador.id))) == db.scalar(select(func.count(Usuario.id))) == 1
        receipt = db.scalars(select(BetaInterest)).one()
        card = db.scalars(select(CrmCard)).one()
        assert card.data["source"] == "landing" and card.data["email"] == EMAIL
        assert receipt.consented_at and receipt.card_id == card.id and receipt.purpose
        issue(admin, card_id=card.id)
        assert admin.get(ROOT).json()["items"][0]["card_id"] == card.id


def test_admin_role_mandatory_on_issue_list_revoke(admin, env):
    path = f"{ROOT}/{issue(admin)['id']}/revoke"
    uid = admin.get(AUTH + "/me").json()["user"]["usuario_id"]
    for role in ("anonymous", None, "platform_editor", "platform_support", "platform_billing"):
        c = TestClient(app) if role == "anonymous" else admin
        if c == admin:
            _set_roles(env, uid, platform_role=role)
        for response in (c.get(ROOT), c.post(ROOT, json=dict(email=EMAIL)), c.post(path)):
            assert response.status_code == (401 if role == "anonymous" else 403)
            assert EMAIL not in response.text
            _assert_no_store_headers(response)


def test_registration_and_invitation_email_rate_limit(admin, monkeypatch):
    monkeypatch.setattr(beta, "auth_register_email_limit", 1)
    rejected(register("bad"))
    assert register("other", email=EMAIL.upper()).status_code == 429
    issue(admin)
    assert admin.post(ROOT, json={"email": EMAIL.upper()}).status_code == 429


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL descartável do CI")
def test_postgres_013_idempotent_reversible_and_private(engine):
    assert {BetaInvite.__tablename__, BetaInterest.__tablename__} <= database.MANUAL_MIGRATION_TABLES
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    sql = (root / "013_beta_invites.sql").read_text()
    down = (root / "down/013_beta_invites.sql").read_text()
    with engine.connect() as conn:
        conn.execute(text(down))
        conn.execute(text(sql))
        conn.execute(text(sql))
        for table in ("beta_invites", "beta_interest"):
            assert not conn.scalar(
                text(f"SELECT has_table_privilege('autosolar_tenant','public.{table}','SELECT')")
            )
            assert conn.scalar(
                text(f"SELECT relrowsecurity FROM pg_class WHERE oid='public.{table}'::regclass")
            )
        conn.execute(text(down))
        assert conn.scalar(text("SELECT to_regclass('public.beta_invites')")) is None
        conn.rollback()


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL descartável do CI")
def test_postgres_invite_survives_tenant_role_switch(engine, monkeypatch, request):
    sql = Path(__file__).resolve().parents[1] / "migrations/sql/013_beta_invites.sql"
    with engine.begin() as conn:
        conn.execute(text(sql.read_text()))

    def local_db():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, database.get_db, local_db)
    monkeypatch.setattr(beta, "auth_captcha_disabled_local", True)
    monkeypatch.setattr(beta, "beta_closed", False)

    def browser():
        return TestClient(app, base_url="https://testserver", client=(f"2001:db8::{uuid4().hex[:4]}", 50000))

    with browser() as staff, browser() as visitor:
        actor = _register(staff, empresa="Teste PG", email=f"{uuid4().hex}@example.org")["user"]
        # A suíte também testa o bootstrap do primeiro admin na mesma instância.
        request.addfinalizer(lambda: _set_roles(engine, actor["usuario_id"], platform_role=None))
        _set_roles(engine, actor["usuario_id"], platform_role="platform_admin")
        monkeypatch.setattr(beta, "beta_closed", True)
        email = f"{uuid4().hex}@example.org"
        code = issue(staff, email=email, cnpj=CNPJ)["code"]
        body = dict(BODY, email=email, invite_code=code)
        result = visitor.post(AUTH + "/register", headers={"X-Declaracao": "privacidade-v1"}, json=body)
        assert result.status_code == 201, result.text
        assert visitor.get(ROOT).status_code == 403
        item = staff.get(ROOT).json()["items"][0]
        assert item["company_id"] == result.json()["user"]["integrador_id"]
        assert item["status"] == "usado"
        rejected(visitor.post(AUTH + "/register", headers={"X-Declaracao": "privacidade-v1"}, json=body))
