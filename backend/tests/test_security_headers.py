import runpy
from pathlib import Path

import pytest
from app.core.config import Settings
from fastapi.testclient import TestClient


@pytest.mark.parametrize("production", [False, True])
def test_security_headers_and_schema(monkeypatch, production, tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core import database

    local = create_engine(f"sqlite:///{tmp_path / 'headers.db'}")
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(local))
    monkeypatch.setenv("APP_ENV", "production" if production else "development")
    monkeypatch.setenv("CORS_ORIGINS", "https://testserver")
    monkeypatch.setattr("app.core.config.settings", Settings())
    # Inicializar as rotas sem recarregar o app compartilhado pela suíte.
    app = runpy.run_path(str(Path(__file__).parents[1] / "app/main.py"))["app"]

    database.Base.metadata.create_all(local)

    @app.get("/test-error")
    def fail():
        raise RuntimeError("Falha simulada")

    client = TestClient(app, raise_server_exceptions=False)
    cases = {"/health": 200, "/api/absent": 404, "/test-error": 500}
    cases.update(
        dict.fromkeys(("/docs", "/redoc", "/openapi.json"), 404 if production else 200)
    )
    for path, expected in cases.items():
        response = client.get(path)
        assert response.status_code == expected
        headers = response.headers
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert (
            headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
        )
        assert "content-security-policy" not in headers
        assert (
            "report-uri /api/csp-report"
            in headers["content-security-policy-report-only"]
        )
        assert headers.get("strict-transport-security") == (
            "max-age=31536000" if production else None
        )


def test_csp_reports_do_not_log_private_urls(caplog):
    from app.main import app

    client = TestClient(app)
    headers = {"Content-Type": "application/csp-report"}
    url = "/api/csp-report"
    report = {
        "csp-report": {
            "effective-directive": "img-src",
            "blocked-uri": "https://example.org/?token=privado",
            "document-uri": "https://example.org/projetos/privado",
        }
    }
    assert client.post(url, headers=headers, json=report).status_code == 204
    assert "directive=img-src resource=url" in caplog.text
    assert "privado" not in caplog.text
    assert client.post(url, json=report).status_code == 415
    assert client.post(url, headers=headers, content=b"{").status_code == 400
    assert client.post(url, headers=headers, content=b"x" * 16385).status_code == 413
