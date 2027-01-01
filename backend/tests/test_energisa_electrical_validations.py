"""Testes TDD da Tarefa 7 — Validações elétricas, fronteiras exatas e bloqueios do recorte Energisa ESS."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.schemas.engineering import (
    EngineeringAcCircuit,
    EngineeringCommercialSummary,
    EngineeringDcCircuit,
    EngineeringEquipment,
    EngineeringResult,
    EngineeringStringItem,
)
from app.services.engineering_validations import (
    NORMATIVE_SOURCES,
    evaluate_electrical_validations,
)
from _project_version import url_version_headers


def _base_project(**overrides):
    data = {
        "utility_company": "Energisa Sul-Sudeste",
        "connection_type": "Bifásico",
        "module_power_wp": 555,
        "module_count": 8,
        "system_power_kwp": 4.44,
        "inverter_model": "Sungrow SG4.0RS (4,0 kW)",
        "inverter_power_kw": 4.0,
        "breaker_rating_a": 25,
        "ac_cable_section_mm2": 6.0,
        "dc_cable_section_mm2": 6.0,
        "sizing_details": {
            "inverter_type": "string",
            "inverter_phase": "Monofásico/Bifásico 220V",
            "inverter_quantity": 1,
            "module_model": "Jinko 555W",
        },
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def _base_eng(**overrides) -> EngineeringResult:
    eq_ov = overrides.pop("equipment", {})
    dc_ov = overrides.pop("dc_circuit", {})
    ac_ov = overrides.pop("ac_circuit", {})
    strings = overrides.pop(
        "strings",
        [
            EngineeringStringItem(
                string_index=1,
                mppt_index=1,
                modules_in_series=4,
                parallel_in_mppt=1,
                vmpp_stc_v=168.4,
                vmpp_hot_v=141.9,
                voc_stc_v=200.4,
                voc_cold_v=210.4,
                imp_a=13.19,
                isc_a=13.98,
                dc_cable_section_mm2=6.0,
                dc_cable_spec="6mm2",
                fuse_spec="Sem fusível",
            ),
            EngineeringStringItem(
                string_index=2,
                mppt_index=2,
                modules_in_series=4,
                parallel_in_mppt=1,
                vmpp_stc_v=168.4,
                vmpp_hot_v=141.9,
                voc_stc_v=200.4,
                voc_cold_v=210.4,
                imp_a=13.19,
                isc_a=13.98,
                dc_cable_section_mm2=6.0,
                dc_cable_spec="6mm2",
                fuse_spec="Sem fusível",
            ),
        ],
    )
    eq_data = {
        "module_model": "Jinko 555W",
        "module_power_wp": 555,
        "module_count": 8,
        "module_voc_v": 50.1,
        "module_vmpp_v": 42.1,
        "module_isc_a": 13.98,
        "module_imp_a": 13.19,
        "module_beta_voc": -0.25,
        "module_beta_vmp": -0.35,
        "module_has_datasheet": True,
        "module_has_inmetro": True,
        "module_doc_model": "Jinko 555W",
        "module_inmetro_status": "ativo",
        "module_max_fuse_a": 25.0,
        "inverter_model": "Sungrow SG4.0RS (4,0 kW)",
        "inverter_power_kw": 4.0,
        "inverter_quantity": 1,
        "inverter_type": "string",
        "inverter_phase": "Monofásico/Bifásico 220V",
        "inverter_mppt_count": 2,
        "inverter_max_dc_v": 600,
        "inverter_mppt_min_v": 100.0,
        "inverter_mppt_max_v": 550.0,
        "inverter_max_input_current_a": 16.0,
        "inverter_max_isc_a": 20.0,
        "inverter_has_datasheet": True,
        "inverter_has_inmetro": True,
        "inverter_doc_model": "Sungrow SG4.0RS (4,0 kW)",
        "inverter_inmetro_status": "ativo",
    }
    eq_data.update(eq_ov)
    eq = EngineeringEquipment(**eq_data)
    dc_data = {
        "max_series_modules": 4,
        "min_series_modules": 4,
        "voc_max_corrected_v": 210.4,
        "voc_within_limit": True,
        "vmpp_min_hot_v": 141.9,
        "vmpp_max_cold_v": 180.0,
        "dc_voltage_limit_v": 600,
        "dc_design_current_a": 17.48,
        "dc_cable_section_mm2": 6.0,
        "dc_cable_distance_m": 12.0,
        "dc_voltage_drop_v": 1.5,
        "dc_voltage_drop_percent": 0.89,
        "dc_ampacity_corrected_a": 45.1,
        "dc_spd_ucpv_v": 1000.0,
        "dc_spd_in_ka": 20.0,
        "dc_spd_imax_ka": 40.0,
        "gpv_fuse_required": False,
    }
    dc_data.update(dc_ov)
    dc = EngineeringDcCircuit(**dc_data)
    ac_data = {
        "nominal_voltage_v": 220,
        "entrance_voltage_v": 220,
        "entrance_breaker_a": 50,
        "entrance_breaker_is_declared": True,
        "available_power_kw": 11.0,
        "power_within_limit": True,
        "recommended_min_breaker_a": 20,
        "nominal_ac_current_a": 18.37,
        "design_ac_current_a": 23.0,
        "ac_breaker_rating_a": 25,
        "ac_breaker_spec": "DIN 25A",
        "ac_cable_section_mm2": 6.0,
        "ac_cable_distance_m": 15.0,
        "ac_ampacity_base_a": 41.0,
        "ac_correction_factor": 0.8,
        "ac_ampacity_corrected_a": 32.8,
        "ac_voltage_drop_v": 2.0,
        "ac_voltage_drop_percent": 0.91,
        "ac_spd_uc_v": 275.0,
        "ac_spd_in_ka": 20.0,
        "ac_spd_imax_ka": 40.0,
        "short_circuit_icu_ka": 10.0,
        "presumed_fault_ka": 6.0,
    }
    ac_data.update(ac_ov)
    ac = EngineeringAcCircuit(**ac_data)
    base = {
        "input_fingerprint": "0123456789abcdef",
        "computed_at": "2026-12-23T00:00:00+00:00",
        "utility_company": "Energisa Sul-Sudeste",
        "norm_ref": "NDU 013 v9.0",
        "equipment": eq,
        "strings": strings,
        "dc_circuit": dc,
        "ac_circuit": ac,
        "commercial": EngineeringCommercialSummary(
            estimated_monthly_generation_kwh=500.0,
            estimated_annual_generation_kwh=6000.0,
            estimated_monthly_savings_brl=450.0,
            estimated_annual_savings_brl=5400.0,
            contract_value_brl=20000.0,
            contract_value_source="proposta",
        ),
        "system_power_kwp": 4.44,
        "inverter_power_kw": 4.0,
        "grounding_measured_ohm": 12.0,
    }
    base.update(overrides)
    return EngineeringResult(**base)


def _codes(findings) -> set[str]:
    return {f.code for f in findings}


def test_clean_baseline_and_normative_sources():
    assert "gpv_fuse_factor" in NORMATIVE_SOURCES
    hard, pronto, _ = evaluate_electrical_validations(
        _base_project(), _base_eng(), {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    )
    assert hard == []
    assert pronto == []


def test_vmp_hot_and_cold_mppt_window_boundaries():
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    h_ok, _, _ = evaluate_electrical_validations(p, _base_eng(dc_circuit={"vmpp_min_hot_v": 100.0}), cfg)
    assert "VMP_QUENTE_ABAIXO_MPPT" not in _codes(h_ok)

    h_bad, _, _ = evaluate_electrical_validations(p, _base_eng(dc_circuit={"vmpp_min_hot_v": 99.99}), cfg)
    assert "VMP_QUENTE_ABAIXO_MPPT" in _codes(h_bad)

    h_ok2, _, _ = evaluate_electrical_validations(p, _base_eng(dc_circuit={"vmpp_max_cold_v": 550.0}), cfg)
    assert "VMP_FRIO_ACIMA_MPPT" not in _codes(h_ok2)

    h_bad2, _, _ = evaluate_electrical_validations(p, _base_eng(dc_circuit={"vmpp_max_cold_v": 550.01}), cfg)
    assert "VMP_FRIO_ACIMA_MPPT" in _codes(h_bad2)


def test_mppt_imp_and_isc_boundaries_and_missing_isc():
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    h_ok, _, _ = evaluate_electrical_validations(p, _base_eng(equipment={"module_imp_a": 16.0, "module_isc_a": 20.0}), cfg)
    assert "MPPT_IMP_EXCEDIDO" not in _codes(h_ok)
    assert "MPPT_ISC_EXCEDIDO" not in _codes(h_ok)

    h_bad, _, _ = evaluate_electrical_validations(
        p, _base_eng(equipment={"module_imp_a": 16.01, "module_isc_a": 20.01}), cfg
    )
    assert "MPPT_IMP_EXCEDIDO" in _codes(h_bad)
    assert "MPPT_ISC_EXCEDIDO" in _codes(h_bad)

    h_miss, p_miss, _ = evaluate_electrical_validations(p, _base_eng(equipment={"inverter_max_isc_a": None}), cfg)
    assert "MPPT_ISC_EXCEDIDO" not in _codes(h_miss)
    assert "MPPT_ISC_DESCONHECIDO" in _codes(p_miss)


def test_parallel_strings_gpv_fuse_coordination():
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    three_par = [
        EngineeringStringItem(
            string_index=i,
            mppt_index=1,
            modules_in_series=4,
            parallel_in_mppt=3,
            vmpp_stc_v=168.4,
            vmpp_hot_v=141.9,
            voc_stc_v=200.4,
            voc_cold_v=210.4,
            imp_a=5.0,
            isc_a=10.0,
            dc_cable_section_mm2=6.0,
            dc_cable_spec="6mm2",
            fuse_spec="Sem fusível",
        )
        for i in range(1, 4)
    ]
    h_no_fuse, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            strings=three_par,
            equipment={"module_isc_a": 10.0, "module_imp_a": 5.0, "inverter_max_input_current_a": 20.0, "inverter_max_isc_a": 35.0, "module_max_fuse_a": 25.0},
            dc_circuit={"gpv_fuse_required": True, "gpv_fuse_min_a": 15.0, "dc_ampacity_corrected_a": 45.0},
        ),
        cfg,
    )
    assert "FUSIVEL_GPV_NECESSARIO" in _codes(h_no_fuse)

    fused_ok = [s.model_copy(update={"fuse_spec": "Fusível gPV 15A/1000V · Ambos os polos"}) for s in three_par]
    h_ok, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            strings=fused_ok,
            equipment={"module_isc_a": 10.0, "module_imp_a": 5.0, "inverter_max_input_current_a": 20.0, "inverter_max_isc_a": 35.0, "module_max_fuse_a": 25.0},
            dc_circuit={"gpv_fuse_required": True, "gpv_fuse_min_a": 15.0, "dc_ampacity_corrected_a": 45.0},
        ),
        cfg,
    )
    assert "FUSIVEL_GPV_NECESSARIO" not in _codes(h_ok)
    assert "FUSIVEL_GPV_INSUFICIENTE" not in _codes(h_ok)
    assert "FUSIVEL_GPV_COORDENACAO" not in _codes(h_ok)

    # MPPT 2 tem somente uma string. A exigência do MPPT 1 não se estende a ela.
    isolated = three_par[0].model_copy(update={"mppt_index": 2, "string_index": 4, "parallel_in_mppt": 1})
    mixed, _, _ = evaluate_electrical_validations(p, _base_eng(strings=[*fused_ok, isolated]), cfg)
    assert "FUSIVEL_GPV_NECESSARIO" not in _codes(mixed)

    fused_low = [s.model_copy(update={"fuse_spec": "Fusível gPV 14A/1000V · Ambos os polos"}) for s in three_par]
    h_low, p_low, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            strings=fused_low,
            equipment={"module_isc_a": 10.0, "module_imp_a": 5.0, "inverter_max_input_current_a": 20.0, "inverter_max_isc_a": 35.0, "module_max_fuse_a": 25.0},
            dc_circuit={"gpv_fuse_required": True, "gpv_fuse_min_a": 15.0, "dc_ampacity_corrected_a": 45.0},
        ),
        cfg,
    )
    assert "FUSIVEL_GPV_INSUFICIENTE" not in _codes(h_low)
    assert "FUSIVEL_GPV_INSUFICIENTE" in _codes(p_low)

    fused_high = [s.model_copy(update={"fuse_spec": "Fusível gPV 30A/1000V · Ambos os polos"}) for s in three_par]
    h_high, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            strings=fused_high,
            equipment={"module_isc_a": 10.0, "module_imp_a": 5.0, "inverter_max_input_current_a": 20.0, "inverter_max_isc_a": 35.0, "module_max_fuse_a": 25.0},
            dc_circuit={"gpv_fuse_required": True, "gpv_fuse_min_a": 15.0, "dc_ampacity_corrected_a": 45.0},
        ),
        cfg,
    )
    assert "FUSIVEL_GPV_COORDENACAO" in _codes(h_high)


def test_dc_and_ac_voltage_drop_and_ampacity_boundaries():
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    h_ok, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            dc_circuit={"dc_voltage_drop_percent": 3.00, "dc_design_current_a": 45.1, "dc_ampacity_corrected_a": 45.1},
            ac_circuit={"ac_voltage_drop_percent": 2.00},
        ),
        cfg,
    )
    assert not ({"QUEDA_TENSAO_CC_EXCEDIDA", "QUEDA_TENSAO_CA_EXCEDIDA", "AMPACIDADE_CC_EXCEDIDA"} & _codes(h_ok))

    h_bad, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            dc_circuit={"dc_voltage_drop_percent": 3.01, "dc_design_current_a": 45.11, "dc_ampacity_corrected_a": 45.1},
            ac_circuit={"ac_voltage_drop_percent": 2.01},
        ),
        cfg,
    )
    assert {"QUEDA_TENSAO_CC_EXCEDIDA", "QUEDA_TENSAO_CA_EXCEDIDA", "AMPACIDADE_CC_EXCEDIDA"} <= _codes(h_bad)


def test_dps_grounding_and_short_circuit_selectivity():
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}

    # DPS ausente -> pronto_blocker; incompatível -> hard_blocker
    h_dps_m, p_dps_m, _ = evaluate_electrical_validations(
        p, _base_eng(dc_circuit={"dc_spd_in_ka": None, "dc_spd_imax_ka": None}, ac_circuit={"ac_spd_in_ka": None}), cfg
    )
    assert "DPS_PARAMETROS_AUSENTES" in _codes(p_dps_m)
    assert "DPS_CC_UCPV_BAIXA" not in _codes(h_dps_m)

    h_dps_bad, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(
            dc_circuit={"voc_max_corrected_v": 500.0, "dc_spd_ucpv_v": 549.0, "dc_spd_in_ka": 20.0, "dc_spd_imax_ka": 15.0},
            ac_circuit={"ac_spd_uc_v": 100.0, "ac_spd_in_ka": 20.0, "ac_spd_imax_ka": 10.0},
        ),
        cfg,
    )
    assert {"DPS_CC_UCPV_BAIXA", "DPS_CC_IMAX_MENOR_IN", "DPS_CA_INCOMPATIVEL"} <= _codes(h_dps_bad)

    # Aterramento: 20.0 OK, 20.01 hard_blocker, None pronto_blocker
    h_g_ok, _, _ = evaluate_electrical_validations(p, _base_eng(grounding_measured_ohm=20.0), cfg)
    assert "ATERRAMENTO_R_EXCEDIDA" not in _codes(h_g_ok)
    h_g_bad, _, _ = evaluate_electrical_validations(p, _base_eng(grounding_measured_ohm=20.01), cfg)
    assert "ATERRAMENTO_R_EXCEDIDA" in _codes(h_g_bad)
    _, p_g_miss, _ = evaluate_electrical_validations(p, _base_eng(grounding_measured_ohm=None), cfg)
    assert "ATERRAMENTO_NAO_MEDIDO" in _codes(p_g_miss)

    # Curto-circuito e seletividade
    _, p_icc, _ = evaluate_electrical_validations(
        p, _base_eng(ac_circuit={"short_circuit_icu_ka": None, "presumed_fault_ka": None}), cfg
    )
    assert "CURTO_CIRCUITO_NAO_INFORMADO" in _codes(p_icc)
    h_icc, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(ac_circuit={"short_circuit_icu_ka": 4.5, "presumed_fault_ka": 6.0, "ac_breaker_rating_a": 63, "entrance_breaker_a": 50}),
        cfg,
    )
    assert {"CURTO_CIRCUITO_ICU_INSUFICIENTE", "SELETIVIDADE_CA_VIOLADA", "COORDENACAO_CA_VIOLADA"} <= _codes(h_icc)


def test_ess_table5_available_power_and_phase_mismatch():
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    h_bi_ok, _, _ = evaluate_electrical_validations(
        _base_project(connection_type="Bifásico", inverter_power_kw=17.70),
        _base_eng(inverter_power_kw=17.70, ac_circuit={"available_power_kw": 17.70, "power_within_limit": True}),
        cfg,
    )
    assert "LIMITE_TABELA5_ESS" not in _codes(h_bi_ok)
    assert "POTENCIA_DISPONIVEL_EXCEDIDA" not in _codes(h_bi_ok)

    h_bi_bad, _, _ = evaluate_electrical_validations(
        _base_project(connection_type="Bifásico", inverter_power_kw=17.71),
        _base_eng(inverter_power_kw=17.71, ac_circuit={"available_power_kw": 17.70, "power_within_limit": False}),
        cfg,
    )
    assert {"LIMITE_TABELA5_ESS", "POTENCIA_DISPONIVEL_EXCEDIDA"} <= _codes(h_bi_bad)

    h_phase, _, _ = evaluate_electrical_validations(
        _base_project(connection_type="Trifásico"),
        _base_eng(equipment={"inverter_phase": "Monofásico/Bifásico 220V"}),
        cfg,
    )
    assert "FASE_INVERSOR_INCOMPATIVEL" in _codes(h_phase)


@pytest.mark.parametrize("status", ["", "inativo", "suspenso"])
def test_module_registry_never_blocks_connection(status):
    hard, ready, _ = evaluate_electrical_validations(
        _base_project(),
        _base_eng(equipment={"module_has_inmetro": False, "module_inmetro_status": status}),
        {"grid_voltage": "127/220", "entrance_breaker_a": 50},
    )
    assert not any("INMETRO" in f.code for f in hard + ready)


@pytest.mark.parametrize("bad_status", ["inativo", "suspenso", "cancelado", "vencido"])
def test_equipment_documentary_proof_and_inmetro_status(bad_status):
    p = _base_project()
    cfg = {"grid_voltage": "127/220", "entrance_breaker_a": 50}
    _, p_docs, _ = evaluate_electrical_validations(
        p,
        _base_eng(equipment={"module_has_datasheet": False, "inverter_has_inmetro": False}),
        cfg,
    )
    assert {"EQUIPAMENTO_SEM_DATASHEET", "EQUIPAMENTO_SEM_INMETRO"} <= _codes(p_docs)

    h_inm, _, _ = evaluate_electrical_validations(
        p,
        _base_eng(equipment={"inverter_inmetro_status": bad_status, "module_doc_model": "OUTRO MODELO 555W"}),
        cfg,
    )
    assert {"INMETRO_NAO_ATIVO", "EQUIPAMENTO_MODELO_DIVERGENTE"} <= _codes(h_inm)


def test_api_blocks_hard_violations_but_module_registry_only_warns_in_study(tmp_path):
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from legal_fixtures import accepted_documents
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.core import database
    from app.core.config import settings
    from app.main import app
    from app.services.equipment_library import ensure_default_equipment_library

    engine = create_engine(f"sqlite:///{tmp_path}/val7.db", connect_args={"check_same_thread": False})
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
                "acceptances": accepted_documents(),
                "nome_empresa": "Solar Val7 Ltda",
                "nome_usuario": "Eng. Val7",
                "email": f"val7-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert _reg.status_code == 201
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, _reg.json()["user"]["integrador_id"])
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Val7 Ltda",
                "cnpj": "12.345.678/0001-95",
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Val7",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        ).status_code == 200

        # Um registro de módulo inativo continua visível sem impedir o estudo.
        from _manual_module import sheet, specs
        files = sheet()
        bad_mod = c.post(
            "/api/v1/equipment-library",
            data={
                "category": "module",
                "brand": "Solar Demo",
                "model_name": "MAN-LX-550",
                "power_label": "550 Wp",
                "inmetro_registry": "INAT-001",
                "specs_json": specs(550, inmetro_status="inativo"),
            }, files=files,
        )
        assert bad_mod.status_code == 201
        proj = c.post(
            "/api/v1/projects",
            headers={"X-Declaracao": "dados-cliente-v1"},
            json={
                "client_name": "Cliente Val7",
                "module_doc_id": bad_mod.json()["id"],
                "client_document": "390.533.447-05",
                "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
                "utility_company": "Energisa Sul-Sudeste",
                "connection_type": "Bifásico",
                "tariff_brl_kwh": 0.94,
                "uc_number": "11223344",
                "consumer_class": "B1 — Residencial",
                "subgroup": "B1",
                "grid_voltage": "127/220",
                "consumption_history": [{"month": "JAN/26", "kwh": 450}],
                "module_count_override": 8,
            },
        ).json()
        pid = proj["id"]
        assert c.put(
            f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(c, f"/api/v1/projects/{pid}/homologation/config"),
            json={
                "uc_number": "11223344",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 50,
                "generation_installed": False,
                "entrance_environment": "urbano_sem_pda",
            },
        ).status_code == 200

        # Falta de prova documental / aterramento / Icc bloqueia 'pronto' (422), mas libera 'estudo' (200)
        assert c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=pronto",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
        ).status_code == 422
        assert c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
        ).status_code == 200

        # Violação objetiva de queda de tensão CA (> 2,00%) bloqueia ambos (422)
        c.put(
            f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(c, f"/api/v1/projects/{pid}/homologation/config"),
            json={
                "uc_number": "11223344",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 50,
                "generation_installed": False,
                "entrance_environment": "urbano_sem_pda",
                "ac_cable_distance_m": 250.0,
            },
        )
        assert c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
        ).status_code == 422

        c.put(
            f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(c, f"/api/v1/projects/{pid}/homologation/config"),
            json={
                "uc_number": "11223344",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 50,
                "generation_installed": False,
                "entrance_environment": "urbano_sem_pda",
                "ac_cable_distance_m": 15.0,
                "module_doc_id": bad_mod.json()["id"],
            },
        )
        study = c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
        )
        assert study.status_code == 200, study.text[:500]
        from io import BytesIO
        from zipfile import ZipFile
        from pypdf import PdfReader

        with ZipFile(BytesIO(study.content)) as package:
            memorial = PdfReader(BytesIO(package.read("02_Memorial_Descritivo_Tecnico.pdf")))
            assert "cadastrado pelo integrador" in " ".join(" ".join(
                page.extract_text() for page in memorial.pages).lower().split())
            pdf = PdfReader(BytesIO(package.read("05_Datasheets_e_Inmetro.pdf")))
            assert "Ficha sintetica MAN-LX-550" in " ".join(page.extract_text() for page in pdf.pages)
            assert package.read("Anexos/modulo_integrador/datasheet.pdf") == files["datasheet_file"][1]
        final = c.get(f"/api/v1/projects/{pid}/guided-flow").json()["revisao_final"]
        assert "inativo" in final["avisos_equipamentos"][0]
        c.close()
    engine.dispose()
