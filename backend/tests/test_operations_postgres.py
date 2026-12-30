"""Cenário PostgreSQL mínimo com a trava de alvo do ensaio de restauração."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import time

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import apply_postgres_rls_context
from app.models.integrador import TenantUsageEvent
from app.services.ai_budget import call_paid_ai
from app.services import generation_control
from scripts.backup_restore import connect
from test_backup_restore import lab  # noqa: F401


def test_postgres_budget_race_and_scoped_generation_receipt(lab, monkeypatch):
    # O fixture cria PGDATA exclusivamente local sem TCP, sem ler URL do ambiente.
    engine = create_engine("postgresql+psycopg://", creator=lambda: connect(lab / "pg"))
    ctx = SimpleNamespace(integrador_id="demo", usuario_id="admin")
    with engine.begin() as connection:
        connection.exec_driver_sql("""
            CREATE ROLE service_test NOINHERIT NOBYPASSRLS;
            GRANT autosolar_tenant TO service_test;
            CREATE TABLE tenant_usage_events (
                id varchar(36) PRIMARY KEY, integrador_id varchar(36), usuario_id varchar(36),
                operation varchar(48), units integer, status varchar(24),
                bytes_processed integer, duration_ms integer, created_at timestamptz
            );
            ALTER TABLE tenant_usage_events ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenant_usage_events FORCE ROW LEVEL SECURITY;
            GRANT SELECT, INSERT, UPDATE(status,bytes_processed,duration_ms)
                ON tenant_usage_events TO autosolar_tenant;
            CREATE POLICY scoped ON tenant_usage_events TO autosolar_tenant
                USING (integrador_id = current_setting('app.current_integrador_id',true));
        """)
    for scope in ("user", "tenant"):
        for period in ("daily", "monthly"):
            monkeypatch.setattr(settings, f"ai_{scope}_{period}_cents", 20)
    monkeypatch.setattr(settings, "ai_call_max_cents", 20)

    def dispatch(_):
        with Session(engine) as db:
            apply_postgres_rls_context(db, "demo", "admin", user_id="admin")
            try:
                return call_paid_ai(db, ctx, lambda: 200)
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(dispatch, range(2))) == [200, 429]

    with Session(engine) as db:
        apply_postgres_rls_context(db, "demo", "admin", user_id="admin")
        monkeypatch.setattr(generation_control, "get_owned_project_or_403",
                            lambda *_: SimpleNamespace(id="project", versao=1))
        args = {"project_id": "project", "idempotency_key": "synthetic"}
        receipt = generation_control._reserve(db, ctx, "zip", args)
        with pytest.raises(HTTPException) as duplicate:
            generation_control._reserve(db, ctx, "zip", args)
        assert duplicate.value.detail["code"] == "generation_pending"
        db.info["generation_ticket"] = (receipt, "demo", "admin", time.monotonic() + 10)
        with Session(engine) as service, service.begin():
            service.execute(text("SET LOCAL ROLE service_test"))
            generation_control.confirm_generation(db, service)
        assert db.get(TenantUsageEvent, receipt).status == "completed"
    with Session(engine) as other:
        apply_postgres_rls_context(other, "different", "admin", user_id="other")
        assert other.scalar(select(TenantUsageEvent)) is None
    engine.dispose()
