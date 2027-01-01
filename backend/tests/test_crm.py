from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core import database
from app.main import app
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.services.financial_engine import monthly_financials
from _project_version import url_version_headers, version_headers


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'crm.db'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(database, "engine", engine)
    database.init_db()
    database.init_db()

    def get_test_db():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, get_test_db)
    # Sem lifespan global: nenhum seed ou acesso ao banco configurado fora do teste.
    http = TestClient(app)
    yield http
    http.close()
    engine.dispose()


def register(client, name):
    res = client.post("/api/v1/auth/register", headers={"X-Declaracao": "privacidade-v1"}, json={
        "nome_empresa": f"Solar {name}", "nome_usuario": f"Engenheiro {name}",
        "email": f"crm-{name}@example.com", "password": "Solar@2026",
    })
    assert res.status_code == 201, res.text
    return res.json()["user"]["integrador_id"]


def create_project(client, name="Cliente Solar"):
    res = client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json={
        "client_name": name,
        "installation_address": "Rua do Sol, 10",
        "utility_company": "CPFL Paulista",
        "consumption_history": [{"month": "JAN/26", "kwh": 500}],
    })
    assert res.status_code == 201, res.text
    return res.json()


def count_rows():
    with Session(database.engine) as db:
        return db.scalar(select(func.count()).select_from(ProjetoAcompanhamento))


def dashboard_months(client):
    res = client.get("/api/v1/projects/dashboard/summary")
    assert res.status_code == 200, res.text
    return res.json()["monthly_financials"]


def test_dashboard_paid_projects_by_payment_date(client):
    register(client, "A")
    today = date.today()
    previous = today.replace(day=1) - timedelta(days=1)
    months = dashboard_months(client)
    assert len(months) == 12
    assert all(m["revenue_brl"] == m["gross_profit_brl"] == m["paid_projects"] == 0 for m in months)
    assert months[-1]["month"] == today.replace(day=1).isoformat()
    assert months[-2]["month"] == previous.replace(day=1).isoformat()

    first = create_project(client)
    second = create_project(client)
    for project, price, cost in [(first, 15000.11, 11000.07), (second, 9000.09, 9500.21)]:
        res = client.put(f"/api/v1/projects/{project['id']}/proposal/config", headers=version_headers(client, project["id"]), json={
            "final_price_brl": price, "base_cost_brl": cost, "cash_discount_percent": 8,
        })
        assert res.status_code == 200, res.text

    url = f"/api/projetos/{first['id']}/crm"
    client.put(url, headers=url_version_headers(client, url), json={"contrato": True, "concluido": True})
    assert dashboard_months(client)[-1]["revenue_brl"] == 0
    for _ in range(2):
        assert client.put(url, headers=url_version_headers(client, url), json={"pagamento": True}).status_code == 200
    client.put(f"/api/projetos/{second['id']}/crm", headers=version_headers(client, second["id"]), json={"pagamento": True, "instalado": True})
    current = dashboard_months(client)[-1]
    assert current["paid_projects"] == 2 and current["estimated_projects"] == 0
    assert current["revenue_brl"] == 24000.20
    assert current["gross_profit_brl"] == 3499.92

    client.put(url, headers=url_version_headers(client, url), json={"data_pagamento": previous.isoformat()})
    months = dashboard_months(client)
    assert months[-2]["revenue_brl"] == 15000.11
    assert months[-2]["gross_profit_brl"] == 4000.04
    assert months[-1]["gross_profit_brl"] == -500.12
    client.put(url, headers=url_version_headers(client, url), json={"pagamento": False})
    assert dashboard_months(client)[-2]["paid_projects"] == 0

    client.cookies.clear()
    register(client, "B")
    assert all(m["paid_projects"] == 0 for m in dashboard_months(client))


def test_dashboard_estimates_and_date_range(client):
    register(client, "A")
    project = create_project(client)
    url = f"/api/projetos/{project['id']}/crm"
    proposal = client.get(f"/api/v1/projects/{project['id']}/proposal").json()
    client.put(url, headers=url_version_headers(client, url), json={"pagamento": True})
    month = dashboard_months(client)[-1]
    assert month["estimated_projects"] == month["paid_projects"] == 1
    assert month["revenue_brl"] == proposal["final_price_brl"]
    assert month["gross_profit_brl"] == round(proposal["final_price_brl"] - proposal["base_cost_brl"], 2)
    client.put(url, headers=url_version_headers(client, url), json={"data_pagamento": (date.today() + timedelta(days=1)).isoformat()})
    assert all(m["paid_projects"] == 0 for m in dashboard_months(client))

    months = monthly_financials([], today=date(2027, 1, 1))
    assert [m.month for m in months] == [date(2026, n, 1) for n in range(2, 13)] + [date(2027, 1, 1)]


def test_new_project_has_no_crm_row(client):
    tenant = register(client, "A")
    project = create_project(client)
    res = client.get(f"/api/projetos/{project['id']}/crm")
    assert res.status_code == 200
    empty = res.json()
    assert empty["tenant_id"] == tenant
    assert empty["etapa_atual"] == "Dimensionado"
    assert empty["data_contato"] is empty["observacoes"] is empty["id"] is None
    assert not any(empty[key] for key in ("aceite", "contrato", "pagamento", "instalado", "concluido"))
    assert client.get("/api/projetos/crm").json()[0]["data_aceite"] is None
    assert count_rows() == 0
    assert client.get("/api/projetos/inexistente/crm").status_code == 404
    assert client.put("/api/projetos/inexistente/crm", headers={"X-Project-Version": "1"}, json={}).status_code == 404


def test_milestones_priority_schedule_and_upsert(client):
    register(client, "A")
    project = create_project(client)
    url = f"/api/projetos/{project['id']}/crm"
    today = date.today().isoformat()
    steps = [
        ({"data_contato": "2026-01-02"}, "Contato"),
        ({"aceite": True}, "Aceite"),
        ({"data_aceite": "2026-01-03"}, "Aceite"),
        ({"data_contrato": "2026-01-04"}, "Contrato"),
        ({"pagamento": True}, "Pagamento"),
        ({"data_instalacao": "2030-01-05"}, "Instalação Agendada"),
        ({"instalado": True}, "Instalado"),
        ({"concluido": True, "observacoes": "Entregue"}, "Concluído"),
    ]
    for payload, stage in steps:
        res = client.put(url, headers=url_version_headers(client, url), json=payload)
        assert res.status_code == 200, res.text
        crm = res.json()
        assert crm["etapa_atual"] == stage
        assert client.get(url).json() == crm
        assert client.get("/api/projetos", params={"etapa": stage}).json()[0]["crm_etapa"] == stage
        if stage == "Instalação Agendada":
            assert not crm["instalado"]
        if payload == {"aceite": True}:
            assert crm["data_aceite"] == today

    assert crm["aceite"] and crm["data_aceite"] == "2026-01-03"
    assert crm["contrato"] and crm["data_contrato"] == "2026-01-04"
    assert crm["data_pagamento"] == crm["data_concluido"] == today
    assert crm["data_instalacao"] == "2030-01-05"
    assert client.put(url, headers=url_version_headers(client, url), json=steps[-1][0]).json()["id"] == crm["id"]
    assert count_rows() == 1
    row = client.get("/api/projetos/crm").json()[0]
    assert row["instalado"] and row["data_instalacao"] == crm["data_instalacao"]
    assert "observacoes" not in row
    assert client.put(url, headers=url_version_headers(client, url), json={"concluido": False}).json()["etapa_atual"] == "Instalado"
    assert client.put(url, headers=url_version_headers(client, url), json={"instalado": False}).json()["etapa_atual"] == "Instalação Agendada"
    assert client.put(url, headers=url_version_headers(client, url), json={"data_instalacao": None}).json()["etapa_atual"] == "Pagamento"
    assert client.put(url, headers=url_version_headers(client, url), json={"instalado": True}).json()["data_instalacao"] == today
    assert client.post(f"/api/clientes/{project['cliente_id']}/anonimizar").status_code == 200
    assert client.get(url).json()["observacoes"] is None
    assert client.delete(f"/api/v1/projects/{project['id']}").status_code == 204
    assert count_rows() == 0


@pytest.mark.parametrize("flag", ["aceite", "contrato", "pagamento", "concluido"])
def test_milestone_date_and_checkbox_sync(client, flag):
    register(client, "A")
    url = f"/api/projetos/{create_project(client)['id']}/crm"
    field = f"data_{flag}"
    assert client.put(url, headers=url_version_headers(client, url), json={flag: True}).json()[field] == date.today().isoformat()
    assert client.put(url, headers=url_version_headers(client, url), json={flag: False}).json()[field] is None
    assert client.put(url, headers=url_version_headers(client, url), json={field: "2026-01-02", flag: False}).json()[flag] is True
    assert client.put(url, headers=url_version_headers(client, url), json={flag: True}).json()[field] == "2026-01-02"
    assert client.put(url, headers=url_version_headers(client, url), json={field: None}).json()[flag] is False


def test_tenant_isolation_and_validation(client):
    tenant_b = register(client, "B")
    project_b = create_project(client)
    url = f"/api/projetos/{project_b['id']}/crm"
    assert client.put(url, headers=url_version_headers(client, url), json={"observacoes": "Privado"}).status_code == 200
    cookies_b = dict(client.cookies)
    client.cookies.clear()
    assert client.get(url).status_code == 401
    assert client.put(url, headers={"X-Project-Version": "1"}, json={}).status_code == 401
    register(client, "A")
    assert client.get(url).status_code == 403
    assert client.put(url, headers={"X-Project-Version": "1"}, json={"aceite": True}).status_code == 403
    assert client.get("/api/projetos").json() == client.get("/api/projetos/crm").json() == []
    own_url = f"/api/projetos/{create_project(client)['id']}/crm"
    for invalid in ({"tenant_id": tenant_b}, {"projeto_id": project_b["id"]},
                    {"data_contato": "2026-02-30"}, {"observacoes": "x" * 501}):
        assert client.put(own_url, headers=url_version_headers(client, own_url), json=invalid).status_code == 422
    client.cookies.clear()
    client.cookies.update(cookies_b)
    unchanged = client.get(url).json()
    assert unchanged["observacoes"] == "Privado" and not unchanged["aceite"]
    assert count_rows() == 1


def test_inconsistent_tenant_link_is_never_read_or_overwritten(client):
    # Simula uma linha importada incorretamente no SQLite, que não possui RLS.
    tenant_b = register(client, "B")
    register(client, "A")
    project = create_project(client)
    with Session(database.engine) as db:
        db.add(ProjetoAcompanhamento(
            tenant_id=tenant_b, projeto_id=project["id"], data_contato=date.today(), observacoes="Privado",
        ))
        db.commit()

    url = f"/api/projetos/{project['id']}/crm"
    assert client.get(url).json()["observacoes"] is None
    assert client.get("/api/projetos").json()[0]["crm_etapa"] == "Dimensionado"
    assert client.get("/api/projetos/crm").json()[0]["data_contato"] is None
    assert client.put(url, headers=url_version_headers(client, url), json={"observacoes": "Alterado"}).status_code == 409
    with Session(database.engine) as db:
        assert db.scalar(select(ProjetoAcompanhamento.observacoes)) == "Privado"


def test_project_lists_filter_by_stage_with_existing_filters(client):
    register(client, "A")
    fresh = create_project(client, "Indústria")
    scheduled = create_project(client, "Padaria")
    url = f"/api/projetos/{scheduled['id']}/crm"
    client.put(url, headers=url_version_headers(client, url), json={"data_instalacao": "2027-01-03", "pagamento": True})
    for path in ("/api/projetos", "/api/v1/projects"):
        assert len(client.get(path).json()) == 2
        assert [p["id"] for p in client.get(path, params={"etapa": "Dimensionado"}).json()] == [fresh["id"]]
        assert client.get(path, params={"etapa": "Pagamento"}).json() == []
        params = {"etapa": "Instalação Agendada", "utility": "CPFL Paulista", "search": "padaria"}
        result = client.get(path, params=params).json()
        assert len(result) == 1 and result[0]["code"] == scheduled["code"]
        assert result[0]["data_instalacao"] == "2027-01-03"
        assert result[0]["status"] == "dimensionado"
        assert client.get(path, params={**params, "search": fresh["code"]}).json() == []


@pytest.mark.parametrize("mode", ["project", "client"])
def test_duplicate_new_client_draft_without_identity_or_signed_documents(client, mode):
    from app.models.project import Project

    register(client, "A")
    original = create_project(client, "Origem privada")
    pid = original["id"]
    url = f"/api/v1/projects/{pid}"
    with Session(database.engine) as db:
        source = db.get(Project, pid)
        source.client_document = "DOCUMENTO-ORIGINAL"
        source.uc_number = "UC-ORIGINAL"
        source.cliente.set_sensitive_data(email="origem@example.org", telefone="999999999")
        source.canonical_data = {"private": "ASSINADO"}
        source.engineering_result = {"private": "ASSINADO"}
        source.art_config = {"protocol_number": "ASSINADO"}
        source.homologation_config = {"guided_flow": {"uploads": {"art": "ASSINADO"}}, "extra": "ASSINADO"}
        source.proposal_config = {"assinatura": "ASSINADO"}
        source.sizing_details = {**source.sizing_details, "unknown": "ASSINADO"}
        source.notes = "ASSINADO"
        db.add(ProjetoAcompanhamento(tenant_id=source.integrador_id, projeto_id=pid, concluido=True))
        db.commit()
    payload = {"mode": mode, "client_name": "Novo cadastro", "average_consumption_kwh": 255}
    headers = {"X-Declaracao": "dados-cliente-v1"}
    assert client.post(url + "/duplicate", json=payload).status_code == 422
    response = client.post(url + "/duplicate", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["status"] == "rascunho" and draft["versao"] == 1
    assert draft["cliente_id"] and draft["cliente_id"] != original["cliente_id"]
    assert draft["client_name"] == "Novo cadastro"
    assert draft["utility_company"] == original["utility_company"]
    if mode == "project":
        assert draft["module_count"] == original["module_count"]
    assert draft["average_consumption_kwh"] == 255
    assert draft["attachments"] == [] and draft["crm_etapa"] == "Dimensionado"
    assert not draft["client_document"] and not draft["installation_address"]
    assert not draft["client_email"] and not draft["client_phone"]
    for marker in ("Origem privada", "ASSINADO", "UC-ORIGINAL", "DOCUMENTO-ORIGINAL", "Rua do Sol"):
        assert marker not in response.text
    with Session(database.engine) as db:
        clone = db.get(Project, draft["id"])
        assert not clone.uc_number and not clone.canonical_data and not clone.engineering_result
        assert not clone.cliente.cpf_cnpj_hash and not clone.cliente.endereco_completo
        assert not clone.acompanhamento
    filters = {"search": "Novo cadastro", "utility": "CPFL Paulista", "etapa": "Dimensionado"}
    assert [p["id"] for p in client.get("/api/v1/projects", params=filters).json()] == [draft["id"]]
    new_url = f"/api/v1/projects/{draft['id']}"
    assert client.get(new_url + "/guided-flow").status_code == 200
    updated = client.patch(new_url, headers={"X-Project-Version": "1"}, json={"client_phone": "123456789"})
    assert updated.status_code == 200
    assert client.get(url).json()["client_phone"] == "999999999"
    register(client, "B")
    assert client.get("/api/v1/projects", params=filters).json() == []
    assert client.get(new_url).status_code in (403, 404)
    assert client.post(url + "/duplicate", json=payload, headers=headers).status_code in (403, 404)


def test_duplicate_rejects_injected_identity_and_missing_client_consumption(client):
    register(client, "A")
    source = create_project(client)
    url = f"/api/v1/projects/{source['id']}/duplicate"
    assert client.post(url, headers={"X-Declaracao": "dados-cliente-v1"}, json={"mode": "client", "client_name": "Novo"}).status_code == 422
    assert client.post(url, headers={"X-Declaracao": "dados-cliente-v1"}, json={"mode": "project", "client_name": "Novo", "cliente_id": source["cliente_id"]}).status_code == 422
    assert len(client.get("/api/v1/projects").json()) == 1


def test_duplicate_quota_and_anonymization_before_creating_client(client, monkeypatch):
    from dataclasses import replace

    from app.models.cliente import Cliente
    from app.models.project import Project
    from app.services import quota_service

    register(client, "A")
    pid = create_project(client)["id"]
    url = f"/api/v1/projects/{pid}/duplicate"
    limit = replace(quota_service.get_plan_quota(None), max_projects=1)
    monkeypatch.setattr(quota_service, "get_plan_quota", lambda plano: limit)
    assert client.post(url).status_code == 429
    with Session(database.engine) as db:
        db.get(Project, pid).anonimizado_lgpd = True
        db.commit()
    assert client.post(url).status_code == 422
    with Session(database.engine) as db:
        assert db.scalar(select(func.count(Cliente.id))) == 1
        assert db.scalar(select(func.count(Project.id))) == 1
