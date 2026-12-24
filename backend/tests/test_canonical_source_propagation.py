"""Testes TDD da Tarefa 4 — Fonte Canônica Titular/UC, propagação, invalidação e anonimização LGPD."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.schemas.homologation import HomologationConfigInput
from app.services.canonical_source import (
    derive_compensation_modality,
    normalize_consumer_class,
    read_canonical_source,
    resolve_applicant,
    resolve_energisa_effective_forms,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.invoice_extractor import generate_sample_invoice_pdf

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXTRACT_HEADERS = {"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"}


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/canonical_test.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "Energia Canonica Ltda",
                "nome_usuario": "Eng. RT Canonico",
                "email": f"canon-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        ).status_code == 201
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Energia Canonica Ltda",
                "cnpj": "12.345.678/0001-90",
                "phone": "(18) 99111-2222",
                "email": "rt@energiacanonica.example.org",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. RT Canonico",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069999999",
                "rnp": "2614999999",
            },
        ).status_code == 200
        yield c, engine
        c.close()
    engine.dispose()


def test_normalize_consumer_class_handles_legacy_labels():
    assert normalize_consumer_class("Residencial") == "B1 — Residencial"
    assert normalize_consumer_class("Comercial") == "B3 — Comercial / Serviços"
    assert normalize_consumer_class("Industrial") == "B3 — Industrial BT"
    assert normalize_consumer_class("Rural") == "B2 — Rural"
    assert normalize_consumer_class("Poder Público") == "B4 — Poder Público"
    assert normalize_consumer_class("B1 — Residencial") == "B1 — Residencial"
    assert normalize_consumer_class("") == ""

    from app.services.canonical_source import is_grupo_b_subgroup

    assert is_grupo_b_subgroup("B1") is True
    assert is_grupo_b_subgroup("B3") is True
    assert is_grupo_b_subgroup("Grupo B — Baixa Tensão") is True
    assert is_grupo_b_subgroup("") is True
    assert is_grupo_b_subgroup("A4") is False
    assert is_grupo_b_subgroup("Grupo A4") is False


def test_simplenamespace_compatibility_and_applicant_derivation():
    proj = SimpleNamespace(
        client_name="Ana Titular",
        client_document="39053344705",
        installation_address="Av. Washington Luiz, 100 - Centro, Presidente Prudente - SP",
        utility_company="Energisa Sul-Sudeste",
        connection_type="Bifásico",
        cliente=SimpleNamespace(
            decrypted_telefone="18999998888",
            decrypted_email="ana@example.org",
        ),
        technical_profile=SimpleNamespace(
            engineer_name="Eng. Lucas RT",
            phone="18988887777",
            email="eng@example.org",
        ),
        homologation_config={
            "uc_number": "102938475",
            "consumer_class": "Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "credit_allocations": [
                {"uc_number": "222222", "holder_name": "Ana Titular", "document": "39053344705", "address": "Rua X", "percentage": 50.0}
            ],
            "official_forms": {"applicant_role": "titular", "phone": "", "email": ""},
        },
    )
    snap = read_canonical_source(proj)
    assert snap.uc_number == "102938475"
    assert snap.consumer_class == "B1 — Residencial"
    assert snap.contacts.phone == "18999998888"
    assert snap.contacts.email == "ana@example.org"
    assert snap.modality == "remoto"
    assert snap.applicant.name == "Ana Titular"
    assert snap.applicant.email == "ana@example.org"

    rt_app = resolve_applicant(proj, role="rt")
    assert rt_app.name == "Eng. Lucas RT"
    assert rt_app.phone == "18988887777"

    assert derive_compensation_modality([], "39053344705") == "local"
    assert derive_compensation_modality(
        [{"document": "52998224725"}], "39053344705"
    ) == "compartilhada"


def test_effective_forms_propagates_contacts_applicant_coords_and_grounding():
    proj = SimpleNamespace(
        client_name="Mariana Canonical",
        client_document="39053344705",
        installation_address="Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP, CEP 19010-090",
        utility_company="Energisa Sul-Sudeste",
        connection_type="Bifásico",
        cliente=SimpleNamespace(decrypted_telefone="1832221111", decrypted_email="mariana@example.org"),
        technical_profile=None,
        sizing_details={"bom": {"values": {"rods": 3, "earth_mm2": 16}}},
        canonical_data={"applicant_role": "titular"},
        homologation_config={
            "uc_number": "102938475",
            "localizacao_v1": {
                "address": "Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP, CEP 19010-090",
                "uc": "102938475",
                "points": {
                    "entrada": {"lat": -22.1201, "lon": -51.3899, "source": "ajuste", "confirm": True, "warnings": []},
                    "centroide": {"lat": -22.1200, "lon": -51.3900, "source": "ajuste", "confirm": True, "warnings": []},
                },
            },
            "site_survey": {"rods": 3, "earth_mm2": 16, "resistance": 11.2},
            "credit_allocations": [
                {"uc_number": "102938999", "holder_name": "Mariana Canonical", "document": "39053344705", "address": "Rua Y", "percentage": 40.0}
            ],
            "official_forms": {
                "street": "Av. Washington Luiz",
                "number": "1234",
                "district": "Centro",
                "state": "SP",
                "city": "Presidente Prudente",
                "postal_code": "19010090",
            },
        },
    )
    cfg = HomologationConfigInput(**proj.homologation_config)
    eff = resolve_energisa_effective_forms(proj, cfg)
    assert eff.official_forms.phone == "1832221111"
    assert eff.official_forms.email == "mariana@example.org"
    assert eff.official_forms.applicant == "Mariana Canonical"
    assert eff.official_forms.applicant_email == "mariana@example.org"
    assert eff.official_forms.modality == "remoto"
    assert eff.official_forms.entry_latitude == pytest.approx(-22.1201)
    assert eff.official_forms.entry_longitude == pytest.approx(-51.3899)
    assert eff.official_forms.earth_mm2 == 16


def test_canonical_columns_encrypted_in_sqlite_and_lgpd_anonymization(env):
    c, engine = env
    create_res = c.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Cifrado ESS",
            "client_document": "390.533.447-05",
            "client_phone": "18991234567",
            "client_email": "cifrado@example.org",
            "installation_address": "Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP, CEP 19010-090",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.94,
            "uc_number": "102938475",
            "consumer_class": "B1 — Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "reference_month": "DEZ/26",
            "consumption_history": [{"month": "JAN/26", "kwh": 500}],
            "module_count_override": 8,
        },
    )
    assert create_res.status_code == 201, create_res.text
    proj = create_res.json()
    pid = proj["id"]
    cliente_id = proj["cliente_id"]

    # Verifica criptografia em repouso: UC e e-mail NÃO podem aparecer em texto puro no SQLite
    with Session(engine) as db:
        row = db.execute(
            text("SELECT uc_number, canonical_data, consumer_class, subgroup, grid_voltage FROM projects WHERE id = :id"),
            {"id": pid},
        ).mappings().one()
        assert "102938475" not in str(row["uc_number"])
        assert "cifrado@example.org" not in str(row["canonical_data"])
        assert "102938475" not in str(row["canonical_data"])
        assert row["consumer_class"] == "B1 — Residencial"
        assert row["subgroup"] == "B1"
        assert row["grid_voltage"] == "127/220"

    with Session(engine) as db:
        assert "102938475" not in db.scalar(text("SELECT engineering_result FROM projects WHERE id=:id"), {"id": pid})
    # Anonimização LGPD limpa uc_number, canonical_data, official_forms e site_survey
    anon = c.post(f"/api/v1/clientes/{cliente_id}/anonimizar")
    assert anon.status_code == 200, anon.text
    after = c.get(f"/api/v1/projects/{pid}").json()
    with Session(engine) as db:
        row = db.execute(text("SELECT * FROM projects WHERE id=:id"), {"id": pid}).mappings().one()
        assert "102938475" not in str(row)
        assert row["engineering_result"] == "{}"
        assert not any(row[k] for k in ("consumer_class", "subgroup", "grid_voltage"))
    assert after["anonimizado_lgpd"] is True
    assert after["homologation_config"].get("uc_number") in ("", "[ANONIMIZADO_LGPD]", None)
    assert after["homologation_config"].get("official_forms") in ({}, None)
    assert after["homologation_config"].get("site_survey") in ({}, None)


def test_beneficiary_from_invoice_leaves_percentage_empty_for_user(env):
    c, _ = env
    proj = c.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Titular Geradora",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.94,
            "consumption_history": [{"month": "JAN/26", "kwh": 500}],
            "module_count_override": 8,
        },
    ).json()
    pid = proj["id"]

    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    res = c.post(
        f"/api/v1/projects/{pid}/beneficiaries/from-invoice",
        headers=EXTRACT_HEADERS,
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200, res.text
    cand = res.json()
    assert cand["uc_number"] == "102938475"
    assert cand["holder_name"] == "MARIANA OLIVEIRA SANTOS"
    assert cand["percentage"] is None


def test_canonical_update_marks_dependent_documents_stale(env):
    c, _ = env
    proj = c.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Titular Invalidação",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.94,
            "uc_number": "102938475",
            "consumer_class": "B1 — Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "consumption_history": [{"month": "JAN/26", "kwh": 500}],
            "module_count_override": 8,
        },
    ).json()
    pid = proj["id"]

    # Marca revisão concluída
    gf1 = c.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert gf1["revisao_final"] is not None
    upd = c.put(
        f"/api/v1/projects/{pid}/homologation/config",
        json={"uc_number": "102938475", "grid_voltage": "127/220"},
    )
    assert upd.status_code == 200
    # Simula mudança canônica de UC
    upd2 = c.put(
        f"/api/v1/projects/{pid}/homologation/config",
        json={"uc_number": "999888777", "grid_voltage": "127/220"},
    )
    assert upd2.status_code == 200
    gf2 = c.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert gf2["revisao_final"]["revisao_concluida"] is False
    assert gf2["invalidation"]["desatualizados"] or (
        gf2["invalidation"]["base_fingerprint"] != gf1["invalidation"]["base_fingerprint"]
    )


def test_legacy_first_write_and_malformed_saved_provenance():
    from app.services.invoice_merge import _read_current_values, record_manual_changes
    project = SimpleNamespace(
        uc_number=None, grid_voltage=None, subgroup=None, consumer_class=None, canonical_data={},
        homologation_config={"uc_number": "12345678", "grid_voltage": "127/220",
                             "provenance_v1": {"uc_number": {"estado": "desconhecido"}}},
    )
    assert not read_canonical_source(project).provenance_v1
    record_manual_changes(project, _read_current_values(project), "user")
    assert project.uc_number == "12345678"
    assert project.grid_voltage == "127/220"
    assert read_canonical_source(project).provenance_v1["uc_number"].origem == "legado"


def test_manual_address_invalidates_previous_structured_copy():
    from app.services.invoice_merge import _read_current_values, record_manual_changes
    project = SimpleNamespace(installation_address="Rua Antiga, 1", canonical_data={
        "installation_address_structured": {"street": "Rua Antiga", "number": "1"},
    }, homologation_config={"official_forms": {"street": "Rua Antiga", "number": "1"}})
    before = _read_current_values(project)
    project.installation_address = "Rua Nova, 42 - Centro, Assis - SP"
    record_manual_changes(project, before, "user")
    assert read_canonical_source(project).installation_address_structured.street == "Rua Nova"


def test_location_writer_and_reader_respect_canonical_uc():
    from app.services.location import SiteUpdate, read_site, save_site
    project = SimpleNamespace(
        uc_number="111222333", canonical_data={}, installation_address="Rua do Teste, 10",
        anonimizado_lgpd=False, homologation_config={"uc_number": "antiga"},
    )
    assert read_site(project)["uc"] == "111222333"
    save_site(project, SiteUpdate(version="", uc="999888777", points={}), "user")
    assert project.uc_number == read_site(project)["uc"] == "999888777"
