"""Perfis, limites elétricos e procedimento de conferência. Só usa dados sintéticos."""
import hashlib
import io
import json
import zipfile
from types import SimpleNamespace

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from app.schemas.homologation import HomologationConfigInput
from app.services.utility_modules import manifest_for, neoenergia
from app.services.utility_modules.neo_gd import documents, evidence, profiles, validation
from test_golden_elektro import client, _create_elektro, EXPORT_HEADERS
from _project_version import url_version_headers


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
        assert [s.id for s in manifest.subetapas] == [
            "neo_portal_gd",
            "neo_conferencia_docs",
            "neo_pendencias",
        ]
        field_ids = {c.id for c in manifest.campos}
        assert {
            "neo_ordem_disposicao",
            "neo_ordem_canal",
            "neo_ordem_referencia",
            "neo_ordem_data",
        } <= field_ids
        assert not ({
            "neo_carga_instalada_kw",
            "neo_bitola",
            "neo_demanda_kva",
            "neo_cnae",
            "neo_corrente_interrupcao_ka",
            "neo_tecnologia_conexao",
            "neo_fator_potencia",
            "neo_tipo_ramal",
        } & field_ids)


def survey():
    data = {k: True if t == "boolean" else "Conferido em campo"
            for k, (_, t) in (profiles.SCOPE_AND_TECH | profiles.METER_BREAKER_EVIDENCE | profiles.REVIEW).items()
            if k not in profiles.OPTIONAL}
    data.update(
        neo_escopo="BT convencional",
        neo_categoria="B1",
        neo_art_kw=10,
        neo_anti_s=2,
        neo_reconexao_s=180,
        neo_protecoes_78_conferidas=True,
        neo_ordem_disposicao="medidor_antes_disjuntor",
        neo_ordem_canal="E-mail oficial Neoenergia",
        neo_ordem_referencia="PROT-2026-01",
        neo_ordem_data="26/12/2026",
    )
    return data


@pytest.mark.parametrize("connection,grid,cat,breaker,load,kw", [
    ("Monofásico", "127/220", "M1", 63, 6, 5),
    ("Bifásico", "127/220", "B1", 63, 12, 10),
    ("Trifásico", "127/220", "T2", 100, 32, 25),
    ("Trifásico", "220/380", "T12", 125, 75, 75),
])
def test_faixas_tabela_3(connection, grid, cat, breaker, load, kw):
    del load
    data = dict(survey(), neo_categoria=cat, neo_art_kw=kw)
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
    ("neo_reconexao_s", 179), ("neo_anti_s", 2.1), ("neo_art_kw", 4),
    ("neo_quitacao", False), ("neo_reanexo", False), ("neo_conferencia", False),
    ("neo_diagrama", False), ("neo_protecoes_78_conferidas", False),
    ("neo_ordem_disposicao", ""), ("neo_ordem_canal", ""),
    ("neo_ordem_referencia", "ab"), ("neo_ordem_data", "2026-12-26"),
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
        return client.put(url + "/state", headers=url_version_headers(client, url + "/state"), json={"module_fields": values})
    assert save(neo_diagrama="false").status_code == 422
    assert save(neo_tipo_ramal="privado@example.net").status_code == 422
    assert save(neo_categoria="invalida").status_code == 422
    assert save(neo_demanda_kva="NaN").status_code == 422
    assert save(neo_art_kw="NaN").status_code == 422
    assert save(neo_etapa="Pronto para portal").status_code == 422
    assert save(neo_etapa="Devolutiva", neo_protocolo="123").status_code == 422
    response = save(**survey())
    assert response.status_code == 200, response.text
    flow = response.json()
    review = flow["neo_review"]
    digest = review["digest"]
    assert review["installed_kw"] > 0
    confirmed = client.put(url + "/state", headers=url_version_headers(client, url + "/state"), json={"neo_confirm_hash": digest})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["neo_review"]["record"]["actor"]
    tracked = save(neo_etapa="Protocolado", neo_protocolo="123").json()["neo_review"]
    assert tracked["record"] and tracked["events"][0]["neo_protocolo"] == "123"
    assert save(neo_diagrama=False).json()["neo_review"]["record"] is None
    assert client.put(url + "/state", headers=url_version_headers(client, url + "/state"), json={"neo_confirm_hash": digest}).status_code == 409


def test_dossie_separa_original_e_completo(client):
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json={"uc_number": "8800112233", "grid_voltage": "127/220",
                "inverter_phases": "L1-L2", "entrance_breaker_a": 63, "subgroup": "B1"})
    buffer = io.BytesIO()
    doc = Canvas(buffer)
    doc.drawString(80, 700, "Documento sintetico de teste")
    doc.save()
    data = buffer.getvalue()
    upload = url + "/guided-flow/upload/neo_simplificado"
    assert client.post(upload, headers=url_version_headers(client, upload), files={"file": ("../Modelo.pdf", data, "application/pdf")}).status_code == 422
    res = client.post(upload, headers=url_version_headers(client, upload), files={"file": ("Modelo Original.pdf", data, "application/pdf")})
    assert res.status_code == 200, res.text
    path = "Anexos/neo_simplificado/neo_simplificado.pdf"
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


def assert_no_private_text(raw, markers):
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(raw)).pages)
    assert not any(marker in text for marker in markers)


def test_versao_conferida_com_anexos_reais(client, monkeypatch):
    """Exercita o caminho positivo com PDFs e fotos sintéticos, sem afrouxar o gate do conselho."""
    from PIL import Image
    from test_art_evidence import pdf, upload

    res = client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json={
        "client_name": "Cliente Elektro Dourado", "client_document": "390.533.447-05",
        "installation_address": "Rua Boa Morte, 100 - Limeira - SP", "client_phone": "19999998888",
        "client_email": "projeto@example.org", "utility_company": "Neoenergia Elektro",
        "connection_type": "Bifásico", "tariff_brl_kwh": 0.91, "uc_number": "8800112233",
        "consumer_class": "B1 — Residencial", "subgroup": "B1", "grid_voltage": "127/220",
        "consumption_history": [{"month": "JAN/26", "kwh": 480}], "module_count_override": 8,
    })
    assert res.status_code == 201, res.text
    item = res.json()
    url = "/api/v1/projects/" + item["id"]
    res = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json={
        "uc_number": "8800112233", "grid_voltage": "127/220", "subgroup": "B1",
        "inverter_phases": "L1-L2", "entrance_breaker_a": 63})
    assert res.status_code == 200, res.text
    guided = url + "/guided-flow"
    values = dict(survey(), neo_art_kw=item["inverter_power_kw"], neo_ordem_referencia="REFPRIVADA123")
    res = client.put(guided + "/state", headers=url_version_headers(client, guided + "/state"), json={"latitude": "-22.5647", "longitude": "-47.4017",
                     "coordenada_confirmada": True, "module_fields": values})
    assert res.status_code == 200, res.text
    for kind, color in (("entrance_photo", "blue"), ("breaker_photo", "grey")):
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), color).save(buf, "PNG")
        res = client.post(url + "/homologation/photo/" + kind, headers=url_version_headers(client, url + "/homologation/photo/" + kind), files={"file": ("vista.png", buf.getvalue(), "image/png")})
        assert res.status_code == 200, res.text
    for kind in [*profiles.UPLOADS, "identificacao_titular"]:
        if kind == "neo_contrato":
            continue
        raw = pdf("Documento sintetico", kind)
        res = client.post(guided + "/upload/" + kind, headers=url_version_headers(client, guided + "/upload/" + kind), files={"file": (kind + ".pdf", raw, "application/pdf")})
        assert res.status_code == 200, res.text
    data = pdf("ART - CREA", "Numero da ART: TESTE", "Titular: Cliente Elektro Dourado")
    res = upload(client, url, data)
    assert res.status_code == 200, res.text
    review = client.put(url + "/art/config", headers=url_version_headers(client, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    approval = client.put(url + "/art/config", headers=url_version_headers(client, url + "/art/config"), json={"protocol_number": "TESTE",
        "review_sha256": hashlib.sha256(data).hexdigest(), "review_fingerprint": review["fingerprint"],
        "confirm_review": True})
    assert approval.status_code == 200, approval.text
    from app.services import storage_service

    reads = []
    read = storage_service.read_private_file_bytes

    def counted(key):
        reads.append(key)
        return read(key)

    monkeypatch.setattr(storage_service, "read_private_file_bytes", counted)
    flow = client.get(guided).json()
    assert flow["revisao_final"]["bloqueado_exportacao_pronto"]
    confirmed = client.put(guided + "/state", headers=url_version_headers(client, guided + "/state"), json={"neo_confirm_hash": flow["neo_review"]["digest"]})
    assert confirmed.status_code == 200, confirmed.text
    assert not reads
    assert confirmed.json()["neo_review"]["record"]["name"] == "Eng. Elektro"
    final = confirmed.json()["revisao_final"]
    assert not final["bloqueado_exportacao_pronto"], ([p["titulo"] for p in final["pendencias"]], final["motivos_pronto"])
    tracked = client.put(guided + "/state", headers=url_version_headers(client, guided + "/state"), json={"module_fields": {"neo_etapa": "Pronto para portal"}})
    assert tracked.status_code == 200, tracked.text
    private = ("PROTINTERNO", "DEVOLUCAOPRIVADA", "CORRECAOINTERNA", "privado@example.net",
               "REFPRIVADA123")
    tracked = client.put(guided + "/state", headers=url_version_headers(client, guided + "/state"), json={"module_fields": {
        "neo_etapa": "Correção", "neo_protocolo": private[0], "neo_devolutiva": private[1],
        "neo_correcao": private[2] + " " + private[3],
    }})
    assert tracked.status_code == 200, tracked.text
    event = tracked.json()["neo_review"]["events"][-1]
    assert event["neo_devolutiva"] == private[1] and event["id"]
    assert client.get(guided).json()["neo_review"]["events"][-1]["id"] == event["id"]
    public = client.get(url + "/homologation/manifest?export_mode=pronto").json()
    assert not any(marker in json.dumps(public) for marker in private)
    assert public["documents"]["neo_lista"] in flow["neo_review"]["documents"].values()
    assert "events" not in json.dumps(public)
    assert not reads
    for fmt in ("zip", "unified-pdf"):
        res = client.post(url + "/homologation/dossier/" + fmt + "?export_mode=pronto", headers=EXPORT_HEADERS)
        assert res.status_code == 200, res.text[:500]
        if fmt == "zip":
            with zipfile.ZipFile(io.BytesIO(res.content)) as package:
                drawing = package.read("03_Diagrama_Unifilar.dxf").decode()
                assert "ORDEM CONFERIDA" in drawing and "ORDEM PENDENTE" not in drawing
                assert flow["neo_review"]["digest"] in drawing
                manifest = json.loads(package.read("00_Manifesto_Dossie.json"))
                assert set(manifest) == {"review", "rules", "sources", "documents"}
                assert set(manifest["review"]) == {"digest", "at", "actor"}
                assert manifest["review"]["digest"] == flow["neo_review"]["digest"]
                assert "events" not in json.dumps(manifest)
                for name in package.namelist():
                    raw = package.read(name)
                    assert not any(marker.encode() in raw for marker in private)
                    if name.endswith(".pdf"):
                        assert_no_private_text(raw, private)
        else:
            assert_no_private_text(res.content, private)
            pages = [page.extract_text() for page in PdfReader(io.BytesIO(res.content)).pages]
            index = next(i for i, body in enumerate(pages) if "Manifesto de conferência" in body)
            assert "8800112233" not in "".join(pages[index:])
            assert "Usuário responsável" in "".join(pages[index:])
    assert any("/neo_lista/" in k for k in reads)
    def corrupt(key):
        return b"%PDF-invalid" if "/neo_lista/" in key else read(key)
    monkeypatch.setattr(storage_service, "read_private_file_bytes", corrupt)
    for fmt in ("zip", "unified-pdf"):
        res = client.post(url + "/homologation/dossier/" + fmt + "?export_mode=pronto", headers=EXPORT_HEADERS)
        assert res.status_code == 409 and "anexos" in res.text
    monkeypatch.setattr(storage_service, "read_private_file_bytes", read)
    changed = client.post(guided + "/upload/neo_lista", headers=url_version_headers(client, guided + "/upload/neo_lista"), files={"file": ("lista.pdf", pdf("Outra lista"), "application/pdf")})
    assert changed.status_code == 200
    flow = client.get(guided).json()
    assert flow["neo_review"]["record"] is None
    assert flow["revisao_final"]["bloqueado_exportacao_pronto"]


def test_arquivos_de_outro_projeto_e_repetidos(monkeypatch):
    from app.services import storage_service
    from test_art_evidence import pdf

    source = SimpleNamespace(client_document="39053344705", applicant=SimpleNamespace(role="titular"))
    uploads = {}
    project = SimpleNamespace(id="projeto", integrador_id="tenant",
                              homologation_config={"guided_flow": {"uploads": uploads}})
    data = pdf("Modelo")
    reads = []

    def read(key):
        reads.append(key)
        return data

    monkeypatch.setattr(storage_service, "read_private_file_bytes", read)
    for kind in ("neo_formulario", "neo_memorial", "neo_lista"):
        folder = "outro" if kind == "neo_lista" else "projeto"
        uploads[kind] = {"original_filename": "Oficial.pdf", "file_size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                         "storage_key": f"tenants/tenant/projetos/{folder}/{kind}/{'a' * 32}.pdf"}
    pending, index, _ = evidence.collect(project, source)
    assert len(index) == 1 and not reads
    pending, index, _ = evidence.collect(project, source, include_bytes=True)
    assert len(index) == 1 and len(reads) == 2
    assert all("outro" not in key for key in reads)
    assert any("repetido" in problem for problem in pending)
    assert any("Lista oficial" in problem for problem in pending)


def test_troca_dentro_do_grupo_preserva_uc_e_isola_modelos():
    from app.services.guided_flow_service import handle_utility_switch

    old = {"neo_formulario": {"storage_key": "anterior"}}
    state = {"module_fields": {validation.GROUP: survey()}, "neo_review": {"digest": "antigo"},
             "uploads": old, "neo_events": [{"neo_etapa": "Coleta"}]}
    project = SimpleNamespace(homologation_config={"uc_number": "123", "guided_flow": state})
    handle_utility_switch(project, "Neoenergia Elektro", "Neoenergia Brasília")
    updated = project.homologation_config["guided_flow"]
    assert not updated["uploads"] and not updated["module_fields"]
    assert not updated.get("neo_review") and not updated.get("neo_events")
    assert updated["neo_history"] == list(old.values())
    assert project.homologation_config["uc_number"] == "123"


@pytest.mark.parametrize("name", ["X" * 180 + ".pdf", "á" * 91 + ".pdf", "../abc.pdf", "x\\a.pdf",
                                  "NUL.pdf", "a.pdf:stream", "a\x00.pdf", "a\u202epdf", "a.pdf."])
def test_nome_inseguro(name):
    assert not evidence.safe_name(name)
    assert evidence.safe_name("Memorial São João (1).pdf")
