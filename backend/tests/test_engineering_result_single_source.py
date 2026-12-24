"""Testes TDD da Tarefa 6 — EngineeringResult versionado único e eliminação de recálculos divergentes."""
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
from app.models.project import Project
from app.services.art_service import build_art_draft
from app.services.cad_service import _compute_strings
from app.services.engineering_engine import (
    ENGINEERING_RULES_VERSION,
    compute_engineering_result,
    sync_project_engineering_result,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.homologation_service import evaluate_homologation_dossier
from app.services.solar_engine import MODULE_CATALOG

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/eng6.db", connect_args={"check_same_thread": False})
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
        assert c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Eng Unica Ltda",
                "nome_usuario": "Eng. Unica",
                "email": f"eng-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        ).status_code == 201
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Eng Unica Ltda",
                "cnpj": "12.345.678/0001-90",
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Unica",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        ).status_code == 200
        yield c, engine
        c.close()
    engine.dispose()


def _create_project(c: TestClient, **overrides) -> dict:
    payload = {
        "client_name": "Titular EngineeringResult",
        "client_document": "390.533.447-05",
        "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
        "utility_company": "Energisa Sul-Sudeste",
        "connection_type": "Bifásico",
        "tariff_brl_kwh": 0.94,
        "uc_number": "102938475",
        "consumer_class": "B1 — Residencial",
        "subgroup": "B1",
        "grid_voltage": "127/220",
        "consumption_history": [{"month": "JAN/26", "kwh": 520}],
        "module_count_override": 8,
    }
    payload.update(overrides)
    res = c.post("/api/v1/projects", headers=CREATE_HEADERS, json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_single_engineering_result_consistency_across_consumers(env):
    c, engine = env
    proj_data = _create_project(c)
    pid = proj_data["id"]

    # Sem disjuntor declarado -> NÃO deve fabricar silenciosamente no EngineeringResult
    with Session(engine) as db:
        project = db.get(Project, pid)
        assert project is not None
        res_no_brk = compute_engineering_result(project, db=db)
        assert res_no_brk.rules_version == ENGINEERING_RULES_VERSION
        assert res_no_brk.ac_circuit.entrance_breaker_a is None
        assert res_no_brk.ac_circuit.entrance_breaker_is_declared is False
        assert any("DISJUNTOR_GERAL_AUSENTE" == b.code for b in res_no_brk.blockers)

    # Agora informa disjuntor real e avalia consistência em todos os consumidores
    assert c.put(
        f"/api/v1/projects/{pid}/homologation/config",
        json={
            "uc_number": "102938475",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
        },
    ).status_code == 200

    with Session(engine) as db:
        project = db.get(Project, pid)
        assert project is not None
        eng = sync_project_engineering_result(project, db=db)
        db.commit()
        fp1 = eng.input_fingerprint

        dossier = evaluate_homologation_dossier(db, project, project.technical_profile)
        cad_strings = _compute_strings(project)
        art = build_art_draft(project, project.technical_profile)

        # Valores técnicos idênticos entre EngineeringResult, Dossiê/Memorial e CAD
        assert dossier.calculations.voc_max_corrected_v == eng.dc_circuit.voc_max_corrected_v
        assert dossier.calculations.ac_voltage_drop_pct == eng.ac_circuit.ac_voltage_drop_percent
        assert dossier.calculations.dc_voltage_drop_pct == eng.dc_circuit.dc_voltage_drop_percent
        assert dossier.calculations.ac_nominal_current_a == pytest.approx(eng.ac_circuit.nominal_ac_current_a, abs=0.1)
        assert dossier.calculations.ac_cable_section_mm2 == eng.ac_circuit.ac_cable_section_mm2
        assert dossier.calculations.dc_cable_section_mm2 == eng.dc_circuit.dc_cable_section_mm2
        assert len(cad_strings) == len(eng.strings)
        assert [s.modules_in_series for s in cad_strings] == [s.modules_in_series for s in eng.strings]
        assert art.quantification.system_power_kwp == eng.system_power_kwp
        assert "R <= 10" not in dossier.calculations.grounding_specification

        # Em projeto Energisa sem valor contratual real -> NÃO fabrica kwp * 3000 na ART
        if eng.commercial.contract_value_source == "ausente":
            assert art.contract_value_brl == 0.0
        else:
            assert art.contract_value_brl == pytest.approx(eng.commercial.contract_value_brl, abs=0.01)

        # Alteração de entrada muda o fingerprint de engenharia e o fingerprint base do fluxo guiado
        from app.services.guided_flow_service import compute_base_fingerprint

        base_fp1 = compute_base_fingerprint(project, project.technical_profile)
        project.ac_cable_section_mm2 = max(eng.ac_circuit.ac_cable_section_mm2, 10.0) + 6.0
        eng2 = sync_project_engineering_result(project, db=db)
        base_fp2 = compute_base_fingerprint(project, project.technical_profile)
        assert eng2.input_fingerprint != fp1
        assert base_fp2 != base_fp1


def test_contract_value_priority_and_bom_reconciliation(env):
    c, engine = env
    proj_data = _create_project(c)
    pid = proj_data["id"]

    with Session(engine) as db:
        project = db.get(Project, pid)
        assert project is not None
        sizing = dict(project.sizing_details or {})
        sizing.pop("estimated_capex_brl", None)
        sizing.pop("bom", None)
        project.sizing_details = sizing
        project.proposal_config = {}
        project.art_config = {}

        eng_none = compute_engineering_result(project, db=db)
        assert eng_none.commercial.contract_value_brl is None
        assert eng_none.commercial.contract_value_source == "ausente"
        assert build_art_draft(project, project.technical_profile).contract_value_brl == 0.0

        project.sizing_details = {**sizing, "estimated_capex_brl": 18500.0}
        eng_est = compute_engineering_result(project, db=db)
        assert eng_est.commercial.contract_value_brl == 18500.0
        assert eng_est.commercial.contract_value_source == "estimado_sizing"

        project.art_config = {"contract_value_brl": 19200.0}
        eng_art = compute_engineering_result(project, db=db)
        assert eng_art.commercial.contract_value_brl == 19200.0
        assert eng_art.commercial.contract_value_source == "art_manual"

        project.proposal_config = {"final_price_brl": 21500.0}
        eng_prop = compute_engineering_result(project, db=db)
        assert eng_prop.commercial.contract_value_brl == 21500.0
        assert eng_prop.commercial.contract_value_source == "proposta"

        project.sizing_details = {
            **sizing,
            "voc_max_corrected_v": 412.5,
            "dc_voltage_limit_v": 600,
            "voc_within_limit": True,
            "dc_voltage_drop_percent": 1.15,
            "voltage_drop_percent": 0.95,
            "design_ac_current_a": 22.8,
            "bom": {
                "strings": [[4, 1], [4, 2]],
                "totals": {"final": 23456.78},
                "values": {
                    "beta_voc": -0.26,
                    "dc_design": 17.5,
                    "dc_corrected": 42.0,
                    "dc_drop_v": 1.9,
                    "dc_distance": 12,
                    "slack": 10,
                    "ac_base": 50.0,
                    "ac_corrected": 40.0,
                    "correction": 0.8,
                    "drop_ac": 0.6,
                    "drop_feed": 0.35,
                    "fuse": "Sem fusível",
                    "fuse_a": 0,
                    "dc_v": 1000,
                    "dc_in_ka": 20,
                    "dc_max": 40,
                    "ucpv": 1000,
                    "ac_in_ka": 20,
                    "ac_max": 40,
                    "uc": 275,
                    "icu": 10,
                    "fault": 6,
                    "dc_breaker": 25,
                    "max_fuse": 25,
                },
            },
        }
        eng_bom = compute_engineering_result(project, db=db)
        assert eng_bom.commercial.contract_value_brl == 23456.78
        assert eng_bom.commercial.contract_value_source == "bom"
        # O cache contradiz as 2 strings de 4 módulos. Conferência independente pelas entradas.
        dc, ac = eng_bom.dc_circuit, eng_bom.ac_circuit
        mod = eng_bom.equipment
        assert dc.voc_max_corrected_v == round(4 * mod.module_voc_v * (1 - .2 * mod.module_beta_voc), 1)
        assert dc.dc_voltage_drop_percent == round(
            100 * .01724 * (1 + .00393 * 70) * 24 * mod.module_imp_a / (dc.dc_cable_section_mm2 * 4 * mod.module_vmpp_v), 2)
        current = project.inverter_power_kw * 1000 / (.99 * ac.nominal_voltage_v)
        drop = round(2 * .01724 * 15 * current / ac.ac_cable_section_mm2, 2)
        assert ac.ac_voltage_drop_percent == round(100 * drop / ac.nominal_voltage_v, 2)
        assert ac.ac_ampacity_base_a == {2.5: 21, 4: 28, 6: 36, 10: 50, 16: 68}[ac.ac_cable_section_mm2]
        assert ac.ac_ampacity_corrected_a == round(ac.ac_ampacity_base_a * .82, 1)
        assert eng_bom.ac_circuit.short_circuit_icu_ka == 10.0
        assert eng_bom.ac_circuit.presumed_fault_ka == 6.0
        assert eng_bom.dc_circuit.dc_spd_ucpv_v == 1000.0
        assert eng_bom.ac_circuit.ac_spd_uc_v == 275.0


def test_module_610_stc_uses_canonical_solar_engine_catalog():
    # Garante que homologation_service não mantém tabela MODULE_ELECTRICAL_STC divergente
    from app.services import homologation_service as hom

    assert not hasattr(hom, "MODULE_ELECTRICAL_STC") or (
        hom.MODULE_ELECTRICAL_STC[610]["voc"] == MODULE_CATALOG[610]["voc"]
        and hom.MODULE_ELECTRICAL_STC[610]["vmpp"] == MODULE_CATALOG[610]["vmpp"]
    )
