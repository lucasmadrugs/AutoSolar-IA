"""Rotas reais com duas sessões independentes e um gerador sintético controlável."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from threading import Event
import zipfile

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1 import homologation
from app.core.config import settings
from app.models.entitlement import ExtractionLedgerEvent
from app.models.integrador import TenantUsageEvent
from test_guided_flow_engine import _create_project, env  # noqa: F401


def archive():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("test.txt", b"synthetic")
    return buf.getvalue(), "test.zip"


@pytest.fixture
def dossier(env, monkeypatch):
    client, other, engine = env
    project = _create_project(client, utility="Light")
    path = f"/api/v1/projects/{project['id']}/homologation/dossier/zip"
    monkeypatch.setattr(homologation, "_check_export", lambda *args: None)
    return client, other, engine, path


@pytest.mark.parametrize("explicit", [True, False])
def test_concurrent_zip_one_artifact_one_extraction(dossier, monkeypatch, explicit, caplog):
    client, other, engine, path = dossier
    headers = {"X-Declaracao": "revisao-tecnica-v1"}
    if explicit:
        headers["X-Idempotency-Key"] = "synthetic-double-submit"
    entered, release = Event(), Event()
    calls = []

    def render(*args, **kwargs):
        calls.append(1)
        entered.set()
        assert release.wait(8)
        return archive()

    monkeypatch.setattr(homologation, "generate_homologation_zip", render)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(client.post, path, headers=headers)
        try:
            assert entered.wait(5)
            duplicate = client.post(path, headers=headers)
        finally:
            release.set()
        result = first.result(timeout=6)
    assert result.status_code == 200 and result.headers["X-Generation-State"] == "completed"
    assert duplicate.status_code == 409 and duplicate.json()["detail"]["code"] == "generation_pending"
    with zipfile.ZipFile(io.BytesIO(result.content)) as z:
        assert z.testzip() is None and z.read("test.txt") == b"synthetic"
    if explicit:
        retry = client.post(path, headers=headers)
        assert retry.status_code == 409 and retry.json()["detail"]["code"] == "generation_completed"
        changed = client.post(path + "?export_mode=pronto", headers=headers)
        assert changed.status_code == 409 and changed.json()["detail"]["code"] == "generation_key_conflict"
        assert other.post(path, headers=headers).status_code in (403, 404)
    assert calls == [1]
    with Session(engine) as db:
        row = db.scalars(select(ExtractionLedgerEvent)).one()
        assert row.file_sha256 == hashlib.sha256(result.content).hexdigest()
    assert "synthetic-double-submit" not in caplog.text


def test_timeout_fences_late_writer_and_allows_same_key_retry(dossier, monkeypatch):
    client, _, engine, path = dossier
    headers = {"X-Declaracao": "revisao-tecnica-v1", "X-Idempotency-Key": "timeout-retry"}
    from app.services import generation_control
    release, late_rejected = Event(), Event()
    confirm = generation_control.confirm_generation

    def check_late(db, transaction):
        try:
            confirm(db, transaction)
        except generation_control.HTTPException as error:
            if error.status_code == 504:
                late_rejected.set()
            raise

    monkeypatch.setattr(generation_control, "confirm_generation", check_late)

    def slow(*args, **kwargs):
        assert release.wait(5)
        return archive()

    monkeypatch.setattr(homologation, "generate_homologation_zip", slow)
    monkeypatch.setattr(settings, "generation_timeout_seconds", 0.35)
    try:
        timeout = client.post(path, headers=headers)
        assert timeout.status_code == 504 and timeout.json()["detail"]["code"] == "generation_timeout"
        assert timeout.headers["X-Generation-State"] == "failed"
    finally:
        release.set()
    assert late_rejected.wait(5)
    monkeypatch.setattr(settings, "generation_timeout_seconds", 10)
    monkeypatch.setattr(homologation, "generate_homologation_zip", lambda *a, **kw: archive())
    retried = client.post(path, headers=headers)
    assert retried.status_code == 200
    with Session(engine) as db:
        assert len(db.scalars(select(ExtractionLedgerEvent)).all()) == 1
        states = db.scalars(select(TenantUsageEvent.status).where(TenantUsageEvent.operation.like("gen:%"))).all()
        assert sorted(states) == ["completed", "timeout"]


def test_failed_generation_safe_retry_without_duplicate_audit(dossier, monkeypatch, caplog):
    client, _, engine, path = dossier
    headers = {"X-Declaracao": "revisao-tecnica-v1", "X-Idempotency-Key": "retry-after-error"}

    def fail(*args, **kwargs):
        raise RuntimeError("private@example.invalid")

    monkeypatch.setattr(homologation, "generate_homologation_zip", fail)
    response = client.post(path, headers=headers)
    assert response.status_code == 500 and response.headers["X-Generation-State"] == "failed"
    assert response.json() == {"detail": {"code": "generation_failed", "message": "Falha na geração. Tente novamente."}}
    assert "private@example.invalid" not in response.text + caplog.text
    monkeypatch.setattr(homologation, "generate_homologation_zip", lambda *a, **kw: archive())
    assert client.post(path, headers=headers).status_code == 200
    with Session(engine) as db:
        assert len(db.scalars(select(ExtractionLedgerEvent)).all()) == 1
