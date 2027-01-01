"""Pausas em SQLite descartável, com clientes HTTP independentes."""
from fastapi.testclient import TestClient
from _project_version import version_headers

from app.main import app
from test_admin_panel import CREATE_PROJECT_HEADERS, _create_project, _register, _set_roles, env

FLAGS = "/api/admin/utility-flags"
CATALOG = "/api/v1/concessionarias"
PROJECTS = "/api/v1/projects"
KEY = "CPFL Paulista"
OTHER = "CPFL Piratininga"
HEADERS = {"X-Requested-With": "XMLHttpRequest"}


def test_pause_is_global_audited_and_scoped_to_canonical_key(env):
    with TestClient(app) as admin, TestClient(app) as client:
        user = _register(admin, empresa="Admin", email="admin139@example.org")["user"]
        _set_roles(env, user["usuario_id"], platform_role="platform_admin")
        _register(client, empresa="Teste", email="outro139@example.org")
        url = f"{FLAGS}/{KEY}"
        pause = {"enabled": False}
        assert client.get(FLAGS).status_code == 403
        assert client.patch(url, headers=HEADERS, json=pause).status_code == 403
        assert admin.patch(url, json=pause).status_code == 403
        assert admin.patch(url, headers=HEADERS, json={"enabled": "false"}).status_code == 422
        assert admin.patch(f"{FLAGS}/qualquer", headers=HEADERS, json=pause).status_code == 404
        initial = admin.get(FLAGS).json()
        assert initial and all(row["enabled"] for row in initial)
        project = _create_project(client)
        existing = f"{PROJECTS}/{project['id']}"
        original = client.get(f"{CATALOG}/{KEY}").json()
        other = client.get(f"{CATALOG}/{OTHER}").json()
        assert original["utility_key"] == KEY and other["utility_key"] == OTHER
        for _ in range(2):
            assert admin.patch(url, headers=HEADERS, json=pause).status_code == 200
        assert [r["key"] for r in admin.get(FLAGS).json() if not r["enabled"]] == [KEY]
        assert [r["utility_key"] for r in client.get(CATALOG).json()["items"] if not r["enabled"]] == [KEY]
        for route in (existing, f"{existing}/guided-flow", f"{existing}/homologation", f"{existing}/delivery-checklist", f"{CATALOG}/{KEY}",
                      f"{CATALOG}/CPFL-P/manifesto", f"{CATALOG}/diagram-library/all?utility=CPFL-P"):
            res = client.get(route)
            assert res.status_code == 423, route
            assert KEY in res.json()["detail"] and OTHER not in res.text
        book = f"{CATALOG}/diagram-library/modelo-norma"
        assert client.get(book, params={"utility": KEY}).status_code == 423
        assert client.get(book, params={"utility": OTHER}).content.startswith(b"%PDF")
        payload = {"client_name": "Teste", "utility_company": KEY, "connection_type": "Bifásico",
                   "installation_address": "Rua Teste, Campinas - SP", "tariff_brl_kwh": 0.95,
                   "consumption_history": [{"month": "JAN/26", "kwh": 520}]}
        res = client.post(PROJECTS, headers=CREATE_PROJECT_HEADERS, json=payload)
        assert res.status_code == 423, res.text
        assert client.get(f"{CATALOG}/{OTHER}").json() == other
        models = client.get(f"{CATALOG}/diagram-library/all").json()["models"]
        assert KEY not in {m["utility_key"] for m in models}
        active = _create_project(client, utility=OTHER)
        assert client.get(f"{PROJECTS}/{active['id']}").status_code == 200
        active_url = f"{PROJECTS}/{active['id']}"
        change = client.patch(active_url, headers=version_headers(client, active["id"]), json={"utility_company": KEY})
        assert change.status_code == 423
        assert client.get(active_url).json()["utility_company"] == OTHER
        override = client.post(f"{PROJECTS}/{active['id']}/cad/unifilar/preview", json={"utility_override": KEY})
        assert override.status_code == 423
        assert admin.patch(url, headers=HEADERS, json={"enabled": True}).status_code == 200
        assert client.get(existing).status_code == 200
        assert client.get(f"{CATALOG}/{KEY}").json() == original
        log = admin.get("/api/admin/audit").json()["items"]
        events = [e for e in log if e["entidade"] == "concessionaria"]
        assert sorted(e["acao"] for e in events) == ["ADMIN_UTILITY_DISABLED", "ADMIN_UTILITY_ENABLED"]
        assert all(e["actor_user_id"] == user["usuario_id"] and e["entidade_id"] == KEY for e in events)


def test_pause_rolls_back_if_audit_fails(env, monkeypatch):
    from app.api.v1 import admin_utilities

    def unavailable(*args, **kwargs):
        raise RuntimeError("auditoria indisponível")

    with TestClient(app, raise_server_exceptions=False) as admin:
        user = _register(admin, empresa="Admin", email="fail139@example.org")["user"]
        _set_roles(env, user["usuario_id"], platform_role="platform_admin")
        monkeypatch.setattr(admin_utilities, "record_audit_log", unavailable)
        result = admin.patch(f"{FLAGS}/{KEY}", json={"enabled": False}, headers=HEADERS)
        assert result.status_code == 500
        assert all(row["enabled"] for row in admin.get(FLAGS).json())
        assert admin.get(f"{CATALOG}/{KEY}").status_code == 200
