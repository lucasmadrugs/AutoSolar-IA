from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from legal_fixtures import accepted_documents
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.auth import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from app.core.config import Settings, settings
from app.core.database import Base, get_db
from app.main import app
from app.models.integrador import UserSession, Usuario


def _register_and_login_payload(email: str, password: str = "FraseSeguraSessao2026") -> dict:
    return {
        "acceptances": accepted_documents(),
        "nome_empresa": "Integradora Sessoes",
        "cnpj": "12.345.678/0001-90",
        "nome_usuario": "Engenheiro Sessao",
        "email": email,
        "password": password,
    }


@pytest.fixture
def env(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'p12.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(engine)

    def override_get_db():
        with SessionLocal() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    return SessionLocal


def test_p12_login_register_and_refresh_never_expose_access_token_in_json(env):
    client = TestClient(app, client=("198.51.100.71", 53001))

    reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_and_login_payload("notoken@solar.test"),
    )
    assert reg.status_code == 201, reg.text
    assert "access_token" not in reg.json()
    assert ACCESS_COOKIE_NAME in reg.cookies
    assert REFRESH_COOKIE_NAME in reg.cookies

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "notoken@solar.test", "password": "FraseSeguraSessao2026"},
    )
    assert login.status_code == 200, login.text
    assert "access_token" not in login.json()

    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200, ref.text
    assert "access_token" not in ref.json()


def test_p12_reused_old_refresh_token_revokes_entire_session_family(env):
    SessionLocal = env
    client = TestClient(app, client=("198.51.100.72", 53002))
    reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_and_login_payload("reuse@solar.test"),
    )
    assert reg.status_code == 201

    # Captura refresh token original (v1) antes da rotação
    refresh_v1 = client.cookies.get(REFRESH_COOKIE_NAME)
    assert refresh_v1

    # Rotação legítima: emite refresh v2
    r1 = client.post("/api/v1/auth/refresh")
    assert r1.status_code == 200
    refresh_v2 = client.cookies.get(REFRESH_COOKIE_NAME)
    assert refresh_v2 and refresh_v2 != refresh_v1

    # Atacante tenta reutilizar refresh v1 antigo -> 401 e revoga TODA a família
    attacker = TestClient(app, client=("198.51.100.73", 53003))
    attacker.cookies.set(REFRESH_COOKIE_NAME, refresh_v1)
    reused = attacker.post("/api/v1/auth/refresh")
    assert reused.status_code == 401

    # Mesmo a sessão legítima (v2) da mesma família fica imediatamente revogada!
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/refresh").status_code == 401

    with SessionLocal() as db:
        sessions = db.scalars(select(UserSession)).all()
        assert sessions and all(s.revoked_reason == "refresh_reuse_detected" for s in sessions)


def test_p12_logout_invalidates_copied_refresh_and_access_cookies(env):
    client = TestClient(app, client=("198.51.100.74", 53004))
    reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_and_login_payload("logout@solar.test"),
    )
    assert reg.status_code == 201

    copied = TestClient(app, client=("198.51.100.75", 53005))
    copied.cookies.update(client.cookies)
    assert copied.get("/api/v1/auth/me").status_code == 200

    # Logout no cliente original revoga sessão no servidor
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200

    # Cookies copiados antes do logout NÃO funcionam mais em /me nem em /refresh
    assert copied.get("/api/v1/auth/me").status_code == 401
    assert copied.post("/api/v1/auth/refresh").status_code == 401


def test_p12_password_change_invalidates_previous_sessions_and_sessions_api_works(env):
    SessionLocal = env
    device_a = TestClient(app, client=("198.51.100.76", 53006), headers={"User-Agent": "DeviceA-Chrome"})
    device_b = TestClient(app, client=("198.51.100.77", 53007), headers={"User-Agent": "DeviceB-Firefox"})

    assert device_a.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_and_login_payload("sessions@solar.test", "SenhaInicialSegura2026"),
    ).status_code == 201

    assert device_b.post(
        "/api/v1/auth/login",
        json={"email": "sessions@solar.test", "password": "SenhaInicialSegura2026"},
    ).status_code == 200

    # API lista as 2 sessões ativas e identifica a atual
    listed = device_a.get("/api/v1/auth/sessions")
    assert listed.status_code == 200
    sessions_data = listed.json()
    assert len(sessions_data) == 2
    assert sum(1 for s in sessions_data if s["is_current"]) == 1

    # Revoga sessão específica do device B via API
    other_sid = next(s["session_id"] for s in sessions_data if not s["is_current"])
    del_res = device_a.delete(f"/api/v1/auth/sessions/{other_sid}")
    assert del_res.status_code == 200
    assert device_b.get("/api/v1/auth/me").status_code == 401
    assert device_b.post("/api/v1/auth/refresh").status_code == 401

    # Device B faz login novamente antes da troca de senha
    assert device_b.post(
        "/api/v1/auth/login",
        json={"email": "sessions@solar.test", "password": "SenhaInicialSegura2026"},
    ).status_code == 200
    assert device_b.get("/api/v1/auth/me").status_code == 200

    # Troca de senha em device A invalida sessões anteriores (device B cai em /me e /refresh)
    chg = device_a.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "SenhaInicialSegura2026",
            "new_password": "NovaFraseSolarSegura2026",
        },
    )
    assert chg.status_code == 200, chg.text
    assert "access_token" not in chg.json()
    assert device_b.get("/api/v1/auth/me").status_code == 401
    assert device_b.post("/api/v1/auth/refresh").status_code == 401

    # Sessão nova de device A continua funcionando
    assert device_a.get("/api/v1/auth/me").status_code == 200

    # Desativação do usuário invalida sessões existentes imediatamente
    with SessionLocal() as db:
        u = db.scalar(select(Usuario))
        u.ativo = False
        db.commit()
    assert device_a.get("/api/v1/auth/me").status_code == 401
    assert device_a.post("/api/v1/auth/refresh").status_code == 401


def test_p12_token_with_wrong_issuer_or_audience_or_supabase_secret_is_rejected(env, monkeypatch):
    client = TestClient(app, client=("198.51.100.78", 53008))
    reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json=_register_and_login_payload("claims@solar.test"),
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["usuario_id"]
    integrador_id = reg.json()["user"]["integrador_id"]

    now = datetime.now(timezone.utc)
    base_claims = {
        "sub": user_id,
        "integrador_id": integrador_id,
        "role": "admin",
        "pwd": 0,
        "type": "access",
        "sid": "fake-sid",
        "fid": "fake-fid",
        "jti": "fake-jti",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }

    # Emissor incorreto -> 401
    wrong_iss = jwt.encode(
        {**base_claims, "iss": "other-issuer", "aud": settings.jwt_audience},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    c1 = TestClient(app)
    c1.cookies.set(ACCESS_COOKIE_NAME, wrong_iss)
    assert c1.get("/api/v1/auth/me").status_code == 401

    # Audiência incorreta -> 401
    wrong_aud = jwt.encode(
        {**base_claims, "iss": settings.jwt_issuer, "aud": "other-audience"},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    c2 = TestClient(app)
    c2.cookies.set(ACCESS_COOKIE_NAME, wrong_aud)
    assert c2.get("/api/v1/auth/me").status_code == 401

    # Token assinado com SUPABASE_JWT_SECRET (fallback antigo) -> recusado (401)
    legacy_secret = "sb-legacy-secret-for-test-at-least-32-bytes"
    monkeypatch.setattr(settings, "supabase_jwt_secret", legacy_secret)
    sb_token = jwt.encode(
        {
            "sub": "sb-user-1",
            "email": "claims@solar.test",
            "aud": "authenticated",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        legacy_secret,
        algorithm="HS256",
    )
    c3 = TestClient(app)
    c3.cookies.set(ACCESS_COOKIE_NAME, sb_token)
    assert c3.get("/api/v1/auth/me").status_code == 401


def test_p12_production_settings_enforce_secure_cookie_and_exact_cors_origins():
    # Produção sem COOKIE_SECURE=true deve falhar
    with pytest.raises(ValueError, match="COOKIE_SECURE"):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret_key="segredo-de-producao-forte-para-teste",
            cookie_secure=False,
            cors_origins="https://app.autosolar.com.br",
        )

    # Produção com wildcard CORS '*' deve falhar
    with pytest.raises(ValueError, match="wildcard"):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret_key="segredo-de-producao-forte-para-teste",
            cookie_secure=True,
            cors_origins="*",
        )

    # Produção com COOKIE_SECURE=true, SameSite=lax e origem exata passa
    prod = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret_key="segredo-de-producao-forte-para-teste",
        cookie_secure=True,
        cookie_samesite="lax",
        cors_origins="https://app.autosolar.com.br",
    )
    assert prod.cookie_secure is True
    assert prod.cookie_samesite == "lax"
    assert prod.cors_origins_list == ["https://app.autosolar.com.br"]


def test_two_tabs_share_one_rotation(env):
    from concurrent.futures import ThreadPoolExecutor

    clients = [TestClient(app, client=("198.51.100.72", 53100 + i)) for i in range(2)]
    assert clients[0].post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                           json=_register_and_login_payload("tabs@solar.test")).status_code == 201
    clients[1].cookies.update(clients[0].cookies)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda c: c.post("/api/v1/auth/refresh"), clients))
    assert [r.status_code for r in results] == [200, 200]
    from app.core.auth import decode_token_payload
    assert len({decode_token_payload(c.cookies.get(REFRESH_COOKIE_NAME), expected_type="refresh")["jti"] for c in clients}) == 1
    assert clients[0].get("/api/v1/auth/me").status_code == 200


def test_session_absolute_deadline(env):
    from datetime import datetime, timedelta, timezone

    client = TestClient(app)
    assert client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"},
                       json=_register_and_login_payload("deadline@solar.test")).status_code == 201
    with env.begin() as db:
        db.scalar(select(UserSession)).created_at = datetime.now(timezone.utc) - timedelta(days=31)
    assert client.post("/api/v1/auth/refresh").status_code == 401


@pytest.mark.parametrize("origin", ["http://testserver", "https://testserver/path", "https://testserver?x", ""])
def test_production_requires_exact_https_origin(origin):
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(_env_file=None, app_env="production", jwt_secret_key=settings.jwt_secret_key,
                 cookie_secure=True, cors_origins=origin)
