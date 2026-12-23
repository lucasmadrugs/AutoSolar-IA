"""A Biblioteca deve verificar o acesso e devolver somente anexos válidos."""
import io
from unittest.mock import Mock
from pypdf import PdfWriter

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.v1.normas_biblioteca import router
from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.core.config import settings
from app.core.database import get_db
from app.models.normas import NormaConcessionariaDocumento
from app.services import storage_service as storage


ROUTE = "/api/biblioteca/normas/arquivos/lei"
KEY = "global/normas/nacional/Lei 14.300.pdf"
writer = PdfWriter()
writer.add_blank_page(width=100, height=100)
out = io.BytesIO()
writer.write(out)
PDF = out.getvalue()


@pytest.fixture
def biblioteca(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "storage_backend", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://storage.example.org/rest/v1/")
    monkeypatch.setattr(settings, "supabase_storage_bucket", "teste")
    monkeypatch.setattr(settings, "supabase_service_role_key", "somente-teste")
    request = Mock(return_value=httpx.Response(200, content=PDF))
    monkeypatch.setattr(storage, "_supabase_request", request)

    doc = NormaConcessionariaDocumento(
        id="lei", tenant_id=None, storage_key=KEY, original_filename="Lei 14.300.pdf",
        content_type="application/octet-stream", file_size=len(PDF),
    )
    db = Mock()
    db.execute.return_value.scalar_one_or_none.return_value = doc
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        assert client.get(ROUTE).status_code == 401
        request.assert_not_called()
        ctx = CurrentIntegradorContext("a", "Teste", "", "free", "u", "Teste", "", "admin", "")
        app.dependency_overrides[get_current_integrador] = lambda: ctx
        yield client, doc, request


@pytest.mark.parametrize("backend", ["supabase", "local_private"])
@pytest.mark.parametrize("download", [True, False])
def test_lei_global_no_supabase(biblioteca, monkeypatch, backend, download):
    client, _, request = biblioteca
    monkeypatch.setattr(settings, "storage_backend", backend)
    res = client.get(ROUTE, params={"download": download})
    assert res.status_code == 200 and res.content == PDF
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["content-disposition"].startswith("attachment;" if download else "inline;")
    assert res.headers["cache-control"] == "private, no-store"
    request.assert_called_once_with(
        "GET", "https://storage.example.org/storage/v1/object/authenticated/teste/global/normas/nacional/Lei%2014.300.pdf",
        timeout=60.0,
    )


def test_arquivo_local_tem_prioridade_e_anexo_privado_nao_muda_de_provedor(biblioteca, monkeypatch):
    client, doc, request = biblioteca
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    target = settings.private_storage_path / KEY
    target.parent.mkdir(parents=True)
    target.write_bytes(PDF)
    assert client.get(ROUTE).content == PDF
    doc.tenant_id = "a"
    doc.storage_key = "tenants/a/normas/nacional/lei.pdf"
    assert client.get(ROUTE).status_code == 404
    request.assert_not_called()


@pytest.mark.parametrize(("tenant", "key"), [
    ("b", "tenants/b/normas/nacional/lei.pdf"),
    ("a", "tenants/b/normas/nacional/lei.pdf"),
    (None, "tenants/a/normas/nacional/lei.pdf"),
    ("a", KEY),
    (None, "global/normas/../../tenants/a/normas/lei.pdf"),
])
def test_chave_fora_do_escopo_e_bloqueada_antes_do_download(biblioteca, tenant, key):
    client, doc, request = biblioteca
    doc.tenant_id, doc.storage_key = tenant, key
    assert client.get(ROUTE).status_code == 403
    request.assert_not_called()


@pytest.mark.parametrize(("status", "code", "expected"), [
    (400, "NoSuchKey", 404), (404, "NoSuchKey", 404), (404, "NoSuchBucket", 503),
    (401, "Unauthorized", 503), (403, "AccessDenied", 503), (500, "InternalError", 503),
])
def test_erro_do_provedor_nao_vira_pdf_ou_falso_404(biblioteca, status, code, expected):
    client, _, request = biblioteca
    request.return_value = httpx.Response(status, json={"code": code, "message": KEY})
    res = client.get(ROUTE)
    assert res.status_code == expected
    assert KEY not in res.text and "somente-teste" not in res.text


@pytest.mark.parametrize("data", [b"", b"<html>sem acesso</html>", b"%PDF-truncado"])
def test_rejeita_anexo_invalido(biblioteca, data):
    client, _, request = biblioteca
    request.return_value = httpx.Response(200, content=data)
    assert client.get(ROUTE).status_code == 502


def test_falha_de_conexao_sem_exposicao_da_chave(biblioteca):
    client, _, request = biblioteca
    request.side_effect = httpx.ReadTimeout(KEY)
    res = client.get(ROUTE)
    assert res.status_code == 504 and KEY not in res.text


def test_sem_credencial_nao_grava_no_disco_efemero(biblioteca, monkeypatch):
    client, _, request = biblioteca
    monkeypatch.setattr(settings, "supabase_service_role_key", None)
    assert client.get(ROUTE).status_code == 503
    with pytest.raises(HTTPException) as exc:
        storage.put_private_bytes(storage_key=KEY, raw_bytes=PDF)
    assert exc.value.status_code == 503
    assert not (settings.private_storage_path / KEY).exists()
    request.assert_not_called()
