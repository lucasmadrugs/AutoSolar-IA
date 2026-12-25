"""Testes de caracterização do recorte Energisa Sul-Sudeste (pré-refatoração fonte única)."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from pypdf import PdfReader

from app.schemas.homologation import HomologationConfigInput
from app.services.utility_modules import energisa
from app.services.utility_modules.energisa_anexos import (
    COMPENSATION,
    MANIFEST as OFFICIAL_MANIFEST,
    PRINT as PRINT_FILE,
    SHEET,
    compensation,
    template,
    workbook,
)
from app.services.utility_modules.energisa_anexos.mapping import map_inputs


def _make_ess_project(
    *,
    connection_type: str = "Bifásico",
    inverter_power_kw: float = 4.0,
    inverter_phase: str = "Bifásico 220 V",
    inverter_type: str = "string",
    inverter_quantity: int = 1,
    nominal_voltage_v: int = 220,
    module_count: int = 8,
    bom_values: dict | None = None,
    location: dict | None = None,
) -> SimpleNamespace:
    sizing = {
        "module_model": "CS6W-555MS",
        "inverter_quantity": inverter_quantity,
        "nominal_voltage_v": nominal_voltage_v,
        "inverter_type": inverter_type,
        "inverter_phase": inverter_phase,
        "bom": {"values": bom_values or {"rods": 2, "ac_in_ka": 20, "dc_in_ka": 20, "dc_breaker": 20}},
    }
    return SimpleNamespace(
        client_name="Titular Caracterização",
        client_document="52998224725",
        installation_address="Rua dos Testes, 46 - Centro, Presidente Prudente - SP",
        connection_type=connection_type,
        module_count=module_count,
        module_power_wp=555,
        system_power_kwp=round(module_count * 555 / 1000, 2),
        inverter_model="SG12KTL-M" if inverter_power_kw > 10 else "SG4K-D",
        inverter_power_kw=inverter_power_kw,
        breaker_rating_a=40 if inverter_power_kw > 10 else 25,
        sizing_details=sizing,
        status="rascunho",
        location=location,
        homologation_config={"guided_flow": {"location": location}} if location else {},
    )


def _official_forms(large: bool = False, n: int = 0) -> dict:
    return {
        "street": "Rua dos Testes",
        "number": "46",
        "district": "Centro",
        "state": "SP",
        "postal_code": "19000000",
        "city": "Presidente Prudente",
        "email": "titular@example.org",
        "phone": "1899999999",
        "mobile": "18999999999",
        "service": "AÉREO",
        "applicant": "Titular Caracterização",
        "applicant_email": "rt@example.org",
        "applicant_phone": "1899999999",
        "loads": [
            {"name": "Iluminação", "quantity": 10, "watts": 40, "factor": 0.8},
            {"name": "Chuveiro", "quantity": 1, "watts": 5000, "factor": 1},
        ],
        "power_factor": 0.95,
        "conductors": 1,
        "phase_mm2": 16,
        "neutral_mm2": 16,
        "earth_mm2": 16,
        "entry_latitude": -22.12,
        "entry_longitude": -51.39,
        "planned_month": 5,
        "planned_year": 2027,
        "array_area": 62.4 if large else 20.8,
        "spd_rating": "In",
        "existing_gd": False,
        "exclusive_transformer": False,
        "inspection": False,
        "declarations": [6, 8, 9, 10, 17, 19, 20, 21, 32] + ([22] if n else []),
        "modality": "remoto" if n else "local",
        "request": "Cadastro",
        "same_area": True,
        "signing_city": "Presidente Prudente",
        "signing_date": "2026-05-08",
    }


def _make_cfg(*, n: int = 0, large: bool = False, **overrides) -> HomologationConfigInput:
    allocations = [
        {
            "holder_name": "Titular Caracterização",
            "document": "52998224725",
            "address": f"Rua Beneficiária, {i + 1}",
            "percentage": 10.0,
            "uc_number": str(20001 + i),
        }
        for i in range(n)
    ]
    data = {
        "uc_number": "124539",
        "consumer_class": "B1 — Residencial",
        "subgroup": "B1",
        "grid_voltage": "127/220",
        "inverter_phases": "L1-L2-L3" if large else "L1-L2",
        "entrance_breaker_a": 63,
        "entrance_environment": "urbano_sem_pda",
        "generation_installed": False,
        "remote_self_consumption": bool(n),
        "credit_allocations": allocations,
        "official_forms": _official_forms(large=large, n=n),
    }
    data.update(overrides)
    return HomologationConfigInput(**data)


def test_manifest_matches_official_energisa_package():
    manifest = energisa.get_manifest()
    docs = {d.id: d for d in manifest.documentos}

    for doc_id, expected_file, expected_hash, expected_out in [
        ("energisa_anexo_i_xlsm_pdf", SHEET, OFFICIAL_MANIFEST["xlsm"]["sha256"], SHEET),
        ("energisa_anexo_ii_memorial", SHEET, OFFICIAL_MANIFEST["xlsm"]["sha256"], PRINT_FILE),
        ("energisa_anexo_iii_pdf", COMPENSATION, OFFICIAL_MANIFEST["pdf"]["sha256"], COMPENSATION),
    ]:
        doc = docs[doc_id]
        assert doc.status_template == "oficial_preenchido"
        assert doc.template_oficial is not None
        assert doc.template_oficial.arquivo == expected_file
        assert doc.template_oficial.hash_sha256 == expected_hash
        assert doc.nome_arquivo_saida == expected_out


def test_ooxml_patch_preserves_zip_structure_and_vba():
    project = _make_ess_project()
    cfg = _make_cfg(n=2)
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors

    patched = workbook.fill(cells)
    with ZipFile(BytesIO(template("xlsm"))) as orig, ZipFile(BytesIO(patched)) as out:
        assert orig.namelist() == out.namelist()
        assert sha256(out.read("xl/vbaProject.bin")).hexdigest() == OFFICIAL_MANIFEST["xlsm"]["vba"]
        orig_wb = ET.fromstring(orig.read("xl/workbook.xml"))
        out_wb = ET.fromstring(out.read("xl/workbook.xml"))
        assert [s.get("name") for s in orig_wb.findall(".//{*}sheet")] == [
            s.get("name") for s in out_wb.findall(".//{*}sheet")
        ]


def test_anexo_iii_pagination_and_residual_preservation():
    project = _make_ess_project()
    cfg_6 = _make_cfg(n=6)
    pdf_6 = compensation.generate(project, cfg_6)
    assert pdf_6 is not None
    reader_6 = PdfReader(BytesIO(pdf_6))
    assert len(reader_6.pages) == 2

    cfg_8 = _make_cfg(n=8)
    pdf_8 = compensation.generate(project, cfg_8)
    assert pdf_8 is not None
    reader_8 = PdfReader(BytesIO(pdf_8))
    assert len(reader_8.pages) >= 3
    full_text = "\n".join(page.extract_text() or "" for page in reader_8.pages)
    for i in range(8):
        assert str(20001 + i) in full_text


def test_gt10kw_finding_depends_on_valid_survey_and_confirmed_centroid():
    # Sem site_survey/centroide -> emite ENERGISA_GT10_PRANCHAS
    project_missing = _make_ess_project(
        connection_type="Trifásico",
        inverter_power_kw=12.0,
        inverter_phase="Trifásico 220 V",
        module_count=24,
    )
    cfg_missing = _make_cfg(large=True)
    findings_missing = {
        f["codigo"]: f
        for f in energisa.evaluate_findings(
            project_missing,
            "ESS",
            cfg_missing.model_dump(),
            None,
            {},
            None,
            [],
        )
    }
    assert "ENERGISA_GT10_PRANCHAS" in findings_missing

    # Com site_survey válido e centroide SIRGAS 2000 Sul confirmado -> não emite erro
    from app.services.utility_modules.coordinates import sirgas_utm

    confirmed_location = {
        "version": 1,
        "address": "Rua dos Testes, 46 - Centro, Presidente Prudente - SP",
        "uc": "124539",
        "points": {
            "centroide": {
                "lat": -22.12,
                "lon": -51.39,
                "source": "ajuste",
                "confirm": True,
                "utm": sirgas_utm(-22.12, -51.39),
                "warnings": [],
            },
            "entrada": {
                "lat": -22.120108,
                "lon": -51.389942,
                "source": "ajuste",
                "confirm": True,
                "utm": sirgas_utm(-22.120108, -51.389942),
                "warnings": [],
            },
        },
    }
    valid_survey = {
        "uc": "124539",
        "latitude": "-22.120000",
        "longitude": "-51.390000",
        "boundaries": "-16 -12 Rua do Sol\n16 -12 Lote lateral\n16 18 Avenida Norte\n-16 18 Lote vizinho",
        "derivation": "6 -21",
        "delivery": "6 -12",
        "pole": "Poste de teste",
        "overhead": True,
        "height": 5500,
        "attachment": 5000,
        "diameter": 100,
        "meter_top": 1700,
        "meter_width": 400,
        "meter_height": 500,
        "sign_base": 1900,
        "conduit": "Aço galvanizado • 1 pol",
        "rods": 3,
        "earth_mm2": 16,
        "resistance": 12.5,
    }
    project_valid = _make_ess_project(
        connection_type="Trifásico",
        inverter_power_kw=12.0,
        inverter_phase="Trifásico 220 V",
        module_count=24,
        bom_values={
            "rods": 3,
            "rod": "2,40 m × 17,30 mm",
            "ac_in_ka": 20,
            "dc_in_ka": 20,
            "dc_breaker": 20,
        },
    )
    forms_valid = _official_forms(large=True)
    forms_valid["entry_latitude"] = -22.120108
    forms_valid["entry_longitude"] = -51.389942
    cfg_valid = _make_cfg(large=True, site_survey=valid_survey, official_forms=forms_valid)
    raw_cfg = cfg_valid.model_dump()
    raw_cfg["localizacao_v1"] = confirmed_location
    project_valid.homologation_config = raw_cfg
    findings_valid = {
        f["codigo"]: f
        for f in energisa.evaluate_findings(
            project_valid,
            "ESS",
            raw_cfg,
            None,
            {},
            None,
            [],
        )
    }
    assert "ENERGISA_GT10_PRANCHAS" not in findings_valid


def test_ess_mono_127v_valid_vs_invalid():
    valid_mono = _make_ess_project(
        connection_type="Monofásico",
        inverter_power_kw=3.0,
        inverter_phase="Monofásico 127 V",
        nominal_voltage_v=127,
        module_count=6,
        bom_values={"poles": 1, "arrangement": "F+N+PE"},
    )
    assert not energisa.scope_errors(
        valid_mono,
        "ESS",
        {"grid_voltage": "127/220", "mono_fv_single_pole": True, "inverter_phases": "L1"},
    )

    invalid_mono = _make_ess_project(
        connection_type="Monofásico",
        inverter_power_kw=3.0,
        inverter_phase="Bifásico 220 V",
        nominal_voltage_v=220,
        module_count=6,
    )
    errs = energisa.scope_errors(invalid_mono, "ESS", {"grid_voltage": "127/220"})
    assert any("ESS monofásica" in e for e in errs)


@pytest.mark.parametrize(
    ("project_kw", "cfg_override", "expected_snippet"),
    [
        ({}, {"grid_voltage": "127/254"}, "254 V"),
        ({}, {"bess": True}, "Híbrido ou bateria"),
        ({"inverter_type": "micro"}, {}, "Microinversor"),
        ({"inverter_quantity": 2}, {}, "Múltiplos inversores"),
        ({}, {"emuc": True}, "EMUC"),
        ({}, {"subgroup": "Grupo A4"}, "Grupo A"),
        ({}, {"existing_generation": True}, "GD existente"),
        ({}, {"zero_grid": True}, "Grid Zero"),
        ({}, {"power_reduction": True}, "Redução de potência"),
        ({}, {"coupling_transformer": True}, "Transformador"),
        ({}, {"indirect_metering": True}, "Medição indireta"),
    ],
)
def test_scope_blockers_characterization(project_kw, cfg_override, expected_snippet):
    project = _make_ess_project(**project_kw)
    cfg = {"grid_voltage": "127/220", **cfg_override}
    errs = energisa.scope_errors(project, "ESS", cfg)
    assert any(expected_snippet in e for e in errs), f"Esperado {expected_snippet!r} em {errs!r}"
