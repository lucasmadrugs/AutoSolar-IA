"""Contas fictícias em SQLite descartável. Segredos gerados a cada teste."""
import base64
import hashlib
import hmac
import secrets
import time
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.main import app
from app.models.audit_log import AuditLog
from app.models.integrador import Usuario
from legal_fixtures import accepted_documents
from test_p01_platform_roles import _promote, env  # noqa: F401

ROOT = "/api/v1/auth/2fa"
LOGIN = "/api/v1/auth/login"
AUDIT = "/api/admin/audit"
ADMIN = "platform_admin"


def otp(key, instant):
    # Referência independente para conferir a interoperabilidade do TOTP.
    digest = hmac.digest(base64.b32decode(key), (instant // 30).to_bytes(8, "big"), "sha1")
    i = digest[-1] & 15
    return f"{(int.from_bytes(digest[i:i+4], 'big') & 0x7fffffff) % 1000000:06}"


@pytest.fixture
def accounts(env):
    password = secrets.token_hex(15) + "Aa1!"
    with TestClient(app) as admin, TestClient(app) as partner:
        ids = []
        for i, client in enumerate((admin, partner)):
            result = client.post("/api/v1/auth/register", headers={"X-Declaracao":"privacidade-v1"},
                                 json=dict(nome_empresa=f"Empresa {i}", nome_usuario=f"Pessoa {i}",
                                           cnpj="41.829.310/0001-52", email=f"user{i}@example.test",
                                           password=password, acceptances=accepted_documents()))
            assert result.status_code == 201
            user = result.json()
            ids.append(user["user"]["usuario_id"])
        _promote(env, ids[0], ADMIN)
        yield admin, partner, ids, password


def test_admin_changes_need_existing_admin_and_strong_confirmation(accounts, env):
    admin, partner, ids, password = accounts
    url = f"/api/v1/platform/users/{ids[1]}/role"
    proof = dict(platform_role=ADMIN, current_password=password, confirmation="PROMOVER")
    assert partner.put(url, json=proof).status_code == 403
    assert admin.put(url.replace(ids[1], ids[0]), json={**proof, "platform_role": None,
                                                       "confirmation": "REVOGAR"}).status_code == 403
    assert admin.put(url, json={"platform_role": ADMIN}).status_code == 403
    assert admin.put(url, json={**proof, "current_password": "errada"}).status_code == 403
    assert admin.put(url, json={**proof, "confirmation": "REVOGAR"}).status_code == 403
    assert admin.put(url, json=proof).status_code == 200
    assert partner.get(AUDIT).status_code == 401
    credentials = dict(email="user1@example.test", password=password)
    assert partner.post(LOGIN, json=credentials).status_code == 200
    assert partner.get(AUDIT).status_code == 200
    assert admin.put(url, json={"platform_role": "platform_editor"}).status_code == 403
    assert admin.put(url, json={**proof, "platform_role": None, "confirmation": "REVOGAR"}).status_code == 200
    assert partner.get(AUDIT).status_code == 401
    with Session(env) as db:
        assert db.get(Usuario, ids[0]).platform_role == ADMIN
        assert db.get(Usuario, ids[1]).platform_role is None
    assert "PLATFORM_ROLE_GRANTED" not in admin.get("/api/v1/audit-logs").text


def test_admin_invites_private_audit(accounts, env):
    from email_fixtures import install_outbox

    install_outbox(env)
    admin, partner, ids, password = accounts
    url = "/api/admin/invites"
    email = "convite@example.test"
    invite = admin.post(url, json={"email": email})
    assert invite.status_code == 201
    assert invite.json()["email_status"] == "disabled"
    key = invite.json()["id"]
    assert admin.post(f"{url}/{key}/revoke").status_code == 200
    assert partner.get(AUDIT).status_code == 403
    response = admin.get(AUDIT)
    rows = [r for r in response.json()["items"] if r["entidade_id"] == key]
    assert {r["acao"] for r in rows} == {"ADMIN_INVITE_CREATED", "ADMIN_INVITE_REVOKED"}
    assert all(r["actor_user_id"] == ids[0] and r["timestamp"] and not r["metadata"] for r in rows)
    assert all(v not in response.text for v in (invite.json()["code"], email, password))
    assert key not in admin.get("/api/v1/audit-logs").text


def enroll(client, password, monkeypatch):
    start = client.post(ROOT + "/start", json={"current_password": password})
    assert start.status_code == 200
    assert "no-store" in start.headers["cache-control"]
    setup = start.json()
    assert setup["qr"].startswith("data:image/png;base64,")
    key = setup["secret"]
    clock = Mock(return_value=int(time.time()))
    monkeypatch.setattr("app.services.second_factor.now", clock)
    confirm = client.post(ROOT + "/confirm", json={"code": otp(key, clock())})
    assert confirm.status_code == 200
    assert "no-store" in confirm.headers["cache-control"]
    codes = confirm.json()["recovery_codes"]
    assert len(set(codes)) == 10
    return clock, key, codes


def test_valid_expired_replay_and_single_use_recovery(accounts, env, monkeypatch):
    admin, partner, ids, password = accounts
    clock, key, codes = enroll(admin, password, monkeypatch)
    with Session(env) as db:
        row = str(db.execute(text("SELECT * FROM user_mfa")).one())
        assert key not in row and all(code not in row for code in codes)
        assert hashlib.sha256(codes[0].encode()).hexdigest() in row
    body = dict(email="user0@example.test", password=password)
    def login(code):
        return admin.post(LOGIN, json={**body, "code": code}).status_code
    assert login(otp(key, clock())) == 401
    clock.return_value += 90
    assert login(otp(key, clock() - 90)) == 401
    assert login(otp(key, clock())) == 200
    assert login(codes[0]) == 200
    assert login(codes[0]) == 401
    assert admin.get(ROOT).json()["remaining"] == 9
    logs = admin.get(AUDIT)
    assert "ADMIN_MFA_ENABLED" in logs.text and "ADMIN_MFA_RECOVERY" in logs.text
    assert key not in logs.text and all(code not in logs.text for code in codes)


def test_mandatory_admin_restricts_existing_session_but_allows_setup(accounts, monkeypatch):
    admin, other, ids, password = accounts
    assert admin.get(AUDIT).status_code == 200
    assert admin.post(ROOT + "/start", json={"current_password": "errada"}).status_code == 403
    monkeypatch.setattr(settings, "admin_2fa_required", True)
    assert admin.get(AUDIT).status_code == 403
    assert admin.get(ROOT).json()["required"] is True
    assert other.get(ROOT).json()["required"] is False
    clock, key, _ = enroll(admin, password, monkeypatch)
    assert admin.get(AUDIT).status_code == 401
    creds = dict(email="user0@example.test", password=password)
    assert admin.post(LOGIN, json=creds).status_code == 401
    assert admin.post(LOGIN, json={**creds, "code": "invalid"}).status_code == 401
    clock.return_value += 30
    assert admin.post(LOGIN, json={**creds, "code": otp(key, clock())}).status_code == 200
    assert admin.get(AUDIT).status_code == 200
    proof = dict(platform_role=ADMIN, current_password=password, confirmation="PROMOVER")
    url = f"/api/v1/platform/users/{ids[1]}/role"
    assert admin.put(url, json=proof).status_code == 403
    clock.return_value += 30
    assert admin.put(url, json={**proof, "code": otp(key, clock())}).status_code == 200


def test_admin_audit_includes_grants_global_download_delete_without_file_data(accounts, env):
    from app.services.audit_service import record_audit_log
    from uuid import uuid4

    admin, other, ids, _ = accounts
    with Session(env) as db:
        user = db.get(Usuario, ids[0])
        for action, entity in [("ENTITLEMENT_GRANTED", "entitlement_ledger"),
                               ("GLOBAL_NORMA_DOCUMENTO_EXCLUIDO", "normas_concessionaria_documentos"),
                               ("NORMA_ARQUIVO_ACESSADO", "normas_concessionaria_documentos")]:
            record_audit_log(db, integrador_id=user.integrador_id, usuario_id=user.id, acao=action,
                             entidade=entity, entidade_id=str(uuid4()),
                             detalhes={"escopo": "global", "filename": "pessoa@example.test.pdf"}, commit=False)
        db.commit()
        event = db.scalar(select(AuditLog).where(AuditLog.acao == "ADMIN_DOWNLOAD_GLOBAL"))
        assert event and not event.detalhes
    result = admin.get(AUDIT)
    assert {r["acao"] for r in result.json()["items"]} == {
        "ENTITLEMENT_GRANTED", "GLOBAL_NORMA_DOCUMENTO_EXCLUIDO", "ADMIN_DOWNLOAD_GLOBAL"}
    assert "pessoa@example.test" not in result.text
    assert other.get(AUDIT).status_code == 403


def test_setup_bound_to_session_and_time_then_recovery_replaces_factor(accounts, monkeypatch):
    admin, other, _, password = accounts
    from app.services import second_factor
    clock = Mock(return_value=int(time.time()))
    monkeypatch.setattr(second_factor, "now", clock)
    credentials = dict(email="user0@example.test", password=password)
    proof = {"current_password": password}
    first = admin.post(ROOT + "/start", json=proof).json()["secret"]
    assert other.post(LOGIN, json=credentials).status_code == 200
    assert other.post(ROOT + "/confirm", json={"code": otp(first, clock())}).status_code == 403
    clock.return_value += 601
    assert admin.post(ROOT + "/confirm", json={"code": otp(first, clock())}).status_code == 403
    clock, _, codes = enroll(admin, password, monkeypatch)
    assert other.get(ROOT).status_code == 401
    assert admin.post(LOGIN, json={**credentials, "code": codes[0]}).status_code == 200
    new_key = admin.post(ROOT + "/start", json=proof).json()["secret"]
    assert admin.post(ROOT + "/confirm", json={"code": otp(new_key, clock())}).status_code == 200
    assert admin.post(LOGIN, json={**credentials, "code": codes[1]}).status_code == 401
    clock.return_value += 30
    assert admin.post(LOGIN, json={**credentials, "code": otp(new_key, clock())}).status_code == 200
    assert admin.post(ROOT + "/start", json=proof).status_code == 403


def test_only_one_concurrent_recovery_login(accounts, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    admin, _, _, password = accounts
    _, _, codes = enroll(admin, password, monkeypatch)
    gate = Barrier(2)
    def attempt(_):
        with TestClient(app) as client:
            gate.wait(timeout=5)
            return client.post(LOGIN, json=dict(email="user0@example.test", password=password, code=codes[0])).status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [200, 401]


def test_password_change_cannot_reopen_session_revoked_during_verification(accounts, env, monkeypatch):
    from app.api.v1 import auth
    from app.services.session_service import revoke_all_user_sessions

    admin, _, ids, password = accounts
    original = auth.verify_password_constant_time

    def revoke_after_check(*args):
        checked = original(*args)
        with Session(env) as db, db.begin():
            revoke_all_user_sessions(db, usuario_id=ids[0], reason="mfa_enabled")
        return checked

    monkeypatch.setattr(auth, "verify_password_constant_time", revoke_after_check)
    response = admin.post("/api/v1/auth/change-password", json={
        "current_password": password, "new_password": secrets.token_hex(15) + "Aa1!",
    })
    assert response.status_code == 401
    assert admin.get(AUDIT).status_code == 401


def test_recovery_session_only_authorizes_immediate_replacement(accounts, monkeypatch):
    admin, _, _, password = accounts
    clock, _, codes = enroll(admin, password, monkeypatch)
    assert admin.post(LOGIN, json=dict(email="user0@example.test", password=password, code=codes[0])).status_code == 200
    assert admin.get(ROOT).json()["recovered"]
    clock.return_value += 602
    assert not admin.get(ROOT).json()["recovered"]
    assert admin.post(ROOT + "/start", json={"current_password": password}).status_code == 403
