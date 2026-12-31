"""Modulação do fluxo e dos arquivos efetivamente entregues em estudo."""
import json
import re
from functools import cache
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from pypdf import PdfReader

from _entitlement_test_helper import DEFAULT_TEST_CNPJ
from _project_version import url_version_headers
from test_energisa_official_api import _prepared, account  # noqa: F401
from test_cpfl_validation import CREATE_HEADERS, EXPORT_HEADERS, api_client  # noqa: F401
from app.services import utility_modules as registry
from app.services.cad_reference import reference_entry
from app.services.normas_seed import utility_key_to_slug
from app.services.concessionarias_rules import get_concessionaria_rule

CASES = (
    "Energisa Sul-Sudeste", "CPFL Paulista", "CPFL Piratininga", "CPFL Santa Cruz", "RGE Sul",
    "Neoenergia Elektro", "Neoenergia Coelba", "Neoenergia Celpe", "Neoenergia Cosern",
    "Neoenergia Brasília", "Copel-DIS", "Enel SP", "EDP SP", "Cemig-D", "Equatorial GO",
)


@cache
def manifest(key):
    return registry.manifest_for(key, get_concessionaria_rule(key))


def uncovered(cases):
    registered = {manifest(key).identidade.id for key in registry.BY_NAME}
    registered.update(module.ID for module in registry.MODULES)
    return registered - {manifest(key).identidade.id for key in cases}


def test_all_manifests_covered():
    assert not uncovered(CASES)
    # Retirar um perfil, ainda que os demais do grupo continuem cobertos, deve falhar.
    without_elektro = set(CASES) - {"Neoenergia Elektro"}
    assert manifest("Neoenergia Elektro").identidade.id in uncovered(without_elektro)


def contents(name, data):
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    if suffix in {".xlsx", ".xlsm", ".docx"}:
        with ZipFile(BytesIO(data)) as office:
            return "\n".join(" ".join(ElementTree.fromstring(office.read(part)).itertext())
                             for part in office.namelist() if part.endswith(".xml"))
    if suffix in {".txt", ".json", ".csv", ".dxf", ".svg", ".html"}:
        return data.decode("utf-8-sig")
    pytest.fail(f"Formato sem leitor na trava de modulação: {suffix}")


@pytest.mark.parametrize("key", CASES)
def test_study_isolation(key, api_client):
    create_study(key, api_client)


def create_study(key, api_client, uc="400123456"):
    profile = api_client.put("/api/v1/profile", json={
        "company_name": "Integradora Sintética", "cnpj": DEFAULT_TEST_CNPJ,
        "phone": "19000000000", "address": "Campinas - SP", "engineer_name": "RT Sintético",
        "professional_title": "Engenheiro Eletricista", "registration_number": "CREA-SP 5069123456",
        "rnp": "2614123456",
    })
    assert profile.status_code == 200
    slug = utility_key_to_slug(key)
    phase = "Trifásico" if reference_entry(slug, "Bifásico").get("grid_voltage") == "220/380" else "Bifásico"
    entry = reference_entry(slug, phase)
    result = api_client.post("/api/v1/projects", headers=CREATE_HEADERS, json={
        "client_name": "Titular Sintético", "client_document": "390.533.447-05",
        "installation_address": "Rua Exemplo, 100 - Campinas - SP",
        "utility_company": key, "connection_type": phase, "tariff_brl_kwh": 0.9,
        "consumption_history": [{"month": "JAN/26", "kwh": 450}], "module_count_override": 8,
    })
    assert result.status_code == 201
    root = f"/api/v1/projects/{result.json()['id']}"
    url = root + "/homologation/config"
    config = {
        "uc_number": uc, "grid_voltage": "127/220", "inverter_phases": "L1-L2",
        "entrance_breaker_a": 63,
    }
    config.update({k: v for k, v in entry.items() if k in config or k == "generation_installed"})
    saved = api_client.put(url, headers=url_version_headers(api_client, url), json=config)
    assert saved.status_code == 200
    return check_package(key, api_client, root)


def test_ess_official_package(account):
    client, root = _prepared(account)
    check_package("Energisa Sul-Sudeste", client, root, official=True)


def check_package(key, api_client, root, *, official=False):
    flow = api_client.get(root + "/guided-flow").json()
    assert flow["manifesto"]["identidade"]["id"] == manifest(key).identidade.id
    result = api_client.post(root + "/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert result.status_code == 200, result.text[:350]
    parts = {"fluxo": json.dumps({k: v for k, v in flow.items() if v is not None}, ensure_ascii=False)}
    with ZipFile(BytesIO(result.content)) as archive:
        assert archive.testzip() is None
        for name in archive.namelist():
            parts[name] = name + "\n" + contents(name, archive.read(name))
    assert "00_Manifesto_Dossie.json" in parts
    assert any(name.endswith(".pdf") for name in parts)
    if official:
        assert any(name.endswith(".xlsm") for name in parts)
        assert "NDU 013" in parts["00_Manifesto_Dossie.json"]
    if key.startswith("CPFL "):
        assert any(name.endswith(".docx") for name in parts)
        assert any(name.endswith(".xlsx") for name in parts)
    if key == "RGE Sul":
        assert not any(kind.startswith("cpfl_") for kind in flow["uploads"])
        assert {step["id"] for step in flow["subetapas_avaliadas"]} == {"cpfl_rge_estudo"}
    bad = leaks(key, parts)
    assert not bad, bad
    return flow, parts


def test_paulista_preserves_sp_after_rge(api_client):
    from app.services.utility_modules.cpfl_gd import CPFL_UPLOADS, FILES
    from app.services.utility_modules.cpfl_gd.profiles import G2_CURRENCY_WARNING

    # Mesma sessão e ordem deliberada. Asserções nos retornos da API, sem usar
    # o cache de manifestos da matriz como fonte do resultado esperado.
    rge, rs_files = create_study("RGE Sul", api_client)
    assert G2_CURRENCY_WARNING not in json.dumps(rge["manifesto"], ensure_ascii=False)
    assert set(FILES.values()).isdisjoint(rs_files)

    flow, files = create_study("CPFL Paulista", api_client, uc="400123457")
    spec = flow["manifesto"]
    steps = {step["id"]: step for step in spec["subetapas"]}
    docs = {doc["id"] for doc in spec["documentos"]}
    for suffix in ("e", "f", "g2"):
        doc_id = f"cpfl_anexo_{suffix}_doc"
        assert doc_id in docs
        assert doc_id in steps[f"cpfl_anexo_{suffix[0]}"]["documentos_ids"]
    assert G2_CURRENCY_WARNING in steps["cpfl_anexo_g"]["observacoes_norma"]
    assert {FILES["anexo_e"], FILES["anexo_f"]} <= files.keys()
    assert FILES["anexo_g2"] not in files  # Autoconsumo local, sem alteração de rateio.
    uploads = steps["cpfl_complementares"]["uploads_ids"]
    assert set(CPFL_UPLOADS) <= set(uploads) <= flow["uploads"].keys()
    rules = {rule["codigo"]: rule for rule in spec["validacoes"]}
    assert rules["CPFL_ANEXO_H_LIMITE"]["subetapa_destino"] == "cpfl_anexo_f"
    assert rules["CPFL_AFCI_INMETRO_NBR"]["campo_destino"] == "cpfl_afci_verificado"


def normalize(value):
    return " " + re.sub(r"[\W_]+", " ", value.casefold()).strip() + " "


def markers(key):
    spec = manifest(key)
    yield key
    if registry.module_for(key):
        yield spec.identidade.id.split("/")[0]
    for norm in spec.identidade.normas:
        yield re.split(r" v[0-9]| \(", norm.codigo)[0]
        yield from re.findall(r"GED \d+", norm.codigo)
    for doc in spec.documentos:
        yield doc.id
        # Anexo I da REN e Anexo C da placa CPFL não identificam um único módulo.
        if doc.id.startswith("cpfl_anexo_"):
            yield from re.findall(r"\bAnexo [A-Z]\b", doc.anexo_correspondente)
    for field in spec.campos:
        if not field.canonico:
            yield field.id
            if len(field.rotulo) > 30:
                yield field.rotulo
    for item in spec.escopo.fora_de_escopo:
        if len(item.descricao) > 30:
            yield item.descricao
    for rule in spec.validacoes:
        yield rule.titulo
        if len(rule.descricao) > 65:
            yield rule.descricao


def leaks(key, parts):
    own = {normalize(m) for m in markers(key)}
    foreign = {normalize(m) for other in CASES if other != key for m in markers(other)} - own
    found = {}
    for name, value in parts.items():
        # O cadastro da Equatorial GO menciona legitimamente a antiga Enel GO.
        text = normalize(value)
        if key == "Equatorial GO":
            text = text.replace(" antiga enel go celg ", " ")
        bad = sorted(m.strip() for m in foreign if len(m) > 4 and m in text)
        if bad:
            found[name] = bad
    return found


def test_planted_foreign_markers():
    cpfl = manifest("CPFL Paulista")
    neo = manifest("Neoenergia Elektro")
    energisa = manifest("Energisa Sul-Sudeste")
    planted = {
        "norma": energisa.identidade.normas[0].codigo,
        "campo": next(field.id for field in neo.campos if not field.canonico),
        "exigência": cpfl.validacoes[0].titulo,
        **{doc.id: doc.anexo_correspondente for doc in cpfl.documentos if doc.id.startswith("cpfl_anexo_")},
    }
    assert set(leaks("Copel-DIS", planted)) == set(planted)
    assert not leaks("Neoenergia Elektro", {"norma comum": neo.identidade.normas[0].codigo})
