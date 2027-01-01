from fastapi.testclient import TestClient

from _project_version import url_version_headers
from app.main import app
from test_admin_panel import _register
from test_crm import client, create_project


def test_company_terms_are_private_and_saved_conditions_survive_change(client):
    _register(client, empresa="Aurora", email="aurora@example.org", cnpj="")
    url = "/api/v1/profile/proposal-branding"
    terms = {"sales_consultant": "Consultora Aurora", "included_services": "Montagem Aurora",
             "installation_days": 18, "offer_cash": True, "card_terms": "Duas parcelas"}
    palette = {"primary_color": "#582237", "highlight_color": "#214896", "accent_color": "#185239"}
    saved = client.put(url, json={**palette, "default_terms": terms})
    assert saved.status_code == 200
    assert client.put(url, json={"accent_color": "invalida"}).status_code == 422
    assert client.put(url, json={"default_terms": {"installation_days": 0}}).status_code == 422
    assert client.put(url, json=palette).json()["proposal_branding"]["default_terms"]["installation_days"] == 18

    project = create_project(client)
    path = f"/api/v1/projects/{project['id']}/proposal"
    initial = client.get(path).json()
    assert all(initial[k] == v for k, v in terms.items())
    assert all(initial["branding"][k] == v for k, v in palette.items())
    config = path + "/config"
    result = client.put(config, headers=url_version_headers(client, config),
                        json={"offer_cash": False, "card_terms": "", "installation_days": 24})
    assert result.status_code == 200
    changed = {**terms, "sales_consultant": "Outra consultora", "installation_days": 30}
    assert client.put(url, json={"default_terms": changed}).status_code == 200
    old = client.get(path).json()
    assert old["sales_consultant"] == "Consultora Aurora" and old["installation_days"] == 24
    assert not old["offer_cash"] and not old["card_terms"]
    new = create_project(client)
    assert client.get(f"/api/v1/projects/{new['id']}/proposal").json()["installation_days"] == 30

    with TestClient(app) as other:
        _register(other, empresa="Outra", email="outra@example.org", cnpj="")
        assert other.get("/api/v1/profile").json()["proposal_branding"]["default_terms"] is None
        for suffix in ("", "/pdf"):
            assert other.get(path + suffix).status_code in (403, 404)
        assert other.put(config, headers={"X-Project-Version": "1"}, json={}).status_code in (403, 404)
        other_project = create_project(other)
        response = other.get(f"/api/v1/projects/{other_project['id']}/proposal")
        assert response.status_code == 200
        assert "Aurora" not in response.text and not response.json()["offer_cash"]
        assert client.get(path).json()["sales_consultant"] == "Consultora Aurora"
