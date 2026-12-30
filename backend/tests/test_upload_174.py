"""Todos os bytes são produzidos no teste. Nenhum serviço ou scanner externo."""
import asyncio
import io
import zipfile
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, UploadFile
from pypdf import PdfWriter
from pypdf.actions import JavaScript
from starlette.datastructures import Headers

from app.core.config import settings
from app.core.file_security import sniff_safe_inline_mime, validate_uploaded_file_content
from app.services import storage_service as storage
from app.services.equipment_library import save_equipment_pdf
from test_p03_upload_xss_security import _make_valid_image, _make_valid_pdf, _register, env  # noqa: F401


def upload(name, data, mime="application/pdf"):
    return UploadFile(io.BytesIO(data), filename=name, headers=Headers({"content-type": mime}))


def attachment(client, filename, data, mime="application/pdf"):
    return client.post("/api/v1/extraction/attachment", headers={"X-Declaracao": "dados-cliente-v1"},
                       files={"file": (filename, data, mime)})


@pytest.mark.parametrize("name", ["../fora.pdf", "dir/f.pdf", "dir\\f.pdf", "C:arquivo.pdf",
                                  "nome\u202e.pdf", "a" * 190 + ".pdf"])
def test_dangerous_original_refused_before_write(name, monkeypatch):
    store = Mock()
    monkeypatch.setattr(storage, "put_private_bytes", store)
    with pytest.raises(HTTPException) as error:
        asyncio.run(storage.save_uploaded_file(upload(name, _make_valid_pdf()), "invoice",
                                               db=None, integrador_id="demo"))
    assert error.value.headers["X-Upload-Error"] == "unsafe_filename"
    store.assert_not_called()


@pytest.mark.parametrize("category", sorted(storage.ALLOWED_EXTENSIONS_BY_CATEGORY))
def test_disguised_content_per_category(category, monkeypatch):
    store = Mock()
    monkeypatch.setattr(storage, "put_private_bytes", store)
    is_pdf = ".pdf" in storage.ALLOWED_EXTENSIONS_BY_CATEGORY[category]
    fake = upload("x.pdf" if is_pdf else "x.png", b"texto sintetico", "application/pdf" if is_pdf else "image/png")
    with pytest.raises(HTTPException) as error:
        asyncio.run(storage.save_uploaded_file(fake, category, db=None, integrador_id="demo"))
    assert error.value.status_code in (400, 422)
    assert error.value.detail and error.value.headers.get("X-Upload-Error")
    store.assert_not_called()


def test_active_pdf_named_and_untrusted_image_never_inline():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_open_action(JavaScript(""))  # estrutura de ação sem instrução executável
    stream = io.BytesIO()
    writer.write(stream)
    with pytest.raises(HTTPException) as error:
        validate_uploaded_file_content(".pdf", stream.getvalue())
    assert error.value.headers["X-Upload-Error"] == "pdf_active"
    assert sniff_safe_inline_mime(stream.getvalue()) is None
    assert sniff_safe_inline_mime(_make_valid_image("PNG")[:12]) is None


@pytest.mark.parametrize("ext,entry", [(".docx", "word/document.xml"), (".xlsx", "xl/workbook.xml"),
                                       (".odt", "content.xml")])
def test_office_disguised_main_part(ext, entry):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        archive.writestr(entry, "<html/>")
    with pytest.raises(HTTPException, match="Office"):
        validate_uploaded_file_content(ext, buf.getvalue())


@pytest.mark.parametrize("name", ["../x", "/absolute", "C:/x", "nested.zip", "same", "ratio"])
def test_zip_limits_and_paths(name):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, b"x" * (1_048_580 if name == "ratio" else 4))
        if name == "same":
            archive.writestr("SAME", b"x")
    with pytest.raises(HTTPException) as error:
        validate_uploaded_file_content(".zip", buf.getvalue())
    assert error.value.status_code == 400


def test_size_and_mime_across_entrypoints(env, monkeypatch):
    client, _ = env
    _register(client, "limite@example.test", "Limites")
    pdf = _make_valid_pdf()
    monkeypatch.setattr(storage, "MAX_FILE_SIZE_BYTES", len(pdf) - 1)
    denied = attachment(client, "teste.pdf", pdf)
    assert denied.status_code == 400 and denied.headers["X-Upload-Error"] == "file_too_large"
    for operation in (
        save_equipment_pdf(upload("teste.pdf", pdf, "image/jpeg"), "datasheet", db=None, integrador_id="test"),
        storage.save_norma_uploaded_file(upload("teste.pdf", pdf, "image/jpeg"),
                                         scope="privado", tenant_id="test", concessionaria_slug="test", db=None),
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(operation)
        assert error.value.status_code == 415 and error.value.headers["X-Upload-Error"] == "mime_mismatch"


@pytest.mark.parametrize("verdict,status,code", [
    (None, 503, "scan_unconfigured"), ("pending", 503, "scan_pending"),
    ("refused", 422, "scan_refused"), ("unexpected", 503, "scan_unavailable"),
    ("timeout", 503, "scan_timeout"), ("error", 503, "scan_unavailable"),
    ("clean", 200, None),
])
def test_production_scan_fail_closed_before_publish(env, monkeypatch, verdict, status, code):
    from app.services import upload_scan
    client, _ = env
    _register(client, "synthetic@example.test", "Varredura")
    pdf = _make_valid_pdf()
    seen = []

    async def inspect(data):
        seen.append(data)
        if verdict == "timeout":
            raise TimeoutError
        if verdict == "error":
            raise RuntimeError("sensitive detail")
        return verdict

    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(upload_scan, "provider", inspect if verdict else None)
    response = attachment(client, "teste.pdf", pdf)
    assert response.status_code == status
    assert seen == ([pdf] if verdict else [])
    assert "sensitive detail" not in response.text
    if code:
        assert response.headers["X-Upload-Error"] == code
        assert not list(settings.private_storage_path.rglob("*.pdf"))
    else:
        saved = response.json()
        assert storage.read_private_file_bytes(saved["storage_key"]) == pdf


@pytest.mark.parametrize("declared", [True, False])
def test_multipart_ceiling_before_spool(env, declared):
    client, _ = env
    headers = {"Content-Type": "multipart/form-data; boundary=demo"}
    if declared:
        headers["Content-Length"] = str(42 * 1024 * 1024)
    def chunks():
        yield b'--demo\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
        if not declared:
            for _ in range(42):
                yield b"0" * 1024 * 1024
        yield b"\r\n--demo--\r\n"
    response = client.post("/api/v1/extraction/attachment", headers=headers, content=chunks())
    assert response.status_code == 413
    assert response.headers["X-Upload-Error"] == "multipart_too_large"
    assert response.headers["X-Correlation-ID"]


def test_zip_invalid_crc_or_no_file():
    for empty in [False, True]:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            if not empty:
                archive.writestr("item.txt", b"antes")
        with pytest.raises(HTTPException) as error:
            validate_uploaded_file_content(".zip", buf.getvalue().replace(b"antes", b"novo!"))
        assert error.value.headers["X-Upload-Error"] == "zip_integrity"


def test_equipment_and_reference_disguised_bytes():
    for operation in (
        save_equipment_pdf(upload("teste.pdf", b"texto"), "datasheet", db=None, integrador_id="test"),
        storage.save_norma_uploaded_file(upload("teste.pdf", b"texto"),
                                         scope="privado", tenant_id="test", concessionaria_slug="test", db=None),
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(operation)
        assert error.value.headers["X-Upload-Error"] == "invalid_content"


def test_real_synthetic_xlsx_and_forged_xlsx():
    from openpyxl import Workbook
    data = io.BytesIO()
    workbook = Workbook()
    workbook.active["A1"] = "sintético"
    workbook.save(data)
    assert validate_uploaded_file_content(".xlsx", data.getvalue()).endswith("sheet")
    forged = io.BytesIO()
    with zipfile.ZipFile(forged, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    with pytest.raises(HTTPException):
        validate_uploaded_file_content(".xlsx", forged.getvalue())


@pytest.mark.parametrize("change,code", [
    ({"original_filename": "../novo.pdf"}, "unsafe_filename"),
    ({"stored_filename": "p/novo.pdf"}, "unsafe_filename"),
    ({"original_filename": "novo.exe"}, "reference_mismatch"),
    ({"content_type": "text/html"}, "reference_mismatch"),
])
def test_tampered_draft_metadata_cannot_change_download(change, code):
    from app.schemas.extraction import UploadedFileRef
    ref = dict(original_filename="conta.pdf", stored_filename="nova.pdf", file_url="",
               file_size=123, content_type="application/pdf")
    with pytest.raises(HTTPException) as error:
        UploadedFileRef(**(ref | change))
    assert error.value.headers["X-Upload-Error"] == code


def test_all_guided_upload_types_have_an_explicit_filter():
    from typing import get_args
    from app.api.v1.guided_flow import GuidedUploadKind

    for kind in get_args(GuidedUploadKind):
        assert ".pdf" in storage.ALLOWED_EXTENSIONS_BY_CATEGORY.get(kind, set()), kind


@pytest.fixture
def scan_exception(monkeypatch):
    """Carrega a flag real em ambiente local e simula apenas a política e o relógio."""
    from datetime import datetime, timezone
    from app.core.config import Settings
    from app.services import upload_scan

    clock = Mock()
    clock.instant = datetime(2027, 2, 1, 2, 59, 59, tzinfo=timezone.utc)
    clock.now.side_effect = lambda tz: clock.instant.astimezone(tz)
    monkeypatch.setattr(upload_scan, "datetime", clock)
    monkeypatch.setattr(upload_scan, "provider", None)

    def configure(value, environment="production"):
        if value is None:
            monkeypatch.delenv("UPLOAD_SCAN_EXCEPTION_UNTIL", raising=False)
        else:
            monkeypatch.setenv("UPLOAD_SCAN_EXCEPTION_UNTIL", value)
        config = Settings(_env_file=None)
        config.app_env = environment
        monkeypatch.setattr(upload_scan, "settings", config)
        return clock

    return configure


@pytest.mark.parametrize("value", [None, "", "2027-01-30", "2027-02-29", "20270131",
                                   "2027-W05-1", "2027-01-31T23:59:59", " 2027-01-31", "true"])
def test_scan_exception_missing_expired_or_invalid_blocks(scan_exception, value):
    from app.services.upload_scan import require_clean
    scan_exception(value)
    with pytest.raises(HTTPException) as error:
        asyncio.run(require_clean(_make_valid_pdf()))
    assert error.value.status_code == 503
    assert error.value.headers["X-Upload-Error"] == "scan_unconfigured"


def test_scan_exception_logs_every_use_then_expires_without_restart(env, scan_exception, caplog):
    import json
    from datetime import timedelta

    client, _ = env
    _register(client, "prazo@example.test", "Prazo")
    clock = scan_exception("2027-01-31")
    pdf = _make_valid_pdf()
    clock.instant -= timedelta(days=1)
    for advance in (0, 1):
        clock.instant += timedelta(days=advance)
        response = attachment(client, "teste.pdf", pdf)
        assert response.status_code == 200
        assert storage.read_private_file_bytes(response.json()["storage_key"]) == pdf
        events = [json.loads(record.getMessage()) for record in caplog.records
                  if record.name == "autosolar.operations"]
        correlated = [e for e in events if e["correlation_id"] == response.headers["X-Correlation-ID"]]
        assert [(e["state"], e["reason"]) for e in correlated if e["event"] == "upload_scan"] == [
            ("exception", "upload_scan_exception_active")
        ]
        assert [e["reason"] for e in correlated if e["event"] == "operations_alert"] == [
            "upload_scan_exception_active"
        ]
    clock.instant += timedelta(seconds=1)
    blocked = attachment(client, "teste.pdf", pdf)
    assert blocked.status_code == 503 and blocked.headers["X-Upload-Error"] == "scan_unconfigured"
    assert len(list(settings.private_storage_path.rglob("*.pdf"))) == 2


def test_scan_exception_still_rejects_active_pdf(env, scan_exception):
    client, _ = env
    _register(client, "passivo@example.test", "Passivo")
    scan_exception("2027-01-31")
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_open_action(JavaScript(""))
    stream = io.BytesIO()
    writer.write(stream)
    denied = attachment(client, "teste.pdf", stream.getvalue())
    assert denied.status_code == 400 and denied.headers["X-Upload-Error"] == "pdf_active"
    assert not list(settings.private_storage_path.rglob("*.pdf"))


def test_scan_exception_only_for_unconfigured_production(scan_exception, monkeypatch):
    from app.services import upload_scan

    scan_exception("2027-01-31", "staging")
    with pytest.raises(HTTPException) as missing:
        asyncio.run(upload_scan.require_clean(_make_valid_pdf()))
    assert missing.value.headers["X-Upload-Error"] == "scan_unconfigured"

    async def refuse(_raw):
        return "refused"

    scan_exception("2027-01-31")
    monkeypatch.setattr(upload_scan, "provider", refuse)
    with pytest.raises(HTTPException) as denied:
        asyncio.run(upload_scan.require_clean(_make_valid_pdf()))
    assert denied.value.headers["X-Upload-Error"] == "scan_refused"
