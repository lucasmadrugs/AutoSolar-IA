"""Projetos dourados da Fase 2 — Energisa Sul-Sudeste (módulo de referência NDU 013 v9.0)."""
from __future__ import annotations

import io
import zipfile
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
from app.services.utility_modules import documents
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/golden_energisa.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "Solar Energisa Ref Ltda",
                "nome_usuario": "Eng. Referencia",
                "email": f"ref-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        prof = c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Energisa Ref Ltda",
                "cnpj": "12.345.678/0001-90",
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Referencia",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        )
        assert prof.status_code == 200
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()['user']['integrador_id'])
        yield c
        c.close()
    engine.dispose()


def _create_energisa_project(client: TestClient, *, connection: str = "Bifásico", modules: int = 8, kwh: int = 480) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "João da Silva Energisa",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": connection,
            "tariff_brl_kwh": 0.94,
            "consumption_history": [{"month": "JAN/26", "kwh": kwh}],
            "module_count_override": modules,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_golden_energisa_lte10kw_without_beneficiaries(client: TestClient):
    """Dourado 1: ESS <= 10 kW sem beneficiárias — I e II aplicáveis, III não aplicável, estudo liberado, pronto bloqueado."""
    proj = _create_energisa_project(client, connection="Bifásico", modules=8, kwh=450)
    pid = proj["id"]

    cfg = client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "10203040",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
            "remote_self_consumption": False,
            "credit_allocations": [],
        },
    )
    assert cfg.status_code == 200

    # Confirma pino SIRGAS 2000 único
    gf = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"latitude": "-22.125600", "longitude": "-51.388900", "coordenada_confirmada": True},
    )
    assert gf.status_code == 200
    flow = gf.json()

    subs = {s["id"]: s for s in flow["subetapas_avaliadas"]}
    assert subs["energisa_anexo_i"]["aplicavel"] is True
    assert subs["energisa_anexo_ii"]["aplicavel"] is True
    assert subs["energisa_anexo_iii"]["aplicavel"] is False
    assert subs["energisa_anexo_iii"]["motivo_nao_aplicavel"]

    # Revisão final honesta: apto_para_protocolo = False (trava preservada)
    rev = flow["revisao_final"]
    assert rev["apto_para_protocolo"] is False
    assert rev["bloqueado_exportacao_pronto"] is True
    assert rev["bloqueado_exportacao_estudo"] is False

    # Exportação modo 'pronto' deve ser bloqueada (422)
    pronto_res = client.post(
        f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=pronto",
        headers=EXPORT_HEADERS,
    )
    assert pronto_res.status_code == 422

    # Exportação modo 'estudo' funciona e registra Anexo III como NÃO APLICÁVEL + prancha CAD separada
    estudo_zip = client.post(
        f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
        headers=EXPORT_HEADERS,
    )
    assert estudo_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(estudo_zip.content)) as zf:
        names = set(zf.namelist())
        assert "03_Diagrama_Unifilar.dxf" in names
        assert "03_Diagrama_Unifilar.pdf" in names
        assert documents.SHEET in names
        assert documents.ART not in names
        assert documents.COMPENSATION in names
        comp_text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(zf.read(documents.COMPENSATION))).pages)
        assert "NÃO APLICÁVEL" in comp_text.upper()

    # Capa do PDF unificado declara norma, escopo e não aplicabilidade do Anexo III
    unified = client.post(
        f"/api/v1/projects/{pid}/homologation/dossier/unified-pdf?export_mode=estudo",
        headers=EXPORT_HEADERS,
    )
    assert unified.status_code == 200
    cover = (PdfReader(io.BytesIO(unified.content)).pages[0].extract_text() or "").upper()
    assert "NDU 013" in cover
    assert "NÃO APLICÁVEIS" in cover or "NÃO APLICÁVEL" in cover


def test_golden_energisa_gt10kw_and_beneficiaries_residual_and_gt7_continuation(client: TestClient):
    """Dourado 2: ESS > 10 kW acusa 013.11/013.13; beneficiárias <= 100% com resíduo e > 7 gera continuação sem perder UCs."""
    # Parte A: > 10 kW com 2 beneficiárias somando 70% (30% resíduo na geradora)
    proj_gt10 = _create_energisa_project(client, connection="Trifásico", modules=24, kwh=1800)
    pid_gt10 = proj_gt10["id"]
    cfg_gt10 = client.put(
        f"/api/v1/projects/{pid_gt10}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_gt10}/homologation/config"),
        json={
            "uc_number": "20304050",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2-L3",
            "entrance_breaker_a": 63,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
            "remote_self_consumption": True,
            "credit_allocations": [
                {"uc_number": "20304051", "holder_name": "Beneficiária 1", "address": "Rua A, 10", "percentage": 40.0},
                {"uc_number": "20304052", "holder_name": "Beneficiária 2", "address": "Rua B, 20", "percentage": 30.0},
            ],
        },
    )
    assert cfg_gt10.status_code == 200
    checks = {c["code"]: c for c in cfg_gt10.json()["checklist"]}
    assert checks["CREDIT_ALLOCATION"]["status"] == "ok"
    assert "resíduo" in checks["CREDIT_ALLOCATION"]["detail"].lower()

    flow_gt10 = client.get(f"/api/v1/projects/{pid_gt10}/guided-flow").json()
    subs_gt10 = {s["id"]: s for s in flow_gt10["subetapas_avaliadas"]}
    assert subs_gt10["energisa_anexo_iii"]["aplicavel"] is True
    pend_codes = {p["codigo"] for p in flow_gt10["revisao_final"]["pendencias"]}
    assert "ENERGISA_GT10_PRANCHAS" in pend_codes

    # Parte B: 9 beneficiárias em projeto <= 10 kW -> continuação acima de 7 sem descartar nenhuma + aviso na Revisão final
    proj_9 = _create_energisa_project(client, connection="Bifásico", modules=8, kwh=450)
    pid_9 = proj_9["id"]
    nine_allocs = [
        {
            "uc_number": f"5500000{i}",
            "holder_name": f"Beneficiária {i}",
            "address": f"Rua Benef {i}, {i * 10}",
            "percentage": 10.0,
        }
        for i in range(1, 10)
    ]
    cfg_9 = client.put(
        f"/api/v1/projects/{pid_9}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_9}/homologation/config"),
        json={
            "uc_number": "55000000",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
            "remote_self_consumption": True,
            "credit_allocations": nine_allocs,
        },
    )
    assert cfg_9.status_code == 200

    flow_9 = client.get(f"/api/v1/projects/{pid_9}/guided-flow").json()
    assert any(p["codigo"] == "ENERGISA_ANEXO_III_CONTINUACAO" for p in flow_9["revisao_final"]["pendencias"])

    zip_9 = client.post(f"/api/v1/projects/{pid_9}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert zip_9.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_9.content)) as zf:
        comp_reader = PdfReader(io.BytesIO(zf.read(documents.COMPENSATION)))
        assert len(comp_reader.pages) >= 2
        full_text = "\n".join(p.extract_text() or "" for p in comp_reader.pages)
        for i in range(1, 10):
            assert f"5500000{i}" in full_text
        assert "não está formalmente confirmada" in " ".join(full_text.lower().split())


def test_golden_energisa_out_of_scope_blocks_export_honestly(client: TestClient):
    """Dourado 3: Casos fora do escopo (Monofásico ESS, 254V, BESS, EMUC) bloqueiam exportação citando NDU 013."""
    proj_mono = _create_energisa_project(client, connection="Monofásico", modules=6, kwh=320)
    pid = proj_mono["id"]

    flow_mono = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    rev = flow_mono["revisao_final"]
    assert rev["apto_para_protocolo"] is False
    assert rev["fora_do_escopo"] is True
    assert rev["bloqueado_exportacao_estudo"] is True
    assert any("NDU 013" in b for b in rev["bloqueios_exportacao"])

    blocked = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked.status_code == 422

    # 254V e BESS em Bifásico também bloqueiam
    proj_bess = _create_energisa_project(client, connection="Bifásico", modules=8, kwh=450)
    pid_b = proj_bess["id"]
    client.put(
        f"/api/v1/projects/{pid_b}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid_b}/homologation/config"),
        json={
            "uc_number": "77889900",
            "grid_voltage": "127/254",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
            "bess": True,
        },
    )
    blocked_bess = client.post(f"/api/v1/projects/{pid_b}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked_bess.status_code == 422
    assert "NDU 013" in blocked_bess.text
