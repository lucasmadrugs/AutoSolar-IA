import io
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import ezdxf
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.project import Project
from app.schemas.cad import UnifilarRequest
from app.services import homologation_service as hom
from app.services.bt_entry import review_entry
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle
from app.services.concessionarias_rules import (
    CONCESSIONARIAS_CAD_RULES,
    resolve_utility_key,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.utility_modules import documents
from app.services.utility_modules import energisa as e
from app.services.utility_modules.coordinates import sirgas_utm, validate_utm
from _project_version import url_version_headers

ESS = "Energisa Sul-Sudeste"
ROOT = "/api/v1/projects"
CREATE = {"X-Declaracao": "dados-cliente-v1"}
EXPORT = {"X-Declaracao": "revisao-tecnica-v1"}
DATA = {
    "client_name": "Teste de conexão",
    "installation_address": "Presidente Prudente - SP",
    "utility_company": ESS,
    "consumption_history": [{"month": "JAN/26", "kwh": 530}],
    "module_count_override": 8,
}
CONFIG = {
    "uc_number": "12345",
    "grid_voltage": "127/220",
    "inverter_phases": "L1-L2",
    "entrance_breaker_a": 50,
    "generation_installed": False,
    "entrance_environment": "urbano_sem_pda",
}


@pytest.fixture(scope="module")
def account(tmp_path_factory):
    path = tmp_path_factory.mktemp("ess")
    engine = create_engine(f"sqlite:///{path}/db.sqlite", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(path / "storage"))
        patch.setitem(app.dependency_overrides, database.get_db, session)
        with Session(engine) as db:
            ensure_default_equipment_library(db)
        client = TestClient(app)
        result = client.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Teste",
                "nome_usuario": "Teste",
                "email": f"{uuid4()}@example.org",
                "password": "TesteSolar123",
            },
        )
        assert result.status_code == 201
        profile = client.put(
            "/api/v1/profile",
            json={
                "company_name": "Empresa de teste",
                "cnpj": "00.000.000/0001-00",
                "phone": "(19) 00000-0000",
                "address": "Endereço de teste",
                "engineer_name": "Teste local",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "TESTE LOCAL",
            },
        )
        assert profile.status_code == 200
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, result.json()['user']['integrador_id'])
        yield client, engine
        client.close()
    engine.dispose()


def create(account, **overrides):
    client, _engine = account
    response = client.post(ROOT, headers=CREATE, json={**DATA, **overrides})
    assert response.status_code == 201, response.text[:500]
    return ROOT + "/" + response.json()["id"]


def test_canonical_manifest_evidence_and_discrepancies():
    assert set(e.CODES.values()) == {"EAC", "ERO", "EMT", "EMS", "ETO", "EPB", "ESE", "EMR", "ESS"}
    assert {k for k, r in CONCESSIONARIAS_CAD_RULES.items() if r.group_name == "Grupo Energisa"} == set(e.CODES)
    for slug, code in e.BY_SLUG.items():
        key = resolve_utility_key(code)
        rule = CONCESSIONARIAS_CAD_RULES[key]
        spec = json.loads((Path(__file__).parents[2] / "specs" / "unifilar" / (slug + ".json")).read_text())
        assert spec["sigla_ndu"] == code and spec["sha256_fonte"] == e.MANIFEST["sha256_ndu013"]
        assert not rule.requires_visible_ac_disconnect and not spec["topologia"]["seccionadora_visivel"]
        assert "não verificado" in rule.diagram_unifilar_note
    assert "10.8" in e.ALERTS["placa"] and "11.9" in e.ALERTS["placa"]
    assert all(x in e.ALERTS["vigencia_003"] for x in ("01/11/2024", "fevereiro/2025", "indisponível"))
    assert "ENF" in e.ALERTS["enf"] and not resolve_utility_key("ENF")
    assert "Tabela 8" in e.ALERTS["ess_254"] and "Tabela 7" in e.ALERTS["ess_230"]
    assert "01/04/2026" in e.ALERTS["vigencia_013"]
    assert "01/07/2024" in e.ALERTS["vigencia_001"]
    assert "26/10/2026" in e.ALERTS["vigencia_015"]
    assert "não localizado" in e.PROXY
    assert "220/380" not in e.available_grids("ESS")


@pytest.mark.parametrize(
    "value",
    ["", "EMG", "ENF", "Energisa", "Energisa Nova Friburgo", "CFLO", "CFLO (Energisa)", "Energisa Borborema"],
)
def test_legacy_preserved_and_blocked_until_explicit_selection(account, value):
    client, engine = account
    assert not resolve_utility_key(value)
    assert client.post(ROOT, headers=CREATE, json=dict(DATA, utility_company=value)).status_code == 422
    url = create(account)
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        p.utility_company = value
        db.commit()
    original = client.get(url).json()
    assert original["revisao_distribuidora_pendente"] and original["utility_company"] == value
    dossier = client.get(url + "/homologation").json()
    assert not dossier["apto_para_protocolo"] and dossier["revisao_distribuidora_pendente"]
    for route in ["/homologation/dossier/zip", "/cad/unifilar/dxf", "/cad/unifilar/svg"]:
        blocked = client.post(url + route, headers=EXPORT)
        assert blocked.status_code == 422 and "revisao_distribuidora_pendente" in blocked.text
    assert client.get(url).json()["utility_company"] == value
    assert client.patch(url, headers=url_version_headers(client, url), json={"utility_company": "Energisa Borborema"}).status_code == 422
    updated = client.patch(url, headers=url_version_headers(client, url), json={"utility_company": "ESS"}).json()
    assert updated["utility_company"] == ESS and not updated["revisao_distribuidora_pendente"]


@pytest.mark.parametrize(
    "code,grid,poles,voltage,bound",
    [
        ("ESS", "127/220", 1, 127, 8.8),
        ("ESS", "127/220", 2, 220, 17.7),
        ("ESS", "127/220", 3, 220, 75),
        ("ESS", "127/254", 1, 254, 23),
        ("ESS", "127/254", 2, 254, 23),
        ("ETO", "220/440", 2, 440, 23),
        ("EMR", "115/230", 1, 115, 8.05),
        ("ESE", "115/230", 2, 230, 23),
        ("EPB", "220/380", 1, 220, 15.4),
        ("EAC", "120/240", 1, 120, 7.5),
        ("ERO", "120/240", 2, 240, 37.5),
    ],
)
def test_tables(code, grid, poles, voltage, bound):
    slug = next(k for k, v in e.BY_SLUG.items() if v == code)
    p = reference_project(
        resolve_utility_key(code), ("Monofásico", "Bifásico", "Trifásico")[poles - 1], 8, 555, 500
    )
    p.sizing_details["nominal_voltage_v"] = voltage
    p.inverter_power_kw = bound
    cfg = {"grid_voltage": grid, "entrance_breaker_a": 400}
    assert not review_entry(p, slug, cfg).errors
    p.inverter_power_kw += 0.01
    assert review_entry(p, slug, cfg).errors


def test_utm():
    for lon, zone in [(-51, 22), (-45, 23), (-57, 21)]:
        point = sirgas_utm("-22,000000", lon)
        assert point["fuso"] == zone and point["hemisferio"] == "Sul"
        assert point["easting"] == pytest.approx(500000, abs=0.01)
        assert point["northing"] == pytest.approx(7567173.04248, abs=0.01)
    for pair in [(0, -51), (-22, 900), ("nan", -51), ("", "")]:
        with pytest.raises(ValueError):
            sirgas_utm(*pair)
    for pair in [(99000, 8000000), (500000, -1), (500000, 10000001), (float("nan"), 10)]:
        with pytest.raises(ValueError):
            validate_utm(*pair)


def test_mono_and_unsupported(account):
    client, _ = account
    url = create(account, connection_type="Monofásico")
    result = client.post(url + "/homologation/preview", json=dict(CONFIG, inverter_phases="L1")).json()
    assert result["calculations"]["available_power_kw"] == 6.35
    assert not result["apto_para_protocolo"] and "monofásica" in str(result["bloqueios_exportacao"])
    preview = client.post(url + "/cad/unifilar/preview").json()
    assert (
        preview["usa_base_universal"] and preview["bloqueios_exportacao"] and "NDU" not in preview["norm_code"]
    )
    url = create(account)
    for key, value, label in [
        ("subgroup", "Grupo A", "NDU 015"),
        ("zero_grid", True, "8.9"),
        ("bess", True, "013.21"),
        ("power_reduction", True, "Redução"),
        ("emuc", True, "NDU 003"),
    ]:
        result = client.post(url + "/homologation/preview", json={**CONFIG, key: value}).json()
        assert not result["apto_para_protocolo"] and label in str(result["bloqueios_exportacao"])


def test_greater_than_10_utm_and_front(account):
    client, engine = account
    url = create(account, connection_type="Trifásico")

    def modify(power, manual=False):
        with Session(engine) as db:
            p = db.get(Project, url.split("/")[-1])
            p.inverter_power_kw = power
            if manual:
                p.art_config = {"latitude": "-22.000000", "longitude": "-51.000000"}
            db.commit()
        return client.get(url + "/homologation").json()

    assert "vista frontal" not in str(modify(10)["bloqueios_exportacao"])
    first = modify(10.01)
    assert not first["utm"] and all(
        k in str(first["bloqueios_exportacao"]) for k in ("UTM pendente", "vista frontal", "A1", "ICP", "7.2.6")
    )
    second = modify(10.01, True)
    assert second["utm"]["fuso"] == 22 and "vista frontal" in str(second["bloqueios_exportacao"])
    assert client.post(url + "/homologation/dossier/zip", headers=EXPORT).status_code == 422
    assert "NDU 015" in str(modify(76)["bloqueios_exportacao"])


def test_no_export_despite_ack(account):
    client, _ = account
    url = create(account)
    response = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json=dict(CONFIG, entrance_breaker_a=10))
    assert response.status_code == 200
    for route in [
        "/homologation/dossier/zip",
        "/homologation/dossier/unified-pdf",
        "/homologation/document/memorial",
        "/cad/unifilar/svg",
        "/cad/unifilar/dxf",
    ]:
        r = client.post(url + route, headers=EXPORT)
        assert r.status_code == 422 and "NDU" in r.text and "disjuntor" in r.text
    assert client.post(url + "/cad/unifilar/dxf", json={"utility_override": "CPFL Paulista"}).status_code == 422


def test_annex_names_survive_zip(monkeypatch):
    names = ("ANEXO II - Geração Própria (V.9.0) ç.PDF", "Cálculo [UC 1] — versão 2.xlsm")
    files = {}
    documents.insert_memorial(files, (names[0], b"PDF"), (names[1], b"Excel"))
    p = reference_project(ESS, "Bifásico", 8, 555, 500)
    monkeypatch.setattr(hom, "_build_all_dossier_artifacts", lambda *a, **kw: (p, files))
    raw, _ = hom.generate_homologation_zip(None, p, None)
    with ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist() == [*names, "00_Manifesto_Dossie.json"]
    with pytest.raises(ValueError):
        documents.insert_memorial({}, ("../a.pdf", b""), ("a.xlsx", b""))


def test_study_explicit_dsv_and_audit():
    p = reference_project(ESS, "Bifásico", 8, 555, 500)
    for active in (False, True):
        raw, preview = generate_unifilar_bundle(p, None, UnifilarRequest(force_visible_ac_disconnect=active))
        cad = ezdxf.read(io.StringIO(raw.decode()))
        assert not cad.audit().errors and not preview.usa_base_universal
        assert cad.ezdxf_metadata()["status_desenho"] == "estudo conforme norma"
        texts = [t.dxf.text for t in cad.modelspace().query("TEXT")]
        assert ("DSV" in texts) == active


def test_valid_study_package(account):
    client, _ = account
    url = create(account)
    client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json=CONFIG)
    current = client.get(url + "/homologation").json()
    assert (
        current["entrance_environment"] == CONFIG["entrance_environment"]
        and current["generation_installed"] is False
    )
    assert not current["bloqueios_exportacao"], current["bloqueios_exportacao"]
    assert not current["apto_para_protocolo"] and current["status_assinatura"] == e.ICP
    result = client.post(url + "/homologation/dossier/zip", headers=EXPORT)
    assert result.status_code == 200, result.text[:300]
    with ZipFile(io.BytesIO(result.content)) as z:
        assert documents.ART not in z.namelist() and not any("Assinada" in f for f in z.namelist())
        assert e.ICP in z.read("00_Pendencias.txt").decode()
        for key in (
            "01_Formulario_Solicitacao_Acesso.pdf",
            "02_Memorial_Descritivo_Tecnico.pdf",
            documents.COMPENSATION,
        ):
            text = PdfReader(io.BytesIO(z.read(key))).pages[0].extract_text()
            assert "GENÉRICO" in text
        assert (
            "Empresa de teste"
            not in PdfReader(io.BytesIO(z.read("07_Placa_Advertencia_Padrao.pdf"))).pages[0].extract_text()
        )
        sheet = load_workbook(io.BytesIO(z.read(documents.SHEET))).active
        assert dict(sheet.values)["UC"] == CONFIG["uc_number"]
        assert dict(sheet.values)["Titular"] == DATA["client_name"]
    pdf = client.post(url + "/homologation/dossier/unified-pdf", headers=EXPORT)
    assert pdf.status_code == 200
    pages = PdfReader(io.BytesIO(pdf.content)).pages
    assert "GENÉRICO" in pages[0].extract_text() and "Anexo III" in pages[-1].extract_text()
    assert any("aguardando assinatura ICP-Brasil pelo RT" in page.extract_text() for page in pages)
    assert all("Assinatura Digitalizada RT" not in page.extract_text() for page in pages)


def test_manifest_and_unsupported_technology(account):
    client, engine = account
    manifest = client.get("/api/v1/concessionarias/ESS/manifesto").json()
    assert manifest["id"] == e.ID and len(manifest["entregaveis"]) == 7
    assert len(manifest["siglas"]) == 9
    assert client.get("/api/v1/concessionarias/ENF").status_code == 404
    url = create(account)
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        p.sizing_details = dict(p.sizing_details, inverter_type="micro")
        db.commit()
    response = client.get(url + "/homologation").json()
    assert not response["apto_para_protocolo"] and "Microinversor" in str(response["bloqueios_exportacao"])


def test_explicit_selection_and_ac_ro_pending(account):
    client, _ = account
    data = dict(DATA)
    del data["utility_company"]
    assert client.post(ROOT, headers=CREATE, json=data).status_code == 422
    for name in ("Energisa AC", "Energisa RO"):
        url = create(account, utility_company=name)
        d = client.post(url + "/homologation/preview", json=CONFIG).json()
        assert any("tabelas 3 e 5" in reason for reason in d["bloqueios_exportacao"])
        assert not d["apto_para_protocolo"]
    p = reference_project("Energisa RO", "Bifásico", 8, 555, 500)
    p.sizing_details["nominal_voltage_v"] = 240
    p.inverter_power_kw = 7.49
    assert review_entry(p, "energisa-ro", dict(CONFIG, grid_voltage="120/240")).errors


def test_saving_art_does_not_turn_city_center_into_site_measurement(account):
    client, engine = account
    url = create(account, connection_type="Trifásico")
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        p.inverter_power_kw = 11
        p.art_config = {"latitude": "-23.5505", "longitude": "-46.6333"}
        db.commit()
    saved = client.put(url + "/art/config", headers=url_version_headers(client, url + "/art/config"), json={"signature_mode": "digitalized"}).json()
    assert "signature_mode" not in saved and client.get(url + "/homologation").json()["status_assinatura"] == e.ICP
    assert saved["client_site"]["latitude"] == ""
    assert client.get(url + "/homologation").json()["utm"] is None
    client.put(url + "/art/config", headers=url_version_headers(client, url + "/art/config"), json={"latitude": "-22.120010", "longitude": "-51.401200"})
    assert client.get(url + "/homologation").json()["utm"]["fuso"] == 22


def test_invoice_extraction_requires_unambiguous_distributor():
    from app.services.invoice_extractor import _detect_utility

    for value in ("fatura de energia", "energisa", "energisa nova friburgo", "cflo", "borborema", "emg", "enf"):
        assert _detect_utility(value) == (None, False)
    assert _detect_utility("energisa sul-sudeste") == (ESS, True)
    assert _detect_utility("energisa minas rio") == ("Energisa Minas Rio", True)
