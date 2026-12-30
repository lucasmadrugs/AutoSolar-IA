"""Cotas físicas e movimentação de uploads sintéticos. Sem storage de rede."""
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.services import storage_service as storage
from test_p11_sync_and_quotas import env, _register  # noqa: F401
from test_p03_upload_xss_security import _make_valid_pdf


@pytest.fixture
def vault(env):
    sessions, client = env
    tenant = _register(client, "storage@example.test")["integrador_id"]
    return sessions, tenant


def put(sessions, key, data):
    with sessions.begin() as db:
        storage.put_private_bytes(db=db, storage_key=key, raw_bytes=data)


@pytest.mark.parametrize("setting,limit,code", [
    ("project_upload_max_files", 1, "project_file_count"),
    ("project_upload_max_bytes", 1, "project_storage_bytes"),
    ("quota_free_max_files", 1, "tenant_file_count"),
    ("quota_free_max_storage_bytes", 1, "tenant_storage_bytes"),
])
def test_physical_limits(vault, monkeypatch, setting, limit, code):
    sessions, tenant = vault
    prefix = f"tenants/{tenant}/projetos"
    pdf = _make_valid_pdf()
    put(sessions, prefix + "/a/invoice/one.pdf", pdf)
    monkeypatch.setattr(settings, setting, limit)
    with pytest.raises(HTTPException) as error:
        put(sessions, prefix + "/a/art_assinada/two.pdf", pdf)
    assert error.value.status_code == 429 and error.value.headers["X-Upload-Error"] == code
    assert storage.read_private_file_bytes(prefix + "/a/invoice/one.pdf") == pdf
    assert storage.tenant_storage_totals(tenant)[0] == 1
    if code == "project_file_count":
        put(sessions, prefix + "/b/invoice/three.pdf", pdf)


def test_promotion_respects_project_budget_and_preserves_draft(vault, monkeypatch):
    sessions, tenant = vault
    draft = f"tenants/{tenant}/projetos/rascunho/invoice/new.pdf"
    target = f"tenants/{tenant}/projetos/p/invoice/new.pdf"
    pdf = _make_valid_pdf()
    put(sessions, draft, pdf)
    monkeypatch.setattr(settings, "project_upload_max_bytes", len(pdf))
    with pytest.raises(HTTPException) as error:
        storage.promote_draft_storage_key(current_key=draft, integrador_id=tenant,
                                          projeto_id="p", tipo_documento="invoice", stored_filename="new.pdf")
    assert error.value.headers["X-Upload-Error"] == "project_storage_bytes"
    assert storage.read_private_file_bytes(draft) == pdf
    assert storage.read_private_file_bytes(target) is None


def test_no_overwrite_or_reassignment(vault):
    sessions, tenant = vault
    prefix = f"tenants/{tenant}/projetos"
    draft, existing = prefix + "/rascunho/invoice/a.pdf", prefix + "/p/invoice/a.pdf"
    one, two = _make_valid_pdf(), _make_valid_pdf(2)
    put(sessions, existing, one)
    put(sessions, draft, two)
    with pytest.raises(HTTPException) as error:
        put(sessions, existing, two)
    assert error.value.status_code == 409
    for source, project, status in [(draft, "p", 409), (existing, "q", 403)]:
        with pytest.raises(HTTPException) as error:
            storage.promote_draft_storage_key(current_key=source, integrador_id=tenant,
                                              projeto_id=project, tipo_documento="invoice", stored_filename="a.pdf")
        assert error.value.status_code == status
    assert storage.read_private_file_bytes(existing) == one
    assert storage.read_private_file_bytes(draft) == two
