"""Exercício dos direitos com cookies, recibos, storage privado e bancos descartáveis."""
import io
import json
import os
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.audit_log import AuditLog
from app.models.beta import BetaInvite, BetaInterest, utcnow
from app.models.admin_crm import CrmCard
from app.models.integrador import Integrador, Usuario, UserSession
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.models.entitlement import EntitlementLedgerEvent
from app.services import storage_service
from legal_fixtures import accepted_documents
from test_admin_panel import env, _create_project
from test_postgres_rls import engine

AUTH = "/api/v1/auth"
RIGHTS = AUTH + "/rights"
PASSWORD = "FraseSolar2026!"
ALL = "EXCLUIR CONTA E PROJETOS"
SELF = "EXCLUIR MINHA CONTA"


def account():
    client = TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 5000))
    result = client.post(AUTH + "/register", headers={"X-Declaracao": "documentos-versionados"}, json={
        "email": f"{uuid4()}@example.org", "nome_usuario": "Pessoa Beta", "nome_empresa": "Solar",
        "password": PASSWORD, "acceptances": accepted_documents(), "marketing_email": True,
    })
    assert result.status_code == 201, result.text
    u = result.json()["user"]
    return client, u, {"usuario_id": u["usuario_id"], "current_password": PASSWORD}


def logo(client, color):
    image = io.BytesIO()
    Image.new("RGB", (60, 60), color).save(image, "PNG")
    response = client.post("/api/v1/profile/upload/logo", files={"file": ("logo.png", image.getvalue(), "image/png")})
    assert response.status_code == 200, response.text


def receipts(db, uid):
    return db.execute(text("SELECT * FROM legal_acceptances WHERE usuario_id=:uid ORDER BY document"),
                      {"uid": uid}).all()


def assert_bundle(response, user):
    assert response.status_code == 200, response.text[:150] if response.status_code != 200 else ""
    assert "no-store" in response.headers["cache-control"]
    assert "attachment" in response.headers["content-disposition"]
    with ZipFile(io.BytesIO(response.content)) as package:
        data = json.loads(package.read("dados.json"))
        assert data["conta"]["email"] == user["email"]
        assert len(data["aceites"]) == 3
        assert data["marketing_email"] is True
        raw = json.dumps(data, ensure_ascii=False)
        for forbidden in ("hash", "password", "digest", "token", "storage_key", "sha256",
                          "Titular Final Secreto", "123.456", "UC-9988", "Rua Secreta", "Nota confidencial"):
            assert forbidden not in raw
        return data


def test_export_only_own_data_and_profile_file(env):
    a, u, body = account()
    b, other, _ = account()
    _create_project(a)
    _create_project(b)
    logo(a, "red")
    logo(b, "blue")
    result = a.post(RIGHTS + "/export", json=body)
    data = assert_bundle(result, u)
    assert len(data["projetos"]) == 1
    assert other["email"] not in str(data) and other["integrador_id"] not in str(data)
    with ZipFile(io.BytesIO(result.content)) as package:
        assert set(package.namelist()) == {"dados.json", "perfil/logo.png"}
        assert Image.open(io.BytesIO(package.read("perfil/logo.png"))).convert("RGB").getpixel((0, 0)) == (255, 0, 0)


@pytest.mark.parametrize("action", ["export", "delete"])
def test_requires_session_password_and_identity(env, action):
    a, u, body = account()
    url = RIGHTS + "/" + action
    if action == "delete":
        assert a.post(url, json=body).status_code == 422
        body["confirmation"] = ALL
    assert TestClient(app).post(url, json=body).status_code == 401
    assert a.post(url, json=dict(body, usuario_id=str(uuid4()))).status_code == 409
    invalid = a.post(url, json=dict(body, integrador_id="outro"))
    assert invalid.status_code == 422 and PASSWORD not in invalid.text
    assert a.post(url, json=body, headers={"Origin": "https://externo.invalid"}).status_code == 403
    for _ in range(5):
        assert a.post(url, json=dict(body, current_password="invalida")).status_code == 403
    assert a.post(url, json=body).status_code == 429
    assert a.get(AUTH + "/me").status_code == 200


def test_delete_exclusive_account_preserves_only_evidence(env):
    a, u, body = account()
    b, other, _ = account()
    uid, cid = u["usuario_id"], u["integrador_id"]
    project, foreign = _create_project(a), _create_project(b)
    logo(a, "red")
    logo(b, "blue")
    with Session(env) as db:
        before = receipts(db, uid)
        assert len(before) == 3
        user = db.get(Usuario, uid)
        email_hash = user.email_hash
        user.reset_digest = "secret-reset"
        card = CrmCard(name=user.nome, city="Campinas", data={"email": user.email}, owner_id=other["usuario_id"])
        db.add(card)
        db.flush()
        db.add(BetaInterest(email_hash=email_hash, card_id=card.id, purpose="beta"))
        db.add(BetaInvite(email_hash=email_hash, email=user.email, digest="abc", used_at=utcnow(),
                          company_id=cid, created_by=other["usuario_id"], expires_at=utcnow(), card_id=card.id))
        event = EntitlementLedgerEvent(integrador_id=cid, cnpj_hash="a"*64, event_type="grant_extra_free_project")
        db.add(event)
        db.flush()
        event_id, card_id = event.id, card.id
        storage_service.put_private_bytes(db=db, storage_key=f"tenants/{cid}/projetos/draft/foto/a.jpg",
                                          raw_bytes=b"rascunho", content_type="image/jpeg")
        db.commit()
    old_cookies = dict(a.cookies)
    assert a.get(RIGHTS).json()["scope"] == "company"
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=SELF)).status_code == 409
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=ALL)).status_code == 204
    a.cookies.update(old_cookies)
    assert a.get(AUTH + "/me").status_code == 401
    assert a.post(AUTH + "/refresh").status_code == 401
    with Session(env) as db:
        user, company = db.get(Usuario, uid), db.get(Integrador, cid)
        assert not user.ativo and user.email_hash != email_hash and user.email != u["email"]
        assert user.nome != u["nome"] and not user.reset_digest and not user.password_hash
        assert not company.ativo and not company.cnpj and company.nome_empresa != "Solar"
        for model in (AuditLog, UserSession, TechnicalProfile):
            assert not db.scalar(select(model.id).where(model.integrador_id == cid))
        assert not db.get(Project, project["id"])
        assert not db.get(CrmCard, card_id) and not db.get(BetaInterest, email_hash)
        assert not db.scalar(select(BetaInvite.id).where(BetaInvite.email_hash == email_hash))
        assert receipts(db, uid) == before and db.get(EntitlementLedgerEvent, event_id)
        assert db.get(Project, foreign["id"]).client_name == "Titular Final Secreto"
        assert len(receipts(db, other["usuario_id"])) == 3
    assert storage_service.tenant_storage_totals(cid) == (0, 0)
    assert storage_service.tenant_storage_totals(other["integrador_id"])[0] == 1
    assert b.get(AUTH + "/me").status_code == 200


def test_shared_company_never_exports_or_erases_colleague_data(env):
    a, u, body = account()
    project = _create_project(a)
    logo(a, "red")
    with Session(env) as db:
        teammate = Usuario(integrador_id=u["integrador_id"], nome="Colega", email="colega@example.org",
                           password_hash="unused")
        db.add(teammate)
        db.commit()
        colleague_id = teammate.id
    assert a.get(RIGHTS).json()["scope"] == "personal"
    bundle = a.post(RIGHTS + "/export", json=body)
    data = assert_bundle(bundle, u)
    assert not data["projetos"] and "colega" not in str(data)
    assert ZipFile(io.BytesIO(bundle.content)).namelist() == ["dados.json"]
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=ALL)).status_code == 409
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=SELF)).status_code == 204
    with Session(env) as db:
        assert db.get(Usuario, colleague_id).ativo and db.get(Project, project["id"])
        assert db.get(Integrador, u["integrador_id"]).ativo
        assert not db.get(Usuario, u["usuario_id"]).ativo
    assert storage_service.tenant_storage_totals(u["integrador_id"])[0] == 1


def test_storage_error_does_not_claim_success_and_retry_works(env, monkeypatch):
    a, u, body = account()
    logo(a, "red")
    body["confirmation"] = ALL
    with monkeypatch.context() as mp:
        mp.setattr("app.services.privacy_storage.remove", lambda *args: False)
        assert a.post(RIGHTS + "/delete", json=body).status_code == 503
    assert a.get(AUTH + "/me").status_code == 200
    assert a.post(RIGHTS + "/delete", json=body).status_code == 204


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="PostgreSQL de teste não configurado")
def test_postgres_account_with_immutable_receipts(engine, monkeypatch, tmp_path):
    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db
    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
    a, u, body = account()
    assert_bundle(a.post(RIGHTS + "/export", json=body), u)
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=ALL)).status_code == 204
    with Session(engine) as db:
        assert not db.get(Usuario, u["usuario_id"]).ativo
        assert len(receipts(db, u["usuario_id"])) == 3


def test_foreign_ref_or_local_symlink_is_never_followed(env):
    a, u, body = account()
    b, other, _ = account()
    logo(a, "red")
    logo(b, "blue")
    with Session(env) as db:
        own = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u["integrador_id"]))
        foreign = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == other["integrador_id"]))
        own.logo_url = foreign.logo_url
        db.commit()
    assert a.post(RIGHTS + "/export", json=body).status_code == 503
    root = settings.private_storage_path / "tenants"
    (root / u["integrador_id"] / "link").symlink_to(root / other["integrador_id"], target_is_directory=True)
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=ALL)).status_code == 503
    assert storage_service.tenant_storage_totals(other["integrador_id"])[0] == 1


def test_antifraud_grant_survives_without_crm_contact_or_note(env):
    from app.models.admin_crm import CrmEvent

    a, u, body = account()
    with Session(env) as db:
        card = CrmCard(name="Contato", city="Campinas", data={"email": u["email"]},
                       owner_id=u["usuario_id"], company_id=u["integrador_id"])
        db.add(card)
        db.flush()
        event = CrmEvent(card_id=card.id, action="grant", version=1, author_id=u["usuario_id"],
                         grant_cnpj="a" * 64, data={"note": u["email"]})
        db.add(event)
        db.flush()
        cid, eid = card.id, event.id
        db.commit()
    assert a.post(RIGHTS + "/delete", json=dict(body, confirmation=ALL)).status_code == 204
    with Session(env) as db:
        event = db.get(CrmEvent, eid)
        assert event and event.grant_cnpj == "a" * 64 and not event.data
        card = db.get(CrmCard, cid)
        assert card.archived and not any(card.data.values()) and card.name != "Contato" and not card.city


def test_remote_inventory_rejects_foreign_and_missing_keys_before_removal(monkeypatch):
    from app.services import privacy_storage
    from fastapi import HTTPException

    tenant = str(uuid4())
    monkeypatch.setattr(settings, "storage_backend", "s3")
    for key in ("tenants/foreign/abc", None, f"tenants/{tenant}/../other"):
        monkeypatch.setattr(storage_service, "remote_inventory", lambda _: [(f"tenants/{tenant}/ok", 3), (key, 1)])
        monkeypatch.setattr(privacy_storage, "remove", lambda *_: pytest.fail("inventário incompleto"))
        with pytest.raises(HTTPException) as error:
            privacy_storage.purge(tenant)
        assert error.value.status_code == 503
