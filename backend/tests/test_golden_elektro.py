"""Projetos dourados da Fase 6 — Grupo Neoenergia / Elektro (DIS-NOR-031 Rev. 02 / DIS-NOR-030 Rev. 07)."""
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
    engine = create_engine(f"sqlite:///{tmp_path}/golden_elektro.db", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def get_session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "storage_backend", "local_private")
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
                "nome_empresa": "Elektro Golden Engenharia",
                "nome_usuario": "Eng. Elektro",
                "email": f"elektro-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        c.put(
            "/api/v1/profile",
            json={
                "company_name": "Elektro Golden Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(19) 99999-0000",
                "address": "Limeira - SP",
                "engineer_name": "Eng. Elektro",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506666111",
                "rnp": "2614000666",
            },
        )
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()["user"]["integrador_id"])
        yield c
        c.close()
    engine.dispose()


def _create_elektro(client: TestClient, *, connection: str = "Bifásico", modules: int = 8, kwh: int = 480) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Elektro Dourado",
            "client_document": "390.533.447-05",
            "installation_address": "Rua Boa Morte, 100 - Limeira - SP",
            "utility_company": "Neoenergia Elektro",
            "connection_type": connection,
            "tariff_brl_kwh": 0.91,
            "consumption_history": [{"month": "JAN/26", "kwh": kwh}],
            "module_count_override": modules,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_golden_elektro_portal_gd_step1_single_source_gms_and_dj_conflict(client: TestClient):
    """Dourado Elektro 1: Portal GD Passo 1 com GMS SIRGAS2000 da fonte única, saída de transcrição e conflito DJ × medidor."""
    proj = _create_elektro(client, connection="Bifásico", modules=8)
    pid = proj["id"]

    # Confirma pino SIRGAS 2000 na fonte única (Etapa 1)
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "8800112233",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    res_state = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={
            "latitude": "-22.5647",
            "longitude": "-47.4017",
            "coordenada_confirmada": True,
            "module_fields": {
                "neo_protecoes_78_conferidas": True,
            },
        },
    )
    assert res_state.status_code == 200, res_state.text

    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    manifesto = flow["manifesto"]
    assert manifesto["identidade"]["id"] == "neoenergia/dis-nor-031-rev02"
    assert [s["id"] for s in flow["subetapas_avaliadas"]] == [
        "neo_portal_gd",
        "neo_conferencia_docs",
        "neo_pendencias",
    ]
    doc_p1 = next(d for d in manifesto["documentos"] if d["id"] == "neoenergia_passo1_transcricao")
    assert doc_p1["status_template"] == "portal_externo"
    assert flow["neo_portal"] is not None
    assert flow["neo_portal"]["portal_url"] == "https://gdneoenergiaelektro.neoenergia.com/"

    # Coordenada GMS SIRGAS 2000 é propagada automaticamente da fonte única
    coords_sec = next(s for s in flow["neo_portal"]["sections"] if s["id"] == "coordenadas")
    gms_field = next(c for c in coords_sec["campos"] if c["id"] == "gms")
    assert "22°" in str(gms_field["valor"])
    assert "47°" in str(gms_field["valor"])
    assert flow["coordenadas_sirgas"]["confirmada"] is True

    # Conflito não resolvido DJ geral × medidor SEMPRE declarado explicitamente na Revisão final
    pendencias = flow["revisao_final"]["pendencias"]
    assert any(p["codigo"] == "NEO_CONFLITO_ORDEM_DJ_MEDIDOR" for p in pendencias)
    assert any(p["codigo"] == "NEO_PORTAL_GD_EXTERNO" for p in pendencias)
    assert flow["revisao_final"]["apto_para_protocolo"] is False

    # Gera folha de conferência/transcrição rotulada do Bloco 1
    conf = client.post(f"/api/v1/projects/{pid}/guided-flow/module-summary/neoenergia_passo1_transcricao")
    assert conf.status_code == 200
    assert conf.content.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(conf.content))
    text = " ".join(" ".join((p.extract_text() or "").split()) for p in reader.pages)
    assert "Portal GD" in text
    assert "Medidor" in text or "medidor" in text


def test_golden_elektro_blocks_mono_in_trifasico_unbalance_63a_and_wrong_grid(client: TestClient):
    """Dourado Elektro 2: 1F em 3F proibido (§7.7.1), desequilíbrio > 63 A (§7.6) e rede 220/380 bloqueiam exportação."""
    # Caso A: inversor monofásico em ligação trifásica (proibido §7.7.1)
    proj_3f = _create_elektro(client, connection="Trifásico", modules=10, kwh=600)
    pid_3f = proj_3f["id"]
    client.put(
        f"/api/v1/projects/{pid_3f}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_3f}/homologation/config"),
        json={
            "uc_number": "8800445566",
            "grid_voltage": "127/220",
            "inverter_phases": "L1",  # monofásico em UC trifásica
            "entrance_breaker_a": 100,
        },
    )
    flow_3f = client.get(f"/api/v1/projects/{pid_3f}/guided-flow").json()
    assert any(p["codigo"] == "NEO_MONO_EM_TRIFASICO" and p["severidade"] == "erro_grave" for p in flow_3f["revisao_final"]["pendencias"])
    blocked_mono = client.post(f"/api/v1/projects/{pid_3f}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_mono.status_code == 422
    assert "DIS-NOR-031" in blocked_mono.text
    assert "7.7.1" in blocked_mono.text

    # Caso B: desequilíbrio > 63 A (20 kW em 2 fases = 90.9 A > 63 A)
    proj_unbal = _create_elektro(client, connection="Trifásico", modules=36, kwh=2500)
    pid_unbal = proj_unbal["id"]
    client.put(
        f"/api/v1/projects/{pid_unbal}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_unbal}/homologation/config"),
        json={
            "uc_number": "8800778899",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 100,
        },
    )
    blocked_unbal = client.post(f"/api/v1/projects/{pid_unbal}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_unbal.status_code == 422
    assert "63 A" in blocked_unbal.text

    # Caso C: rede 220/380 V fora do estudo Elektro 127/220 V (Nota 18)
    proj_grid = _create_elektro(client, connection="Bifásico", modules=8)
    pid_grid = proj_grid["id"]
    client.put(
        f"/api/v1/projects/{pid_grid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_grid}/homologation/config"),
        json={
            "uc_number": "8800990011",
            "grid_voltage": "220/380",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    blocked_grid = client.post(f"/api/v1/projects/{pid_grid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_grid.status_code == 422
    assert "Nota 18" in blocked_grid.text or "220/127" in blocked_grid.text


def test_golden_utility_switch_energisa_to_cpfl_to_elektro_preserves_canonical_data(client: TestClient):
    """Prova o critério de aceite 3: trocar concessionária altera subetapas/campos/validações via manifesto preservando canônicos."""
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Troca Dinâmica",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Paulista, 1000 - São Paulo - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.92,
            "consumption_history": [{"month": "JAN/26", "kwh": 480}],
            "module_count_override": 8,
        },
    )
    assert res.status_code == 201
    pid = res.json()["id"]

    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "123450001", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={
            "latitude": "-22.1256",
            "longitude": "-51.3889",
            "coordenada_confirmada": True,
            "module_fields": {"energisa_area_confirmada": True},
        },
    )

    flow_e = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow_e["manifesto"]["identidade"]["id"] == "energisa/NDU013-v9"
    assert [s["id"] for s in flow_e["subetapas_avaliadas"]][:3] == ["energisa_anexo_i", "energisa_anexo_ii", "energisa_anexo_iii"]

    # Troca para CPFL Paulista
    sw1 = client.patch(f"/api/v1/projects/{pid}", headers=url_version_headers(client, f"/api/v1/projects/{pid}"), json={"utility_company": "CPFL Paulista"})
    assert sw1.status_code == 200
    flow_c = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow_c["manifesto"]["identidade"]["id"] == "cpfl/ged-15303-v13"
    assert flow_c["aviso_troca_concessionaria"] is not None
    assert "energisa_area_confirmada" in flow_c["aviso_troca_concessionaria"]["campos_descartados"]
    assert flow_c["coordenadas_sirgas"]["confirmada"] is True  # canônico preservado
    assert "cpfl_anexo_e" in [s["id"] for s in flow_c["subetapas_avaliadas"]]

    # Troca para Neoenergia Elektro
    sw2 = client.patch(f"/api/v1/projects/{pid}", headers=url_version_headers(client, f"/api/v1/projects/{pid}"), json={"utility_company": "Neoenergia Elektro"})
    assert sw2.status_code == 200
    flow_n = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow_n["manifesto"]["identidade"]["id"] == "neoenergia/dis-nor-031-rev02"
    assert flow_n["coordenadas_sirgas"]["confirmada"] is True
    neo_ids = [s["id"] for s in flow_n["subetapas_avaliadas"]]
    assert neo_ids == ["neo_portal_gd", "neo_conferencia_docs", "neo_pendencias"]
    assert "neoenergia_portal_gd_passo1" not in neo_ids
