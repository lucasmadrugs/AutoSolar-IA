"""Provas das pranchas em BT e do fallback. A integridade CAD não comprova conformidade normativa."""
import io
import json
import re

import ezdxf
import pytest

from app.schemas.cad import UnifilarRequest
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle
from app.services.concessionarias_rules import list_diagram_library
import engine.unifilar as layouts


@pytest.mark.parametrize("key,slug", [
    ("CPFL Paulista", "cpfl-paulista"), ("CPFL Piratininga", "cpfl-piratininga"),
    ("CPFL Santa Cruz", "cpfl-santa-cruz"), ("RGE Sul", "rge-sul"),
    ("Neoenergia Coelba", "neoenergia-coelba"), ("Neoenergia Celpe", "neoenergia-celpe"),
    ("Neoenergia Elektro", "neoenergia-elektro"), ("Neoenergia Cosern", "neoenergia-cosern"),
    ("Neoenergia Brasília", "neoenergia-brasilia"),
    ("Cemig", "cemig-d"), ("Copel", "copel-dis"), ("Celesc", "celesc-dis"),
])
def test_geracao(key, slug):
    individual = slug.startswith(("cpfl-", "rge-", "neoenergia-"))
    first = "Monofásico" if slug in layouts.NEO_TABELA_2 else "Bifásico"
    evidence = "conforme_texto_norma" if individual else "pendente_documento"
    signatures = []
    for phase, count, wp, kwh in [(first, 8, 555, 500), ("Trifásico", 20, 585, 1300)]:
        project = reference_project(key, phase, count, wp, kwh)
        project.homologation_config = {"uc_number": f"UC-{count}"}
        data, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
        doc = ezdxf.read(io.StringIO(data.decode("utf-8")))
        audit = doc.audit()
        assert not audit.errors and not audit.fixes
        assert preview.usa_base_universal is not individual
        assert doc.ezdxf_metadata()["tipo_evidencia"] == preview.tipo_evidencia == evidence
        assert doc.ezdxf_metadata()["concessionaria_slug"] == preview.concessionaria_slug == slug
        texts = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
        assert ("BASE UNIVERSAL" in texts) is not individual
        assert project.client_name in texts and f"UC-{count}" in texts
        if individual:
            meta = doc.ezdxf_metadata()
            assert meta["sha256_fonte"] == json.loads((layouts.SPECS / f"{slug}.json").read_text())["sha256_fonte"]
            assert "GERAÇÃO PRÓPRIA" in texts and "MEDIÇÃO BIDIRECIONAL" in texts
            labels = {e.dxf.text.split(" /")[0].strip(): e.dxf.insert.y for e in doc.modelspace().query("TEXT")}
            neo = slug.startswith("neoenergia-")
            if slug == "neoenergia-elektro":
                assert labels["MEDIÇÃO BIDIRECIONAL"] > labels["DISJUNTOR GERAL"]
                assert "DIS-NOR-030 §6.12.1.1" in texts and "DIS-NOR-031 §7.8.3" in texts
            else:
                assert (labels["DISJUNTOR GERAL"] > labels["MEDIÇÃO BIDIRECIONAL"]) == neo
            assert ("25 × 18 cm" if neo else "13 × 13 cm") in texts
            assert project.sizing_details["module_model"] in texts
            assert project.sizing_details["dps_specification"] in texts
            assert f"CC {project.dc_cable_section_mm2:g}mm²" in texts
            signatures.append((project.inverter_model, project.ac_cable_section_mm2,
                               project.breaker_rating_a, project.sizing_details["dps_dc_voltage"],
                               project.client_name, preview.title_block.uc_number))
        assert f"{count} × {wp} Wp" in texts
        assert preview.title_block.system_power_label in texts
        assert project.inverter_model in texts
        assert f"DJ {project.breaker_rating_a}A" in texts
        assert f"CA {project.ac_cable_section_mm2:g}mm²" in texts
        sizing = project.sizing_details
        assert sizing["dps_ac_voltage"] in texts
        assert sizing["dps_dc_voltage"].removesuffix(" DC") in texts
        assert f"ΔV = {sizing['voltage_drop_percent']:.2f}%" in texts
        assert not re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", texts)


    if individual:
        assert all(a != b for a, b in zip(*signatures))


@pytest.mark.parametrize("key,options,changes", [
    ("Neoenergia Brasília", {}, {}), ("Neoenergia Cosern", {}, {}),
    ("Neoenergia Celpe", {}, {}),  # Entrada bifásica fora da tabela 2.
    ("CPFL Santa Cruz", {"sheet_format": "A2"}, {}),
    ("CPFL Paulista", {"mode": "simplified"}, {}),
    ("CPFL Paulista", {"force_visible_ac_disconnect": True}, {}),
    ("CPFL Paulista", {}, {"inverter_type": "micro"}),
    ("Neoenergia Coelba", {}, {"dps_dc_voltage": ""}),
])
def test_fora_do_recorte_usa_universal(key, options, changes):
    project = reference_project(key, "Bifásico", 8, 555, 500)
    project.sizing_details.update(changes)
    data, preview = generate_unifilar_bundle(project, None, UnifilarRequest(**options))
    assert preview.usa_base_universal and preview.tipo_evidencia == "base_universal_pendente"
    assert "BASE UNIVERSAL" in data.decode()


def test_ficha_sem_prova_nao_promove_universal(tmp_path, monkeypatch):
    monkeypatch.setattr(layouts, "SPECS", tmp_path)
    path = tmp_path / "cemig-d.json"
    path.write_text(json.dumps({"concessionaria_slug": "cemig-d", "tipo_evidencia": "modelo_oficial_reproduzido"}))
    layout = layouts.select_layout("cemig-d", "complete", "A3", "Bifásico")
    assert layout.evidence == "base_universal_pendente" and layout.render is None


def test_universal_e_contadores():
    library = list_diagram_library()
    assert (library.total_utilities + 1, library.total_models + len(library.universal_models)) == (65, 195)
    project = reference_project("UNIVERSAL_ABNT", "Bifásico", 8, 555, 500)
    for mode, paper in [("simplified", "A4"), ("complete", "A2"), ("multifilar", "A1")]:
        data, meta = generate_unifilar_bundle(project, None, UnifilarRequest(mode=mode, sheet_format=paper))
        assert meta.usa_base_universal and meta.tipo_evidencia == "base_universal_pendente"
        assert meta.concessionaria_slug == "universal-abnt"
        assert not ezdxf.read(io.StringIO(data.decode())).audit().errors


@pytest.fixture
def library_db(tmp_path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from app.core.database import Base
    from app.models import entitlement as _entitlement_models  # noqa: F401
    from app.models.integrador import Integrador, TenantUsageEvent, Usuario
    from app.models.technical_profile import TechnicalProfile
    from _entitlement_test_helper import DEFAULT_TEST_CNPJ, grant_test_access_window

    engine = create_engine(f"sqlite:///{tmp_path}/library.db")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Integrador(id="auditoria-local", nome_empresa="Auditoria Local", cnpj=DEFAULT_TEST_CNPJ))
        db.add(Usuario(
            id="usuario-auditoria-local",
            integrador_id="auditoria-local",
            nome="Auditor Local",
            email="auditoria@example.org",
            password_hash="x",
            role="admin",
        ))
        db.add(TechnicalProfile(
            integrador_id="auditoria-local",
            company_name="Auditoria Local",
            cnpj=DEFAULT_TEST_CNPJ,
        ))
        db.commit()
    grant_test_access_window(engine, "auditoria-local", cnpj=DEFAULT_TEST_CNPJ, include_dxf=True)
    with Session(engine) as db:
        yield db
        usage = db.scalars(select(TenantUsageEvent)).one()
        assert (usage.operation, usage.status) == ("cad", "ok")
    engine.dispose()


def test_metadados_no_download_da_biblioteca(library_db):
    from unittest.mock import Mock

    from app.api.v1.concessionarias import download_diagram_library_template_dxf

    response = download_diagram_library_template_dxf(
        utility="Cemig-D", mode="complete", sheet_format="A2", include_string_box=True,
        db=library_db, ctx=Mock(integrador_id="auditoria-local", plano="free_dev", usuario_id="usuario-auditoria-local"),
    )
    assert response.headers["X-Cad-Evidence"] == "pendente_documento"
    assert response.headers["X-Cad-Utility-Slug"] == "cemig-d"
    assert ezdxf.read(io.StringIO(response.body.decode())).ezdxf_metadata()["tipo_evidencia"] == "pendente_documento"


def test_selo_e_evidencia_dependem_dos_dados_e_da_fonte(monkeypatch, tmp_path):
    from types import SimpleNamespace

    profile = SimpleNamespace(company_name="Engenharia de teste", cnpj=None, engineer_name="RT de teste",
                              professional_title="Engenharia elétrica", registration_number="Registro de teste", rnp=None)
    project = reference_project("CPFL Paulista", "Bifásico", 8, 555, 500)
    project.art_config = {"document_type": "TRT", "protocol_number": "TRT-teste"}
    project.homologation_config = {"uc_number": "UC-teste"}
    data, preview = generate_unifilar_bundle(project, profile, UnifilarRequest())
    assert not preview.usa_base_universal
    for field in (profile.company_name, profile.engineer_name, profile.registration_number,
                  "TRT-teste", "UC-teste", preview.title_block.issue_date_br):
        assert field in data.decode()
    path = layouts.SPECS / "cpfl-paulista.json"
    spec = json.loads(path.read_text())
    monkeypatch.setattr(layouts, "SPECS", tmp_path)
    for change in ({"sha256_fonte": "a"*64}, {"tipo_evidencia": "modelo_oficial_reproduzido"},
                   {"revisao_visual_humana": True}):
        (tmp_path / path.name).write_text(json.dumps({**spec, **change}))
        assert not layouts.select_layout("cpfl-paulista", "complete", "A3", "Bifásico").render


@pytest.mark.parametrize("key", ["CPFL Paulista", "CPFL Piratininga", "CPFL Santa Cruz",
                                 "RGE Sul", "Neoenergia Coelba", "Neoenergia Celpe",
                                 "Neoenergia Cosern", "Neoenergia Brasília", "Neoenergia Elektro",
                                 "Enel SP", "Enel RJ", "Enel CE", "Light", "EDP SP", "EDP ES",
                                 "Equatorial GO", "Equatorial PA", "Equatorial MA", "Equatorial PI",
                                 "Equatorial AL", "CEEE Equatorial", "Equatorial AP"])
def test_biblioteca_entrega_prancha_do_lote(key, library_db):
    from unittest.mock import Mock

    from app.api.v1.concessionarias import download_diagram_library_template_dxf

    result = download_diagram_library_template_dxf(
        utility=key, mode="complete", sheet_format="A3", include_string_box=True,
        db=library_db, ctx=Mock(integrador_id="auditoria-local", plano="free_dev", usuario_id="usuario-auditoria-local"),
    )
    assert result.headers["X-Cad-Evidence"] == "conforme_texto_norma"
    assert result.headers["X-Cad-Utility-Slug"] == key.lower().replace(" ", "-").replace("í", "i")


@pytest.mark.parametrize("key,phase,grid,category,general,phases", [
    ("CPFL Paulista", "Bifásico", "127/220", "B1", 63, "L1-L2"),
    ("CPFL Piratininga", "Trifásico", "127/220", "C1", 63, "L1-L2-L3"),
    ("CPFL Santa Cruz", "Bifásico", "127/220", "B1", 63, "L1-L2"),
    ("RGE Sul", "Trifásico", "220/380", "C7", 40, "L1-L2-L3"),
    ("Neoenergia Coelba", "Bifásico", "127/220", "B0", 50, "L1-L2"),
    ("Neoenergia Elektro", "Bifásico", "127/220", "B1", 63, "L1-L2"),
    ("Neoenergia Elektro", "Trifásico", "127/220", "T0", 50, "L1-L2-L3"),
    ("Neoenergia Cosern", "Monofásico", "220/380", "M2", 40, "L1-N"),
    ("Neoenergia Brasília", "Monofásico", "220/380", "M2", 40, "L1-N"),
    ("Neoenergia Celpe", "Monofásico", "220/380", "M2", 40, "L1-N"),
])
def test_entrada_do_lote(key, phase, grid, category, general, phases):
    args = (20, 585, 1300) if phase == "Trifásico" else (8, 555, 500)
    project = reference_project(key, phase, *args)
    content, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
    doc = ezdxf.read(io.StringIO(content.decode()))
    texts = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
    assert f"Entrada {category}" in texts and "SIMULAÇÃO" in texts
    assert f"≤ {general} A do DJ geral" in texts
    assert doc.ezdxf_metadata()["fases_inversor"] == phases
    assert f"Rede {grid} V / Inversor {phases}" in texts
    if key.startswith("Neoenergia"):
        assert "CAIXA DPS CA" in texts and "ORDEM PENDENTE" in texts
        assert any("ordem" in msg for msg in preview.pendencias_entrada)
        if phase == "Monofásico":
            assert "Caixa de medição polifásica" in texts
            assert "1P/2P" not in texts and "Unipolar (1P)" in texts
    else:
        assert "DPS DE ENTRADA" in texts and "Tipo II / 275 V" in texts
        assert "BEP / PE" in texts and "DPS CA" in texts


def test_entrada_sem_dados_e_conflitos_nao_sao_aprovados():
    from app.services.bt_entry import review_entry

    p = reference_project("RGE Sul", "Bifásico", 8, 555, 500)
    missing = review_entry(p, "rge-sul", {})
    assert len(missing.warnings) == 3 and "pendente" in missing.general
    bad = dict(inverter_phases="L1", grid_voltage="220/380", entrance_breaker_a=16)
    entry = review_entry(p, "rge-sul", bad)
    assert len(entry.errors) == 3 and "EXCEDE" in entry.comparison
    p.homologation_config = {}
    data, meta = generate_unifilar_bundle(p, None, UnifilarRequest(), config_override=bad)
    assert len(meta.pendencias_entrada) == 3 and "BLOQUEADO" in data.decode()
    assert p.homologation_config == {}


def test_dossie_usa_dados_da_previa_sem_persistir():
    from app.schemas.homologation import HomologationConfigInput
    from app.services.homologation_service import generate_unifilar_pdf

    p = reference_project("Neoenergia Celpe", "Monofásico", 8, 555, 500)
    p.homologation_config = {}
    params = HomologationConfigInput(uc_number="UC-CAD", inverter_phases="L3",
                                    grid_voltage="220/380", entrance_breaker_a=40)
    data, pdf = generate_unifilar_pdf(p, None, config_override=params)
    assert pdf.startswith(b"%PDF-")
    assert "UC-CAD" in data.decode() and "L3-N" in data.decode()
    assert "polos pendentes do RT" in data.decode()
    assert p.homologation_config == {}


@pytest.mark.parametrize("utility,width,height", [
    ("Neoenergia Coelba", 250, 180), ("CPFL Paulista", 130, 130),
])
def test_dimensao_placa_no_pdf(utility, width, height):
    from app.services.homologation_service import generate_warning_plaque_pdf
    from pypdf import PdfReader

    project = reference_project(utility, "Bifásico", 8, 555, 500)
    pdf = PdfReader(io.BytesIO(generate_warning_plaque_pdf(project, None)))
    assert len(pdf.pages) == 1
    assert f"{width} × {height} mm" in pdf.pages[0].extract_text()

@pytest.mark.parametrize("name,slug,other_grid", [
    ("Elektro", "elektro", "220/380"),
    ("Cosern", "cosern", "127/220"),
    ("Brasília", "brasilia", "127/220"),
])
def test_tensao_fora_do_estudo_neoenergia(name, slug, other_grid):
    from app.services.bt_entry import review_entry

    p = reference_project("Neoenergia " + name, "Trifásico", 20, 585, 1300)
    assert not review_entry(p, "neoenergia-" + slug, p.homologation_config).errors
    assert review_entry(p, "neoenergia-" + slug, dict(p.homologation_config, grid_voltage=other_grid)).errors


@pytest.mark.parametrize("cfg", [
    {"grid_voltage": "220/380"}, {"entrance_environment": "rural"}, {"coupling_transformer": True},
    {"bess": True}, {"indirect_metering": True}, {"reticulado": True},
])
def test_equatorial_fora_da_figura_5(cfg):
    project = reference_project("CEEE Equatorial", "Bifásico", 8, 555, 500)
    _, meta = generate_unifilar_bundle(project, None, UnifilarRequest(), config_override=cfg)
    assert meta.usa_base_universal and meta.tipo_evidencia == "base_universal_pendente"


def test_equatorial_dossie_exige_confirmacoes(monkeypatch):
    from app.services import homologation_service as service

    project = reference_project("Equatorial GO", "Monofásico", 8, 555, 500)
    monkeypatch.setattr(service, "match_project_equipment_docs", lambda **kwargs: (None, None))
    dossier = service.evaluate_homologation_dossier(None, project, None)
    checks = {item.code: item for item in dossier.checklist}
    assert checks["POWER_LIMIT"].status == "warning"
    assert "fator de potência" in checks["POWER_LIMIT"].detail
    assert checks["BT_ENTRY"].status == "warning"
    assert "Anexo III" in dossier.calculations.grounding_specification
    for item in dossier.package_files:
        if item.filename[:2] in ("01", "02", "03", "06", "07"):
            assert item.status == "warning"
