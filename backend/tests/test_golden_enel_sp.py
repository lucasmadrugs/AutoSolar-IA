"""Projetos dourados da Fase 4 — Grupo Enel SP (GRI-EDBR-CNC-GRI-0005 Rev. 05)."""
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
from app.services.concessionarias_rules import get_concessionaria_rule, requires_utility_review
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import _build_enel_profile
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/golden_enel.db", connect_args={"check_same_thread": False})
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
        res = c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Enel SP Golden Engenharia",
                "nome_usuario": "Eng. Enel",
                "email": f"enel-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        c.put(
            "/api/v1/profile",
            json={
                "company_name": "Enel SP Golden Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(11) 99999-0000",
                "address": "São Paulo - SP",
                "engineer_name": "Eng. Enel",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506888111",
                "rnp": "2614000888",
            },
        )
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()["user"]["integrador_id"])
        yield c
        c.close()
    engine.dispose()


def _create_enel_sp(client: TestClient, *, connection: str = "Bifásico", modules: int = 8) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Enel SP Dourado",
            "client_document": "390.533.447-05",
            "installation_address": "Rua Vergueiro, 1200 - São Paulo - SP",
            "utility_company": "Enel SP",
            "connection_type": connection,
            "tariff_brl_kwh": 0.90,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": modules,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_enel_alias_removed_and_dsv_seed_corrected():
    """Alias genérico 'Enel' exige revisão explícita (sem esconder estado); seed BT não exige DSV com inversor."""
    assert requires_utility_review("Enel") is True
    assert requires_utility_review("Enel SP") is False
    profile = _build_enel_profile(get_concessionaria_rule("Enel SP"))
    assert profile["regras"]["exige_dsv_ca"] is False
    assert "7.4.4.2" in profile["regras"]["obs_padrao_entrada"]


def test_golden_enel_sp_anexo_a_blocos_dsv_and_conference_pdf(client: TestClient):
    """Dourado Enel SP 1: Anexo A + Diagrama de Blocos, DSV=False, declaração honesta de ET 0005 e folha de conferência."""
    proj = _create_enel_sp(client, connection="Bifásico", modules=8)
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "1100223344",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    manifesto = flow["manifesto"]
    assert manifesto["identidade"]["id"] == "enel/gri-edbr-cnc-gri-0005-v05"
    assert manifesto["diagramas"]["dsv_obrigatorio_bt_com_inversor"] is False
    assert "et_0005" in manifesto["identidade"]["divergencias_registradas"]
    assert any("Diagrama de Blocos" in t for t in manifesto["diagramas"]["tipos_exigidos"])

    subs = {s["id"]: s for s in flow["subetapas_avaliadas"]}
    assert subs["enel_anexo_a"]["aplicavel"] is True
    assert subs["enel_blocos_unifilar"]["aplicavel"] is True
    assert subs["enel_rateio"]["aplicavel"] is False

    conf = client.post(f"/api/v1/projects/{pid}/guided-flow/module-summary/enel_anexo_a_doc")
    assert conf.status_code == 200
    assert conf.content.startswith(b"%PDF-")


def test_golden_enel_sp_blocks_invalid_grid_and_reticulated_network(client: TestClient):
    """Dourado Enel SP 2: Rede 220/380 V ou secundário reticulado bloqueia exportação citando GRI-EDBR-CNC-GRI-0005."""
    proj = _create_enel_sp(client, connection="Bifásico", modules=8)
    pid = proj["id"]

    # Rede incompatível com Enel SP (esperado 127/220 V)
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "1100223344",
            "grid_voltage": "220/380",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    blocked_grid = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_grid.status_code == 422
    assert "GRI-EDBR-CNC-GRI-0005" in blocked_grid.text

    # Rede volta para 127/220 V, mas declara secundário reticulado (subterrâneo)
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "1100223344",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"enel_rede_reticulada": "sim"}},
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert any(p["codigo"] == "ENEL_SECUNDARIO_RETICULADO" and p["severidade"] == "erro_grave" for p in flow["revisao_final"]["pendencias"])
    blocked_ret = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_ret.status_code == 422
    assert "reticulada" in blocked_ret.text.lower()
