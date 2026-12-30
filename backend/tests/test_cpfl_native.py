"""Prova no OOXML entregue. Todos os dados são sintéticos."""
from io import BytesIO
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import openpyxl
import pytest
from fastapi import HTTPException
from _project_version import url_version_headers
from test_cpfl_validation import CREATE_HEADERS, EXPORT_HEADERS, api_client  # noqa: F401

from app.services.utility_modules.cpfl_gd import ASSETS_DIR, FILES
from app.services.utility_modules.cpfl_gd.forms import (
    W, W14, fill_anexo_e, fill_anexo_f, fill_anexo_g1, fill_anexo_g2,
)


@pytest.fixture
def project():
    return SimpleNamespace(
        client_name="=1+1", client_document="390.533.447-05",
        installation_address="Rua Exemplo, 5 - Campinas - SP 13010-000",
        client_email="teste@example.org", client_phone="19999999999",
        utility_company="CPFL Paulista", connection_type="Bifásico",
        system_power_kwp=4.125, inverter_power_kw=5, module_count=11,
        inverter_model="SOL-5 X", sizing_details={
            "module_model": "FV-375 Y", "module_brand": "Nova Solar",
            "inverter_brand": "Marca Dupla", "nominal_voltage_v": 220,
            "inverter_quantity": 1, "estimated_roof_area_m2": 31,
        }, art_config={}, homologation_config={"uc_number": "000132", "entrance_breaker_a": 63},
    )


def word(kind, data):
    with ZipFile(ASSETS_DIR / FILES[kind]) as original, ZipFile(BytesIO(data)) as output:
        assert original.namelist() == output.namelist()
        for name in original.namelist():
            if name != "word/document.xml":
                assert original.read(name) == output.read(name)
        root = ET.fromstring(output.read("word/document.xml"))
        source = ET.fromstring(original.read("word/document.xml"))
        for tag in ("tbl", "tr", "tc", "sdt", "fldChar", "sectPr"):
            assert len(list(root.iter(W + tag))) == len(list(source.iter(W + tag)))
        return root.find(W + "body")


def row_text(row):
    return "".join(t.text or "" for t in row.iter(W + "t"))


def test_e_only_explicit_choices_exact_power_and_date(project):
    def render(extra):
        body = word("anexo_e", fill_anexo_e(project, project.homologation_config, None, extra))
        return body.find(W + "tbl").findall(W + "tr")

    rows = render({})
    for i in (32, 33, 34, 35, 37):
        assert rows[i].find(".//" + W14 + "checked").get(W14 + "val") == "0"
    rows = render({"cpfl_e_41": True, "cpfl_e_44": True, "cpfl_e_46": True,
                   "cpfl_local_assinatura": "Limeira", "cpfl_data_assinatura": "2026-12-29"})
    assert "000132" in row_text(rows[2])
    assert "4,125" in row_text(rows[14])
    assert all(s in row_text(rows[16]) for s in ("Marca Dupla", "SOL-5 X", "220 V", "5,00 kW"))
    assert all("☒" in row_text(rows[i]) for i in (32, 35, 37))
    assert all("☐" in row_text(rows[i]) for i in (33, 34))
    assert "Limeira" in row_text(rows[42]) and "29/12/2026" in row_text(rows[42])
    assert "Limeira" not in row_text(rows[48])


def spreadsheet(kind, data):
    part = "xl/worksheets/sheet1.xml"
    with ZipFile(ASSETS_DIR / FILES[kind]) as original, ZipFile(BytesIO(data)) as output:
        assert original.namelist() == output.namelist()
        for name in original.namelist():
            if name != part:
                assert original.read(name) == output.read(name)
        old, new = (ET.fromstring(z.read(part)) for z in (original, output))
        for tag in ("mergeCells", "extLst", "dataValidations", "pageSetup", "cols"):
            before = old.find("{*}" + tag)
            if before is not None:
                assert ET.tostring(before) == ET.tostring(new.find("{*}" + tag))
    return openpyxl.load_workbook(BytesIO(data)).active


def test_f_preserves_validation_and_literal_values_without_guesses(project):
    cfg = project.homologation_config
    ws = spreadsheet("anexo_f", fill_anexo_f(project, cfg, None))
    assert ws["B4"].data_type == "s" and ws["B4"].value == "=1+1"
    assert all(ws[key].value is None for key in ("B14", "B24", "B25", "B26", "C63"))
    extra = {"cpfl_outorga": "SIM", "cpfl_ceg": "001", "cpfl_ato": "007",
             "cpfl_usina": "Teste", "cpfl_ano_ato": "2025", "cpfl_categoria_ged13": "B1",
             "cpfl_tipo_atendimento": "Aéreo", "cpfl_secao": "16 mm²", "cpfl_caixa": "Caixa X",
             "cpfl_carga_kw": "7,2", "cpfl_area_m2": "22,5", "cpfl_data_operacao": "2027-02-01"}
    ws = spreadsheet("anexo_f", fill_anexo_f(project, cfg, None, extra))
    assert [ws[f"B{i}"].value for i in range(14, 19)] == ["SIM", "001", "007", "Teste", "2025"]
    assert [ws[f"B{i}"].value for i in range(21, 28)] == ["B1", "Aéreo", "Bifásico", "16 mm²", "Caixa X", 7.2, 63]
    for col in "CD":
        assert [ws[f"{col}{i}"].value for i in range(60, 70)] == [
            11, "Nova Solar", "FV-375 Y", 22.5, 1, "Marca Dupla", "SOL-5 X", 4.125, 5, "01/02/2027",
        ]


def allocations(n):
    return {"credit_allocations": [{"uc_number": f"005{i:03}", "percentage": 1 if i else 101-n}
                                   for i in range(n)]}


def test_g1_last_cell_and_live_formula(project):
    data = fill_anexo_g1(project, allocations(88))
    ws = spreadsheet("anexo_g1", data)
    assert [ws[key].value for key in ("B3", "A7", "B7", "C7", "C50", "D50", "D51")] == [
        "000132", "005000", 13, "005044", "005087", 1, "=SUM(B7:B50,D7:D50)",
    ]
    assert openpyxl.load_workbook(BytesIO(data), data_only=True).active["D51"].value == 100


@pytest.mark.parametrize("fill,n", [(fill_anexo_g1, 89), (fill_anexo_g2, 21)])
def test_rateio_never_truncates_or_rounds(project, fill, n):
    for cfg in [allocations(n), {"credit_allocations": [{"uc_number": "999", "percentage": 99.9999}]},
                {"credit_allocations": [{"uc_number": "999", "percentage": 50}]*2}]:
        with pytest.raises(HTTPException) as exc:
            fill(project, cfg)
        assert exc.value.status_code == 422


def test_g2_last_row_no_fake_signature_or_cnpj_as_cpf(project):
    project.client_document = "12.345.678/0001-95"
    body = word("anexo_g2", fill_anexo_g2(project, allocations(20)))
    tables = body.findall(W + "tbl")
    assert "000132" in row_text(tables[0])
    assert "005019" in row_text(tables[1]) and "1,0000" in row_text(tables[1])
    fields = [row_text(p) for p in body.findall(W + "p") if "FORMTEXT" in "".join(p.itertext())]
    assert "=1+1" in fields[0] and project.client_document in fields[1]
    assert "=1+1" not in fields[3] and project.client_document not in fields[5]


@pytest.fixture
def native_api(api_client):
    client = api_client
    response = client.post("/api/v1/projects", headers=CREATE_HEADERS, json={
        "client_name": "Titular Exemplo", "client_document": "390.533.447-05",
        "installation_address": "Campinas - SP", "utility_company": "CPFL Paulista",
        "connection_type": "Bifásico", "tariff_brl_kwh": 0.9, "module_count_override": 8,
        "consumption_history": [{"month": "JAN/26", "kwh": 450}],
    })
    root = f"/api/v1/projects/{response.json()['id']}"
    cfg = {
        "uc_number": "400123456", "grid_voltage": "127/220", "inverter_phases": "L1-L2",
        "entrance_breaker_a": 63, "remote_self_consumption": True, "credit_allocations": [
            {"uc_number": "400999222", "holder_name": "Titular Exemplo", "percentage": 100.0,
             "document": "390.533.447-05"}],
    }
    assert client.put(root + "/homologation/config", headers=url_version_headers(client, root), json=cfg).status_code == 200
    return client, root


def test_cpfl_download_matches_zip_and_saved_fields(native_api):
    client, root = native_api
    flow = client.get(root + "/guided-flow").json()
    checklist = {v["doc_kind"]: v for v in flow["cpfl_portal"]["checklist_anexos"]}
    assert "declaração 4.4" in checklist["cpfl_anexo_e"]["nota"]
    assert "área dos arranjos" in checklist["cpfl_anexo_f"]["nota"]
    assert checklist["cpfl_anexo_e"]["status"] == "pendente"
    assert flow["revisao_final"]["apto_para_protocolo"] is False
    fields = {f["id"] for sub in flow["subetapas_avaliadas"] for f in sub["campos"]}
    assert {"cpfl_e_44", "cpfl_outorga", "cpfl_area_m2"} <= fields
    assert not {"cpfl_ceg", "cpfl_cpf_signatario"} & fields

    for change, key in ((False, "anexo_g1"), (True, "anexo_g2")):
        res = client.put(root + "/guided-flow/state", headers=url_version_headers(client, root), json={
            "credit_change_requested": change,
            "module_fields": {"cpfl_area_m2": "19,25", "cpfl_e_44": True, "cpfl_outorga": "SIM",
                              "cpfl_beneficiarias_mesma_concessao": True},
        })
        assert res.status_code == 200, res.text[:240]
        saved = client.get(root + "/guided-flow").json()
        assert "cpfl_ceg" in {f["id"] for sub in saved["subetapas_avaliadas"] for f in sub["campos"]}
        files = {}
        for kind in ("anexo_e", "anexo_f", key):
            res = client.post(root + "/homologation/document/cpfl_" + kind, headers=EXPORT_HEADERS)
            assert res.status_code == 200, res.text[:240]
            files[kind] = res.content
        rows = word("anexo_e", files["anexo_e"]).find(W + "tbl").findall(W + "tr")
        assert "400123456" in row_text(rows[2]) and "☒" in row_text(rows[35])
        ws = spreadsheet("anexo_f", files["anexo_f"])
        assert (ws["B6"].value, ws["C63"].value, ws["B14"].value) == ("400123456", 19.25, "SIM")
        if change:
            assert "400999222" in row_text(word(key, files[key]))
        else:
            assert spreadsheet(key, files[key])["A7"].value == "400999222"
        result = client.post(root + "/homologation/dossier/zip", headers=EXPORT_HEADERS)
        assert result.status_code == 200, result.text[:240]
        with ZipFile(BytesIO(result.content)) as z:
            for kind, data in files.items():
                assert z.read(FILES[kind]) == data
            assert FILES["anexo_g1" if change else "anexo_g2"] not in z.namelist()
            assert "declaração 4.6" in z.read("00_Pendencias.txt").decode()


def test_no_unsaved_or_unsupported_cpfl_fallback(native_api):
    client, root = native_api
    paths = ("document/cpfl_anexo_f", "dossier/zip")
    for path in paths:
        res = client.post(root + "/homologation/" + path, headers=EXPORT_HEADERS, json={"entrance_breaker_a": 50})
        assert res.status_code == 422 and "salv" in res.text.lower()
    res = client.put(root + "/guided-flow/state", headers=url_version_headers(client, root),
                     json={"module_fields": {"cpfl_enquadramento": "expansao_aumento"}})
    assert res.status_code == 200
    for path in paths:
        res = client.post(root + "/homologation/" + path, headers=EXPORT_HEADERS)
        assert res.status_code == 422 and "expansão" in res.text.lower(), res.status_code


@pytest.mark.parametrize("field", ["uc_number", "inverter_model", "registration_number", "credit_change_requested"])
def test_saved_cpfl_document_expires(field):
    from app.services.guided_flow_service import record_artifact_generation, compute_base_fingerprint
    from test_energisa_golden_matrix import _base_project, _profile

    project, *_ = _base_project()
    project.utility_company = "CPFL Paulista"
    profile = _profile()
    for kind in ("anexo_e", "anexo_f", "anexo_g1", "anexo_g2"):
        record_artifact_generation(project, profile, "documento_cpfl_" + kind)
    flow = project.homologation_config["guided_flow"]
    if field == "registration_number":
        profile.registration_number = "OUTRO-RT"
    elif field == "credit_change_requested":
        flow[field] = True
    else:
        setattr(project, field, "99887" if field == "uc_number" else "OUTRO-INV")
    fp = compute_base_fingerprint(project, profile)
    assert all(flow["generated_fingerprints"]["documento_cpfl_" + kind] != fp
               for kind in ("anexo_e", "anexo_f", "anexo_g1", "anexo_g2"))


def test_representative_and_holder_are_not_interchangeable(project):
    project.technical_profile = SimpleNamespace(engineer_name="RT Sintético", phone="19990000001", email="rt@example.org")
    project.canonical_data = {
        "applicant_role": "rt", "contacts": {"phone": "19990000002", "email": "titular@example.org"},
        "installation_address_structured": {"city": "Campinas", "postal_code": "13010-000", "street": "Rua Exemplo"},
        "loads": [{"name": "Motor", "quantity": 2, "watts": 1100, "factor": 0.4}],
    }
    cfg = project.homologation_config
    fields = {"cpfl_endereco_titular": "instalacao", "cpfl_carga_kw": "99", "cpfl_cpf_signatario": "11111111111"}
    cfg["guided_flow"] = {"module_fields": {"cpfl/ged-15303-v13": fields}}
    e = word("anexo_e", fill_anexo_e(project, cfg, project.technical_profile))
    rows = e.find(W + "tbl").findall(W + "tr")
    assert "RT Sintético" in row_text(rows[39])
    assert "rt@example.org" in row_text(rows[40]) and "titular@" not in row_text(rows[40])
    ws = spreadsheet("anexo_f", fill_anexo_f(project, cfg, None, coords_bundle={
        "confirmada": False, "decimal": {"latitude": -22.99, "longitude": -47.01},
    }))
    assert [ws[f"B{i}"].value for i in range(7, 14)] == [
        project.installation_address, "13010-000", "Campinas", None, None, "19990000002", "titular@example.org",
    ]
    assert ws["B26"].value == 2.2
    g2 = word("anexo_g2", fill_anexo_g2(project, allocations(1)))
    assert "11111111111" not in row_text(g2)
    assert "RT Sintético" in row_text(g2)


@pytest.mark.parametrize("kind", ["anexo_e", "anexo_f"])
def test_no_invalid_xml_from_user_inputs(project, kind):
    project.client_name = "Nome\x07 inválido"
    fill = fill_anexo_e if kind == "anexo_e" else fill_anexo_f
    with pytest.raises(HTTPException, match="CPFL_CAMPO_INVALIDO") as exc:
        fill(project, project.homologation_config, None)
    assert exc.value.status_code == 422 and "Nome" not in exc.value.detail


def test_four_decimals_only_in_g2(project):
    cfg = allocations(2)
    for row, value in zip(cfg["credit_allocations"], (33.3333, 66.6667)):
        row["percentage"] = value
    with pytest.raises(HTTPException, match="2 casas decimais"):
        fill_anexo_g1(project, cfg)
    table = word("anexo_g2", fill_anexo_g2(project, cfg)).findall(W + "tbl")[1]
    assert all(v in row_text(table) for v in ("33,3333", "66,6667"))


@pytest.mark.parametrize("code", ["CPFL-P", "CPFL-PIR", "CPFL-SC"])
def test_sp_questions_stay_in_documents_without_portal_reentry(code):
    from app.services.utility_modules.cpfl import manifest_for_code

    manifest = manifest_for_code(code)
    keys = {f.id for f in manifest.campos if f.editavel}
    assert {"cpfl_outorga", "cpfl_e_46", "cpfl_area_m2"} <= keys
    assert "cpfl_area_m2" not in {f.id for f in manifest_for_code("RGE").campos}
    body = manifest.model_dump_json().lower()
    assert "preencher os dados estruturados" not in body
    assert "preencher dados da uc" not in body
    assert "transcrição em nova aba" not in body
    assert "pacote de estudo/revisão completo" not in body
