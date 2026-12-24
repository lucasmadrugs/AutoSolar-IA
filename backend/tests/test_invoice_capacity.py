import asyncio
import fcntl
from pathlib import Path

import pytest

from app.services import invoice_pipeline as pipeline
from app.services.invoice_extractor import generate_sample_invoice_pdf


def test_beta_manual_no_worker_or_charge(monkeypatch):
    monkeypatch.setattr(pipeline, "execute", lambda *a: pytest.fail("motor desnecessário"))
    result = asyncio.run(pipeline.read(b"\xff\xd8\xff", "jpg", None, lambda: pytest.fail("cobrança")))
    assert result.codes == ["ocr_disabled"]


def test_native_runs_during_ocr():
    with pipeline.WORKER.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = asyncio.run(pipeline.read(generate_sample_invoice_pdf()[0], "pdf", None, None))
        assert result.engines == ["native"]


def test_cancel_reaps_before_unlock(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "enabled", lambda: True)
    marker = tmp_path / "pid"
    worker = tmp_path / "dummy.py"
    worker.write_text(f"import os,time\nopen({str(marker)!r},'w').write(str(os.getpid()))\ntime.sleep(20)")
    monkeypatch.setattr(pipeline, "WORKER", worker)

    async def check():
        task = asyncio.create_task(pipeline.read(b"\xff\xd8\xff", "jpg", None, None))
        for _ in range(150):
            if marker.exists() and marker.read_text():
                break
            await asyncio.sleep(0.02)
        pid = int(marker.read_text())
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with worker.open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert not Path(f"/proc/{pid}").exists()

    asyncio.run(check())


def test_free_capacity_even_when_flag_on(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "invoice_ocr_enabled", True)
    monkeypatch.setattr(pipeline, "capacity", lambda: (0.1, 512))
    assert not pipeline.enabled()


def test_worker_above_rss_limit_is_terminated(tmp_path, monkeypatch):
    import time

    worker = tmp_path / "dummy.py"
    worker.write_text("import time; time.sleep(10)")
    monkeypatch.setattr(pipeline, "WORKER", worker)
    monkeypatch.setattr(pipeline, "group_rss", lambda pid: 385 * 1024)
    assert pipeline.execute(b"", "pp", 0, time.monotonic() + 1)["error"] == "memory_limit"


def test_stale_ocr_reservation_does_not_spend_quota():
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import select, create_engine
    from sqlalchemy.orm import Session
    from app.core.database import Base
    from app.services.quota_service import TenantUsageEvent, countable_usage

    now = datetime.now(timezone.utc)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for operation, status, age in (
            ("ocr", "attempt", 0),
            ("ocr", "attempt", 10),
            ("ocr", "refunded", 0),
            ("ocr", "ok", 10),
            ("pdf", "attempt", 10),
        ):
            db.add(
                TenantUsageEvent(
                    operation=operation,
                    status=status,
                    integrador_id="teste",
                    created_at=now - timedelta(minutes=age),
                )
            )
        db.flush()
        assert sorted(db.scalars(select(TenantUsageEvent.operation).where(countable_usage(now)))) == [
            "ocr",
            "ocr",
            "pdf",
        ]
