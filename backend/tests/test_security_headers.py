import json
import logging
import runpy
from pathlib import Path

import pytest
from app.core.config import Settings
from fastapi import HTTPException
from fastapi.testclient import TestClient


@pytest.mark.parametrize("production", [False, True])
def test_security_headers_and_schema(monkeypatch, production, tmp_path, caplog):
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

    @app.get("/test-explicit-error")
    def explicit():
        raise HTTPException(500, detail="Falha simulada", headers={"X-Internal": "privado"})

    @app.get("/test-domain-error")
    def domain():
        raise HTTPException(429, detail="Aguarde.", headers={"Retry-After": "10"})

    monkeypatch.setattr(logging.getLogger("autosolar.operations"), "propagate", True)
    caplog.set_level("INFO", logger="autosolar.operations")
    client = TestClient(app, raise_server_exceptions=False)
    domain_response = client.get("/test-domain-error")
    assert domain_response.json() == {"detail": "Aguarde."}
    assert domain_response.headers["retry-after"] == "10"
    cases = {"/health": 200, "/api/absent": 404, "/test-error": 500, "/test-explicit-error": 500}
    cases.update(
        dict.fromkeys(("/docs", "/redoc", "/openapi.json"), 404 if production else 200)
    )
    for path, expected in cases.items():
        response = client.get(path)
        assert response.status_code == expected
        if expected == 500:
            assert response.json() == {
                "code": "internal_error",
                "detail": "Não foi possível concluir a solicitação. Tente novamente.",
            }
            assert response.headers["X-Correlation-ID"]
            diagnostics = [json.loads(r.getMessage()) for r in caplog.records if r.name == "autosolar.operations"]
            assert any(
                event.get("event") == "internal_error"
                and event["correlation_id"] == response.headers["X-Correlation-ID"]
                and event["exception_type"] == ("RuntimeError" if path == "/test-error" else "HTTPException")
                for event in diagnostics
            )
            assert "Falha simulada" not in str(diagnostics)
            assert "X-Internal" not in response.headers
            assert response.headers["cache-control"] == "no-store"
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
