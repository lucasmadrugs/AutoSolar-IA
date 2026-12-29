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
from _project_version import url_version_headers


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


def upload(client, url, raw, replace=None):
    return client.post(
        url + "/guided-flow/upload/art_assinada", headers=url_version_headers(client, url + "/guided-flow/upload/art_assinada"),
        data={"replace_sha256": replace} if replace else {},
        files={"file": ("teste.pdf", raw, "application/pdf")},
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
        c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]["state"] == "ausente"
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
        c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "OUTRO"}).json()["review"]["state"]
        == "divergente"
    )
    review = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    signed = {
        "protocol_number": "TESTE",
        "review_sha256": h,
        "review_fingerprint": review["fingerprint"],
        "confirm_review": True,
    }
    ok = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=signed).json()["review"]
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
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=signed).status_code == 409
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
    r = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"validation_code": "TESTE"}).json()["review"]
    assert r["state"] == "manual" and r["blocked"] and r["can_confirm"]
    assert all(row["state"] == "nao_verificado" for row in r["rows"])
    assert c.get(r["file_url"]).content == data
    old = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=old).status_code == 422
    items = ["document_type", "identifier", "client_name", "engineer_name", "system_power_kwp"]
    for item in items:
        partial = {**old, "attested_items": [i for i in items if i != item]}
        assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=partial).status_code == 422
    old["attested_items"] = items
    result = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=old).json()["review"]
    assert result["state"] == "conferido" and not result["blocked"]
    assert "manual" in result["message"] and "não verificadas" in result["message"]
    from app.models.audit_log import AuditLog

    with Session(engine) as db:
        entry = db.query(AuditLog).filter_by(acao="ART_REVIEW").one()
        assert entry.usuario_id and entry.detalhes["sha256"] == r["sha256"]
        assert sorted(entry.detalhes["attested_items"]) == sorted(items)
        assert "TESTE" not in json.dumps(entry.detalhes)
        review = db.get(Project, url.split("/")[-1]).art_config["review"]
        assert review["at"] and review["user_id"] == entry.usuario_id
    replacement = pdf("ART - CREA", "Numero da ART: SUBSTITUTA")
    assert upload(c, url, replacement).status_code == 409
    assert upload(c, url, replacement, replace="0" * 64).status_code == 409
    assert upload(c, url, replacement, replace=r["sha256"]).status_code == 200
    updated = c.get(url + "/art").json()
    assert updated["review"]["blocked"] and not updated["validation_code"]
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=old).status_code == 409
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
    r = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=accept).json()["review"]["state"] == "conferido"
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
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=accept).status_code == 409


def test_pdf_missing_or_tampered_never_ready(project, monkeypatch):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    r = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=accept).json()["review"]["state"] == "conferido"
    monkeypatch.setattr("app.services.art_evidence.read_private_file_bytes", lambda _: b"different")
    assert c.get(url + "/art").json()["review"]["state"] == "conferido"
    assert c.get(url + "/art?verify_integrity=true").json()["review"]["state"] == "indisponivel"
    assert c.post(url + "/homologation/dossier/unified-pdf?export_mode=pronto", headers=EXPORT_HEADERS).status_code == 422


def test_scheduled_installation_is_not_assumed_contract_term(project):
    c, _, url = project
    crm = "/api/projetos/" + url.split("/")[-1] + "/crm"
    assert c.put(crm, headers=url_version_headers(c, crm), json={"data_instalacao": "2030-01-05"}).status_code == 200
    art = c.get(url + "/art").json()
    assert art["scheduled_installation"] == "05/01/2030"
    assert not art["start_date"] and not art["expected_end_date"]


def test_project_response_excludes_confidential_art_data(project):
    c, _, url = project
    assert upload(c, url, pdf("ART - CREA", "Codigo de validacao: CONTROLETESTE")).status_code == 200
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"validation_code": "CONTROLETESTE"}).status_code == 200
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
    review = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    accept = {
        "protocol_number": "TESTE",
        "confirm_review": True,
        "review_sha256": review["sha256"],
        "review_fingerprint": review["fingerprint"],
    }
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "NOVO"}).status_code == 200
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=accept).status_code == 409
    current = c.get(url + "/art").json()
    assert current["protocol_number"] == "NOVO" and current["review"]["blocked"]


def test_unified_pdf_checks_effective_project_after_saved_flow_review(project, monkeypatch):
    from types import SimpleNamespace

    c, _, url = project
    assert upload(c, url, pdf("ART - CREA")).status_code == 200
    r = c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"protocol_number": "TESTE"}).json()["review"]
    accept = {"confirm_review": True, "review_sha256": r["sha256"], "review_fingerprint": r["fingerprint"]}
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json=accept).json()["review"]["state"] == "conferido"
    # Isola a segunda barreira. A revisão inicial avalia só a versão salva, antes do override.
    saved = SimpleNamespace(revisao_final=SimpleNamespace(bloqueado_exportacao_pronto=False))
    monkeypatch.setattr("app.services.guided_flow_service.build_guided_flow_response", lambda *_: saved)
    result = c.post(
        url + "/homologation/dossier/unified-pdf?export_mode=pronto",
        headers=EXPORT_HEADERS,
        json={"min_ambient_temp_c": -3.0},
    )
    assert result.status_code == 422 and "ART/TRT" in result.text


def scanned(pages=1, images=1, dimensions=(80, 50)):
    from reportlab.lib.utils import ImageReader
    from PIL import Image

    stream = io.BytesIO()
    canvas = Canvas(stream)
    image = ImageReader(Image.new("RGB", dimensions, "grey"))
    for _ in range(pages):
        for i in range(images):
            canvas.drawImage(image, i, 30, width=80, height=50)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def test_no_art_reader_inside_api(project, monkeypatch):
    c, _, url = project
    raw = scanned()
    seen = []
    original = PdfReader.__init__

    def watch(self, stream, *args, **kwargs):
        if isinstance(stream, io.BytesIO) and stream.getvalue() == raw:
            seen.append(True)
        original(self, stream, *args, **kwargs)

    monkeypatch.setattr(PdfReader, "__init__", watch)
    assert upload(c, url, raw).status_code == 200
    r = c.get(url + "/art").json()["review"]
    assert c.get(r["file_url"]).content == raw
    assert c.post(url + "/homologation/dossier/unified-pdf", headers=EXPORT_HEADERS).status_code == 200
    assert not seen


@pytest.mark.parametrize(
    "make,code",
    [
        (lambda: scanned()[:-30], "art_pdf_invalid"),
        (lambda: scanned(images=0), "art_pdf_empty"),
        (lambda: scanned(pages=16), "art_pdf_pages"),
        (lambda: scanned(pages=2, images=33), "art_pdf_images"),
        (lambda: scanned(images=5, dimensions=(2200, 1800)), "art_pdf_decoded_limit"),
    ],
)
def test_worker_limits_and_clean_errors(project, make, code):
    c, _, url = project
    response = upload(c, url, make())
    assert response.status_code == 422
    assert response.headers.get("X-Art-Error") == code
    assert c.get(url + "/art").json()["review"]["state"] == "ausente"


def test_legitimate_art_with_incidental_terms(project):
    c, _, url = project
    assert (
        upload(
            c, url, pdf("ART - CREA", "Numero da ART: TESTE", "Consultar espelho ou rascunho da TRT anterior")
        ).status_code
        == 200
    )
    assert upload(c, url, pdf("Espelho de ART - AutoSolar IA", "CREA")).status_code == 422
    assert (
        upload(c, url, pdf("ART / TRT - Conselho CREA", "Contratante: Titular Manifesto ESS")).status_code
        == 200
    )
    assert c.get(url + "/art").json()["review"]["required_attestations"]


@pytest.mark.parametrize("cleanup", ["delete", "anonymize"])
def test_retention_quota_and_cleanup(project, cleanup):
    from app.services.storage_service import tenant_storage_totals
    from app.models.audit_log import AuditLog

    c, engine, url = project
    details = c.get(url).json()
    tenant = details["integrador_id"]
    before = tenant_storage_totals(tenant)
    versions = []
    for i in range(7):
        raw = pdf("ART - CREA", f"Numero da ART: TESTE{i}")
        response = upload(c, url, raw)
        assert response.status_code == 200
        versions.append((response.json()["file_url"], raw))
    count, size = tenant_storage_totals(tenant)
    assert count == before[0] + 6 and size >= before[1] + sum(len(v) for _, v in versions[1:])
    assert c.get(versions[0][0]).status_code == 404
    for link, raw in versions[1:]:
        assert c.get(link).content == raw
    with Session(engine) as db:
        p = db.get(Project, details["id"])
        history = p.homologation_config["guided_flow"]["art_history"]
        assert [i["sha256"] for i in history] == [
            hashlib.sha256(raw).hexdigest() for _, raw in versions[1:-1]
        ]
        event = db.query(AuditLog).filter_by(acao="ART_HISTORY_PURGED").one()
        assert event.usuario_id and event.detalhes["sha256"] == hashlib.sha256(versions[0][1]).hexdigest()
    if cleanup == "delete":
        assert c.delete(url).status_code == 204
    else:
        assert c.post("/api/clientes/" + details["cliente_id"] + "/anonimizar").status_code == 200
        with Session(engine) as db:
            p = db.get(Project, details["id"])
            assert "art_history" not in p.homologation_config["guided_flow"]
            assert not p.art_config
    assert tenant_storage_totals(tenant) == before


def test_description_is_persisted_without_changing_source(project):
    c, _, url = project
    before = c.get(url + "/art").json()
    text = "Texto livre para transcrição."
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"activity_description": text}).status_code == 200
    result = c.get(url + "/art").json()
    assert result["activity_description"] == text
    for key in ["responsible", "client_site", "technical_observations", "quantification", "review"]:
        assert before[key] == result[key]
    assert text not in c.get(url).text


def test_isolated_timeout_is_a_safe_422(project, monkeypatch):
    async def timeout(*args):
        return {"error": "ocr_timeout"}

    monkeypatch.setattr("app.services.art_evidence.supervised", timeout)
    c, _, url = project
    res = upload(c, url, scanned())
    assert res.status_code == 422 and res.headers["X-Art-Error"] == "art_pdf_timeout"


def test_conflicting_version_during_upload_is_discarded(project, monkeypatch):
    from app.api.v1 import guided_flow
    from app.services.storage_service import tenant_storage_totals

    c, _, url = project
    tenant = c.get(url).json()["integrador_id"]
    before = tenant_storage_totals(tenant)
    original = guided_flow.save_uploaded_file

    async def changed(*args, **kwargs):
        saved = await original(*args, **kwargs)
        db = kwargs["db"]
        db.get(Project, kwargs["projeto_id"]).uc_number = "123000"
        db.flush()
        return saved

    monkeypatch.setattr(guided_flow, "save_uploaded_file", changed)
    assert upload(c, url, pdf("ART - CREA")).status_code == 409
    assert tenant_storage_totals(tenant) == before


def test_failed_purge_keeps_current_and_discards_unlinked_upload(project, monkeypatch):
    from types import SimpleNamespace
    from app.api.v1 import guided_flow
    from app.models.audit_log import AuditLog
    from app.services.attachment_retention import drain_project_pending_purges
    from app.services.storage_service import tenant_storage_totals, delete_private_file

    c, engine, url = project
    pid = url.split("/")[-1]
    tenant = c.get(url).json()["integrador_id"]
    for i in range(6):
        assert upload(c, url, pdf("ART - CREA", f"Numero da ART: V{i}")).status_code == 200
    with Session(engine) as db:
        p = db.get(Project, pid)
        oldest = p.homologation_config["guided_flow"]["art_history"][0]["storage_key"]
    before = tenant_storage_totals(tenant)
    monkeypatch.setattr(
        guided_flow,
        "delete_private_file",
        lambda key, **kw: False if key == oldest else delete_private_file(key, **kw),
    )
    assert upload(c, url, pdf("ART - CREA", "Numero da ART: V6")).status_code == 200
    assert tenant_storage_totals(tenant)[0] == before[0] + 1
    with Session(engine) as db:
        p = db.get(Project, pid)
        pending = (p.homologation_config or {}).get("guided_flow", {}).get("pending_purges") or []
        assert [item["storage_key"] for item in pending] == [oldest]
        assert pending[0]["audit_action"] == "ART_HISTORY_PURGED"
    monkeypatch.setattr(guided_flow, "delete_private_file", delete_private_file)
    ctx = SimpleNamespace(integrador_id=tenant, usuario_id=None, client_ip=None)
    with Session(engine) as db:
        assert drain_project_pending_purges(db, ctx, pid, delete_fn=delete_private_file) == []
    with Session(engine) as db:
        p = db.get(Project, pid)
        assert not ((p.homologation_config or {}).get("guided_flow", {}).get("pending_purges") or [])
        assert db.query(AuditLog).filter_by(entidade_id=pid, acao="ART_HISTORY_PURGED").count() == 1
    assert tenant_storage_totals(tenant)[0] == before[0]


def test_anonymized_project_cannot_reacquire_art_data(project):
    c, _, url = project
    client = c.get(url).json()["cliente_id"]
    assert c.post("/api/clientes/" + client + "/anonimizar").status_code == 200
    assert upload(c, url, pdf("ART - CREA")).status_code == 422
    assert c.put(url + "/art/config", headers=url_version_headers(c, url + "/art/config"), json={"activity_description": "Nova descrição"}).status_code == 422
