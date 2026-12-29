"""Projetos dourados da Fase 5 — Grupo EDP SP (PT.DT.PDN.00059 v8)."""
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
from app.services.concessionarias_rules import requires_utility_review
from app.services.equipment_library import ensure_default_equipment_library
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/golden_edp.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "EDP SP Golden Engenharia",
                "nome_usuario": "Eng. EDP",
                "email": f"edp-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        c.put(
            "/api/v1/profile",
            json={
                "company_name": "EDP SP Golden Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(12) 99999-0000",
                "address": "São José dos Campos - SP",
                "engineer_name": "Eng. EDP",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506777111",
                "rnp": "2614000777",
            },
        )
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()["user"]["integrador_id"])
        yield c
        c.close()
    engine.dispose()


def _create_edp_sp(
    client: TestClient,
    *,
    connection: str = "Bifásico",
    modules: int = 8,
    address: str = "Av. São João, 420 - São José dos Campos - SP",
) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente EDP SP Dourado",
            "client_document": "390.533.447-05",
            "installation_address": address,
            "utility_company": "EDP SP",
            "connection_type": connection,
            "tariff_brl_kwh": 0.89,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": modules,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_edp_alias_removed():
    """Alias genérico 'EDP' exige revisão explícita (sem esconder EDP SP vs EDP ES)."""
    assert requires_utility_review("EDP") is True
    assert requires_utility_review("EDP SP") is False
    assert requires_utility_review("EDP ES") is False


def test_golden_edp_sp_anexo_c001_blocos_plaques_and_procuracao(client: TestClient):
    """Dourado EDP SP 1: Anexo C-001, Diagrama de Blocos, 3 placas 25×15 cm com endereço e procuração firma reconhecida."""
    proj = _create_edp_sp(client, address="Av. São João, 420 - São José dos Campos - SP")
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "7700112233",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    manifesto = flow["manifesto"]
    assert manifesto["identidade"]["id"] == "edp/pt-dt-pdn-00059-v8"
    assert manifesto["diagramas"]["placa_advertencia"]["quantidade_minima"] == 3
    assert manifesto["diagramas"]["placa_advertencia"]["exige_endereco"] is True
    assert "250 × 150" in manifesto["diagramas"]["placa_advertencia"]["dimensoes_mm"]
    assert any("Diagrama de Blocos" in t for t in manifesto["diagramas"]["tipos_exigidos"])
    assert "firma reconhecida" in manifesto["protocolo"]["procuracao_exige_cartorio_ou_icp"].lower()

    subs = {s["id"]: s for s in flow["subetapas_avaliadas"]}
    assert subs["edp_anexo_c001"]["aplicavel"] is True
    assert subs["edp_blocos_unifilar"]["aplicavel"] is True
    assert subs["edp_rateio"]["aplicavel"] is False

    # Sem número no endereço -> pendência explícita para as 3 placas (§5.8)
    proj_no_num = _create_edp_sp(client, address="Estrada Rural Sem Numero - Taubaté - SP")
    flow_no_num = client.get(f"/api/v1/projects/{proj_no_num['id']}/guided-flow").json()
    assert any(p["codigo"] == "EDP_PLACA_ENDERECO_OBRIGATORIO" for p in flow_no_num["revisao_final"]["pendencias"])

    conf = client.post(f"/api/v1/projects/{pid}/guided-flow/module-summary/edp_anexo_c001_doc")
    assert conf.status_code == 200
    assert conf.content.startswith(b"%PDF-")


def test_golden_edp_sp_blocks_delta_120_240_and_breaker_exceeded(client: TestClient):
    """Dourado EDP SP 2: Delta 120/240 V ou corrente acima do DJ geral bloqueia exportação citando PT.DT.PDN.00059."""
    proj = _create_edp_sp(client, connection="Bifásico", modules=10)
    pid = proj["id"]

    # Delta 120/240 V excluído do padrão BT EDP SP
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "7700112233",
            "grid_voltage": "120/240",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    blocked_delta = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_delta.status_code == 422
    assert "PT.DT.PDN.00059" in blocked_delta.text
    assert "120/240" in blocked_delta.text

    # Rede correta 127/220 V, mas DJ geral subdimensionado (10 A < I_fase)
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "7700112233",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 10,
        },
    )
    blocked_dj = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_dj.status_code == 422
    assert "PT.DT.PDN.00059" in blocked_dj.text
