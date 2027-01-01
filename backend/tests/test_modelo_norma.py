from hashlib import sha256
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.concessionarias import router
from app.core.auth import get_current_integrador
from app.core.database import get_db
from app.models.normas import UtilityPause
from app.services.concessionarias_rules import NORM_BOOKS

ENDPOINT = "/concessionarias/diagram-library/modelo-norma"


@pytest.fixture
def api():
    app = FastAPI()
    app.include_router(router)
    engine = create_engine("sqlite:///:memory:", poolclass=StaticPool, connect_args={"check_same_thread": False})
    UtilityPause.__table__.create(engine)

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        engine.dispose()


def test_acesso_e_catalogo(api):
    assert api.get(ENDPOINT, params={"utility": "Neoenergia Coelba"}).status_code == 401
    data = api.get("/concessionarias").json()["items"]
    books = {i["utility_key"]: i["modelo_norma"]["table"] for i in data if i.get("modelo_norma")}
    assert books == {
        "CPFL Paulista": None, "CPFL Piratininga": None, "CPFL Santa Cruz": None, "RGE Sul": None,
        "CERBRANORTE": 4, "CERIM": 5, "CERTEL": 3, "COPREL": 3,
        "CERFOX": 3, "CERMISSÕES": 3, "CRERAL": 3,
        "ELFSM": None, "Hidropan": 11, "Nova Palma (UHENPAL)": None, "DCELT": None,
        "Equatorial GO": 1, "Equatorial PA": 2, "Equatorial MA": 1, "Equatorial PI": 1,
        "Equatorial AL": 1, "CEEE Equatorial": 2, "Equatorial AP": 2,
        "Enel SP": 5, "Enel RJ": 3, "Enel CE": 4, "Light": 2, "EDP SP": 1, "EDP ES": 1,
        "Neoenergia Cosern": 2, "Neoenergia Brasília": 2, "Neoenergia Elektro": 3,
        "Neoenergia Coelba": 1, "Neoenergia Celpe": 2,
        "Energisa MT": 16, "Energisa MS": 16, "Energisa Minas Rio": 16,
        "Energisa Sul-Sudeste": 16, "Energisa TO": 18, "Energisa PB": 18,
        "Energisa SE": 16, "Energisa RO": 16, "Energisa AC": 16,
    }
    assert len(data) == 64
    assert not {"Energisa Borborema", "CFLO (Energisa)"} & {r["utility_key"] for r in data}
    assert all(i["diagram_models_count"] == 3 for i in data)
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    for key in ("Neoenergia", "Neoenergia inexistente", "UNIVERSAL_ABNT", "../catalog.json"):
        assert api.get(ENDPOINT, params={"utility": key}).status_code == 404


@pytest.mark.parametrize("key,region,number", [
    ("Neoenergia Coelba", "coelba", 61),
    ("Neoenergia Celpe", "pernambuco", 62),
])
def test_download_e_visualizacao(api, key, region, number):
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    index = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma.json"
    record = json.loads(index.read_text(encoding="utf-8"))["cadernos"][key]
    name = f"modelo_diagrama_norma_neoenergia_{region}.pdf"
    assert record["arquivo"] == name
    for download, disposition in [(True, "attachment"), (False, "inline")]:
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["content-disposition"] == f'{disposition}; filename="{name}"'
        assert response.headers["cache-control"] == "private, no-store"
        assert response.content.startswith(b"%PDF-")
        assert sha256(response.content).hexdigest() == record["sha256"]
    sources = {(r["fonte"], r["original"]) for r in record["recortes"]}
    assert ("DIS-NOR-067", 64) not in sources
    assert ("DIS-NOR-030", number) in sources
    assert ("DIS-NOR-030", 123-number) not in sources
    assert {("DIS-NOR-033", n) for n in (31, 32, 33, 34, 49, 50, 51, 52)} <= sources
    assert len(sources) == 26


@pytest.mark.parametrize("key", ["Neoenergia Coelba", "Neoenergia Celpe"])
def test_paginas_e_sumario(key):
    pdf = pytest.importorskip("pymupdf")
    from app.services.concessionarias_rules import get_norm_book
    book = get_norm_book(key)
    with pdf.open(NORM_BOOKS / book.filename) as doc:
        assert len(doc) == book.pages == 28
        assert [link["page"]+1 for link in doc[0].get_links()] == [2, 3, 11, 16, 24, 25, 28]
        for i in range(1, len(doc)):
            assert [link["page"] for link in doc[i].get_links()] == [0]
            if i >= 2:
                assert doc[i].get_xobjects()
        assert f"Tabela {book.table}" in doc[17].get_text()
        assert "HISTÓRICO" in doc[-1].get_text()


@pytest.mark.parametrize("key", ["Energisa Minas Rio", "Energisa Sul-Sudeste", "Energisa MT",
                                 "Energisa MS", "Energisa TO", "Energisa PB",
                                 "Energisa SE", "Energisa RO", "Energisa AC"])
def test_energisa_caderno_e_dois_projetos(api, key):
    import io
    import re
    import ezdxf
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.concessionarias_rules import get_norm_book
    from app.services.normas_seed import utility_key_to_slug

    slug = utility_key_to_slug(key)
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    response = api.get(ENDPOINT, params={"utility": key, "download": True})
    assert response.status_code == 200
    path = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma_energisa.json"
    batch_b = key in ("Energisa SE", "Energisa RO", "Energisa AC")
    if batch_b:
        path = path.with_name("modelo_norma_energisa_b.json")
    m = json.loads(path.read_text())
    book = m["cadernos"][slug]
    assert sha256(response.content).hexdigest() == book["sha256"]
    assert book["arquivo"] == get_norm_book(key).filename
    high = key in ("Energisa TO", "Energisa PB")
    pages = {(r["fonte"], r["original"]) for r in book["recortes"]}
    assert ("NDU-001", 78 if high else 73) in pages
    if batch_b:
        assert {("NDU-013", i) for i in (21, 44, 45)} <= pages
        assert ("NDU-001", 78 if key == "Energisa SE" else 89) in pages
    first = "Monofásico" if high else "Bifásico"
    for mode, n, wp, kwh in [(first, 8, 555, 500), ("Trifásico", 20, 585, 1300)]:
        project = reference_project(key, mode, n, wp, kwh)
        project.homologation_config["uc_number"] = f"UC-{n}"
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert preview.sheet_format == "A1" and not preview.requires_visible_ac_disconnect
        assert preview.status_desenho == "estudo conforme norma"
        assert not preview.usa_base_universal and preview.tipo_evidencia == "conforme_texto_norma"
        doc = ezdxf.read(io.StringIO(data.decode()))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        meta = doc.ezdxf_metadata()
        assert meta["concessionaria_slug"] == slug and meta["sha256_fonte"] == m["fontes"]["013"][1]
        text = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", text, re.I)
        s = project.sizing_details
        for field in ("ac_cable_specification", "dc_cable_specification", "dps_specification"):
            assert s[field] in text
        for value in (f"UC-{n}", project.client_name, project.inverter_model, f"DJ FV {project.breaker_rating_a} A",
                      f"{n} × {wp} Wp", "NDU 013.01", "NDU 013.09", "DSV", "DPS entrada II"):
            assert value in text
        if key in ("Energisa RO", "Energisa AC"):
            assert "GD em 220/127 V pendente" in text
            assert any("tabelas 3 e 5" in item for item in preview.pendencias_entrada)
            assert meta["validacao_entrada"] == "pendente"
        if key == "Energisa SE":
            assert "aprovação prévia" in text
        assert ("11,70 kWp" if mode == "Trifásico" else "4,44 kWp") in text


def test_energisa_escopo_dps_e_dossie():
    import io
    import ezdxf
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.homologation_service import generate_unifilar_pdf
    from app.services.solar_engine import energisa_entrance_spd

    assert "16 mm²" in energisa_entrance_spd("rural")
    assert "16 mm²" in energisa_entrance_spd("urbano_com_pda")
    assert "confirmar" in energisa_entrance_spd(None)
    p = reference_project("Energisa PB", "Trifásico", 20, 585, 1300)
    # Bug 1 (2026-12-29): A3 explícito força A1 nativo; simplified/override seguem universal com motivo.
    _, preview = generate_unifilar_bundle(p, None, UnifilarRequest(sheet_format="A3"))
    assert not preview.usa_base_universal and preview.sheet_format == "A1"
    for options in ({"mode": "simplified"}, {"utility_override": "Energisa"}):
        _, preview = generate_unifilar_bundle(p, None, UnifilarRequest(**options))
        assert preview.usa_base_universal and preview.motivo_base_universal
    p.status = "draft"
    raw, content = generate_unifilar_pdf(p, None)
    doc = ezdxf.read(io.StringIO(raw.decode()))
    assert doc.ezdxf_metadata()["formato_prancha"] == "A1"
    assert "DPS entrada / confirmar" in raw.decode()
    pdf = pytest.importorskip("pymupdf")
    with pdf.open(stream=content, filetype="pdf") as result:
        assert len(result) == 1
        assert result[0].rect.width*25.4/72 == pytest.approx(841, abs=0.1)
        assert result[0].rect.height*25.4/72 == pytest.approx(594, abs=0.1)


def test_energisa_levantamento_real_tem_prioridade():
    from app.services.bt_entry import review_entry
    from app.services.cad_reference import reference_project
    from app.schemas.homologation import HomologationConfigInput

    project = reference_project("Energisa MT", "Bifásico", 8, 555, 500)
    project.status = "draft"
    cfg = HomologationConfigInput(entrance_environment="rural", generation_installed=True,
                                  grid_voltage="127/220", inverter_phases="L1-L2", entrance_breaker_a=50)
    entry = review_entry(project, "energisa-mt", cfg.model_dump())
    assert "16 mm²" in entry.entrance_spd and entry.installed == "Sim" and not entry.errors
    cfg.grid_voltage = "220/380"
    assert review_entry(project, "energisa-mt", cfg.model_dump()).errors


def test_borborema_sem_equivalencia_presumida(api):
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.schemas.cad import UnifilarRequest

    key = "Energisa Borborema"
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    assert api.get(ENDPOINT, params={"utility": key}).status_code == 404
    project = reference_project(key, "Bifásico", 8, 555, 500)
    _, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
    assert "Borborema" in preview.pendencias_entrada[0]
    assert preview.mandatory_notes[0].startswith("BASE UNIVERSAL DE ESTUDO — ")
    assert "NDU" not in preview.norm_code
    assert preview.concessionaria_slug == "energisa-borborema"
    assert preview.usa_base_universal and preview.tipo_evidencia == "pendente_documento"


@pytest.mark.parametrize("slug", ["energisa-ac", "energisa-ro"])
def test_energisa_nao_transpoe_limites_de_outra_rede(slug):
    from app.services.bt_entry import review_entry
    from app.services.cad_reference import reference_project

    p = reference_project("Energisa " + slug[-2:].upper(), "Bifásico", 8, 555, 500)
    cfg = dict(p.homologation_config, grid_voltage="120/240")
    assert review_entry(p, slug, cfg).errors
    cfg.update(grid_voltage="127/220", entrance_breaker_a=100)
    p.inverter_power_kw = 18
    study = review_entry(p, slug, cfg)
    assert not study.errors and any("tabelas 3 e 5" in item for item in study.warnings)
    assert review_entry(p, "energisa-se", cfg).errors

@pytest.mark.parametrize("name,slug,table,pages", [
    ("Elektro", "elektro", 3, 36),
    ("Cosern", "cosern", 2, 32),
    ("Brasília", "brasilia", 2, 32),
])
def test_neoenergia_recortes_regionais(api, name, slug, table, pages):
    pdf = pytest.importorskip("pymupdf")
    key = "Neoenergia " + name
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    index = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma_neoenergia_b.json"
    book = json.loads(index.read_text())["cadernos"][key]
    assert book["arquivo"] == f"modelo_diagrama_norma_neoenergia_{slug}.pdf"
    for download, mode in [(True, "attachment"), (False, "inline")]:
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert response.status_code == 200
        assert response.headers["content-disposition"].startswith(mode)
        assert response.headers["cache-control"] == "private, no-store"
        assert sha256(response.content).hexdigest() == book["sha256"]
    with pdf.open(stream=response.content, filetype="pdf") as doc:
        assert len(doc) == pages and not doc.is_repaired
        assert f"Tabela {table}" in doc[18].get_text()
        assert [l["page"] for l in doc[0].get_links()] == [r[2]-1 for r in doc.get_toc()[1:] if r[0] == 1]
        for p in list(doc)[1:]:
            assert [l["page"] for l in p.get_links()] == [0]
            assert p.number == 1 or p.get_xobjects()
    sources = {(r["fonte"], r["original"]) for r in book["recortes"]}
    assert ("DIS-NOR-030", 60 + table) in sources
    assert (("DIS-NOR-030", 64) in sources) == (name == "Elektro")
    assert (("DIS-NOR-067", 64) in sources) == (name == "Elektro")
    assert (("DIS-PTC-077", 5) in sources) == (name == "Cosern")
    assert (("Manual técnico MT", 15) in sources) == (name == "Brasília")
    assert {("DIS-NOR-031", 19), ("DIS-NOR-030", 34)} <= sources


@pytest.mark.parametrize("key,slug,page,voltage", [
    ("Enel SP", "enel-sp", 44, 220), ("Enel RJ", "enel-rj", 44, 220),
    ("Enel CE", "enel-ce", 44, 380), ("Light", "light", 29, 220),
    ("EDP SP", "edp-sp", 20, 220), ("EDP ES", "edp-es", 20, 380),
])
def test_lote_3_referencia_e_provas(api, key, slug, page, voltage):
    import io
    import re
    import ezdxf
    from app.api.v1.concessionarias import _build_library_reference_project
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.homologation_service import _plaque_data

    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    index = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma_lote_3.json"
    book = json.loads(index.read_text())["cadernos"][key]
    assert book["concessionaria_slug"] == slug
    assert book["recortes"][0]["pagina_fonte"] == page
    if key.startswith("EDP"):
        mt = {r["pagina_fonte"] for r in book["recortes"] if "00058" in r["fonte"]}
        assert mt == ({22, 23, 26} if key == "EDP SP" else {24, 25, 26})
    for download, disposition in [(True, "attachment"), (False, "inline")]:
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert response.status_code == 200 and response.headers["content-disposition"].startswith(disposition)
        assert sha256(response.content).hexdigest() == book["sha256"]

    for project in (_build_library_reference_project(key), reference_project(key, "Trifásico", 20, 585, 1300)):
        n = project.module_count
        project.client_name = f"Geração São José {n}"
        project.installation_address = f"Rua A & B, {n}"
        project.homologation_config["uc_number"] = f"UC-{n}"
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert not preview.usa_base_universal and not preview.requires_visible_ac_disconnect
        doc = ezdxf.read(io.StringIO(data.decode()))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        meta = doc.ezdxf_metadata()
        assert meta["concessionaria_slug"] == slug
        assert meta["tipo_evidencia"] == preview.tipo_evidencia == "conforme_texto_norma"
        assert meta["sha256_fonte"] == book["recortes"][0]["sha256_fonte"]
        assert meta["fases_inversor"] == ("L1-L2-L3" if n == 20 else "L1-N" if voltage == 380 else "L1-L2")
        text = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", text, re.I)
        s = project.sizing_details
        assert s["nominal_voltage_v"] == (voltage if n == 20 else 220)
        for field in ("ac_cable_specification", "dc_cable_specification", "dps_specification"):
            assert s[field] in text
        for value in (project.client_name, f"UC-{n}", project.inverter_model, f"{project.breaker_rating_a}A",
                      f"{n} × {project.module_power_wp} Wp", "DPS CA", "DPS CC"):
            assert value in text
        if key.startswith("EDP"):
            assert f"Rua A &amp; B, {n}" in _plaque_data(project)[3]
        if key.startswith("Enel"):
            _, forced = generate_unifilar_bundle(project, None, UnifilarRequest(force_visible_ac_disconnect=True))
            assert forced.usa_base_universal and forced.requires_visible_ac_disconnect
        other = "220/380" if voltage == 220 else "127/220"
        _, fallback = generate_unifilar_bundle(project, None, UnifilarRequest(), config_override={"grid_voltage": other})
        assert fallback.usa_base_universal


@pytest.mark.parametrize("key,slug,table", [
    ("Equatorial GO", "equatorial-go", 1), ("Equatorial PA", "equatorial-pa", 2),
    ("Equatorial MA", "equatorial-ma", 1), ("Equatorial PI", "equatorial-pi", 1),
    ("Equatorial AL", "equatorial-al", 1), ("CEEE Equatorial", "ceee-equatorial", 2),
    ("Equatorial AP", "equatorial-ap", 2),
])
def test_equatorial_modelo_e_cad(api, key, slug, table):
    import io
    import re
    import ezdxf
    from app.api.v1.concessionarias import _build_library_reference_project
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle

    index = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma_lote_4.json"
    book = json.loads(index.read_text())["cadernos"][key]
    assert book["concessionaria_slug"] == slug
    recortes = book["recortes"]
    assert [r["pagina_fonte"] for r in recortes[:2]] == [58, 87]
    bt = {r["pagina_fonte"] for r in recortes if "00001" in r["fonte"]}
    assert (bt & {29, 30, 31, 32}) == ({29, 30} if table == 1 else {31, 32})
    assert (bt & {39, 40}) == ({39, 40} if slug == "ceee-equatorial" else set())
    assert api.get(ENDPOINT, params={"utility": key}).status_code == 401
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    assert api.get(ENDPOINT, params={"utility": "Equatorial"}).status_code == 404
    for download, disposition in [(True, "attachment"), (False, "inline")]:
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert response.headers["content-disposition"].startswith(disposition)
        assert sha256(response.content).hexdigest() == book["sha256"]

    for project in (_build_library_reference_project(key), reference_project(key, "Trifásico", 20, 585, 1300)):
        n = project.module_count
        project.client_name = f"Geração São José {n}"
        project.homologation_config["uc_number"] = f"UC-{n}"
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert not preview.usa_base_universal and not preview.requires_visible_ac_disconnect
        doc = ezdxf.read(io.StringIO(data.decode()))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        assert doc.dxfversion == "AC1021" and preview.dxf_version.startswith("AC1021")
        meta = doc.ezdxf_metadata()
        assert meta["concessionaria_slug"] == slug and meta["validacao_entrada"] == "pendente"
        assert meta["tipo_evidencia"] == preview.tipo_evidencia == "conforme_texto_norma"
        assert meta["sha256_fonte"] == recortes[0]["sha256_fonte"]
        assert meta["fases_inversor"] == ("L1-L2-L3" if n == 20 else "L1-N" if table == 1 else "L1-L2")
        assert meta["tensao_rede"] == ("220/380 V" if table == 1 else "127/220 V")
        amps = (40 if table == 1 else 50 if n == 20 else 63)
        assert meta["disjuntor_geral"].endswith(f"/ {amps} A")
        labels = [e.dxf.text for e in doc.modelspace().query("TEXT")]
        assert {"D1", "D2", "D3", "D4", "D5", "MEDIDOR", "ANTI-ILHAMENTO", "PROTEÇÃO CC"} <= set(labels)
        text = "\n".join(labels)
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", text, re.I)
        for field in ("ac_cable_specification", "dc_cable_specification", "dps_specification"):
            assert project.sizing_details[field] in text
        for value in (project.client_name, f"UC-{n}", project.inverter_model, f"DJ FV {project.breaker_rating_a} A",
                      f"{n} × {project.module_power_wp} Wp", "DPS CA", "DPS CC", "DESENHO 2", "D5 a definir"):
            assert value in text
        assert ("tabela 8, pp. 39–40" in text) == (slug == "ceee-equatorial")


@pytest.mark.parametrize("key,slug,page,feature", [
    ("ELFSM", "elfsm", 21, "QDC / BARRAMENTO E CARGAS"),
    ("Hidropan", "hidropan", 24, "DSV   /   CR30"),
    ("Nova Palma (UHENPAL)", "nova-palma-uhenpal", 8, "CHAVE MANUAL / ITEM 12"),
    ("DCELT", "dcelt", 29, "DJ do DPS"),
])
def test_regionais_estudo_e_documento(api, key, slug, page, feature):
    import io
    import re
    import ezdxf
    from app.api.v1.concessionarias import _build_library_reference_project
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.homologation_service import _plaque_data

    index = Path(__file__).resolve().parents[2] / "docs/auditoria_unifilar/modelo_norma_lote_5.json"
    book = json.loads(index.read_text())["cadernos"][key]
    first = book["recortes"][0]
    assert book["concessionaria_slug"] == slug and first["pagina_fonte"] == page
    if slug == "elfsm":
        assert first["rotacao_graus"] == 90
    assert api.get(ENDPOINT, params={"utility": key}).status_code == 401
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    for download in (True, False):
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert sha256(response.content).hexdigest() == book["sha256"]
    for project in (_build_library_reference_project(key), reference_project(key, "Trifásico", 20, 585, 1300)):
        n = project.module_count
        project.client_name = f"São João {n}"
        project.homologation_config["uc_number"] = f"UC-{n}"
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert not preview.usa_base_universal
        assert preview.requires_visible_ac_disconnect == (slug in ("hidropan", "dcelt"))
        doc = ezdxf.read(io.StringIO(data.decode()))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        meta = doc.ezdxf_metadata()
        assert meta["sha256_fonte"] == first["sha256_fonte"]
        assert meta["concessionaria_slug"] == slug and meta["validacao_entrada"] == "pendente"
        assert meta["tipo_evidencia"] == preview.tipo_evidencia == "conforme_texto_norma"
        assert meta["fases_inversor"] == ("L1-L2-L3" if n == 20 else "L1-L2" if slug == "elfsm" else "L1-N")
        text = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", text, re.I)
        for value in (feature, project.client_name, f"UC-{n}", project.inverter_model,
                      f"{n} × {project.module_power_wp} Wp", f"DJ FV {project.breaker_rating_a} A",
                      project.sizing_details["ac_cable_specification"], project.sizing_details["dc_cable_specification"],
                      project.sizing_details["dps_specification"], "DPS CA", "DPS CC", "Não usar para protocolo"):
            assert value in text
        assert (_plaque_data(project)[3] is None) == (slug == "nova-palma-uhenpal")
        project.status = "rascunho"
        _, real = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert real.usa_base_universal and real.tipo_evidencia == "base_universal_pendente"
        assert _plaque_data(project)[3] is None


def test_regionais_sem_transferencia_de_norma(api):
    from engine.unifilar import select_layout

    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    for key, slug in (("Eletrocar", "eletrocar"), ("EFLJC", "efljc"), ("CFLO (Energisa)", "cflo-energisa")):
        assert api.get(ENDPOINT, params={"utility": key}).status_code == 404
        layout = select_layout(slug, "complete", "A3", "Trifásico")
        assert layout.evidence == "pendente_documento" and not layout.render


@pytest.mark.parametrize("key,slug,page", [
    ("CERBRANORTE", "cerbranorte", 35), ("CERIM", "cerim", 50),
    ("CERTEL", "certel", 63), ("COPREL", "coprel", 63), ("CERFOX", "cerfox", 63),
    ("CERMISSÕES", "cermissoes", 63), ("CRERAL", "creral", 63),
])
def test_lote_6_recortes_e_estudos(api, key, slug, page):
    import io
    import re
    import ezdxf
    from ezdxf import bbox
    from app.api.v1.concessionarias import _build_library_reference_project
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_reference import reference_project
    from app.services.cad_service import generate_unifilar_bundle

    root = Path(__file__).resolve().parents[2]
    index = root / "docs/auditoria_unifilar/modelo_norma_lote_6.json"
    book = json.loads(index.read_text(encoding="utf-8"))["cadernos"][key]
    assert book["concessionaria_slug"] == slug
    spec = json.loads((root / f"specs/unifilar/{slug}.json").read_text(encoding="utf-8"))
    assert not spec["vigencia_externa_confirmada"] and spec["somente_estudo"]
    assert book["recortes"][0]["pagina_fonte"] == page
    assert book["recortes"][0]["sha256_fonte"] == spec["sha256_fonte"]
    if page == 63:
        assert spec["revisao"] == "10/09/2025"
        assert {34, 49, 63, 64, 48} <= {p["pagina_fonte"] for p in book["recortes"]}
        assert {p["sha256_fonte"] for p in book["recortes"]} == {spec["sha256_fonte"]}
    assert api.get(ENDPOINT, params={"utility": key}).status_code == 401
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    for download, disposition in ((True, "attachment"), (False, "inline")):
        response = api.get(ENDPOINT, params={"utility": key, "download": download})
        assert response.headers["content-disposition"].startswith(disposition)
        assert sha256(response.content).hexdigest() == book["sha256"]

    for project in (_build_library_reference_project(key), reference_project(key, "Trifásico", 20, 585, 1300)):
        n = project.module_count
        project.client_name = f"João da Conceição {n}"
        project.homologation_config["uc_number"] = f"UC-{n}"
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert not preview.usa_base_universal and not preview.requires_visible_ac_disconnect
        doc = ezdxf.read(io.StringIO(data.decode()))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        meta = doc.ezdxf_metadata()
        assert meta["concessionaria_slug"] == slug and meta["sha256_fonte"] == spec["sha256_fonte"]
        assert meta["tipo_evidencia"] == preview.tipo_evidencia == "conforme_texto_norma"
        assert meta["escopo"] == "somente_estudo" and meta["vigencia_confirmada"] == "nao"
        assert meta["fases_inversor"] == ("L1-L2-L3" if n == 20 else "L1-L2" if page == 50 else "L1-N")
        entities = list(doc.modelspace().query("TEXT"))
        labels = {e.dxf.text for e in entities}
        text = "\n".join(labels)
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", text, re.I)
        assert all(e.dxf.text.strip() for e in entities)
        for value in (project.client_name, f"UC-{n}", project.inverter_model,
                      f"{n} × {project.module_power_wp} Wp", f"DJ FV {project.breaker_rating_a} A",
                      project.sizing_details["ac_cable_specification"], project.sizing_details["dc_cable_specification"],
                      project.sizing_details["dps_specification"], "DPS CA", "DPS CC", "Não usar para protocolo"):
            assert value in text
        if page == 63:
            assert "78" not in labels and "62" in labels and "sem salto de vetor" in text
            assert "CREA ou CFT" in text and "Foto do DJ geral" in text
            for e in entities:
                box = bbox.extents([e])
                if box.center.y < 46 and box.center.x > 191:
                    assert not any(box.extmin.y < border < box.extmax.y for border in (16, 23, 38))
        else:
            assert {"50/51", "78", "25", "27", "59", "81 O/U"} <= labels
            assert ("DG / GERAL" if page == 50 else "E.I / GERAL") in labels
        project.status = "rascunho"
        _, real = generate_unifilar_bundle(project, None, UnifilarRequest())
        assert real.usa_base_universal and real.tipo_evidencia == "base_universal_pendente"


def test_lote_6_escopo_e_pendencias(api):
    from app.api.v1.concessionarias import _build_library_reference_project
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_service import generate_unifilar_bundle
    from engine.unifilar import select_layout

    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    for key, slug in (("CooperAliança", "cooperalianca"), ("COOPERA", "coopera"), ("CERMOFUL", "cermoful"),
                      ("CERSUL", "cersul"), ("CERRP", "cerrp"), ("CERCOS", "cercos")):
        assert api.get(ENDPOINT, params={"utility": key}).status_code == 404
        layout = select_layout(slug, "complete", "A3", "Trifásico")
        assert layout.evidence == "pendente_documento" and layout.render is None
    for key, configuration in (("CERTEL", {"emuc": True}), ("CERBRANORTE", {"entrance_breaker_a": 125}),
                               ("CERIM", {"grid_voltage": "220/380"})):
        project = _build_library_reference_project(key)
        _, preview = generate_unifilar_bundle(project, None, UnifilarRequest(), config_override=configuration)
        assert preview.usa_base_universal


@pytest.mark.parametrize("key", ["CPFL Paulista", "CPFL Piratininga", "CPFL Santa Cruz", "RGE Sul"])
def test_cpfl_anexos_e_padrao_na_biblioteca(api, key):
    root = Path(__file__).resolve().parents[2]
    register = root / "docs/auditoria_unifilar/modelo_norma_cpfl.json"
    record = json.loads(register.read_text(encoding="utf-8"))["cadernos"][key]
    slug = record["concessionaria_slug"]
    spec = json.loads((root / "specs/unifilar" / f"{slug}.json").read_text(encoding="utf-8"))
    pages = record["recortes"]
    assert [p["pagina_fonte"] for p in pages[:2]] == [47, 50]
    assert pages[0]["sha256_fonte"] == spec["sha256_fonte"]
    assert pages[-1]["sha256_fonte"] == spec["padrao_entrada"]["sha256"]
    api.app.dependency_overrides[get_current_integrador] = lambda: object()
    response = api.get(ENDPOINT, params={"utility": key})
    assert sha256(response.content).hexdigest() == record["sha256"]
