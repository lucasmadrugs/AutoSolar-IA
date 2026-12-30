from __future__ import annotations

from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from legal_fixtures import accepted_documents
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.integrador import AuthSecurityEvent


def _make_db(tmp_path, name: str):
    engine = create_engine(f"sqlite:///{tmp_path / name}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(engine)

    def override_get_db():
        with SessionLocal() as db:
            yield db

    return SessionLocal, override_get_db


def _register_payload(email: str, password: str = "FraseLongaSeguraSolar") -> dict:
    return {
        "acceptances": accepted_documents(),
        "nome_empresa": "Integradora Solar Teste",
        "cnpj": "12.345.678/0001-90",
        "nome_usuario": "Engenheiro Teste",
        "email": email,
        "password": password,
    }


def test_p02_login_repeated_failures_trigger_429_and_challenge_without_locking_simple_typo(tmp_path, monkeypatch):
    SessionLocal, override_get_db = _make_db(tmp_path, "p02_login.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    client = TestClient(app, client=("198.51.100.10", 50001))
    reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("ana@solar.test", "SenhaCorretaLonga"),
    )
    assert reg.status_code == 201

    # 1 e 2 erros simples de digitação não bloqueiam usuário legítimo
    for _ in range(2):
        bad = client.post("/api/v1/auth/login", json={"email": "ana@solar.test", "password": "ErradaPassword1"})
        assert bad.status_code == 401
        assert bad.json()["detail"] == "E-mail ou senha inválidos."

    # Login correto logo após erro simples funciona e limpa falhas anteriores
    ok = client.post("/api/v1/auth/login", json={"email": "ana@solar.test", "password": "SenhaCorretaLonga"})
    assert ok.status_code == 200

    # Tentativas repetidas (4 falhas consecutivas armam backoff progressivo -> 5ª recebe 429)
    statuses = []
    headers_429 = {}
    for _ in range(5):
        res = client.post("/api/v1/auth/login", json={"email": "ana@solar.test", "password": "SenhaErradaQualquer"})
        statuses.append(res.status_code)
        if res.status_code == 429:
            headers_429 = dict(res.headers)
    assert statuses[:4] == [401, 401, 401, 401]
    assert statuses[4] == 429
    assert int(headers_429.get("retry-after", "0")) >= 1

    # Confirma registro de eventos de abuso sem guardar senha ou e-mail em claro
    with SessionLocal() as db:
        events = db.scalars(select(AuthSecurityEvent)).all()
        event_types = {e.event_type for e in events}
        assert "LOGIN_FAILED" in event_types
        assert "LOGIN_RATE_LIMITED" in event_types or "LOGIN_CHALLENGE_REQUIRED" in event_types
        for ev in events:
            serialized = str(ev.details)
            assert "SenhaErradaQualquer" not in serialized
            assert "ana@solar.test" not in serialized


def test_p02_mass_registration_from_same_ip_is_rate_limited(tmp_path, monkeypatch):
    SessionLocal, override_get_db = _make_db(tmp_path, "p02_mass_reg.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "auth_register_ip_limit", 3)

    client = TestClient(app, client=("198.51.100.22", 50002))
    for i in range(3):
        res = client.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json=_register_payload(f"conta{i}@solar.test"),
        )
        assert res.status_code == 201

    blocked = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("conta3@solar.test"),
    )
    assert blocked.status_code == 429
    assert int(blocked.headers.get("retry-after", "0")) >= 1

    with SessionLocal() as db:
        ev = db.scalar(select(AuthSecurityEvent).where(AuthSecurityEvent.event_type == "REGISTER_RATE_LIMITED"))
        assert ev is not None


def test_p02_recovery_behind_local_proxy_does_not_block_other_users(tmp_path, monkeypatch):
    _, override_get_db = _make_db(tmp_path, "p02_recovery_proxy.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "public_web_url", "https://autosolar.example.org")
    monkeypatch.setattr(settings, "password_reset_from", "AutoSolar IA <auth@autosolar.example.org>")
    monkeypatch.setattr(settings, "resend_api_key", "mock-key")
    monkeypatch.setattr(settings, "trusted_proxies", "127.0.0.1/32,::1/128,10.0.0.0/8")
    monkeypatch.setattr(settings, "auth_recovery_ip_limit", 2)

    # Todas as requisições chegam ao FastAPI pelo proxy local Next.js em 127.0.0.1
    proxy_client = TestClient(app, client=("127.0.0.1", 50003))
    reg_b = proxy_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "203.0.113.20, 10.0.0.5"},
        json=_register_payload("usuario.b@solar.test"),
    )
    assert reg_b.status_code == 201

    with patch("app.api.v1.recovery.httpx.post") as mock_send:
        mock_send.return_value = httpx.Response(200, request=httpx.Request("POST", "https://api.resend.com/emails"))

        # Usuário A (IP 203.0.113.10) esgota o limite de recuperação do próprio IP
        for i in range(2):
            res = proxy_client.post(
                "/api/v1/auth/forgot-password",
                headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.5"},
                json={"email": f"alvo{i}@solar.test"},
            )
            assert res.status_code == 202

        blocked_a = proxy_client.post(
            "/api/v1/auth/forgot-password",
            headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.5"},
            json={"email": "alvo2@solar.test"},
        )
        assert blocked_a.status_code == 429

        # Usuário B (IP 203.0.113.20) atrás do MESMO proxy 127.0.0.1 continua atendido normalmente
        ok_b = proxy_client.post(
            "/api/v1/auth/forgot-password",
            headers={"X-Forwarded-For": "203.0.113.20, 10.0.0.5"},
            json={"email": "usuario.b@solar.test"},
        )
        assert ok_b.status_code == 202
        assert mock_send.call_count == 1
        assert mock_send.call_args.kwargs["json"]["to"] == ["usuario.b@solar.test"]


def test_p02_spoofed_x_forwarded_for_cannot_alter_audit_ip_or_bypass_rate_limit(tmp_path, monkeypatch):
    SessionLocal, override_get_db = _make_db(tmp_path, "p02_xff_spoof.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "trusted_proxies", "127.0.0.1/32,::1/128")
    monkeypatch.setattr(settings, "auth_register_ip_limit", 2)

    # Caso 1: Peer direto NÃO confiável tentando forjar X-Forwarded-For diferente a cada requisição
    direct_client = TestClient(app, client=("198.51.100.77", 50004))
    r1 = direct_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "1.1.1.1"},
        json=_register_payload("direct1@solar.test"),
    )
    r2 = direct_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "2.2.2.2"},
        json=_register_payload("direct2@solar.test"),
    )
    r3 = direct_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "3.3.3.3"},
        json=_register_payload("direct3@solar.test"),
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    # Mesmo trocando X-Forwarded-For, o limite por IP real (198.51.100.77) bloqueia a 3ª tentativa
    assert r3.status_code == 429

    with SessionLocal() as db:
        reg_logs = db.scalars(select(AuditLog).where(AuditLog.acao == "REGISTER_INTEGRADOR")).all()
        assert len(reg_logs) == 2
        assert all(log.ip == "198.51.100.77" for log in reg_logs)

    # Caso 2: Atrás de proxy confiável (127.0.0.1), cliente tenta forjar IP à esquerda de X-Forwarded-For
    # Render anexa o IP real (203.0.113.88) à direita.
    proxy_client = TestClient(app, client=("127.0.0.1", 50005))
    p1 = proxy_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "8.8.8.8, 203.0.113.88"},
        json=_register_payload("proxy1@solar.test"),
    )
    p2 = proxy_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "9.9.9.9, 203.0.113.88"},
        json=_register_payload("proxy2@solar.test"),
    )
    p3 = proxy_client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1", "X-Forwarded-For": "4.4.4.4, 203.0.113.88"},
        json=_register_payload("proxy3@solar.test"),
    )
    assert p1.status_code == 201
    assert p2.status_code == 201
    assert p3.status_code == 429

    with SessionLocal() as db:
        proxy_logs = db.scalars(
            select(AuditLog).where(AuditLog.acao == "REGISTER_INTEGRADOR")
        ).all()
        ips = [log.ip for log in proxy_logs]
        assert ips.count("203.0.113.88") == 2
        assert "8.8.8.8" not in ips and "9.9.9.9" not in ips


def test_p02_register_and_recovery_do_not_confirm_email_existence_and_password_policy_is_unified(tmp_path, monkeypatch):
    _, override_get_db = _make_db(tmp_path, "p02_enum_pwd.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "public_web_url", "https://autosolar.example.org")
    monkeypatch.setattr(settings, "password_reset_from", "AutoSolar IA <auth@autosolar.example.org>")
    monkeypatch.setattr(settings, "resend_api_key", "mock-key")

    client = TestClient(app, client=("198.51.100.30", 50006))

    # Política unificada: rejeita 6 caracteres e senhas comuns; aceita frase longa sem símbolos
    short_pwd = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("curta@solar.test", "123456"),
    )
    assert short_pwd.status_code in (400, 422)

    common_pwd = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("comum@solar.test", "12345678"),
    )
    assert common_pwd.status_code == 400

    # Frase sem símbolos arbitrários é aceita (NIST 800-63B)
    created = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("existente@solar.test", "minha frase solar segura"),
    )
    assert created.status_code == 201

    # Cadastro duplicado NÃO retorna 409 nem confirma que o e-mail já existe
    dup = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("existente@solar.test", "outra frase solar segura"),
    )
    assert dup.status_code != 409
    assert dup.status_code == 400
    detail_lower = dup.json()["detail"].lower()
    assert "já existe" not in detail_lower
    assert "cadastrad" not in detail_lower

    # Modo resposta uniforme (para quando confirmação por e-mail estiver ativa): 202 idêntico para novo e existente
    monkeypatch.setattr(settings, "auth_register_uniform_response", True)
    u_existing = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("existente@solar.test", "outra frase solar segura"),
    )
    u_new = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_payload("novo.uniforme@solar.test", "outra frase solar segura"),
    )
    assert u_existing.status_code == 202
    assert u_new.status_code == 202
    assert u_existing.json() == u_new.json()

    # Recuperação retorna resposta idêntica (202 + mesma mensagem) para e-mail existente e inexistente
    with patch("app.api.v1.recovery.httpx.post") as mock_send:
        mock_send.return_value = httpx.Response(200, request=httpx.Request("POST", "https://api.resend.com/emails"))
        rec_existing = client.post("/api/v1/auth/forgot-password", json={"email": "existente@solar.test"})
        rec_missing = client.post("/api/v1/auth/forgot-password", json={"email": "naoexiste@solar.test"})
        assert rec_existing.status_code == 202
        assert rec_missing.status_code == 202
        assert rec_existing.json() == rec_missing.json()
        assert mock_send.call_count == 1
        token = mock_send.call_args.kwargs["json"]["text"].splitlines()[1].split("#token=")[1]

        # Reset também aplica a mesma política de senhas comuns
        weak_reset = client.post("/api/v1/auth/reset-password", json={"token": token, "password": "password123"})
        assert weak_reset.status_code == 400
        ok_reset = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "password": "nova frase solar segura"},
        )
        assert ok_reset.status_code == 200


def test_account_pressure_does_not_lock_another_ip(tmp_path, monkeypatch):
    from app.services.rate_limit_service import record_login_failure

    sessions, override = _make_db(tmp_path, "account.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    client = TestClient(app, client=("198.51.100.10", 50100))
    data = _register_payload("login@solar.test")
    assert client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"}, json=data).status_code == 201
    with sessions.begin() as db:
        for _ in range(8):
            record_login_failure(db, client_ip="198.51.100.11", normalized_email=data["email"])
    assert client.post("/api/v1/auth/login", json={k: data[k] for k in ("email", "password")}).status_code == 200


def test_incomplete_captcha_config_rejected():
    from app.core.config import Settings

    with pytest.raises(ValueError, match="CAPTCHA"):
        Settings(app_env="production", auth_captcha_provider="turnstile", auth_captcha_secret="",
                 jwt_secret_key=settings.jwt_secret_key, cookie_secure=True)


def test_change_password_limit(tmp_path, monkeypatch):
    _, override = _make_db(tmp_path, "password.db")
    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    client = TestClient(app)
    assert client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                       json=_register_payload("change@solar.test")).status_code == 201
    payload = {"current_password": "IncorrectCurrent", "new_password": "NovaSenhaDeTesteLonga"}
    for _ in range(5):
        assert client.post("/api/v1/auth/change-password", json=payload).status_code == 401
    assert client.post("/api/v1/auth/change-password", json=payload).status_code == 429
