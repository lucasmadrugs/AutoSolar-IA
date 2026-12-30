from email_fixtures import deliver_in_memory, install_outbox
from app.services import email_outbox
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.integrador import Usuario


def test_password_recovery(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'reset.db'}")
    Base.metadata.create_all(engine)
    install_outbox(engine)
    sessions = sessionmaker(engine)

    def database():
        with sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, database)
    monkeypatch.setattr(settings, "public_web_url", "https://example.org")
    monkeypatch.setattr(settings, "password_reset_from", "AutoSolar IA <auth@example.org>")
    monkeypatch.setattr(settings, "resend_api_key", "")
    base = "/api/v1/auth"
    account = {"email": "user@example.org", "password": "Senhaantiga1"}
    client = TestClient(app)
    old = TestClient(app)
    registration = client.post(base + "/register", headers={"X-Declaracao": "privacidade-v1"},
                               json={**account, "nome_empresa": "Teste", "nome_usuario": "Teste"})
    assert registration.status_code == 201
    old.cookies.update(client.cookies)

    def request(email=account["email"]):
        return client.post(base + "/forgot-password", json={"email": email})

    def reset(token):
        return client.post(base + "/reset-password", json={"token": token, "password": "NovaSenha2"})

    assert request().status_code == 503
    monkeypatch.setattr(settings, "resend_api_key", "mock")
    unknown = request("unknown@example.org")
    assert unknown.status_code == 202 and not deliver_in_memory(engine)
    assert request().json() == unknown.json()
    mail, = deliver_in_memory(engine)
    assert mail["to"] == [account["email"]]
    link = mail["text"].splitlines()[1]
    assert link.startswith("https://example.org/redefinir-senha#token=")
    first = link.split("#token=")[1]
    with sessions() as db:
        user = db.scalar(select(Usuario))
        assert first not in user.reset_digest
        user.reset_expiry = 0
        db.commit()
    assert reset(first).status_code == 400
    assert request().status_code == 202
    second_mail, = deliver_in_memory(engine)
    second = second_mail["text"].splitlines()[1].split("#token=")[1]
    # Uma nova solicitação fora da janela de deduplicação invalida o token anterior.
    later = email_outbox.now_seconds() + 61
    monkeypatch.setattr(email_outbox, "now_seconds", lambda: later)
    assert request().status_code == 202
    third_mail, = deliver_in_memory(engine)
    third = third_mail["text"].splitlines()[1].split("#token=")[1]
    assert request().json() == unknown.json() and not deliver_in_memory(engine)
    assert reset(second).status_code == 400
    assert reset(third).status_code == 200
    assert reset(third).status_code == 400
    assert old.get(base + "/me").status_code == 401
    assert old.post(base + "/refresh").status_code == 401
    assert client.post(base + "/login", json=account).status_code == 401
    assert client.post(base + "/login", json={**account, "password": "NovaSenha2"}).status_code == 200
    with sessions() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.acao == "PASSWORD_RESET"))
