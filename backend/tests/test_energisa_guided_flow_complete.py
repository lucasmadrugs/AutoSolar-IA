"""Testes TDD da Tarefa 5 — estados inequívocos, separação GD existente vs instalada e etapas neutras."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.services.equipment_library import ensure_default_equipment_library
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/gf5.db", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def get_session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
        patch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
        patch.setitem(app.dependency_overrides, database.get_db, get_session)
        with Session(engine) as db:
            ensure_default_equipment_library(db)
        c = TestClient(app)
        reg = c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Fluxo Ltda",
                "nome_usuario": "Eng. Fluxo",
                "email": f"fluxo-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert reg.status_code == 201
        from _entitlement_test_helper import DEFAULT_TEST_CNPJ, grant_test_access_window
        grant_test_access_window(engine, reg.json()["user"]["integrador_id"])
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Fluxo Ltda",
                "cnpj": DEFAULT_TEST_CNPJ,
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Fluxo",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        ).status_code == 200
        yield c
        c.close()
    engine.dispose()


def _create_ess(client: TestClient, **overrides) -> dict:
    payload = {
        "client_name": "Titular Fluxo Guiado",
        "client_document": "390.533.447-05",
        "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
        "utility_company": "Energisa Sul-Sudeste",
        "connection_type": "Bifásico",
        "tariff_brl_kwh": 0.94,
        "uc_number": "102938475",
        "consumer_class": "B1 — Residencial",
        "subgroup": "B1",
        "grid_voltage": "127/220",
        "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        "module_count_override": 8,
    }
    payload.update(overrides)
    res = client.post("/api/v1/projects", headers=CREATE_HEADERS, json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_guided_flow_exposes_unambiguous_estado_fluxo_and_keeps_etapas_clean(client: TestClient):
    proj = _create_ess(client)
    pid = proj["id"]
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()

    assert flow["estado_fluxo"] in (
        "rascunho",
        "estudo_com_pendencias",
        "pronto_para_conferencia",
        "conferido_escopo_validado",
        "exportado_assinatura_protocolo",
    )
    assert flow["rotulo_estado_fluxo"]
    assert flow["proxima_acao"]
    assert flow["consequencia_estado"]
    assert isinstance(flow["pendencias_por_etapa"], dict)

    # Contrato inviolável: objetos em etapas[] NUNCA carregam pendencias/warnings/erros
    for etapa in flow["etapas"]:
        assert "pendencias" not in etapa
        assert "warnings" not in etapa
        assert "erros" not in etapa


def test_separates_generation_installed_from_existing_gd(client: TestClient):
    proj = _create_ess(client)
    pid = proj["id"]

    # Sistema FV deste projeto já instalado (Nota IV) != outra GD existente prévia
    res = client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": True,
            "existing_generation": False,
            "entrance_environment": "urbano_sem_pda",
        },
    )
    assert res.status_code == 200
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["revisao_final"]["fora_do_escopo"] is False

    # Agora marca outra GD existente prévia -> fora do escopo (expansão)
    res2 = client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "existing_generation": True,
            "entrance_environment": "urbano_sem_pda",
        },
    )
    assert res2.status_code == 200
    flow2 = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow2["revisao_final"]["fora_do_escopo"] is True
    assert flow2["estado_fluxo"] == "estudo_com_pendencias"


def test_exported_state_after_study_generation_and_no_fabricated_loads(client: TestClient):
    proj = _create_ess(client)
    pid = proj["id"]

    # Fatura não deve inventar relação de carga automática
    hom = client.get(f"/api/v1/projects/{pid}/homologation").json()
    assert not hom.get("official_forms") or not hom["official_forms"].get("loads")

    # Após configurar entrada completa sem erros graves, estado reflete pendência de estudo ou conferência
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
        },
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["estado_fluxo"] in ("estudo_com_pendencias", "pronto_para_conferencia")
    assert "revisao_final" in flow


def test_estudo_official_forms_draft_persists_in_homologation_response_without_reload(client: TestClient):
    proj = _create_ess(client)
    pid = proj["id"]
    draft = {
        "loads": [{"name": "Bomba Poço", "quantity": 2, "watts": 750.0, "factor": 0.9}],
        "declarations": [6, 8, 9, 17],
        "mobile": "18991234567",
        "phone": "1832221111",
        "email": "titular@example.org",
        "business_phone": "1832229999",
        "signing_city": "Assis",
        "signing_date": "2026-05-08",
    }

    put_res = client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "official_forms": None,
            "official_forms_draft": draft,
        },
    )
    assert put_res.status_code == 200, put_res.text
    put_body = put_res.json()
    assert put_body["official_forms"] is None
    assert put_body["official_forms_draft"]["loads"] == draft["loads"]
    assert put_body["official_forms_draft"]["declarations"] == draft["declarations"]
    assert put_body["official_forms_draft"]["mobile"] == draft["mobile"]
    assert put_body["official_forms_draft"]["phone"] == draft["phone"]
    assert put_body["official_forms_draft"]["email"] == draft["email"]
    assert put_body["official_forms_draft"]["business_phone"] == draft["business_phone"]
    assert put_body["official_forms_draft"]["signing_city"] == draft["signing_city"]
    assert put_body["official_forms_draft"]["signing_date"] == draft["signing_date"]

    # Simula desmontar e remontar a etapa sem reload da página (busca apenas GET /homologation)
    get_res = client.get(f"/api/v1/projects/{pid}/homologation")
    assert get_res.status_code == 200
    get_body = get_res.json()
    assert get_body["official_forms"] is None
    assert get_body["official_forms_draft"]["loads"] == draft["loads"]
    assert get_body["official_forms_draft"]["declarations"] == draft["declarations"]
    assert get_body["official_forms_draft"]["mobile"] == draft["mobile"]
    assert get_body["official_forms_draft"]["phone"] == draft["phone"]
    assert get_body["official_forms_draft"]["email"] == draft["email"]
    assert get_body["official_forms_draft"]["business_phone"] == draft["business_phone"]
    assert get_body["official_forms_draft"]["signing_city"] == draft["signing_city"]
    assert get_body["official_forms_draft"]["signing_date"] == draft["signing_date"]

    # Promover para modo oficial limpa o rascunho
    put_official = client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "official_forms": draft,
            "official_forms_draft": None,
        },
    )
    assert put_official.status_code == 200, put_official.text
    get_official = client.get(f"/api/v1/projects/{pid}/homologation").json()
    assert get_official["official_forms"]["loads"] == draft["loads"]
    assert get_official["official_forms_draft"] is None

