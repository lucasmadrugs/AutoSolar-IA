"""Somente PDFs sintéticos. A conferência interna nunca autentica o conselho."""

import hashlib
import io
import json
import zipfile

import pytest
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy.orm import Session

from app.models.project import Project
from test_dossier_crosscheck_manifest import env, _create_ess_project, EXPORT_HEADERS


def pdf(*lines):
    stream = io.BytesIO()
    doc = Canvas(stream)
    for i, line in enumerate(lines):
        doc.drawString(40, 800 - 22 * i, line)
    doc.save()
    return stream.getvalue()


@pytest.fixture
def project(env):
    client, engine = env
    item = _create_ess_project(client)
    url = "/api/v1/projects/" + item["id"]
    return client, engine, url


def upload(client, url, raw):
    return client.post(
        url + "/guided-flow/upload/art_assinada", files={"file": ("teste.pdf", raw, "application/pdf")}
    )


def test_no_generated_art_or_invented_terms(project):
    c, _, url = project
    draft = c.get(url + "/art").json()
    assert draft["review"]["state"] == "ausente"
    assert draft["start_date"] == draft["expected_end_date"] == ""
    assert not draft["contract_value_brl"]
    assert draft["client_site"]["uc_number"] == c.get(url).json()["homologation_config"]["uc_number"]
    assert draft["quantification"]["voltage_level"] == "127/220"
    assert c.post(url + "/art/pdf").status_code in (404, 405, 410)
    assert (
        c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]["state"] == "ausente"
    )
    r = c.post(url + "/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert r.status_code == 422 and "ART/TRT" in r.text


def test_real_attachment_manifest_and_integrity(project, caplog):
    c, engine, url = project
    data = pdf("ART - CREA", "Numero da ART: TESTE", "Titular: Titular Manifesto ESS")
    assert upload(c, url, data).status_code == 200
    h = hashlib.sha256(data).hexdigest()
    review = c.get(url + "/art").json()["review"]
    assert review["state"] == "manual" and review["sha256"] == h
    assert review["file_size"] == len(data) and review["uploaded_by"]
    for invalid in [pdf("RECIBO DE PAGAMENTO"), b"%PDF-broken", pdf("Espelho de ART - AutoSolar")]:
        assert upload(c, url, invalid).status_code in (400, 422)
    buf = io.BytesIO()
    writer = PdfWriter(io.BytesIO(data))
    writer.add_attachment("teste.txt", b"arquivo incorporado")
    writer.write(buf)
    assert upload(c, url, buf.getvalue()).status_code in (400, 422)
    assert c.get(url + "/art").json()["review"]["sha256"] == h
    assert (
        c.put(url + "/art/config", json={"protocol_number": "OUTRO"}).json()["review"]["state"]
        == "divergente"
    )
    review = c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]
    signed = {
        "protocol_number": "TESTE",
        "review_sha256": h,
        "review_fingerprint": review["fingerprint"],
        "confirm_review": True,
    }
    ok = c.put(url + "/art/config", json=signed).json()["review"]
    assert ok["state"] == "conferido"
    res = c.post(url + "/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(res.content)) as z:
        manifest = json.loads(z.read("00_Manifesto_Dossie.json"))
        assert manifest["art_trt"]["state"] == "conferido"
        assert manifest["art_trt"]["sha256"] == h
        assert z.read("04_ART_TRT_Emitida.pdf") == data
    result = c.post(url + "/homologation/dossier/unified-pdf", headers=EXPORT_HEADERS)
    assert result.status_code == 200
    reader = PdfReader(io.BytesIO(result.content))
    assert any("Numero da ART: TESTE" in (p.extract_text() or "") for p in reader.pages)
    assert reader.metadata["/ArtSHA256"] == h
    assert reader.metadata["/ArtEstado"] == "conferido"
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        p.uc_number = "90000009"
        db.commit()
    assert c.get(url + "/art").json()["review"]["state"] == "revisar"
    assert c.put(url + "/art/config", json=signed).status_code == 409
    assert "Titular Manifesto ESS" not in caplog.text


@pytest.mark.parametrize(
    "line,key",
    [
        ("Contratante: OUTRO", "client_name"),
        ("Endereco da obra: OUTRO", "installation_address"),
        ("Responsavel tecnico: OUTRO", "engineer_name"),
        ("Potencia instalada: 987,6 kWp", "system_power_kwp"),
        ("Modelo do inversor: OUTRO", "inverter_model"),
    ],
)
def test_divergences_block_ready(project, line, key):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA", "Numero da ART: TESTE", line)).status_code == 200
    review = c.get(url + "/art").json()["review"]
    assert review["state"] == "divergente"
    assert any(row["key"] == key and row["state"] == "divergente" for row in review["rows"])
    res = c.post(url + "/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert res.status_code == 422 and "ART/TRT" in res.text
    assert not c.get(url + "/homologation/manifest").json()["apto_para_protocolo"]


def test_scan_requires_human_review_and_replacement_preserves_history(project):
    from reportlab.lib.utils import ImageReader
    from PIL import Image

    c, engine, url = project
    stream = io.BytesIO()
    canvas = Canvas(stream)
    canvas.drawImage(ImageReader(Image.new("RGB", (80, 50), "grey")), 30, 30)
    canvas.save()
    data = stream.getvalue()
    assert upload(c, url, data).status_code == 200
    r = c.put(url + "/art/config", json={"validation_code": "TESTE"}).json()["review"]
    assert r["state"] == "manual" and r["blocked"] and r["can_confirm"]
    assert all(row["state"] == "nao_verificado" for row in r["rows"])
    assert c.get(r["file_url"]).content == data
    old = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", json=old).json()["review"]["state"] == "conferido"
    assert upload(c, url, pdf("ART - CREA", "Numero da ART: SUBSTITUTA")).status_code == 200
    updated = c.get(url + "/art").json()
    assert updated["review"]["blocked"] and not updated["validation_code"]
    assert c.put(url + "/art/config", json=old).status_code == 409
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        assert p.homologation_config["guided_flow"]["art_history"][0]["sha256"] == r["sha256"]
        assert not p.art_config.get("review")
    assert c.get(r["file_url"]).content == data


@pytest.mark.parametrize(
    "field", ["client_name", "installation_address", "module_count", "inverter_model", "engineer_name"]
)
def test_relevant_changes_require_new_review(project, field):
    c, engine, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    r = c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", json=accept).json()["review"]["state"] == "conferido"
    with Session(engine) as db:
        p = db.get(Project, url.split("/")[-1])
        if field == "engineer_name":
            from app.models.technical_profile import TechnicalProfile

            db.query(TechnicalProfile).filter_by(
                integrador_id=p.integrador_id
            ).one().engineer_name = "Outro RT"
        elif field == "module_count":
            p.module_count += 1
        else:
            setattr(p, field, "Outro valor")
        db.commit()
    review = c.get(url + "/art").json()["review"]
    assert review["state"] == "revisar" and review["blocked"]
    assert c.put(url + "/art/config", json=accept).status_code == 409


def test_pdf_missing_or_tampered_never_ready(project, monkeypatch):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    r = c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", json=accept).json()["review"]["state"] == "conferido"
    monkeypatch.setattr("app.services.art_evidence.read_private_file_bytes", lambda _: b"different")
    assert c.get(url + "/art").json()["review"]["state"] == "indisponivel"
    assert c.get(url + "/homologation/manifest").json()["art_trt"]["blocked"]


def test_scheduled_installation_is_not_assumed_contract_term(project):
    c, _, url = project
    crm = "/api/projetos/" + url.split("/")[-1] + "/crm"
    assert c.put(crm, json={"data_instalacao": "2030-01-05"}).status_code == 200
    art = c.get(url + "/art").json()
    assert art["scheduled_installation"] == "05/01/2030"
    assert not art["start_date"] and not art["expected_end_date"]


def test_project_response_excludes_confidential_art_data(project):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA", "Codigo de validacao: CONTROLETESTE")).status_code == 200
    assert c.put(url + "/art/config", json={"validation_code": "CONTROLETESTE"}).status_code == 200
    assert "CONTROLETESTE" not in c.get(url).text
    summary = c.get(url + "/homologation/manifest").json()["art_trt"]
    assert summary["fields"]["validation_code"] == "confere"
    assert "CONTROLETESTE" not in json.dumps(summary)


def test_cft_registration_does_not_invent_a_brazilian_state():
    from app.services.art_service import council_for

    assert council_for("CFT-BR 000000", "") == ("TRT", "CFT-BR", "")
    assert council_for("CRT-SP 000000", "") == ("TRT", "CRT-SP", "SP")
    assert council_for("", "") == ("", "", "")


def test_parallel_identification_change_rejects_old_confirmation(project):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    review = c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]
    accept = {
        "protocol_number": "TESTE",
        "confirm_review": True,
        "review_sha256": review["sha256"],
        "review_fingerprint": review["fingerprint"],
    }
    assert c.put(url + "/art/config", json={"protocol_number": "NOVO"}).status_code == 200
    assert c.put(url + "/art/config", json=accept).status_code == 409
    current = c.get(url + "/art").json()
    assert current["protocol_number"] == "NOVO" and current["review"]["blocked"]


def test_unified_pdf_checks_effective_project_after_saved_flow_review(project, monkeypatch):
    from types import SimpleNamespace

    c, _, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    r = c.put(url + "/art/config", json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", json=accept).json()["review"]["state"] == "conferido"
    # Isola a segunda barreira. A revisão inicial avalia só a versão salva, antes do override.
    saved = SimpleNamespace(revisao_final=SimpleNamespace(bloqueado_exportacao_pronto=False))
    monkeypatch.setattr("app.services.guided_flow_service.build_guided_flow_response", lambda *_: saved)
    result = c.post(
        url + "/homologation/dossier/unified-pdf?export_mode=pronto",
        headers=EXPORT_HEADERS,
        json={"min_ambient_temp_c": -3.0},
    )
    assert result.status_code == 422 and "ART/TRT" in result.text
