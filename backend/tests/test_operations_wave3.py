import json
import logging
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import AutoSolarAPI, app


def test_correlated_errors_without_secrets_or_unbounded_routes(caplog):
    private = "pessoa@example.test"
    api = AutoSolarAPI()

    @api.get("/sample/{document}")
    def error(document: str):
        raise RuntimeError(private)

    with caplog.at_level(logging.INFO, logger="autosolar.operations"):
        client = TestClient(api, raise_server_exceptions=False)
        response = client.get("/sample/12345678901?token=secret-value", headers={
            "Authorization": "Bearer secret-value", "X-Correlation-ID": private})
        missing = client.get("/arbitrary/" + private)

    assert response.status_code == 500 and missing.status_code == 404
    assert UUID(response.headers["X-Correlation-ID"]).version == 4
    assert missing.headers["X-Correlation-ID"] != response.headers["X-Correlation-ID"]
    messages = [r.getMessage() for r in caplog.records if r.name == "autosolar.operations"]
    assert all(value not in str(messages) for value in (private, "12345678901", "secret-value"))
    entries = [json.loads(m) for m in messages]
    failure = next(row for row in entries if row["event"] == "http" and row["status"] == 500)
    assert failure["route"] == "/sample/{document}" and failure["errors_total"] >= 1
    assert failure["correlation_id"] == response.headers["X-Correlation-ID"]
    assert any(row["event"] == "operations_alert" and row["reason"] == "http_5xx" for row in entries)
    assert any(row["event"] == "http" and row["route"] == "unmatched" and row["status"] == 404 for row in entries)


def test_correlation_survives_origin_guard_and_health():
    client = TestClient(app)
    assert client.get("/live").headers["X-Correlation-ID"]
    error = client.post("/api/v1/projects", headers={"Origin": "https://untrusted.invalid"})
    assert error.status_code >= 400 and error.headers["X-Correlation-ID"]


def test_production_diagnostic_drops_trace_and_raw_access_log():
    from app.core.observability import SafeRequestLog
    redaction = SafeRequestLog()
    record = logging.LogRecord("uvicorn.error", logging.ERROR, "", 1, "token=%s", ("sensitive",),
                               (ValueError, ValueError("sensitive"), None))
    assert redaction.filter(record)
    assert "sensitive" not in logging.Formatter().format(record)
    record.name = "uvicorn.access"
    assert not redaction.filter(record)
