import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base
from app.models.integrador import TenantUsageEvent
from app.services import invoice_extractor, storage_service


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/costs.db")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def context(user="one", company="test"):
    return SimpleNamespace(usuario_id=user, integrador_id=company, plano="free_dev")


@pytest.fixture
def budget(monkeypatch):
    for scope in ("tenant", "user"):
        for period in ("daily", "monthly"):
            monkeypatch.setattr(settings, f"ai_{scope}_{period}_cents", 100)
            monkeypatch.setattr(settings, f"ai_{scope}_{period}_calls", 100)
    monkeypatch.setattr(settings, "ai_call_max_cents", 10)


def test_no_implicit_paid_ai(engine):
    from app.services.ai_budget import call_paid_ai
    provider = Mock()
    with Session(engine) as db, pytest.raises(HTTPException) as error:
        call_paid_ai(db, context(), provider)
    assert error.value.detail["code"] == "ai_budget_unconfigured"
    provider.assert_not_called()


@pytest.mark.parametrize("scope", ["tenant", "user"])
@pytest.mark.parametrize("period", ["daily", "monthly"])
@pytest.mark.parametrize("unit,limit", [("calls", 1), ("cents", 15)])
def test_budget_blocks_before_dispatch(engine, budget, monkeypatch, caplog, scope, period, unit, limit):
    from app.services.ai_budget import call_paid_ai

    monkeypatch.setattr(settings, f"ai_{scope}_{period}_{unit}", limit)
    provider = Mock(return_value="result")
    with Session(engine) as db:
        assert call_paid_ai(db, context(), provider) == "result"
    with Session(engine) as db, pytest.raises(HTTPException) as error:
        call_paid_ai(db, context("two" if scope == "tenant" else "one"), provider)
    assert error.value.status_code == 429
    assert error.value.detail["code"] == "ai_budget_exceeded"
    assert provider.call_count == 1
    assert "operations_alert" in caplog.text and "ai_budget_exceeded" in caplog.text
    with Session(engine) as db:
        assert call_paid_ai(db, context("other", "other"), provider) == "result"


def test_failed_dispatch_spends_reservation_and_calendar_resets(engine, budget, monkeypatch):
    from app.services.ai_budget import call_paid_ai

    monkeypatch.setattr(settings, "ai_tenant_monthly_cents", 10)
    provider = Mock(side_effect=TimeoutError())
    with Session(engine) as db:
        with pytest.raises(TimeoutError):
            call_paid_ai(db, context(), provider)
        with pytest.raises(HTTPException):
            call_paid_ai(db, context(), provider)
        event = db.scalar(select(TenantUsageEvent))
        event.created_at = datetime(2000, 12, 31, tzinfo=timezone.utc)
        db.commit()
        assert call_paid_ai(db, context(), lambda: "new month") == "new month"
    provider.assert_called_once()


def test_last_reservation_is_atomic(engine, budget, monkeypatch):
    from app.services.ai_budget import call_paid_ai
    monkeypatch.setattr(settings, "ai_tenant_daily_cents", 10)
    provider = Mock(return_value=200)

    def dispatch(user):
        with Session(engine) as db:
            try:
                return call_paid_ai(db, context(user), provider)
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(dispatch, ["one", "two"])) == [200, 429]
    provider.assert_called_once()


def test_ocr_limit_preserves_reason_and_stops_before_engine(engine, budget, monkeypatch):
    monkeypatch.setattr(settings, "ai_user_monthly_calls", 0)
    worker = Mock()

    async def fake_read(data, ext, tenant, reserve):
        reserve()
        worker()
        pytest.fail("OCR não deveria iniciar")

    monkeypatch.setattr(invoice_extractor, "read", fake_read)
    monkeypatch.setattr(storage_service, "delete_private_file", Mock())
    saved = dict(raw_bytes=b"synthetic", original_filename="test.jpg", content_type="image/jpeg",
                 storage_key="invalid", file_size=9)
    with Session(engine) as db, pytest.raises(HTTPException) as error:
        asyncio.run(invoice_extractor.extract_saved_invoice(db, context(), saved))
    assert error.value.status_code == 429 and error.value.detail["code"] == "ai_budget_exceeded"
    worker.assert_not_called()
