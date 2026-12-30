"""Somente dados sintéticos, transporte em memória e migrations em bases descartáveis."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import os
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.beta import BetaInvite, utcnow
from app.models.integrador import Usuario
from test_admin_panel import env
from test_beta_access import admin, issue, register, AUTH, EMAIL, BODY
from test_postgres_rls import engine

FORGOT = AUTH + "/forgot-password"


def test_recovery_does_not_call_provider_in_request(env, monkeypatch):
    from test_admin_panel import _register

    client = TestClient(app)
    _register(client, empresa="Solar", email=EMAIL)
    monkeypatch.setattr(settings, "resend_api_key", "mock")
    monkeypatch.setattr(settings, "password_reset_from", "teste@example.org")
    monkeypatch.setattr(settings, "public_web_url", "https://example.org")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("I/O durante a requisição"))
    response = client.post(FORGOT, json={"email": EMAIL})
    assert response.status_code == 503  # A 015 não foi aplicada. Não há envio alternativo.
    with Session(env) as db:
        assert db.scalar(select(Usuario.reset_digest)) is None


@pytest.fixture
def queue(admin, env, monkeypatch):
    from app.services import email_worker as mail
    from email_fixtures import install_outbox

    install_outbox(env)
    monkeypatch.setattr(settings, "resend_api_key", "mock")
    monkeypatch.setattr(settings, "transactional_email_provider", "resend")
    monkeypatch.setattr(settings, "transactional_email_from", "Beta <teste@example.org>")
    monkeypatch.setattr(settings, "public_web_url", "https://example.org/")
    return mail


def rows(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM transactional_emails ORDER BY created_at, kind")).mappings().all()


def transport(calls, status=200):
    def fake(request):
        assert request.url == "https://api.resend.com/emails"
        calls.append((request.headers["Idempotency-Key"], json.loads(request.content)))
        return httpx.Response(status, json={"id": "sintetico", "error": "NAO-REGISTRAR"})
    return httpx.MockTransport(fake)


def test_invite_retry_uses_same_message_and_expiry(admin, env, queue, caplog):
    invite = issue(admin, days=1)
    assert invite["email_status"] == "pending"
    assert EMAIL not in str(rows(env)) and invite["code"] not in str(rows(env))
    calls = []
    now = rows(env)[0].created_at
    assert queue.run_batch(env, transport=transport(calls, 503), now=now) == 1
    row, = rows(env)
    assert row.state == "pending" and row.attempts == 1 and row.reason == "provider_unavailable"
    assert queue.run_batch(env, transport=transport(calls), now=now) == 0
    assert queue.run_batch(env, transport=transport(calls), now=row.available_at) == 1
    assert calls[0] == calls[1]
    message = calls[0][1]
    assert message["to"] == [EMAIL]
    for part in ["text", "html"]:
        value = message[part]
        assert "beta fechado" in value and "https://example.org/cadastro#convite=" + invite["code"] in value
        assert "UTC" in value and EMAIL not in value and "oferta" not in value.lower()
    assert rows(env)[0].state == "sent" and rows(env)[0].sealed is None
    assert "NAO-REGISTRAR" not in str(rows(env)) + caplog.text
    assert invite["code"] not in caplog.text and EMAIL not in caplog.text
    assert queue.run_batch(env, transport=transport(calls), now=now + 120) == 0


def test_signup_reset_and_deletion_no_marketing_or_stale_delivery(admin, env, queue):
    invite = issue(admin)
    client = TestClient(app)
    response = client.post(AUTH + "/register", json=dict(BODY, invite_code=invite["code"], marketing_email=False),
                           headers={"X-Declaracao": "documentos-versionados"})
    assert response.status_code == 201
    calls = []
    queue.run_batch(env, transport=transport(calls))
    assert len(calls) == 1 and "Conta criada" in calls[0][1]["subject"]
    for _ in range(2):
        assert client.post(FORGOT, json={"email": EMAIL}).status_code == 202
    assert len([r for r in rows(env) if r.kind == "recovery"]) == 1
    queue.run_batch(env, transport=transport(calls))
    assert len(calls) == 2
    mail = calls[1][1]
    link = mail["text"].splitlines()[1]
    assert link.startswith("https://example.org/redefinir-senha#token=")
    assert link in mail["html"] and "UTC" in mail["text"] and "UTC" in mail["html"]
    assert link.split("=")[1] not in str(rows(env))
    deleted = client.post(AUTH + "/rights/delete", json={
        "usuario_id": response.json()["user"]["usuario_id"], "current_password": BODY["password"],
        "confirmation": "EXCLUIR CONTA E PROJETOS",
    })
    assert deleted.status_code == 204
    assert EMAIL not in str(rows(env))
    queue.run_batch(env, transport=transport(calls))
    assert len(calls) == 3 and "Conta excluída" in calls[-1][1]["subject"]
    for _, message in calls:
        assert message["to"] == [EMAIL]
        assert "oferta" not in str(message).lower() and BODY["nome_empresa"] not in message["text"]
    assert all(row.sealed is None for row in rows(env))


def test_not_configured_or_invalid_origin_never_claims_delivery(admin, env, queue, monkeypatch):
    monkeypatch.setattr(settings, "transactional_email_provider", "disabled")
    invitation = issue(admin)
    assert invitation["email_status"] == "disabled"
    assert register(invitation["code"]).status_code == 201
    assert all(r.state == "disabled" and r.sealed is None for r in rows(env))
    assert admin.post(FORGOT, json={"email": EMAIL}).status_code == 503
    monkeypatch.setattr(settings, "transactional_email_provider", "resend")
    for url in ("https://example.org/a", "https://example.org@other.test", "https://host.invalid:bad", "http://other.test"):
        monkeypatch.setattr(settings, "public_web_url", url)
        assert admin.post(FORGOT, json={"email": EMAIL}).status_code == 503


def test_retry_ceiling_and_provider_failure_does_not_break_recovery(admin, env, queue):
    assert register(issue(admin)["code"]).status_code == 201
    assert admin.post(FORGOT, json={"email": EMAIL}).status_code == 202
    calls = []
    now = max(row.created_at for row in rows(env))
    for offset in [0, 60, 360, 720]:
        queue.run_batch(env, transport=transport(calls, 503), now=now + offset)
    assert len(calls) == 6
    assert len({key for key, _ in calls}) == 2
    for row in rows(env):
        if row.kind != "invite":
            assert row.attempts == 3 and row.state == "failed"
            assert row.reason == "provider_unavailable" and row.sealed is None


def test_no_duplicate_invites_or_delivery_after_revocation(admin, env, queue):
    first = issue(admin)
    assert issue(admin)["email_status"] == "deduplicated"
    assert admin.post(f"/api/admin/invites/{first['id']}/revoke").status_code == 200
    calls = []
    queue.run_batch(env, transport=transport(calls))
    assert not calls
    assert all(r.sealed is None for r in rows(env))


def test_worker_claim_and_expiry(admin, env, queue):
    issue(admin)
    calls = []
    def run(_):
        return queue.run_batch(env, transport=transport(calls))
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(run, range(2))) == 1
    assert len(calls) == 1
    invite = issue(admin, email="outra@example.org")
    with Session(env) as db:
        db.get(BetaInvite, invite["id"]).expires_at = utcnow() - timedelta(seconds=5)
        db.commit()
    run(None)
    assert len(calls) == 1


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="Requer PostgreSQL descartável")
def test_postgres_015_is_service_only(engine, monkeypatch):
    from email_fixtures import install_outbox
    from app.services import email_worker as mail
    from test_admin_panel import _register, _set_roles
    from app.core.beta import beta

    install_outbox(engine)
    install_outbox(engine)
    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db
    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    monkeypatch.setattr(settings, "resend_api_key", "mock")
    monkeypatch.setattr(settings, "transactional_email_provider", "resend")
    monkeypatch.setattr(settings, "transactional_email_from", "teste@example.org")
    client = TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 5000))
    email = f"{uuid4()}@example.org"
    monkeypatch.setattr(settings, "public_web_url", "https://example.org")
    uid = _register(client, empresa="Solar", email=email)["user"]["usuario_id"]
    with engine.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
        with pytest.raises(DBAPIError):
            c.exec_driver_sql("SELECT * FROM transactional_emails")
    calls = []
    mail.run_batch(engine, transport=transport(calls))
    assert [m["to"] for _, m in calls] == [[email]]

    _set_roles(engine, uid, platform_role="platform_admin")
    monkeypatch.setattr(beta, "beta_closed", True)
    invited = f"{uuid4()}@example.org"
    assert issue(client, email=invited)["email_status"] == "pending"
    assert issue(client, email=invited)["email_status"] == "deduplicated"
    for _ in range(2):
        assert client.post(FORGOT, json={"email": email}).status_code == 202
    calls.clear()
    mail.run_batch(engine, transport=transport(calls))
    assert sorted(m["to"][0] for _, m in calls) == sorted([email, invited])


def test_lease_recovery_and_terminal_cleanup(admin, env, queue):
    issue(admin)
    now = rows(env)[0].created_at
    abandoned = queue._claim(env, now)
    calls = []
    assert queue.run_batch(env, transport=transport(calls), now=now + 5) == 0
    assert queue.run_batch(env, transport=transport(calls, 400), now=now + 91) == 1
    assert calls[0][0] == abandoned.id
    queue._finish(env, abandoned, now + 100, None)
    row, = rows(env)
    assert row.state == "failed" and row.reason == "provider_rejected" and row.sealed is None
    assert queue.run_batch(env, transport=transport(calls), now=now + 400) == 0


def test_expire_unsent_secrets_even_for_long_lived_invites(admin, env, queue):
    issue(admin, days=14)
    row, = rows(env)
    calls = []
    queue.run_batch(env, transport=transport(calls), now=row.created_at + 1800)
    assert not calls
    expired, = rows(env)
    assert expired.sealed is None and expired.reason == "expired"


def test_deletion_cancels_pending_and_purges_its_address_on_expiry(admin, env, queue):
    c = TestClient(app)
    invite = issue(admin)
    signup = c.post(AUTH + "/register", json=dict(BODY, invite_code=invite["code"]),
                    headers={"X-Declaracao": "documentos-versionados"})
    assert signup.status_code == 201
    assert c.post(FORGOT, json={"email": EMAIL}).status_code == 202
    assert c.post(AUTH + "/rights/delete", json={
        "usuario_id": signup.json()["user"]["usuario_id"], "current_password": BODY["password"],
        "confirmation": "EXCLUIR CONTA E PROJETOS",
    }).status_code == 204
    jobs = {row.kind: row for row in rows(env)}
    assert all(jobs[k].sealed is None for k in ("created", "invite", "recovery"))
    assert jobs["deleted"].sealed and EMAIL not in str(jobs)
    calls = []
    queue.run_batch(env, transport=transport(calls), now=jobs["deleted"].created_at + 1800)
    assert not calls and all(r.sealed is None for r in rows(env))


def test_config_switch_and_rollback_cannot_dispatch(admin, env, queue, monkeypatch):
    assert register(issue(admin)["code"], acceptances=[]).status_code in (409, 422)
    assert [row.kind for row in rows(env)] == ["invite"]
    monkeypatch.setattr(settings, "transactional_email_provider", "disabled")
    calls = []
    queue.run_batch(env, transport=transport(calls))
    assert not calls and rows(env)[0].reason == "configuration_changed"
    assert rows(env)[0].sealed is None
    with pytest.raises(RuntimeError, match="transporte"):
        queue.run_batch(env)


def test_uniform_registration_without_provider_does_not_promise_email(admin, env, queue, monkeypatch):
    monkeypatch.setattr(settings, "transactional_email_provider", "disabled")
    monkeypatch.setattr(settings, "auth_register_uniform_response", True)
    result = register(issue(admin)["code"])
    assert result.status_code == 202
    assert "receberá" not in result.json()["message"]


def test_ambiguous_provider_result_retries_without_exposing_payload(admin, env, queue, caplog):
    invitation = issue(admin)
    keys = []

    def ambiguous(request):
        keys.append(request.headers["Idempotency-Key"])
        if len(keys) == 1:
            raise httpx.ReadTimeout(invitation["code"])
        return httpx.Response(200, json={"id": ["invalid"]})

    for reason in ("provider_unavailable", "invalid_response"):
        row, = rows(env)
        queue.run_batch(env, transport=httpx.MockTransport(ambiguous), now=row.available_at)
        updated, = rows(env)
        assert updated.state == "pending" and updated.reason == reason
        assert invitation["code"] not in str(updated) + caplog.text
    assert keys == [row.id, row.id]
