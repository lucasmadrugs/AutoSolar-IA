import shutil
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from app.schemas.homologation import HomologationConfigInput
from app.services.utility_modules.energisa_anexos import (
    MANIFEST,
    compensation,
    printing,
    template,
    workbook,
)
from app.services.utility_modules.energisa_anexos.mapping import map_inputs
from fastapi import HTTPException
from pypdf import PdfReader


def fixture(large=False, n=1):
    project = SimpleNamespace(
        client_name="Solar Teste",
        client_document="52998224725",
        connection_type="Trifásico" if large else "Bifásico",
        module_count=24 if large else 8,
        module_power_wp=555,
        system_power_kwp=13.32 if large else 4.44,
        inverter_model="SG12KTL-M" if large else "SG4K-D",
        inverter_power_kw=12 if large else 4,
        breaker_rating_a=40 if large else 25,
        sizing_details={
            "module_model": "CS6W-555MS",
            "inverter_quantity": 1,
            "nominal_voltage_v": 220,
            "inverter_type": "string",
            "bom": {"values": {"rods": 2, "ac_in_ka": 20, "dc_in_ka": 20, "dc_breaker": 20}},
        },
    )
    cfg = HomologationConfigInput(
        uc_number="124539",
        consumer_class="B1 — Residencial",
        subgroup="B1",
        grid_voltage="127/220",
        entrance_breaker_a=63,
        entrance_environment="urbano_sem_pda",
        generation_installed=False,
        remote_self_consumption=bool(n),
        credit_allocations=[
            {
                "holder_name": "Solar Teste",
                "document": project.client_document,
                "address": f"Rua das Flores, {i + 5}",
                "percentage": 7.25,
                "uc_number": str(12371 + i),
            }
            for i in range(n)
        ],
        official_forms={
            "street": "Rua dos Testes",
            "number": "46",
            "district": "Centro",
            "state": "SP",
            "postal_code": "19000000",
            "city": "Presidente Prudente",
            "email": "teste@example.org",
            "phone": "1899999999",
            "mobile": "18999999999",
            "service": "AÉREO",
            "applicant": "Solar Teste",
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
        },
    )
    return project, cfg


def _read(data):
    return ZipFile(BytesIO(data))


def _values(z, n):
    root = ET.fromstring(z.read(f"xl/worksheets/sheet{n}.xml"))
    return {c.get("r"): (c.findtext("{*}v") or c.findtext("{*}is/{*}t")) for c in root.findall(".//{*}c")}


@pytest.mark.parametrize("large", [True, False])
def test_preservation(large):
    project, cfg = fixture(large)
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors
    data = workbook.fill(cells)
    with _read(template("xlsm")) as original, _read(data) as z:
        assert original.namelist() == z.namelist()
        assert sha256(z.read("xl/vbaProject.bin")).hexdigest() == MANIFEST["xlsm"]["vba"]
        book = ET.fromstring(z.read("xl/workbook.xml"))
        old = ET.fromstring(original.read("xl/workbook.xml"))
        assert book.find("{*}calcPr").get("fullCalcOnLoad") == "1"
        assert [t.get("name") for t in book.find("{*}sheets")] == [
            t.get("name") for t in old.find("{*}sheets")
        ]
        assert ET.tostring(book.find("{*}definedNames")) == ET.tostring(old.find("{*}definedNames"))
        for name in z.namelist():
            if name == "xl/workbook.xml":
                continue
            if name in ("xl/connections.xml", "xl/queryTables/queryTable1.xml"):
                assert b'refreshOnLoad="0"' in z.read(name)
                ET.fromstring(z.read(name))
                continue
            if name.startswith("xl/worksheets/sheet"):
                n = int(name.split("sheet")[-1].split(".")[0])
                if n in cells:
                    style = ET.fromstring(original.read("xl/styles.xml")).find("{*}cellXfs")

                    def strip(xml, n=n, style=style):
                        root = ET.fromstring(xml)
                        for c in root.findall(".//{*}c"):
                            if c.get("r") in cells[n]:
                                assert style[int(c.get("s"))].find('{*}protection[@locked="0"]') is not None
                                assert c.find("{*}f") is None
                                c.attrib.pop("t", None)
                                for child in list(c):
                                    c.remove(child)
                        return ET.tostring(root)

                    assert strip(original.read(name)) == strip(z.read(name))
                    for key, value in cells[n].items():
                        assert _values(z, n)[key] == str(value)
                    continue
            assert original.read(name) == z.read(name)
        assert _values(z, 6)["D16"] == project.connection_type.upper()
        assert _values(z, 10)["G46"].endswith(project.inverter_model)
        assert _values(z, 10)["B17"] == " Autoconsumo remoto"
        assert _values(z, 8)["K29"] == " NÃO"
    with _read(printing._print_copy(data, workbook.pages_for(cells))) as copy:
        for name in copy.namelist():
            assert not name.startswith(printing.DISCARD) and not name.endswith(".bin")
            if name.endswith((".xml", ".rels")):
                payload = copy.read(name)
                ET.fromstring(payload)
                assert not any(
                    token in payload
                    for token in (b'TargetMode="External"', b'macro="', b"vbaProject", b'refreshOnLoad="1"')
                )


def test_no_arbitrary_patch_or_formulas():
    with pytest.raises(ValueError):
        workbook.fill({12: {"A1": "x"}})
    with pytest.raises(ValueError):
        workbook.fill({6: {"E19": 3}})
    with pytest.raises(ValueError):
        workbook._patch(b'<c r="C7" s="1"><f>1+1</f></c>', 6, {"C7": 2})
    with _read(workbook.fill({6: {"C8": "=2+2 & < >"}})) as z:
        assert _values(z, 6)["C8"] == "=2+2 & < >"


@pytest.mark.parametrize("n,pages", [(0, 0), (1, 2), (6, 2), (7, 3), (8, 3), (10, 3), (13, 4)])
def test_compensation_pagination(n, pages):
    project, cfg = fixture(n=n)
    result = compensation.generate(project, cfg)
    if not n:
        assert result is None
        return
    pdf = PdfReader(BytesIO(result))
    assert len(pdf.pages) == pages
    text = " ".join(page.extract_text() for page in pdf.pages)
    assert all(str(12371 + i) in text for i in range(n))
    assert text.count("7,25%") == n and text.count(cfg.uc_number) == pages - 1
    assert "Presidente Prudente" in text and "maio" in text
    for page in pdf.pages[:-2]:
        assert "Declaro" not in page.extract_text()
    if n > 10:
        assert "dez vagas" in str(map_inputs(project, cfg, "ESS")[1])


@pytest.mark.parametrize(
    "field,value",
    [
        ("percentage", 94),
        ("percentage", 1.234),
        ("document", "123"),
        ("document", "11144477735"),
        ("address", " "),
        ("uc_number", "124539"),
        ("uc_number", "12372"),
        ("address", "Z" * 180),
    ],
)
def test_compensation_refuses_invalid(field, value):
    project, cfg = fixture(n=2)
    setattr(cfg.credit_allocations[0], field, value)
    with pytest.raises(HTTPException) as ex:
        compensation.generate(project, cfg)
    assert ex.value.status_code == 422


def test_obligations_and_catalog():
    project, cfg = fixture()
    f = cfg.official_forms
    optional = {"business_phone", "solidarity", "contracted_load_kw", "contracted_generation_kw"}
    for name in set(type(f).model_fields) - optional:
        original = getattr(f, name)
        setattr(f, name, type(f)().model_dump()[name])
        assert map_inputs(project, cfg, "ESS")[1], name
        setattr(f, name, original)
    project.inverter_model = "SG4K-D-OUTRO"
    assert "G46" in str(map_inputs(project, cfg, "ESS")[1])
    assert "I11" in str(map_inputs(project, cfg, "EPB")[1])
    project.inverter_power_kw = 76
    assert "microgeração BT" in str(map_inputs(project, cfg, "ESS")[1])


def test_print_copy_caps_scale_for_calc_font_metrics():
    # Regressão CI 2026-12-30: sem teto, a aba de carga (escala 70 no
    # template) vazava uma página no Calc e o render era recusado com
    # "número de páginas diferente das áreas de impressão".
    import re
    from zipfile import ZipFile

    project, cfg = fixture()
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors
    pages = workbook.pages_for(cells)
    copy = printing._print_copy(workbook.fill(cells), pages)
    with ZipFile(BytesIO(copy)) as archive:
        for sheet in pages:
            body = archive.read(f"xl/worksheets/sheet{sheet}.xml")
            scale = re.search(rb'<pageSetup [^>]*scale="(\d+)"', body)
            assert scale is None or int(scale[1]) <= 60, sheet


@pytest.mark.skipif(not shutil.which("soffice"), reason="Requer Calc instalado como no Dockerfile")
@pytest.mark.parametrize("large,n", [(False, 0), (True, 8)])
def test_print_copy(large, n):
    project, cfg = fixture(large, n)
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors
    result = printing.render(workbook.fill(cells), workbook.pages_for(cells), cells)
    pdf = PdfReader(BytesIO(result))
    assert len(pdf.pages) == (7 if n else 6)
    assert project.client_name.upper() in pdf.pages[3].extract_text().upper()
    assert project.inverter_model in pdf.pages[-1].extract_text()
    assert "GENÉRICO" not in "".join(p.extract_text() for p in pdf.pages)


@pytest.mark.parametrize("field,cell", [("contracted_load_kw", "G15"), ("contracted_generation_kw", "G17")])
def test_demand_optional_bt(field, cell):
    project, cfg = fixture()
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors and cell not in cells[10]
    setattr(cfg.official_forms, field, 5.7)
    cells, errors = map_inputs(project, cfg, "ESS")
    assert not errors and _values(_read(workbook.fill(cells)), 10)[cell] == "5.7"
    setattr(cfg.official_forms, field, -2)
    assert cell in str(map_inputs(project, cfg, "ESS")[1])


def test_titularidade_compartilhada():
    project, cfg = fixture()
    cfg.credit_allocations[0].document = "11144477735"
    cfg.official_forms.modality = "compartilhada"
    cfg.official_forms.declarations.append(23)
    assert "solidariedade" in str(map_inputs(project, cfg, "ESS")[1])
    cfg.official_forms.solidarity = True
    assert not map_inputs(project, cfg, "ESS")[1]
    cfg.official_forms.same_area = False
    assert "área de concessão" in str(map_inputs(project, cfg, "ESS")[1])


def test_canonical_corrections_replace_old_cells_and_annex():
    from app.services.utility_modules.energisa_anexos.service import generate
    project, cfg = fixture()
    project.uc_number = "99887766"
    project.homologation_config = cfg.model_dump()
    project.canonical_data = {
        "installation_address_structured": {"street": "Rua Nova"},
        "contacts": {"phone": "18991110000", "mobile": "18991110000"},
        "grounding": {"earth_mm2": 16},
        "loads": [{"name": "Bomba", "watts": 800, "factor": 1, "quantity": 1}],
    }
    _, sheet = generate(project, cfg, "ESS", "official_sheet")
    with _read(sheet) as z:
        request = _values(z, 6)
        assert request["C7"] == "99887766"
        assert request["C9"] == "Rua Nova"
        assert request["C12"] == "18991110000"
        assert _values(z, 7)["C16"] == "Bomba"
        assert _values(z, 10)["G22"] == "16"
    _, pdf = generate(project, cfg, "ESS", "official_compensation")
    assert "99887766" in "".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)


def test_crosscheck_reads_generated_annex_and_workbook():
    from app.services import dossier_crosscheck as checks
    from app.services.utility_modules.energisa_anexos.service import generate
    project, cfg = fixture()
    name, pdf = generate(project, cfg, "ESS", "official_compensation")
    sheet, data = generate(project, cfg, "ESS", "official_sheet")
    assert checks.generated_sheet_cells({sheet: data})[6] == {"C7": cfg.uc_number, "J15": cfg.grid_voltage}
    assert checks.generated_allocations_total({name: pdf}) == sum(a.percentage for a in cfg.credit_allocations)
    assert checks.generated_allocations_total({name: b"pdf incompleto"}) is None


def test_clearing_canonical_values_overwrites_legacy_forms_and_blocks_stale_emission():
    from app.services.canonical_source import apply_canonical_update, resolve_energisa_effective_forms
    from app.services.location import SiteUpdate, invalidate, save_site
    from app.services.utility_modules.energisa_anexos.service import generate

    def fresh():
        project, cfg = fixture()
        project.uc_number = "124539"
        project.consumer_class = "B1 — Residencial"
        project.subgroup = "B1"
        project.grid_voltage = "127/220"
        project.installation_address = "Rua dos Testes, 46 - Centro, Presidente Prudente - SP"
        project.anonimizado_lgpd = False
        project.cliente = SimpleNamespace(decrypted_telefone="1899999999", decrypted_email="teste@example.org")
        project.canonical_data = {}
        project.homologation_config = {
            **cfg.model_dump(),
            "localizacao_v1": {
                "version": "v1",
                "address": project.installation_address,
                "uc": "124539",
                "points": {
                    "entrada": {
                        "lat": -22.120108,
                        "lon": -51.389942,
                        "source": "ajuste",
                        "confirm": True,
                        "warnings": [],
                    }
                },
            },
        }
        return project, cfg

    # 1) Limpar UC na fonte canônica bloqueia emissão XLSM e Anexo III (sem vazar "124539")
    p_uc, c_uc = fresh()
    apply_canonical_update(p_uc, {"uc_number": ""})
    eff_uc = resolve_energisa_effective_forms(p_uc, c_uc)
    assert eff_uc.uc_number == ""
    _, errs_uc = map_inputs(p_uc, eff_uc, "ESS")
    assert any("Solicitação C7" in e for e in errs_uc)
    for key in ("official_sheet", "official_compensation"):
        with pytest.raises(HTTPException) as exc:
            generate(p_uc, c_uc, "ESS", key)
        assert exc.value.status_code == 422

    # 2) Limpar contatos na fonte canônica apaga phone/mobile/email e applicant_phone/email
    p_ct, c_ct = fresh()
    apply_canonical_update(p_ct, {"contacts": {"phone": "", "mobile": "", "email": ""}})
    eff_ct = resolve_energisa_effective_forms(p_ct, c_ct)
    assert eff_ct.official_forms.phone == ""
    assert eff_ct.official_forms.mobile == ""
    assert eff_ct.official_forms.email == ""
    assert eff_ct.official_forms.applicant_phone == ""
    assert eff_ct.official_forms.applicant_email == ""
    _, errs_ct = map_inputs(p_ct, eff_ct, "ESS")
    for cell in ("C11", "C12", "I12", "C27", "G27"):
        assert any(f"Solicitação {cell}" in e for e in errs_ct), f"Faltou bloqueio {cell}: {errs_ct}"
    assert any("telefone" in e.lower() for e in compensation.checks(p_ct, eff_ct))
    for key in ("official_sheet", "official_compensation"):
        with pytest.raises(HTTPException) as exc:
            generate(p_ct, c_ct, "ESS", key)
        assert exc.value.status_code == 422

    # 3a) Limpar coordenada via location.invalidate(project)
    p_inv, c_inv = fresh()
    invalidate(p_inv)
    eff_inv = resolve_energisa_effective_forms(p_inv, c_inv)
    assert eff_inv.official_forms.entry_latitude is None
    assert eff_inv.official_forms.entry_longitude is None
    _, errs_inv = map_inputs(p_inv, eff_inv, "ESS")
    assert any("F19/H19/J19" in e for e in errs_inv)
    with pytest.raises(HTTPException) as exc:
        generate(p_inv, c_inv, "ESS", "official_sheet")
    assert exc.value.status_code == 422

    # 3b) Limpar coordenada via save_site(..., points={"entrada": None})
    p_ss, c_ss = fresh()
    save_site(p_ss, SiteUpdate(version="v1", uc="124539", points={"entrada": None}), "user")
    eff_ss = resolve_energisa_effective_forms(p_ss, c_ss)
    assert eff_ss.official_forms.entry_latitude is None
    assert eff_ss.official_forms.entry_longitude is None
    _, errs_ss = map_inputs(p_ss, eff_ss, "ESS")
    assert any("F19/H19/J19" in e for e in errs_ss)
    with pytest.raises(HTTPException) as exc:
        generate(p_ss, c_ss, "ESS", "official_sheet")
    assert exc.value.status_code == 422

    # 4) Limpar partes do endereço estruturado apaga cópia legada em official_forms
    p_ad, c_ad = fresh()
    apply_canonical_update(
        p_ad,
        {"installation_address_structured": {"street": "Rua Nova", "number": "", "district": "", "postal_code": ""}},
    )
    eff_ad = resolve_energisa_effective_forms(p_ad, c_ad)
    assert eff_ad.official_forms.street == "Rua Nova"
    assert eff_ad.official_forms.number == ""
    assert eff_ad.official_forms.district == ""
    assert eff_ad.official_forms.postal_code == ""
    _, errs_ad = map_inputs(p_ad, eff_ad, "ESS")
    for cell in ("C10", "E10", "K10"):
        assert any(f"Solicitação {cell}" in e for e in errs_ad), f"Faltou bloqueio {cell}: {errs_ad}"
    with pytest.raises(HTTPException) as exc:
        generate(p_ad, c_ad, "ESS", "official_sheet")
    assert exc.value.status_code == 422

    # 5) Limpar classe/subgrupo/tensão apaga cópia legada em cfg
    p_cl, c_cl = fresh()
    apply_canonical_update(p_cl, {"consumer_class": "", "subgroup": "", "grid_voltage": ""})
    eff_cl = resolve_energisa_effective_forms(p_cl, c_cl)
    assert eff_cl.consumer_class == ""
    assert eff_cl.subgroup == ""
    assert eff_cl.grid_voltage is None
    _, errs_cl = map_inputs(p_cl, eff_cl, "ESS")
    assert any("Solicitação I7" in e for e in errs_cl)
    assert any("Solicitação J15" in e for e in errs_cl)
    with pytest.raises(HTTPException) as exc:
        generate(p_cl, c_cl, "ESS", "official_sheet")
    assert exc.value.status_code == 422

