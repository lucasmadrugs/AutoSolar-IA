"""Perfis, limites elétricos e procedimento de conferência. Só usa dados sintéticos."""
import hashlib
import io
import json
import zipfile
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from app.schemas.homologation import HomologationConfigInput
from app.services.utility_modules import manifest_for, neoenergia
from app.services.utility_modules.neo_gd import documents, evidence, profiles, validation
from test_golden_elektro import client, _create_elektro, EXPORT_HEADERS


@pytest.mark.parametrize("name,code", neoenergia.CODES.items())
def test_perfil_local(name, code):
    manifest = manifest_for(name)
    assert manifest.identidade.id == manifest_for(code).identidade.id
    assert manifest.protocolo.portal_url == profiles.PROFILES[code].portal
    assert len({p.portal for p in profiles.PROFILES.values()}) == 5
    if code != profiles.ELEKTRO:
        assert manifest.identidade.status_modulo == "estacionado"
        assert not manifest.campos and not manifest.documentos
        assert "elektro" not in manifest.protocolo.portal_url
        result = {"sigla_distribuidora": code}
        evidence.evaluate(result, *([None] * 9))
        assert not result["apto_para_protocolo"] and result["neo_pending"]
    else:
        optional = {c.id for c in manifest.campos if not c.obrigatorio_quando}
        assert {"neo_cnae", "neo_corrente_interrupcao_ka", "neo_tecnologia_conexao"} <= optional


def survey():
    data = {k: True if t == "boolean" else "Conferido em campo"
            for k, (_, t) in (profiles.SURVEY | profiles.TECHNICAL | profiles.REVIEW).items()
            if k not in profiles.OPTIONAL}
    data.update(neo_escopo="BT convencional", neo_categoria="B1", neo_email=True,
                neo_carga_instalada_kw="12,5", neo_carga_cadastro=12.5, neo_bitola=16,
                neo_tipo_ramal="aereo", neo_fator_potencia="0,92", neo_art_kw=10,
                neo_anti_s=2, neo_reconexao_s=180, neo_fim="01/02/2027",
                neo_protecoes_78_conferidas=True, neo_declaracoes_portal_gd=True)
    return data


@pytest.mark.parametrize("connection,grid,cat,breaker,load,kw", [
    ("Monofásico", "127/220", "M1", 63, 6, 5),
    ("Bifásico", "127/220", "B1", 63, 12, 10),
    ("Trifásico", "127/220", "T2", 100, 32, 25),
    ("Trifásico", "220/380", "T12", 125, 75, 75),
])
def test_faixas_tabela_3(connection, grid, cat, breaker, load, kw):
    data = dict(survey(), neo_categoria=cat, neo_art_kw=kw, neo_demanda_kva=load,
                neo_carga_cadastro=load, neo_carga_instalada_kw=load)
    cfg = HomologationConfigInput(grid_voltage=grid, entrance_breaker_a=breaker)
    def check():
        return validation.technical_errors(data, cfg, connection, kw, kw, kw, 0)
    if kw > 10:
        assert any("certificado" in e for e in check())
        data["neo_criterio_certificado"] = "Fonte conferida pelo RT"
    assert check() == []
    cfg.entrance_breaker_a = 20
    assert any("disjuntor" in e for e in check())


@pytest.mark.parametrize("key,value", [
    ("neo_fatura", False), ("neo_email", False), ("neo_carga_cadastro", 8),
    ("neo_padrao", False), ("neo_placa", False), ("neo_acesso", False),
    ("neo_reconexao_s", 179), ("neo_anti_s", 2.1), ("neo_art_kw", 4),
    ("neo_terra", ""), ("neo_dps", ""), ("neo_gpv", ""), ("neo_quitacao", False),
    ("neo_reanexo", False), ("neo_ordem", ""), ("neo_diagrama", False),
])
def test_impedimentos(key, value):
    cfg = HomologationConfigInput(grid_voltage="127/220", entrance_breaker_a=63)
    def check(data, available=11, imbalance=0):
        return validation.technical_errors(data, cfg, "Bifásico", 11, 10, available, imbalance)
    assert not check(survey())
    assert check({**survey(), key: value})
    assert check(survey(), available=9)
    assert check(survey(), imbalance=63)
    assert not check(dict(survey(), neo_desequilibrio="Decisão RT"), imbalance=63)


@pytest.mark.parametrize("reason", profiles.SPECIAL)
def test_especiais_e_rede_excepcional(reason):
    values = {"neo_escopo": reason}
    project = SimpleNamespace(installation_address="São João da Boa Vista - SP", sizing_details={},
                              homologation_config={"guided_flow": {"module_fields": values}})
    assert validation.extra_scope(project, profiles.ELEKTRO, {})
    assert not validation.exceptional_grid(project, "220/380")
    values["neo_rede_excecao"] = "Consulta de rede da UC"
    assert validation.exceptional_grid(project, "220/380")
    project.installation_address = "Limeira"
    assert not validation.exceptional_grid(project, "220/380")


def test_rateio():
    row = dict(document="39053344705", holder_name="Pessoa Teste", address="Rua A", percentage=50)
    cfg = HomologationConfigInput(remote_self_consumption=True,
        credit_allocations=[dict(row, uc_number="123"), dict(row, uc_number="456")])
    def check():
        return validation.rateio_errors(cfg, "390.533.447-05", "999")
    assert not check()
    cfg.credit_allocations[1].percentage = 49.99
    assert check()
    cfg.credit_allocations[1].percentage = 50
    cfg.credit_allocations[1].document = "11111111111"
    assert check()
    cfg.credit_allocations[1].uc_number = "123"
    assert len(check()) == 2


def test_revisao_vinculada_e_acompanhamento(client):
    url = "/api/v1/projects/" + _create_elektro(client)["id"] + "/guided-flow"
    def save(**values):
        return client.put(url + "/state", json={"module_fields": values})
    assert save(neo_diagrama="false").status_code == 422
    assert save(neo_demanda_kva="NaN").status_code == 422
    assert save(neo_etapa="Pronto para portal").status_code == 422
    assert save(neo_etapa="Devolutiva", neo_protocolo="123").status_code == 422
    response = save(**survey())
    assert response.status_code == 200, response.text
    flow = response.json()
    review = flow["neo_review"]
    digest = review["digest"]
    assert review["installed_kw"] > 0
    confirmed = client.put(url + "/state", json={"neo_confirm_hash": digest})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["neo_review"]["record"]["actor"]
    tracked = save(neo_etapa="Protocolado", neo_protocolo="123").json()["neo_review"]
    assert tracked["record"] and tracked["events"][0]["neo_protocolo"] == "123"
    assert save(neo_placa=False).json()["neo_review"]["record"] is None
    assert client.put(url + "/state", json={"neo_confirm_hash": digest}).status_code == 409


def test_dossie_separa_original_e_completo(client):
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    client.put(url + "/homologation/config", json={"uc_number": "8800112233", "grid_voltage": "127/220",
                "inverter_phases": "L1-L2", "entrance_breaker_a": 63, "subgroup": "B1"})
    buffer = io.BytesIO()
    doc = Canvas(buffer)
    doc.drawString(80, 700, "Documento sintetico de teste")
    doc.save()
    data = buffer.getvalue()
    upload = url + "/guided-flow/upload/neo_simplificado"
    assert client.post(upload, files={"file": ("../Modelo.pdf", data, "application/pdf")}).status_code == 422
    res = client.post(upload, files={"file": ("Modelo Original.pdf", data, "application/pdf")})
    assert res.status_code == 200, res.text
    path = "Anexos/neo_simplificado/Modelo Original.pdf"
    flow = client.get(url + "/guided-flow").json()
    assert flow["neo_review"]["documents"][path] == hashlib.sha256(data).hexdigest()
    assert not flow["revisao_final"]["apto_para_protocolo"]
    for fmt in ("zip", "unified-pdf"):
        route = url + "/homologation/dossier/" + fmt
        assert client.post(route + "?export_mode=pronto", headers=EXPORT_HEADERS).status_code == 422
        result = client.post(route, headers=EXPORT_HEADERS)
        assert result.status_code == 200, result.text[:500]
        if fmt == "zip":
            with zipfile.ZipFile(io.BytesIO(result.content)) as package:
                assert package.read(path) == data
                assert package.read("03_Diagrama_Unifilar.dxf")
                assert package.read(documents.REPORT).startswith(b"%PDF-")
                manifest = json.loads(package.read("00_Manifesto_Dossie.json"))
                assert manifest["templates"]["sources"]["030"]["sha256"] == profiles.SOURCES["030"]["sha256"]
                assert manifest["readiness_reasons"]
        else:
            reader = PdfReader(io.BytesIO(result.content))
            assert "SHA-256" in reader.pages[-1].extract_text() or any(
                "Manifesto de conferência" in page.extract_text() for page in reader.pages)
