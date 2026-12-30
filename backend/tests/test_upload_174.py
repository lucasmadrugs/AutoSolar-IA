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
