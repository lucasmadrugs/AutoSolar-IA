"""Fixtures sintéticas. Inclui prova PostgreSQL apenas no serviço de teste descartável."""

import os
from pathlib import Path
from uuid import uuid4
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.main import app
from app.models.technical_profile import TechnicalProfile
from app.models.integrador import Integrador
from app.models.audit_log import AuditLog
from app.core import database
from app.core.config import settings
from test_admin_panel import env, _register, _set_roles, _create_project, _assert_no_store_headers
from test_postgres_rls import engine

ROOT = "/api/admin/crm"


def register(c, name):
    return _register(c, empresa=name, email=f"{uuid4().hex[:8]}@example.org")["user"]


def fields(uid):
    return dict(
        name="Empresa de teste",
        city="São Carlos",
        uf="SP",
        owner_id=uid,
        source="cold_call",
        utilities=["ESS", "CPFL"],
        contact="Contato reservado",
        email="segredo@example.org",
        phone="11900001234",
    )


@pytest.fixture
def admin(env):
    with TestClient(app) as c:
        u = register(c, "Conta interna")
        _set_roles(env, u["usuario_id"], platform_role="platform_admin")
        yield c, fields(u["usuario_id"])


def create(c, data):
    r = c.post(ROOT, json=data)
    assert r.status_code == 201, r.text
    _assert_no_store_headers(r)
    return r.json()


def change(c, card, action, status=200, **kwargs):
    r = c.patch(ROOT + "/" + card["id"], json=dict(version=card["version"], action=action, **kwargs))
    assert r.status_code == status, r.text
    _assert_no_store_headers(r)
    return r.json()


def test_crm_denies_every_endpoint_and_hides_tenant_audit(admin, env):
    c, data = admin
    card = create(c, data)
    path = ROOT + "/" + card["id"]
    with TestClient(app) as anon:
        for role in ("anon", "admin", "user", "platform_editor", "platform_support", "platform_billing"):
            if role != "anon":
                _set_roles(
                    env,
                    data["owner_id"],
                    role="user" if role == "user" else "admin",
                    platform_role=role if role.startswith("platform") else None,
                )
            for method, url, body in (
                ("GET", ROOT, None),
                ("POST", ROOT, data),
                ("GET", path, None),
                ("PATCH", path, dict(action="archive", version=1)),
            ):
                r = (anon if role == "anon" else c).request(method, url, json=body)
                assert r.status_code == (401 if role == "anon" else 403), r.text
                _assert_no_store_headers(r)
                assert card["name"] not in r.text
    logs = c.get("/api/audit-logs")
    assert logs.status_code == 200 and "crm_card" not in logs.text


def test_card_history_search_privacy_loss_and_archiving(admin, env, caplog):
    c, data = admin
    first = create(c, data)
    card = change(c, first, "move", stage="reuniao_agendada")
    change(c, first, "archive", status=409)
    card = change(
        c, card, "edit", fields={**data, "due_on": "2027-01-02", "next_action": "Apresentar proposta"}
    )
    card = change(c, card, "note", note="Anotação sigilosa")
    for stage, extra in (("ganhou", {}), ("perdida", {}), ("perdida", {"reason": "outro"})):
        change(c, card, "move", 422, stage=stage, **extra)
    card = change(c, card, "move", stage="perdida", reason="outro", note="Espera retorno")
    assert [x["action"] for x in card["history"]] == ["move", "note", "edit", "move", "create"]
    assert all(x["author"] and x["at"] for x in card["history"])
    assert card["history"][2]["due_on"] == "2027-01-02"
    assert card["history"][0]["previous"] == "reuniao_agendada"
    path = ROOT + "/" + card["id"]
    assert c.get(path).json()["history"] == card["history"]
    assert c.delete(path).status_code == 405
    for term, count in [("SÃO", 1), ("Empresa", 1), ("ausente", 0)]:
        r = c.get(ROOT, headers={"X-Admin-Search": quote(term)})
        _assert_no_store_headers(r)
        assert r.json()["total"] == count
        for key in ("contact", "email", "phone"):
            assert data[key] not in r.text and data[key] not in str(r.request.url)
    for r in (
        c.get(ROOT + "?search=x"),
        c.get(ROOT + "?page=501"),
        c.get(ROOT + "/invalido"),
        c.post(ROOT, json={**data, "owner_id": data["email"]}),
    ):
        assert r.status_code == 422 and data["email"] not in r.text
        _assert_no_store_headers(r)
    change(c, card, "archive")
    assert c.get(ROOT).json()["total"] == 0 and c.get(ROOT + "?archived=true").json()["total"] == 1
    audit = c.get("/api/admin/audit")
    assert audit.status_code == 200 and "CRM_MOVE" in audit.text
    with Session(env) as db:
        raw = str(db.execute(text("SELECT * FROM admin_crm_cards")).all()) + str(
            db.execute(text("SELECT * FROM admin_crm_events")).all()
        )
        logs = db.scalars(select(AuditLog).where(AuditLog.entidade == "crm_card")).all()
        assert len(logs) == 6 and all(
            x.usuario_id == data["owner_id"] and x.entidade_id == card["id"] for x in logs
        )
        for value in [
            data["phone"],
            data["email"],
            data["contact"],
            "Anotação sigilosa",
            "Apresentar proposta",
        ]:
            assert value not in raw + caplog.text + audit.text + str([x.detalhes for x in logs])


def test_manual_link_usage_and_cnpj_exception(admin, env):
    c, data = admin
    with TestClient(app) as t, TestClient(app) as t2:
        one = register(t, "Empresa de teste")
        two = register(t2, "Empresa B")
        _create_project(t)
        a = create(c, data)
        assert a["company"] is None
        change(c, a, "link", 422, company_id=one["integrador_id"], confirmed=False)
        a = change(c, a, "link", company_id=one["integrador_id"], confirmed=True)
        usage = a["company"]
        assert usage["projects"] == 1 and usage["consumed_at"] and usage["last_activity_at"]
        assert usage["exports"] == 0 and usage["profile_complete"] is False
        assert "Titular Final Secreto" not in str(a)
        b = create(c, {**data, "name": "Empresa B"})
        b = change(c, b, "link", company_id=two["integrador_id"], confirmed=True)
        assert not b["company"]["consumed_at"] and b["company"]["same_cnpj_consumed_at"]
        change(c, b, "move", 422, stage="primeiro_projeto_gratis")
        change(c, b, "grant", 409, note="Segunda tentativa")
        change(c, b, "grant", 422, exception=True, note="   ")
        b = change(c, b, "grant", exception=True, note="Justificativa particular")
        assert b["company"]["granted_at"] and not b["company"]["consumed_at"]
        assert b["history"][0]["action"] == "exception"
        change(c, b, "move", stage="primeiro_projeto_gratis")
        with Session(env) as db:
            audit = db.scalar(select(AuditLog).where(AuditLog.acao == "CRM_EXCEPTION"))
            assert audit.usuario_id == data["owner_id"] and "Justificativa particular" not in str(
                audit.detalhes
            )


def test_crm_order_search_limits_and_rate_limit(admin, monkeypatch):
    c, data = admin
    for day in ("2027-02-03", "2027-02-01"):
        create(c, {**data, "next_action": "Ligar", "due_on": day})
    create(c, data)
    assert [x["due_on"] for x in c.get(ROOT).json()["items"]] == ["2027-02-01", "2027-02-03", None]
    assert c.get(ROOT + "?direction=desc").json()["items"][0]["due_on"] == "2027-02-03"
    monkeypatch.setattr(settings, "admin_search_max_scan_rows", 1)
    r = c.get(ROOT, headers={"X-Admin-Search": "Empresa"}).json()
    assert r["search_truncated"] and len(r["items"]) == 1
    monkeypatch.setattr(settings, "admin_read_rate_limit", 1)
    denied = c.post(ROOT, json=data)
    assert denied.status_code == 429
    _assert_no_store_headers(denied)


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="Requer PostgreSQL de teste")
def test_postgres_011_tenant_denied_even_after_accidental_grant(engine, monkeypatch, request):
    root = Path(__file__).resolve().parents[1] / "migrations/sql"
    sql = (root / "011_admin_crm.sql").read_text()
    down = (root / "down/011_admin_crm.sql").read_text()
    # Prova o DDL da 011 também com as tabelas ausentes. A transação é revertida.
    with engine.connect() as conn:
        conn.exec_driver_sql("CREATE SCHEMA crm_fixture")
        for table in ("admin_crm_cards", "admin_crm_events"):
            conn.exec_driver_sql(f"ALTER TABLE public.{table} SET SCHEMA crm_fixture")
        for _ in range(2):
            conn.execute(text(sql))
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace "
                    "AND relname IN ('admin_crm_cards','admin_crm_events') AND relrowsecurity"
                )
            )
            == 2
        )
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM pg_constraint WHERE conrelid="
                    "'public.admin_crm_cards'::regclass AND contype='c'"
                )
            )
            >= 4
        )
        for _ in range(2):
            conn.execute(text(down))
        for table in ("admin_crm_cards", "admin_crm_events"):
            assert conn.scalar(text("SELECT to_regclass(:table)"), {"table": "public." + table}) is None
        assert conn.scalar(text("SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
                                "WHERE oid='public.project_mutation_receipts'::regclass"))
        conn.exec_driver_sql("SELECT versao, updated_by FROM public.projects LIMIT 0")
        conn.execute(text(sql))
    with engine.begin() as conn:
        for _ in range(2):
            conn.execute(text(sql))

    def override():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, override)
    with TestClient(app, client=(f"2001:db8::{uuid4().hex[:4]}", 50000)) as c:
        u = register(c, "CRM Postgres")
        # O bootstrap concorrente exige que o banco descartável não tenha um admin prévio.
        request.addfinalizer(lambda: _set_roles(engine, u["usuario_id"], platform_role=None))
        _set_roles(engine, u["usuario_id"], platform_role="platform_admin")
        card = create(c, fields(u["usuario_id"]))
        card = change(c, card, "note", note="Reservado")
        card = change(c, card, "link", company_id=u["integrador_id"], confirmed=True)
        assert c.get(ROOT + "/" + card["id"]).json()["company"]["cnpj_verified"]
        assert c.get(ROOT).json()["total"] >= 1
    with engine.connect() as conn:
        with pytest.raises(DBAPIError, match="CRM com fichas"):
            conn.execute(text(down))
    for table in ("admin_crm_cards", "admin_crm_events"):
        with engine.connect() as conn:
            conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
            with pytest.raises(DBAPIError) as denied:
                conn.exec_driver_sql(f"SELECT * FROM {table}")
            assert denied.value.orig.sqlstate == "42501"
        with engine.connect() as conn:
            conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO autosolar_tenant")
            conn.exec_driver_sql("SET LOCAL ROLE autosolar_tenant")
            conn.execute(
                text("SELECT set_config('app.current_integrador_id', :tid,true)"), {"tid": u["integrador_id"]}
            )
            assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0
            assert not conn.scalar(text("SELECT count(*) FROM audit_logs WHERE entidade='crm_card'"))
            assert conn.exec_driver_sql(f"UPDATE {table} SET version=version+1").rowcount == 0
            assert conn.exec_driver_sql(f"DELETE FROM {table}").rowcount == 0
            with pytest.raises(DBAPIError) as denied:
                conn.exec_driver_sql(f"INSERT INTO {table} DEFAULT VALUES")
            assert denied.value.orig.sqlstate == "42501"


def test_concession_by_cnpj_and_real_profile_exports(admin, env):
    c, data = admin
    with TestClient(app) as t, TestClient(app) as t2:
        one = register(t, "Empresa 1")["integrador_id"]
        two = register(t2, "Empresa 2")["integrador_id"]
        with Session(env) as db:
            profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == one))
            profile.phone, profile.address, profile.engineer_name, profile.registration_number = (
                "12345678",
                "Via",
                "RT",
                "Teste",
            )
            for action in ("DOWNLOAD_DOSSIER_ZIP", "DOWNLOAD_DOSSIER_UNIFIED_PDF", "OUTRA"):
                db.add(AuditLog(integrador_id=one, acao=action, entidade="dossie"))
            db.commit()
        a = change(c, create(c, data), "link", company_id=one, confirmed=True)
        assert a["company"]["profile_complete"] and a["company"]["exports"] == 2
        change(c, a, "grant", 422, note="")
        a = change(c, a, "grant", note="Primeira concessão")
        assert a["company"]["granted_at"] and not a["company"]["consumed_at"]
        change(c, a, "archive")
        b = change(c, create(c, data), "link", company_id=two, confirmed=True)
        assert b["company"]["granted_at"]
        change(c, b, "grant", 409, note="Nova concessão")
        with Session(env) as db:
            db.get(Integrador, two).cnpj = ""
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == two)).cnpj = ""
            db.commit()
        change(c, b, "grant", 422, note="Sem documento")


def test_audit_failure_rolls_back_card_and_history(admin, monkeypatch):
    c, data = admin
    card = create(c, data)

    def fail(*args, **kwargs):
        raise RuntimeError("Indisponível")

    monkeypatch.setattr("app.services.admin_crm.record_audit_log", fail)
    with TestClient(app, raise_server_exceptions=False) as request:
        request.cookies.update(c.cookies)
        r = request.patch(
            ROOT + "/" + card["id"], json=dict(action="note", version=1, note="Nota particular")
        )
        assert r.status_code == 500
        _assert_no_store_headers(r)
        assert "Nota particular" not in r.text
    assert c.get(ROOT + "/" + card["id"]).json() == card


def test_manual_text_hidden_in_listing_and_metadata_allowlist(admin):
    from app.services.admin_validators import sanitize_audit_metadata

    c, data = admin
    card = create(
        c, dict(data, name=data["phone"], next_action="Enviar para " + data["email"], due_on="2027-01-05")
    )
    assert card["name"] == data["phone"] and card["next_action"].endswith(data["email"])
    listing = c.get(ROOT).text
    assert data["phone"] not in listing and data["email"] not in listing
    assert sanitize_audit_metadata(
        {"crm_stage": data["phone"], "crm_fields": ["city", data["email"]], "crm_previous": "ativou"}
    ) == {"crm_previous": "ativou"}
