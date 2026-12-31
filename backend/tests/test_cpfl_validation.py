"""Testes completos de validação CPFL BT (GED 15303 v13.0 / GED 13 v46.0 tab. conf. v44.0 / Anexo H / zero vazamento)."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.services.equipment_library import ensure_default_equipment_library
from app.services.utility_modules import cpfl as cpfl_mod
from app.services.utility_modules.cpfl_gd import ASSETS_DIR, FILES, HASHES, MANIFEST_PATH
from app.services.utility_modules.cpfl_gd.categories import (
    CATEGORIES,
    check_anexo_h,
    resolve_inverter_connection_kind,
    validate_category_compatibility,
)
from app.services.utility_modules.cpfl_gd.forms import fill_anexo_e, fill_anexo_f, fill_anexo_g1, fill_anexo_g2
from app.services.utility_modules.cpfl_gd.validation import out_of_scope_reasons, validate_beneficiaries
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


def test_official_templates_sha256_integrity_and_manifest():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    by_papel = {item["papel"]: item for item in manifest["arquivos"]}
    for papel, filename in FILES.items():
        path = ASSETS_DIR / filename
        assert path.is_file(), f"Arquivo ausente: {path}"
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        assert actual == HASHES[papel]
        assert by_papel[papel]["sha256"] == actual
    assert "v1.9" in by_papel["anexo_g2"]["vigencia_nota"] or "Versão 1.9" in by_papel["anexo_g2"]["vigencia_nota"]
    assert manifest["ausencias_declaradas"]


def test_all_18_ged13_categories_and_direct_vs_indirect_boundary():
    expected_codes = {
        "A1", "A2", "A3", "A4",
        "B1", "B2", "B3",
        "C1", "C2", "C3", "C4", "C5", "C6",
        "C7", "C8", "C9", "C10", "C11",
    }
    assert set(CATEGORIES.keys()) == expected_codes

    # Direta permitida em C3 (127/220 V, 100 A) e C10 (220/380 V, 100 A)
    assert validate_category_compatibility("C3", "Trifásico", "127/220", 100) == []
    assert validate_category_compatibility("C10", "Trifásico", "220/380", 100) == []

    # Indireta bloqueada em C4–C6 (127/220 V) e C11 (220/380 V)
    for cat_code, grid, brk in (("C4", "127/220", 125), ("C5", "127/220", 150), ("C6", "127/220", 200), ("C11", "220/380", 125)):
        errs = validate_category_compatibility(cat_code, "Trifásico", grid, brk)
        assert any("indireta" in e.lower() and "GED 13" in e for e in errs), (cat_code, errs)


@pytest.mark.parametrize(
    "cat,kind,limit_kw",
    [
        ("A1", "FN", 4.0), ("A2", "FN", 8.0), ("A3", "FN", 7.0), ("A4", "FN", 13.0),
        ("B1", "FN", 8.0), ("B1", "FF", 13.0), ("B2", "FN", 10.0), ("B2", "FF", 17.0),
        ("B3", "FN", 13.0), ("B3", "FF", 23.0),
        ("C1", "FN", 6.0), ("C1", "FF", 11.0), ("C1", "FFFN", 18.0),
        ("C2", "FN", 9.0), ("C2", "FF", 17.0), ("C2", "FFFN", 28.0),
        ("C3", "FN", 12.0), ("C3", "FF", 22.0), ("C3", "FFFN", 38.0),
        ("C4", "FN", 15.0), ("C4", "FF", 27.0), ("C4", "FFFN", 47.0),
        ("C5", "FN", 19.0), ("C5", "FF", 33.0), ("C5", "FFFN", 57.0),
        ("C6", "FN", 25.0), ("C6", "FF", 44.0), ("C6", "FFFN", 75.0),
        ("C7", "FN", 8.0), ("C7", "FF", 15.0), ("C7", "FFFN", 26.0),
        ("C8", "FN", 13.0), ("C8", "FF", 23.0), ("C8", "FFFN", 41.0),
        ("C9", "FN", 17.0), ("C9", "FF", 30.0), ("C9", "FFFN", 52.0),
        ("C10", "FN", 22.0), ("C10", "FF", 38.0), ("C10", "FFFN", 66.0),
        ("C11", "FN", 27.0), ("C11", "FF", 47.0), ("C11", "FFFN", 75.0),
    ],
)
def test_anexo_h_exact_boundaries(cat: str, kind: str, limit_kw: float):
    assert check_anexo_h(cat, kind, limit_kw)["ok"] is True
    over = check_anexo_h(cat, kind, limit_kw + 0.01)
    assert over["ok"] is False
    assert "Anexo H" in over["error"]


def test_anexo_h_disallowed_connection_types_and_mono_in_tri_resolution():
    assert check_anexo_h("A2", "FF", 2.0)["ok"] is False
    assert check_anexo_h("A2", "FFFN", 2.0)["ok"] is False
    assert check_anexo_h("B2", "FFFN", 5.0)["ok"] is False
    assert resolve_inverter_connection_kind("Trifásico", "L1") == "FN"
    assert resolve_inverter_connection_kind("Trifásico", "L1-L2") == "FF"
    assert resolve_inverter_connection_kind("Trifásico", "L1-L2-L3") == "FFFN"


@pytest.mark.parametrize(
    "cfg,extra,sizing,expected_key",
    [
        ({"subgroup": "A4"}, {}, {}, "MT_MINIGERACAO"),
        ({"zero_grid": True}, {}, {}, "ZERO_GRID_SCRPI"),
        ({}, {"cpfl_enquadramento": "lpi"}, {}, "LPI"),
        ({"emuc": True}, {}, {}, "EMUC"),
        ({}, {"cpfl_enquadramento": "expansao_aumento"}, {}, "EXPANSAO_AUMENTO"),
        ({"grid_voltage": "127/220", "entrance_breaker_a": 125}, {}, {}, "MEDICAO_INDIRETA"),
        ({}, {"cpfl_enquadramento": "ligacao_nova_reforma"}, {}, "LIGACAO_NOVA_REFORMA"),
        ({}, {}, {"inverter_quantity": 2}, "MULTIPLOS_INVERSORES"),
        ({}, {}, {"inverter_type": "micro"}, "MICROINVERSOR"),
        ({"bess": True}, {}, {}, "BESS_SAE"),
    ],
)
def test_all_10_out_of_scope_cases_blocked_with_norm(cfg, extra, sizing, expected_key):
    proj = SimpleNamespace(
        inverter_power_kw=5.0,
        system_power_kwp=5.5,
        connection_type="Bifásico",
        sizing_details=sizing,
        homologation_config=cfg,
    )
    reasons = out_of_scope_reasons(proj, "CPFL-P", cfg, extra)
    assert any(k == expected_key and norm for k, norm, _ in reasons), reasons


def test_beneficiaries_g1_and_g2_validation_rules():
    proj = SimpleNamespace(client_document="390.533.447-05")
    # Soma ≠ 100%
    errs = validate_beneficiaries(proj, {"remote_self_consumption": True, "credit_allocations": [{"uc_number": "1", "percentage": 60.0}]}, {"cpfl_beneficiarias_mesma_concessao": True})
    assert any("100,00%" in e for e in errs)
    # > 2 casas decimais no G.1
    errs_dec = validate_beneficiaries(proj, {"remote_self_consumption": True, "credit_allocations": [{"uc_number": "1", "percentage": 33.333}, {"uc_number": "2", "percentage": 66.667}]}, {"cpfl_beneficiarias_mesma_concessao": True})
    assert any("2 casas decimais" in e for e in errs_dec)
    # Mesmo CPF divergente em autoconsumo remoto
    errs_owner = validate_beneficiaries(proj, {"remote_self_consumption": True, "credit_allocations": [{"uc_number": "1", "percentage": 100.0, "document": "111.222.333-44"}]}, {"cpfl_beneficiarias_mesma_concessao": True})
    assert any("titularidade" in e for e in errs_owner)
    # Caso válido G.1
    ok = validate_beneficiaries(proj, {"remote_self_consumption": True, "credit_allocations": [{"uc_number": "1", "percentage": 100.0, "document": "390.533.447-05"}]}, {"cpfl_beneficiarias_mesma_concessao": True})
    assert ok == []


def test_forms_fill_anexo_e_f_g1_g2_preserve_structure():
    proj = SimpleNamespace(
        code="AS-TEST",
        client_name="Titular CPFL",
        client_document="390.533.447-05",
        client_phone="(19) 99999-0000",
        client_email="t@example.org",
        installation_address="Rua Teste, 100 - Campinas - SP 13010-000",
        utility_company="CPFL Paulista",
        connection_type="Bifásico",
        system_power_kwp=6.66,
        inverter_power_kw=5.0,
        module_count=12,
        module_power_wp=555,
        inverter_model="Growatt MIN 5000TL-X",
        homologation_config={
            "uc_number": "400123456",
            "consumer_class": "Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "entrance_breaker_a": 63,
            "remote_self_consumption": False,
            "credit_allocations": [{"uc_number": "400999111", "percentage": 100.0}],
            "guided_flow": {
                "applicant_is_holder": True,
                "module_fields": {"cpfl/ged-15303-v13": {"cpfl_categoria_ged13": "B1", "cpfl_tipo_atendimento": "Aéreo", "cpfl_dispensa_inversao_fluxo": True}},
            },
        },
        sizing_details={"nominal_voltage_v": 220, "inverter_quantity": 1, "module_model": "Canadian 555W", "estimated_roof_area_m2": 30.0},
        art_config={},
    )
    e_bytes = fill_anexo_e(proj, proj.homologation_config, None)
    with zipfile.ZipFile(io.BytesIO(e_bytes)) as z:
        xml_text = z.read("word/document.xml").decode("utf-8")
        assert "400123456" in xml_text
        assert "5,00" in xml_text  # min(6.66, 5.0)
        assert "Growatt" in xml_text

    f_bytes = fill_anexo_f(proj, proj.homologation_config, None, coords_bundle={"decimal": {"latitude": -22.9, "longitude": -47.0}})
    wb_f = openpyxl.load_workbook(io.BytesIO(f_bytes), data_only=False)
    assert wb_f["Suspensa"].sheet_state == "hidden"
    assert len(wb_f["Anexo F - GED 15303"].merged_cells.ranges) >= 160

    g1_bytes = fill_anexo_g1(proj, proj.homologation_config)
    wb_g1 = openpyxl.load_workbook(io.BytesIO(g1_bytes), data_only=False)
    assert wb_g1.active["D51"].value == "=SUM(B7:B50,D7:D50)"
    assert wb_g1.active["B7"].value == 100.0

    g2_bytes = fill_anexo_g2(proj, proj.homologation_config)
    with zipfile.ZipFile(io.BytesIO(g2_bytes)) as z:
        assert "400123456" in z.read("word/document.xml").decode("utf-8")


@pytest.fixture
def api_client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/cpfl_val.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "Integradora Sintética",
                "nome_usuario": "Eng. Teste",
                "email": f"cpfl-val-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert reg.status_code == 201
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, reg.json()['user']['integrador_id'])
        yield c
        c.close()
    engine.dispose()


def test_rge_is_study_only_and_cpfl_never_marks_apto_or_leaks_other_utilities(api_client: TestClient):
    rge_manifest = cpfl_mod.manifest_for_code("RGE")
    assert rge_manifest.identidade.status_modulo == "estacionado"
    assert "RGE Sul" in rge_manifest.identidade.grupo

    p_cpfl = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente SP",
            "client_document": "390.533.447-05",
            "installation_address": "Campinas - SP",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    pid = p_cpfl["id"]
    api_client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "400981234", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    flow = api_client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["revisao_final"]["apto_para_protocolo"] is False
    pronto = api_client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert pronto.status_code == 422

    # Zero vazamento Energisa/Neoenergia na resposta CPFL
    dump = json.dumps(flow, ensure_ascii=False)
    for forbidden in ("NDU 013", "NDU-001", "DIS-NOR-031", "DIS-NOR-030", "ac_spd_side", "neo_formulario"):
        assert forbidden not in dump, forbidden

    # Zero vazamento CPFL na resposta Energisa ou Neoenergia
    p_neo = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Neo",
            "client_document": "390.533.447-05",
            "installation_address": "Campinas - SP",
            "utility_company": "Neoenergia Elektro",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    neo_flow = api_client.get(f"/api/v1/projects/{p_neo['id']}/guided-flow").json()
    assert neo_flow["cpfl_portal"] is None
    assert "cpfl_certidao_rt" not in neo_flow["uploads"]
    assert "GED 15303" not in json.dumps(neo_flow["manifesto"], ensure_ascii=False)


def test_cpfl_requires_inverter_certificate_at_both_powers_and_contract_only_for_pj(api_client: TestClient):
    p_pj = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Empresa Solar LTDA",
            "client_document": "12.345.678/0001-95",
            "installation_address": "Campinas - SP",
            "utility_company": "CPFL Piratininga",
            "connection_type": "Trifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 2200}],
            "module_count_override": 26,
        },
    ).json()
    assert p_pj["inverter_power_kw"] > 10.0, p_pj
    pid = p_pj["id"]
    api_client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "400777888", "grid_voltage": "127/220", "inverter_phases": "L1-L2-L3", "entrance_breaker_a": 100},
    )
    api_client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"cpfl_categoria_ged13": "C3"}},
    )
    flow = api_client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    codigos = {p["codigo"] for p in flow["revisao_final"]["pendencias"]}
    assert "CPFL_AFCI_INMETRO" in codigos
    assert "CPFL_CERTIFICADO_INVERSOR" in codigos
    assert flow["uploads"]["cpfl_certificado_inversor"]["aplicavel"]
    assert flow["uploads"]["cpfl_contrato_social_pj"]["aplicavel"]
    assert "CPFL_CERTIDAO_RT" in codigos
    assert "CPFL_CONTRATO_SOCIAL_PJ" in codigos
    assert "CPFL_ID_TITULAR" in codigos
    assert "CPFL_PROVA_EXTERNA_PENDENTE" in codigos

    # A potência não dispensa o certificado. A PF é dispensada do contrato social.
    p_pf = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente PF",
            "client_document": "390.533.447-05",
            "installation_address": "Campinas - SP",
            "utility_company": "CPFL Piratininga",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    assert p_pf["inverter_power_kw"] <= 10.0, p_pf
    api_client.put(
        f"/api/v1/projects/{p_pf['id']}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{p_pf['id']}/homologation/config"),
        json={"uc_number": "400123999", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    pf_flow = api_client.get(f"/api/v1/projects/{p_pf['id']}/guided-flow").json()
    pf_codigos = {p["codigo"] for p in pf_flow["revisao_final"]["pendencias"]}
    assert "CPFL_CERTIFICADO_INVERSOR" in pf_codigos
    assert "CPFL_CONTRATO_SOCIAL_PJ" not in pf_codigos


def test_cpfl_crosscheck_passes_aligned_and_blocks_tampered_or_corrupt(monkeypatch):
    import ezdxf
    from app.schemas.cad import UnifilarRequest
    from app.services import homologation_service as hom_service
    from app.services.art_service import build_art_draft
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.dossier_crosscheck import run_dossier_crosscheck
    from app.services.engineering_engine import compute_engineering_result
    from app.services.financial_engine import build_commercial_proposal_analysis
    from app.services.homologation_service import evaluate_homologation_dossier
    from app.services.utility_modules.coordinates import format_sirgas_bundle
    from app.services.utility_modules.cpfl_gd import forms as cpfl_forms

    monkeypatch.setattr(hom_service, "match_project_equipment_docs", lambda **kwargs: (None, None))
    proj = reference_project("CPFL Paulista", "Bifásico", 8, 555, 500)
    cfg = dict(proj.homologation_config or {})
    cfg.update({
        "uc_number": "400123456",
        "grid_voltage": "127/220",
        "inverter_phases": "L1-L2",
        "entrance_breaker_a": 63,
        "remote_self_consumption": True,
        "credit_allocations": [{"uc_number": "400999111", "holder_name": "Titular CPFL", "percentage": 100.0, "document": "390.533.447-05"}],
        "guided_flow": {"module_fields": {"cpfl/ged-15303-v13": {"cpfl_categoria_ged13": "B1", "cpfl_beneficiarias_mesma_concessao": True}}},
    })
    proj.homologation_config = cfg
    proj.client_document = "390.533.447-05"
    dossier = evaluate_homologation_dossier(None, proj, None)
    eng = compute_engineering_result(proj)
    art_draft = build_art_draft(proj, None, eng=eng)
    proposal = build_commercial_proposal_analysis(proj)
    coords = format_sirgas_bundle(dossier.latitude, dossier.longitude, confirmada=bool(dossier.latitude and dossier.longitude))
    dxf_bytes, _ = generate_unifilar_bundle(proj, None, UnifilarRequest(mode="complete", sheet_format="A3"))
    gen_files = cpfl_forms.generate_package_files(proj, cfg, None, dossier.sigla_distribuidora, dossier, eng, coords)

    aligned = run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=gen_files)
    assert aligned.passed is True, aligned.divergences
    assert "uc_number" in aligned.checked_fields
    assert "beneficiaries" in aligned.checked_fields

    # Tamper UC in Anexo F
    f_wb = openpyxl.load_workbook(io.BytesIO(gen_files[FILES["anexo_f"]]), data_only=False)
    f_wb["Anexo F - GED 15303"]["B6"].value = "999999999"
    buf = io.BytesIO()
    f_wb.save(buf)
    tampered_f = dict(gen_files, **{FILES["anexo_f"]: buf.getvalue()})
    assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=tampered_f).passed is False

    # Tamper power in Anexo E
    e_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(gen_files[FILES["anexo_e"]]), "r") as zin, zipfile.ZipFile(e_buf, "w") as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename == "word/document.xml":
                assert b"4,00" in raw
                raw = raw.replace(b"4,00", b"9,99")
            zout.writestr(item, raw)
    tampered_e = dict(gen_files, **{FILES["anexo_e"]: e_buf.getvalue()})
    assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=tampered_e).passed is False

    # Tamper power in DXF
    assert b"4,00" in dxf_bytes
    tampered_dxf = dxf_bytes.replace(b"4,00", b"9,99")
    assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=tampered_dxf, generated_files=gen_files).passed is False

    # Tamper D51 formula in Anexo G.1
    g_wb = openpyxl.load_workbook(io.BytesIO(gen_files[FILES["anexo_g1"]]), data_only=False)
    g_wb.active["D51"].value = "=100"
    g_buf = io.BytesIO()
    g_wb.save(g_buf)
    tampered_g_formula = dict(gen_files, **{FILES["anexo_g1"]: g_buf.getvalue()})
    assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=tampered_g_formula).passed is False

    # Tamper sum in Anexo G.1
    g_wb2 = openpyxl.load_workbook(io.BytesIO(gen_files[FILES["anexo_g1"]]), data_only=False)
    g_wb2.active["B7"].value = 50.0
    g_buf2 = io.BytesIO()
    g_wb2.save(g_buf2)
    tampered_g_sum = dict(gen_files, **{FILES["anexo_g1"]: g_buf2.getvalue()})
    rep_sum = run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=tampered_g_sum)
    assert rep_sum.passed is False
    assert any("Anexo G.1 CPFL" in d.source_b for d in rep_sum.divergences)

    # Corrupt file bytes never pass silently
    for key in ("anexo_e", "anexo_f", "anexo_g1"):
        corrupt = dict(gen_files, **{FILES[key]: b"not-a-zip"})
        assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=corrupt).passed is False

    # Corrupt Anexo G.2 also fails
    corrupt_g2 = dict(gen_files, **{FILES["anexo_g2"]: b"not-a-docx"})
    assert run_dossier_crosscheck(proj, dossier, eng, art_draft, proposal, dxf_bytes=dxf_bytes, generated_files=corrupt_g2).passed is False


def test_anexo_e_453_checkbox_opt_in_and_opt_out():
    import xml.etree.ElementTree as ET

    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"

    def read_checkboxes(docx_bytes: bytes) -> dict[str, str]:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        states: dict[str, str] = {}
        for sdt in root.iter(f"{W}sdt"):
            id_el = sdt.find(f".//{W}sdtPr/{W}id")
            chk = sdt.find(f".//{W}sdtPr/{W14}checkbox/{W14}checked")
            if id_el is not None and chk is not None:
                states[id_el.get(f"{W}val")] = chk.get(f"{W14}val")
        return states

    def make_proj(*, kwp: float, inv_kw: float, remote: bool, opt_in: bool):
        return SimpleNamespace(
            code="AS-453",
            client_name="Titular 453",
            client_document="390.533.447-05",
            client_phone="(19) 99999-0000",
            client_email="t@example.org",
            installation_address="Rua Teste, 10 - Campinas - SP 13010-000",
            utility_company="CPFL Paulista",
            connection_type="Bifásico",
            system_power_kwp=kwp,
            inverter_power_kw=inv_kw,
            module_count=12,
            module_power_wp=555,
            inverter_model="Growatt MIN 5000TL-X",
            homologation_config={
                "uc_number": "400123456",
                "grid_voltage": "127/220",
                "entrance_breaker_a": 63,
                "remote_self_consumption": remote,
                "credit_allocations": [{"uc_number": "400999111", "percentage": 100.0}] if remote else [],
                "guided_flow": {
                    "applicant_is_holder": True,
                    "module_fields": {"cpfl/ged-15303-v13": {"cpfl_dispensa_inversao_fluxo": opt_in}},
                },
            },
            sizing_details={"nominal_voltage_v": 220, "inverter_quantity": 1},
            art_config={},
        )

    # Local <= 7.5 kW with opt-in -> checked
    on_proj = make_proj(kwp=6.66, inv_kw=5.0, remote=False, opt_in=True)
    on_states = read_checkboxes(fill_anexo_e(on_proj, on_proj.homologation_config, None))
    assert on_states["-74288066"] == "1"
    assert on_states["753407676"] == "1"

    # > 7.5 kW -> forced off
    big_proj = make_proj(kwp=10.0, inv_kw=8.0, remote=False, opt_in=True)
    big_states = read_checkboxes(fill_anexo_e(big_proj, big_proj.homologation_config, None))
    assert big_states["-74288066"] == "0"
    assert big_states["753407676"] == "0"

    # Remote -> forced off
    rem_proj = make_proj(kwp=6.66, inv_kw=5.0, remote=True, opt_in=True)
    rem_states = read_checkboxes(fill_anexo_e(rem_proj, rem_proj.homologation_config, None))
    assert rem_states["-74288066"] == "0"
    assert rem_states["753407676"] == "0"


def test_cpfl_individual_document_downloads(api_client: TestClient):
    p = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Download",
            "client_document": "390.533.447-05",
            "installation_address": "Campinas - SP",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    pid = p["id"]
    api_client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "400555111", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )

    r_e = api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_e", headers=EXPORT_HEADERS)
    assert r_e.status_code == 200 and ".docx" in r_e.headers.get("content-disposition", "")
    r_f = api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_f", headers=EXPORT_HEADERS)
    assert r_f.status_code == 200 and ".xlsx" in r_f.headers.get("content-disposition", "")
    r_p = api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_portal_mirror", headers=EXPORT_HEADERS)
    assert r_p.status_code == 200 and r_p.content.startswith(b"%PDF")

    # Sem beneficiárias: G.1 e G.2 retornam 422
    assert api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g1", headers=EXPORT_HEADERS).status_code == 422
    assert api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g2", headers=EXPORT_HEADERS).status_code == 422

    # Com beneficiárias (conexão inicial): G.1 = 200, G.2 = 422
    cfg_res = api_client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400555111",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
            "remote_self_consumption": True,
            "credit_allocations": [{"uc_number": "400999222", "holder_name": "Cliente Download", "percentage": 100.0, "document": "390.533.447-05"}],
        },
    )
    assert cfg_res.status_code == 200, cfg_res.text
    r_g1 = api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g1", headers=EXPORT_HEADERS)
    assert r_g1.status_code == 200 and ".xlsx" in r_g1.headers.get("content-disposition", "")
    assert api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g2", headers=EXPORT_HEADERS).status_code == 422

    # Alteração posterior (credit_change_requested=True): G.2 = 200, G.1 = 422
    api_client.put(f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/guided-flow/state"), json={"credit_change_requested": True})
    r_g2 = api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g2", headers=EXPORT_HEADERS)
    assert r_g2.status_code == 200 and ".docx" in r_g2.headers.get("content-disposition", "")
    assert api_client.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_g1", headers=EXPORT_HEADERS).status_code == 422


def test_cpfl_mono_127_220_and_tri_220_380_render_without_universal_fallback():
    import ezdxf
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle

    # Monofásico 127/220 V (A2 — DJ 63 A pela GED 13)
    p_mono = reference_project("CPFL Paulista", "Monofásico", 6, 555, 320)
    p_mono.sizing_details = dict(p_mono.sizing_details or {}, nominal_voltage_v=127)
    p_mono.homologation_config = dict(
        p_mono.homologation_config or {},
        grid_voltage="127/220",
        inverter_phases="L1",
        entrance_breaker_a=63,
        reference_category="A2",
    )
    dxf_mono, meta_mono = generate_unifilar_bundle(p_mono, None, UnifilarRequest(mode="complete", sheet_format="A3"))
    assert meta_mono.usa_base_universal is False
    txt_mono = "\n".join(e.dxf.text for e in ezdxf.read(io.StringIO(dxf_mono.decode("utf-8"))).modelspace().query("TEXT"))
    assert "127/220 V" in txt_mono and "Cat. A2 (GED 13)" in txt_mono and "1F + N" in txt_mono

    # Trifásico 220/380 V (C10)
    p_tri = reference_project("CPFL Paulista", "Trifásico", 20, 585, 1300)
    p_tri.sizing_details = dict(p_tri.sizing_details or {}, nominal_voltage_v=220)
    p_tri.homologation_config = dict(
        p_tri.homologation_config or {},
        grid_voltage="220/380",
        inverter_phases="L1-L2-L3",
        entrance_breaker_a=100,
        reference_category="C10",
    )
    dxf_tri, meta_tri = generate_unifilar_bundle(p_tri, None, UnifilarRequest(mode="complete", sheet_format="A3"))
    assert meta_tri.usa_base_universal is False
    txt_tri = "\n".join(e.dxf.text for e in ezdxf.read(io.StringIO(dxf_tri.decode("utf-8"))).modelspace().query("TEXT"))
    assert "220/380 V" in txt_tri and "Cat. C10 (GED 13)" in txt_tri and "3F + N" in txt_tri


def test_cpfl_switch_to_neoenergia_isolates_portal_and_uploads(api_client: TestClient):
    p = api_client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Troca",
            "client_document": "390.533.447-05",
            "installation_address": "Campinas - SP",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    pid = p["id"]
    api_client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "400888999", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    )
    assert api_client.get(f"/api/v1/projects/{pid}/guided-flow").json()["cpfl_portal"] is not None

    # Troca para Neoenergia Elektro
    up = api_client.patch(f"/api/v1/projects/{pid}", headers=url_version_headers(api_client, f"/api/v1/projects/{pid}"), json={"utility_company": "Neoenergia Elektro"})
    assert up.status_code == 200, up.text
    after = api_client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert after["cpfl_portal"] is None
    assert "cpfl_certidao_rt" not in after["uploads"]
    assert "cpfl_contrato_social_pj" not in after["uploads"]
    assert "cpfl_certificado_inversor" not in after["uploads"]
    assert "GED 15303" not in json.dumps(after["manifesto"], ensure_ascii=False)


def test_uses_official_bt_templates_and_sirgas_coords_in_anexo_f_and_mirror():
    from pypdf import PdfReader
    from app.services.cad_reference import reference_project
    from app.services.engineering_engine import compute_engineering_result
    from app.services.utility_modules.cpfl_gd.forms import uses_official_bt_templates, render_portal_mirror_pdf
    from app.services.utility_modules.cpfl_gd.portal import build_cpfl_portal_sheet
    from app.services.utility_modules.coordinates import format_sirgas_bundle

    in_scope = reference_project("CPFL Paulista", "Bifásico", 8, 555, 500)
    in_scope.homologation_config = {
        **(in_scope.homologation_config or {}),
        "uc_number": "400123456",
        "grid_voltage": "127/220",
        "entrance_breaker_a": 63,
    }
    assert uses_official_bt_templates(in_scope, in_scope.homologation_config, "CPFL-P") is True
    assert uses_official_bt_templates(in_scope, in_scope.homologation_config, "RGE") is False

    bom_batt = SimpleNamespace(
        inverter_power_kw=in_scope.inverter_power_kw,
        system_power_kwp=in_scope.system_power_kwp,
        connection_type=in_scope.connection_type,
        homologation_config=in_scope.homologation_config,
        sizing_details={**(in_scope.sizing_details or {}), "bom": {"values": {"battery": "Sim"}}},
    )
    assert uses_official_bt_templates(bom_batt, bom_batt.homologation_config, "CPFL-P") is False

    bom_ind = SimpleNamespace(
        inverter_power_kw=in_scope.inverter_power_kw,
        system_power_kwp=in_scope.system_power_kwp,
        connection_type=in_scope.connection_type,
        homologation_config=in_scope.homologation_config,
        sizing_details={**(in_scope.sizing_details or {}), "bom": {"values": {"entrance": "Medição indireta TC/TP"}}},
    )
    assert uses_official_bt_templates(bom_ind, bom_ind.homologation_config, "CPFL-P") is False

    coords = format_sirgas_bundle("-22.90788600", "-47.05731600", confirmada=True)
    f_bytes = fill_anexo_f(in_scope, in_scope.homologation_config, None, coords_bundle=coords)
    ws = openpyxl.load_workbook(io.BytesIO(f_bytes), data_only=False)["Anexo F - GED 15303"]
    assert float(ws["B10"].value) == pytest.approx(-22.907886, abs=1e-6)
    assert float(ws["B11"].value) == pytest.approx(-47.057316, abs=1e-6)

    eng = compute_engineering_result(in_scope)
    dossier_stub = SimpleNamespace(
        uc_number="400123456",
        sigla_distribuidora="CPFL-P",
        grid_voltage="127/220",
        inverter_phases="L1-L2",
        consumer_class="Residencial",
        subgroup="B1",
        credit_allocations=[],
        latitude="-22.90788600",
        longitude="-47.05731600",
        bt_entry=None,
    )
    sheet = build_cpfl_portal_sheet(in_scope, None, dossier_stub, eng, coords, {})
    pdf_bytes = render_portal_mirror_pdf(sheet, in_scope)
    pdf_text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
    assert "-22.907886" in pdf_text and "-47.057316" in pdf_text


def test_cpfl_upload_rules_use_ged_even_with_legacy_checkbox(api_client):
    from test_procuracao_applicability import _create_cpfl_project, _minimal_pdf_bytes

    pid = _create_cpfl_project(api_client)
    root = f"/api/v1/projects/{pid}"
    state = root + "/guided-flow/state"
    res = api_client.put(state, headers=url_version_headers(api_client, state),
                         json={"module_fields": {"cpfl_certificados_nbr_10kw": True}})
    assert res.status_code == 200
    flow = api_client.get(root + "/guided-flow").json()
    cert = "cpfl_certificado_inversor"
    rows = {row["doc_kind"]: row for row in flow["cpfl_portal"]["checklist_anexos"]}
    assert flow["uploads"][cert]["aplicavel"] is True
    assert rows[cert]["aplicavel"] is True and rows[cert]["status"] == "pendente"
    finding = next(p for p in flow["revisao_final"]["pendencias"] if p["campo_destino"] == cert)
    assert "6.8.6" in finding["norma_ref"]
    assert not flow["uploads"]["cpfl_contrato_social_pj"]["aplicavel"]
    assert rows["cpfl_contrato_social_pj"]["status"] == "nao_aplicavel"
    assert all(c["id"] != "cpfl_certificados_nbr_10kw" for c in flow["manifesto"]["campos"])

    url = root + "/guided-flow/upload/" + cert
    res = api_client.post(url, headers=url_version_headers(api_client, url),
                          files={"file": ("inversor.pdf", _minimal_pdf_bytes(), "application/pdf")})
    assert res.status_code == 200
    after = api_client.get(root + "/guided-flow").json()
    rows = {row["doc_kind"]: row for row in after["cpfl_portal"]["checklist_anexos"]}
    assert after["uploads"][cert]["enviado"] and rows[cert]["status"] == "pronto"
    assert not any(p["campo_destino"] == cert for p in after["revisao_final"]["pendencias"])
    assert after["revisao_final"]["apto_para_protocolo"] is False


def test_cpfl_unknown_holder_does_not_exempt_social_documents(api_client):
    p = api_client.post("/api/v1/projects", headers=CREATE_HEADERS, json={
        "client_name": "Titular sem documento", "installation_address": "Campinas - SP",
        "utility_company": "CPFL Santa Cruz", "connection_type": "Bifásico",
        "tariff_brl_kwh": 0.9, "consumption_history": [{"month": "JAN/26", "kwh": 450}],
        "module_count_override": 8,
    })
    assert p.status_code == 201
    flow = api_client.get(f"/api/v1/projects/{p.json()['id']}/guided-flow").json()
    doc = "cpfl_contrato_social_pj"
    row = next(row for row in flow["cpfl_portal"]["checklist_anexos"] if row["doc_kind"] == doc)
    assert flow["uploads"][doc]["aplicavel"] and row["status"] == "pendente"
    assert "CPF/CNPJ" in row["nota"]
    assert any(p["codigo"] == "CPFL_TITULARIDADE_PENDENTE" for p in flow["revisao_final"]["pendencias"])
