"""Testes TDD da Tarefa 8 — Conferência cruzada automática e manifesto verificável do dossiê."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from _project_version import url_version_headers, version_headers
from app.main import app
from app.models.project import Project
from app.services.art_service import build_art_draft
from app.services.dossier_crosscheck import run_dossier_crosscheck
from app.services.engineering_engine import compute_engineering_result
from app.services.equipment_library import ensure_default_equipment_library
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.homologation_service import evaluate_homologation_dossier, generate_homologation_zip

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/t8.db", connect_args={"check_same_thread": False})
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
        _reg = c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Manifesto Ltda",
                "nome_usuario": "Eng. Manifesto",
                "email": f"man-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert _reg.status_code == 201
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Manifesto Ltda",
                "cnpj": "12.345.678/0001-90",
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Manifesto",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        ).status_code == 200
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, _reg.json()['user']['integrador_id'])
        yield c, engine
        c.close()
    engine.dispose()


def _create_ess_project(c: TestClient) -> dict:
    proj = c.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Titular Manifesto ESS",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.94,
            "uc_number": "90807060",
            "consumer_class": "B1 — Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    pid = proj["id"]
    assert c.put(
        f"/api/v1/projects/{pid}/homologation/config",
        headers=version_headers(c, pid),
        json={
            "uc_number": "90807060",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
            "remote_self_consumption": True,
            "credit_allocations": [
                {"uc_number": "90807061", "holder_name": "Beneficiária 1", "address": "Rua A, 10", "percentage": 60.0}
            ],
        },
    ).status_code == 200
    assert c.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        headers=version_headers(c, pid),
        json={"latitude": "-22.125600", "longitude": "-51.388900", "coordenada_confirmada": True},
    ).status_code == 200
    return proj


def test_clean_crosscheck_and_five_planted_divergences(env):
    c, engine = env
    proj = _create_ess_project(c)
    pid = proj["id"]

    with Session(engine) as db:
        project = db.get(Project, pid)
        assert project is not None
        profile = project.technical_profile
        dossier = evaluate_homologation_dossier(db, project, profile)
        eng = compute_engineering_result(project, db=db)
        art_draft = build_art_draft(project, profile)
        proposal = build_commercial_proposal_analysis(project)

        clean = run_dossier_crosscheck(project, dossier, eng, art_draft, proposal)
        assert clean.passed is True
        assert clean.divergences == []
        assert "grid_voltage" in clean.unverified_fields
        assert "uc_number" in clean.unverified_fields
        assert set(clean.checked_fields).isdisjoint(clean.unverified_fields)
        assert clean.checked_fields_count == len(clean.checked_fields)
        assert len(clean.checked_fields) + len(clean.unverified_fields) == 16
        assert {"client_name", "client_document", "system_power_kwp", "strings"} <= set(clean.checked_fields)

        # 1. ART power divergence
        r1 = run_dossier_crosscheck(
            project, dossier, eng, art_draft, proposal, overrides={"art": {"system_power_kwp": 9.99}}
        )
        assert r1.passed is False
        assert any("9.99" in d.value_b and d.source_a and d.source_b for d in r1.divergences)

        # 2. DXF UC divergence
        r2 = run_dossier_crosscheck(
            project, dossier, eng, art_draft, proposal, overrides={"dxf": {"uc_number": "11111111"}}
        )
        assert r2.passed is False
        assert any("11111111" in d.value_b and "90807060" in d.value_a for d in r2.divergences)

        # 3. Proposal vs ART contract value divergence
        r3 = run_dossier_crosscheck(
            project,
            dossier,
            eng,
            art_draft,
            proposal,
            overrides={"proposal": {"contract_value_brl": 10000.0}, "art": {"contract_value_brl": 25000.0}},
        )
        assert r3.passed is False
        assert any("10000" in d.value_a or "25000" in d.value_b for d in r3.divergences)

        # 4. Anexo III beneficiary percentage divergence
        r4 = run_dossier_crosscheck(
            project,
            dossier,
            eng,
            art_draft,
            proposal,
            overrides={"anexo_iii": {"allocations_sum_pct": 85.0}},
        )
        assert r4.passed is False
        assert any("85" in d.value_b and "60" in d.value_a for d in r4.divergences)

        # 5. MD-SOLAR vs canonical coordinates divergence
        r5 = run_dossier_crosscheck(
            project,
            dossier,
            eng,
            art_draft,
            proposal,
            overrides={"md_solar": {"coordinates": "-23.000000, -46.000000"}},
        )
        assert r5.passed is False
        assert any("-23.000000" in d.value_b for d in r5.divergences)

        # generate_homologation_zip with export_mode="pronto" blocks on planted divergence (422)
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            generate_homologation_zip(
                db,
                project,
                profile,
                export_mode="pronto",
                crosscheck_overrides={"art": {"system_power_kwp": 9.99}},
            )
        assert exc.value.status_code == 422
        assert "ESS_ESTUDO" in str(exc.value.detail)
        # A recusa ESS antecede a montagem. O diagnóstico interno ainda identifica a potência divergente.
        from app.services.dossier_manifest import readiness_reasons
        assert any("9.99" in reason for reason in readiness_reasons(project, profile, dossier, eng, r1))


def test_zip_manifest_endpoint_tenant_isolation_and_no_pii_logs(env, caplog):
    c, _ = env
    proj = _create_ess_project(c)
    pid = proj["id"]

    with caplog.at_level(logging.INFO):
        zip_res = c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers=EXPORT_HEADERS,
        )
        assert zip_res.status_code == 200
        man_res = c.get(f"/api/v1/projects/{pid}/homologation/manifest")
        assert man_res.status_code == 200

    # Zero CPF/CNPJ logged
    for rec in caplog.records:
        msg = rec.getMessage()
        assert "390.533.447-05" not in msg
        assert "39053344705" not in msg

    manifest = man_res.json()
    for key in (
        "manifest_version",
        "platform_version",
        "engineering_rules_version",
        "engineering_schema_version",
        "input_fingerprint",
        "norm",
        "templates",
        "equipment",
        "alerts",
        "blockers",
        "crosscheck",
        "export_mode",
        "apto_para_protocolo",
        "approval",
        "files",
    ):
        assert key in manifest
    assert manifest["manifest_version"] == "dossier_manifest_v1"
    assert manifest["apto_para_protocolo"] is False

    # Confere hashes SHA-256 reais no ZIP
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        assert "00_Manifesto_Dossie.json" in zf.namelist()
        zip_manifest = json.loads(zf.read("00_Manifesto_Dossie.json").decode("utf-8"))
        assert zip_manifest["export_mode"] == "estudo"
        assert zip_manifest["readiness_reasons"]
        assert zip_manifest["approval"]["declaration"] == "revisao-tecnica-v1"
        assert zip_manifest["approval"]["approved_by"]
        assert zip_manifest["templates"]["xlsm"]["sha256"]
        for entry in zip_manifest["files"]:
            raw = zf.read(entry["filename"])
            assert entry["size_bytes"] == len(raw)
            assert entry["sha256"] == hashlib.sha256(raw).hexdigest()

    # Isolamento multi-tenant: segundo integrador recebe 403/404
    c.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "nome_empresa": "Outro Integrador",
            "nome_usuario": "Intruso",
            "email": f"int-{uuid4().hex[:6]}@example.org",
            "password": "SolarPassword123!",
        },
    )
    denied = c.get(f"/api/v1/projects/{pid}/homologation/manifest")
    assert denied.status_code in (403, 404)


@pytest.mark.parametrize("code", ["VOC_EXCEDE_LIMITE", "DPS_PARAMETROS_AUSENTES",
    "ATERRAMENTO_NAO_MEDIDO", "EQUIPAMENTO_SEM_INMETRO", "DOSSIE_NAO_APTO", "STALE_DIAGRAMAS"])
def test_ready_zip_returns_reasons(env, code):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    with Session(engine) as db:
        p = db.get(Project, pid)
        if code == "VOC_EXCEDE_LIMITE":
            from app.services.equipment_library import match_project_equipment_docs
            module, _ = match_project_equipment_docs(db, p)
            assert module is None  # Pré-dimensionamento sem identidade documental exata.
            p.sizing_details = dict(p.sizing_details, module_voc_v=2000)
        if code == "STALE_DIAGRAMAS":
            p.homologation_config = dict(p.homologation_config, guided_flow={"generated_fingerprints": {"diagramas": "old"}})
        db.commit()
    url = f"/api/v1/projects/{pid}/homologation"
    response = c.post(url+"/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert response.status_code == 422
    reasons = response.json()["detail"]
    assert isinstance(reasons, list) and any(code in item for item in reasons), reasons
    manifest = c.get(url+"/manifest?export_mode=pronto").json()
    assert manifest["export_mode"] == "estudo" and not manifest["apto_para_protocolo"]
    assert any(code in item for item in manifest["readiness_reasons"])


def test_study_retains_official_draft(env):
    c, _ = env
    url = "/api/v1/projects/" + _create_ess_project(c)["id"]
    draft = {"mobile":"18991234444", "declarations":[12], "loads":[{"name":"Bomba","quantity":1,"watts":123}]}
    r = c.put(url + "/homologation/config", headers=url_version_headers(c, url), json={"official_forms":None,"official_forms_draft":draft})
    assert r.status_code == 200
    saved = c.get(url).json()["homologation_config"]
    assert saved["official_forms_draft"]["loads"][0]["watts"] == 123
    assert not saved.get("official_forms")


def test_measurements_injected_by_sizing_remain_pending_until_declared(env):
    client, _ = env
    url = "/api/v1/projects/" + _create_ess_project(client)["id"] + "/homologation"
    def pending():
        blockers = client.get(url + "/manifest").json()["blockers"]["pronto_blockers"]
        return {item["source_rule"] for item in blockers}

    fields = {"min_ambient_temp_c": 0, "dc_cable_distance_m": 19, "ac_cable_distance_m": 21}
    assert fields.keys() <= pending()
    assert client.put(url + "/config", headers=url_version_headers(client, url), json=fields).status_code == 200
    assert fields.keys().isdisjoint(pending())
