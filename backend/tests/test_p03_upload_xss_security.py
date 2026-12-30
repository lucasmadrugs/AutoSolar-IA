from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.file_security import validate_safe_zip_bytes
from app.core.pdf_security import safe_weasyprint_url_fetcher
from app.core.svg_sanitizer import sanitize_svg_markup
from app.main import app



def _make_valid_pdf(pages: int = 1) -> bytes:
    buf = io.BytesIO()
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


def _make_valid_image(fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    mode = "RGBA" if fmt == "PNG" else "RGB"
    img = Image.new(mode, (32, 32), (16, 185, 129, 255) if mode == "RGBA" else (16, 185, 129))
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_valid_docx() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        zf.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>')
    return buf.getvalue()


def _register(client: TestClient, email: str, company: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "nome_empresa": company,
            "cnpj": "12.345.678/0001-90",
            "nome_usuario": "Engenheiro Teste",
            "email": email,
            "password": "FraseSeguraUpload2026",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["user"]


@pytest.fixture
def env(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'p03.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(engine)

    def override_get_db():
        with SessionLocal() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path / "private_storage"))
    return TestClient(app, client=("198.51.100.41", 51001)), TestClient(app, client=("198.51.100.42", 51002))


def test_p03_html_renamed_to_pdf_or_jpg_is_rejected_and_client_mime_checked(env):
    client_a, _ = env
    _register(client_a, "upload.a@solar.test", "Empresa A")

    html_payload = b"<!DOCTYPE html><html><body><script>alert('xss')</script></body></html>"

    # HTML renomeado para PDF é recusado (400)
    bad_pdf = client_a.post(
        "/api/v1/extraction/attachment",
        headers={"X-Declaracao": "dados-cliente-v1"},
        files={"file": ("fatura.pdf", html_payload, "application/pdf")},
    )
    assert bad_pdf.status_code == 400

    # HTML renomeado para JPG é recusado (400)
    bad_jpg = client_a.post(
        "/api/v1/profile/upload/logo",
        files={"file": ("logo.jpg", html_payload, "image/jpeg")},
    )
    assert bad_jpg.status_code == 400

    # Conteúdo legítimo com MIME forjado também deve ser recusado.
    for name, data in (("conta.pdf", _make_valid_pdf()), ("memorial.docx", _make_valid_docx())):
        mismatch = client_a.post(
            "/api/v1/extraction/attachment",
            headers={"X-Declaracao": "dados-cliente-v1"},
            files={"file": (name, data, "text/html")},
        )
        assert mismatch.status_code == 415
        assert mismatch.headers["X-Upload-Error"] == "mime_mismatch"

    # PDF íntegro e MIME correspondente.
    valid_pdf = _make_valid_pdf()
    ok_pdf = client_a.post(
        "/api/v1/extraction/attachment",
        headers={"X-Declaracao": "dados-cliente-v1"},
        files={"file": ("conta_valida.pdf", valid_pdf, "application/pdf")},
    )
    assert ok_pdf.status_code == 200, ok_pdf.text
    assert ok_pdf.json()["content_type"] == "application/pdf"

    # DOCX legítimo preserva o MIME canônico.
    ok_docx = client_a.post(
        "/api/v1/extraction/attachment",
        headers={"X-Declaracao": "dados-cliente-v1"},
        files={"file": ("memorial.docx", _make_valid_docx(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert ok_docx.status_code == 200, ok_docx.text
    assert ok_docx.json()["content_type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def test_p03_svg_with_script_is_blocked_on_upload_and_inert_if_legacy_asset(env):
    client_a, _ = env
    user_a = _register(client_a, "svg.a@solar.test", "Empresa SVG")

    malicious_svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(2)</script></svg>'

    # Upload de SVG como logo é recusado
    res_svg = client_a.post(
        "/api/v1/profile/upload/logo",
        files={"file": ("logo.svg", malicious_svg, "image/svg+xml")},
    )
    assert res_svg.status_code == 400

    # Mesmo se um SVG legado existir no bucket privado, `/storage/asset` serve como anexo inerte + CSP sandbox
    legacy_key = f"tenants/{user_a['integrador_id']}/perfil/logo/legacy.svg"
    legacy = settings.private_storage_path / legacy_key
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_bytes(malicious_svg)
    asset_res = client_a.get("/api/v1/storage/asset", params={"key": legacy_key})
    assert asset_res.status_code == 200
    assert asset_res.headers["content-type"].startswith("application/octet-stream")
    assert asset_res.headers["content-disposition"].startswith("attachment;")
    assert asset_res.headers["content-security-policy"] == "sandbox"
    assert asset_res.headers["x-content-type-options"] == "nosniff"


def _sample_consumption() -> list[dict]:
    return [
        {"month": m, "kwh": 550.0}
        for m in ("JAN/26", "FEV/26", "MAR/26", "ABR/26", "MAI/26", "JUN/26",
                  "JUL/26", "AGO/26", "SET/26", "OUT/26", "NOV/26", "DEZ/26")
    ]


def test_p03_cad_svg_preview_neutralizes_script_and_event_handlers_from_client_name(env):
    client_a, _ = env
    _register(client_a, "cad.xss@solar.test", "Empresa CAD")

    xss_name = '<script>alert(1)</script><img src=x onerror="alert(2)"> Cliente Solar'
    proj_res = client_a.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": xss_name,
            "installation_address": 'Rua Teste <svg onload="alert(3)">, 100 - Campinas/SP',
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "consumption_history": _sample_consumption(),
            "average_consumption_kwh": 550.0,
            "tariff_brl_kwh": 0.92,
            "module_power_wp": 555,
            "attachments": [],
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    project_id = proj_res.json()["id"]

    cad_res = client_a.post(f"/api/v1/projects/{project_id}/cad/unifilar/preview", json={})
    assert cad_res.status_code == 200, cad_res.text
    svg = cad_res.json()["svg_preview"]
    lowered = svg.lower()
    assert "<script" not in lowered
    assert "<foreignobject" not in lowered
    assert "onerror=" not in lowered
    assert "onload=" not in lowered
    assert "javascript:" not in lowered

    # Testa diretamente o sanitizador contra injeções complexas de SVG
    raw_evil = (
        '<?xml-stylesheet type="text/xsl" href="https://evil.test/x.xsl"?>'
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
        '<script>alert(2)</script>'
        '<foreignObject><body xmlns="http://www.w3.org/1999/xhtml"><img src="x" onerror="alert(3)"/></body></foreignObject>'
        '<a href="javascript:alert(4)"><rect width="10" height="10"/></a>'
        '<use href="https://evil.test/sprite.svg#a"/>'
        '<g onclick="alert(5)" style="background:url(https://evil.test/track.png)"><path d="M0 0 L10 10" stroke="#000"/></g>'
        "</svg>"
    )
    sanitized = sanitize_svg_markup(raw_evil)
    low = sanitized.lower()
    assert "<script" not in low
    assert "<foreignobject" not in low
    assert "onload=" not in low
    assert "onclick=" not in low
    assert "javascript:" not in low
    assert "evil.test" not in low
    assert "<path" in low

    # Garante que o frontend não usa mais dangerouslySetInnerHTML nos previews CAD
    repo_root = Path(__file__).resolve().parents[2]
    for rel in (
        "frontend/src/components/cad/UnifilarCadTab.tsx",
        "frontend/src/components/library/DiagramTemplatePreviewModal.tsx",
    ):
        assert "dangerouslySetInnerHTML" not in (repo_root / rel).read_text(encoding="utf-8")


def test_p03_valid_pdf_and_images_open_with_sandbox_headers_and_cross_tenant_blocked(env):
    from app.services.storage_service import extract_storage_key_from_ref

    client_a, client_b = env
    user_a = _register(client_a, "tenant.a@solar.test", "Integradora A")
    user_b = _register(client_b, "tenant.b@solar.test", "Integradora B")

    # Upload de PNG legítimo (logo) e PDF legítimo (fatura)
    logo_res = client_a.post(
        "/api/v1/profile/upload/logo",
        files={"file": ("logo.png", _make_valid_image("PNG"), "image/png")},
    )
    assert logo_res.status_code == 200, logo_res.text
    logo_url = logo_res.json()["file_url"]
    logo_key = extract_storage_key_from_ref(logo_url)
    assert logo_key and logo_key.startswith(f"tenants/{user_a['integrador_id']}/")

    asset_a = client_a.get("/api/v1/storage/asset", params={"key": logo_key})
    assert asset_a.status_code == 200
    assert asset_a.headers["content-type"] == "image/png"
    assert asset_a.headers["content-security-policy"] == "sandbox"
    assert asset_a.headers["x-content-type-options"] == "nosniff"

    # Empresa B não acessa ativo da Empresa A — nem direto nem via path traversal `..`
    assert client_b.get("/api/v1/storage/asset", params={"key": logo_key}).status_code == 403
    traversal_key = f"tenants/{user_b['integrador_id']}/../{user_a['integrador_id']}/perfil/logo/{logo_key.rsplit('/', 1)[-1]}"
    assert client_b.get("/api/v1/storage/asset", params={"key": traversal_key}).status_code == 403

    # Empresa B não consegue salvar logo_url apontando para o storage da Empresa A no próprio perfil
    evil_profile = client_b.put(
        "/api/v1/profile",
        json={
            "company_name": "Integradora B",
            "cnpj": "12.345.678/0001-90",
            "phone": "11999999999",
            "address": "Rua B, 10",
            "engineer_name": "Eng B",
            "professional_title": "Eng. Eletricista",
            "registration_number": "CREA-SP 123456",
            "logo_url": logo_url,
        },
    )
    assert evil_profile.status_code == 403

    # Upload de PDF legítimo + projeto + signed download (attachment por padrão, inline quando pedido)
    valid_pdf = _make_valid_pdf()
    att = client_a.post(
        "/api/v1/extraction/attachment",
        headers={"X-Declaracao": "dados-cliente-v1"},
        files={"file": ("fatura.pdf", valid_pdf, "application/pdf")},
    )
    assert att.status_code == 200
    proj = client_a.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente Legitimo",
            "installation_address": "Av. Brasil, 100 - Campinas/SP",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "consumption_history": _sample_consumption(),
            "average_consumption_kwh": 500.0,
            "tariff_brl_kwh": 0.90,
            "module_power_wp": 555,
            "attachments": [att.json()],
        },
    )
    assert proj.status_code == 201, proj.text
    doc_id = proj.json()["attachments"][0]["id"]

    # Empresa B recebe 403 ao solicitar URL assinada do documento da Empresa A
    assert client_b.get(f"/api/v1/documentos/{doc_id}/download-url").status_code == 403

    dl_meta = client_a.get(f"/api/v1/documentos/{doc_id}/download-url")
    assert dl_meta.status_code == 200
    signed_url = dl_meta.json()["download_url"]

    # Padrão = attachment + sandbox + nosniff
    dl_default = client_a.get(signed_url)
    assert dl_default.status_code == 200
    assert dl_default.content == valid_pdf
    assert dl_default.headers["content-disposition"].startswith("attachment;")
    assert dl_default.headers["content-security-policy"] == "sandbox"
    assert dl_default.headers["x-content-type-options"] == "nosniff"

    # Inline explícito funciona apenas para PDF/imagem validados, ainda com sandbox + nosniff
    dl_inline = client_a.get(signed_url + "&inline=true")
    assert dl_inline.status_code == 200
    assert dl_inline.headers["content-disposition"].startswith("inline;")
    assert dl_inline.headers["content-security-policy"] == "sandbox"
    assert dl_inline.headers["x-content-type-options"] == "nosniff"


def test_p03_zip_slip_symlink_nested_zip_and_weasyprint_ssrf_blocked():
    # Zip-slip (`../../evil.txt`)
    buf_slip = io.BytesIO()
    with zipfile.ZipFile(buf_slip, "w") as zf:
        zf.writestr("../../evil.txt", "boom")
    with pytest.raises(HTTPException) as exc:
        validate_safe_zip_bytes(buf_slip.getvalue())
    assert exc.value.status_code == 400

    # Symlink dentro de ZIP
    buf_sym = io.BytesIO()
    with zipfile.ZipFile(buf_sym, "w") as zf:
        zi = zipfile.ZipInfo("link.txt")
        zi.external_attr = (0o120777 << 16)
        zf.writestr(zi, "/etc/passwd")
    with pytest.raises(HTTPException) as exc:
        validate_safe_zip_bytes(buf_sym.getvalue())
    assert exc.value.status_code == 400

    # ZIP aninhado
    buf_nested = io.BytesIO()
    with zipfile.ZipFile(buf_nested, "w") as zf:
        zf.writestr("inner.zip", b"PK\x03\x04fake")
    with pytest.raises(HTTPException) as exc:
        validate_safe_zip_bytes(buf_nested.getvalue())
    assert exc.value.status_code == 400

    # Zip-bomb (tamanho expandido > limite)
    buf_bomb = io.BytesIO()
    with zipfile.ZipFile(buf_bomb, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("huge.txt", b"0" * (2 * 1024 * 1024))
    with pytest.raises(HTTPException) as exc:
        validate_safe_zip_bytes(buf_bomb.getvalue(), max_uncompressed_bytes=512 * 1024)
    assert exc.value.status_code == 400

    # WeasyPrint url_fetcher bloqueia SSRF / file://
    for blocked_url in ("http://169.254.169.254/latest/meta-data/", "https://evil.test/x.png", "file:///etc/passwd"):
        with pytest.raises(ValueError):
            safe_weasyprint_url_fetcher(blocked_url)


def test_signed_claims_and_tenant_asset_boundary(monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    import jwt
    from app.services import storage_service as storage

    key = "tenants/one/perfil/logo/image.png"
    url, ttl, _ = storage.generate_signed_download_url(storage_key=key, integrador_id="one",
                                                        original_filename="image.png", expires_in_seconds=900)
    token = parse_qs(urlsplit(url).query)["token"][0]
    assert ttl <= 600
    claims = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"], issuer=settings.jwt_issuer,
                        audience="autosolar-download", options={"require": ["iss", "aud", "jti"]})
    assert key not in str(claims)
    assert storage.verify_signed_download_token(token)["key"] == key
    monkeypatch.setattr(storage, "read_private_file_bytes", lambda ref: pytest.fail("leitura indevida"))
    with pytest.raises(TypeError):
        storage.load_private_asset_as_data_uri(key)
    with pytest.raises(HTTPException):
        storage.load_private_asset_as_data_uri(key, expected_integrador_id="two")
    assert storage.load_private_asset_as_data_uri("/uploads/image.png", expected_integrador_id="one") is None


def test_inline_requires_valid_passive_pdf():
    from app.core.file_security import sniff_safe_inline_mime
    assert sniff_safe_inline_mime(b"%PDF-1.7\n%%EOF") is None
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    from pypdf.actions import JavaScript
    writer.add_open_action(JavaScript("void(0)"))
    out = io.BytesIO()
    writer.write(out)
    assert sniff_safe_inline_mime(out.getvalue()) is None
    assert sniff_safe_inline_mime(_make_valid_pdf()) == "application/pdf"


@pytest.mark.parametrize("part", ["word/vbaProject.bin", "xl/externalLinks/externalLink1.xml",
                                  "word/_rels/document.xml.rels"])
def test_office_active_parts_rejected(part):
    from app.core.file_security import validate_uploaded_file_content
    buf = io.BytesIO(_make_valid_docx())
    with zipfile.ZipFile(buf, "a") as zf:
        zf.writestr(part, '<Relationships><Relationship TargetMode="External"/></Relationships>')
    with pytest.raises(HTTPException):
        validate_uploaded_file_content(".docx", buf.getvalue())


def test_svg_all_url_attributes_and_size(monkeypatch):
    svg = '<svg><path fill="URL(https://example.org)" stroke="url(#ok)" mask="url(#x) url(data:test)"/></svg>'
    result = sanitize_svg_markup(svg)
    assert "url(#ok)" in result and "example.org" not in result and "data:" not in result
    monkeypatch.setattr("app.core.svg_sanitizer.ET.fromstring", lambda _: pytest.fail("parse excessivo"))
    sanitize_svg_markup("<svg>" + "a" * (5 * 1024**2) + "</svg>")
