"""Projetos dourados da Fase 7 — Cemig-D e Grupo Equatorial (módulos estacionados com honestidade)."""
from __future__ import annotations

import io
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.services.equipment_library import ensure_default_equipment_library
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/golden_estacionados.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "Estacionados Golden Solar Ltda",
                "nome_usuario": "Eng. Minas Goias",
                "email": f"estac-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        c.put(
            "/api/v1/profile",
            json={
                "company_name": "Estacionados Golden Solar Ltda",
                "cnpj": "12.345.678/0001-90",
                "phone": "(31) 99999-0000",
                "address": "Belo Horizonte - MG",
                "engineer_name": "Eng. Minas Goias",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-MG 506555111",
                "rnp": "2614000555",
            },
        )
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()["user"]["integrador_id"])
        yield c
        c.close()
    engine.dispose()


def _create_project(client: TestClient, utility: str, *, connection: str = "Bifásico") -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": f"Cliente {utility}",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Afonso Pena, 1500 - Belo Horizonte - MG",
            "utility_company": utility,
            "connection_type": connection,
            "tariff_brl_kwh": 0.95,
            "consumption_history": [{"month": "JAN/26", "kwh": 460}],
            "module_count_override": 8,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_golden_cemig_estacionado_no_brand_plaque_black_only_and_prohibited_box_blocks(client: TestClient):
    """Dourado Cemig-D: estacionado, regra somente_preto, placa sem logomarca da integradora e CM-1 bloqueia exportação."""
    proj = _create_project(client, "Cemig-D", connection="Bifásico")
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "300112233", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    manifesto = flow["manifesto"]
    assert manifesto["identidade"]["id"] == "cemig/nd-5-30-estacionado"
    assert manifesto["identidade"]["status_modulo"] == "estacionado"
    assert manifesto["diagramas"]["regra_cor"] == "somente_preto"
    assert manifesto["diagramas"]["renderer_adapter"] is None
    assert flow["revisao_final"]["apto_para_protocolo"] is False

    # Placa de advertência da Cemig-D NUNCA exibe marca/nome da integradora (ND-5.30 §5.4)
    plaque = client.post(f"/api/v1/projects/{pid}/homologation/document/plaque", headers=EXPORT_HEADERS)
    assert plaque.status_code == 200
    assert plaque.content.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(plaque.content))
    text = " ".join(" ".join((p.extract_text() or "").split()) for p in reader.pages)
    assert "Estacionados Golden Solar Ltda" not in text
    assert "Integradora:" not in text

    # Caixa proibida CM-1 -> erro grave e bloqueio HTTP 422 citando CM-1 / ND-5.30
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"cemig_tipo_caixa": "CM-1"}},
    )
    flow_bad = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert any(p["codigo"] == "CEMIG_CAIXA_PROIBIDA" and p["severidade"] == "erro_grave" for p in flow_bad["revisao_final"]["pendencias"])
    blocked = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked.status_code == 422
    assert "CM-1" in blocked.text
    assert "ND-5.30" in blocked.text


def test_golden_equatorial_estacionado_declares_rev07_absence_ac1021_and_blocks_wrong_grid(client: TestClient):
    """Dourado Equatorial: estacionado, declara Anexos Rev. 07 ausentes, DXF AC1021, FP p. 45, procuração pp. 79-80 e bloqueia rede errada."""
    proj = _create_project(client, "Equatorial GO", connection="Bifásico")
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "6200112233", "grid_voltage": "220/380", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    manifesto = flow["manifesto"]
    assert manifesto["identidade"]["id"] == "equatorial/nt-00020-rev07-estacionado"
    assert manifesto["identidade"]["status_modulo"] == "estacionado"
    assert manifesto["diagramas"]["versao_dxf"] == "AC1021"
    assert flow["revisao_final"]["apto_para_protocolo"] is False
    assert any(p["codigo"] == "EQTL_ANEXOS_REV07_AUSENTES" for p in flow["revisao_final"]["pendencias"])
    assert "79" in manifesto["protocolo"]["procuracao_exige_cartorio_ou_icp"]

    # Rede fora da ficha (127/220 em Equatorial GO — Tabela 1 exige 220/380 V) bloqueia exportação
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "6200112233", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    blocked = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked.status_code == 422
    assert "NT.00001.EQTL" in blocked.text
