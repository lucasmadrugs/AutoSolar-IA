from fastapi.testclient import TestClient

from app.main import app
from test_admin_panel import _create_project, _register, env  # noqa: F401


def test_project_list_exposes_only_card_fields(env):
    with TestClient(app) as client:
        _register(client, empresa="Solar Teste", email="lista@example.org")
        project = _create_project(client)
        response = client.get("/api/v1/projects")
        assert response.status_code == 200
        card, = response.json()
        assert set(card) == {
            "id",
            "status",
            "code",
            "client_name",
            "client_document",
            "installation_address",
            "utility_company",
            "connection_type",
            "crm_etapa",
            "data_instalacao",
            "system_power_kwp",
            "module_count",
            "module_power_wp",
            "inverter_power_kw",
            "inverter_model",
            "estimated_monthly_savings_brl",
            "project_price_brl",
            "project_price_is_estimate",
            "created_at",
            "attachment_count",
        }
        assert client.get("/api/projetos").json() == [card]
        assert card["status"] == project["status"]
        assert card["id"] == project["id"]
        assert card["attachment_count"] == len(project["attachments"])
        assert "sizing_details" in client.get(f"/api/v1/projects/{project['id']}").json()
