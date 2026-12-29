"""Retenção, isolamento e escrita otimista de documentos sintéticos Elektro."""
import hashlib

import pytest
from sqlalchemy.orm import Session

from app.api.v1 import guided_flow
from app.models.audit_log import AuditLog
from app.models.project import Project
from app.services.storage_service import tenant_storage_totals
from test_art_evidence import pdf
from test_dossier_crosscheck_manifest import env
from test_golden_elektro import _create_elektro
from _project_version import url_version_headers


@pytest.fixture
def project(env):
    c, engine = env
    url = "/api/v1/projects/" + _create_elektro(c)["id"]
    return c, engine, url, c.get(url).json()


def send(c, url, i, name="Lista.pdf", **data):
    return c.post(url + "/guided-flow/upload/neo_lista", headers=url_version_headers(c, url + "/guided-flow/upload/neo_lista"),
                  files={"file": (name, pdf(str(i)), "application/pdf")}, data=data)


@pytest.mark.parametrize("cleanup", ["delete", "anonymize"])
def test_neo_retencao_quota_expurgo_lgpd(project, cleanup):
    c, engine, url, details = project
    tenant = details["integrador_id"]
    before = tenant_storage_totals(tenant)
    versions = []
    for i in range(7):
        res = send(c, url, i)
        assert res.status_code == 200, res.text
        link = res.json()["file_url"]
        versions.append((link, c.get(link).content))
    count, size = tenant_storage_totals(tenant)
    assert count == before[0] + 6 and size >= before[1] + sum(len(raw) for _, raw in versions[1:])
    assert c.get(versions[0][0]).status_code == 404
    for link, raw in versions[1:]:
        assert c.get(link).content == raw
    with Session(engine) as db:
        history = db.get(Project, details["id"]).homologation_config["guided_flow"]["neo_history"]
        assert [v["sha256"] for v in history] == [hashlib.sha256(b).hexdigest() for _, b in versions[1:-1]]
        event = db.query(AuditLog).filter_by(acao="NEO_HISTORY_PURGED").one()
        assert event.usuario_id and event.detalhes == {
            "doc_kind": "neo_lista", "sha256": hashlib.sha256(versions[0][1]).hexdigest(),
        }
    if cleanup == "delete":
        assert c.delete(url).status_code == 204
    else:
        assert c.post("/api/clientes/" + details["cliente_id"] + "/anonimizar").status_code == 200
        with Session(engine) as db:
            assert "neo_history" not in db.get(Project, details["id"]).homologation_config["guided_flow"]
    assert tenant_storage_totals(tenant) == before


def test_neo_concorrencia_e_versao_antiga(project, monkeypatch):
    c, _, url, details = project
    assert send(c, url, 0, "á" * 100 + ".pdf").status_code == 422
    assert send(c, url, 1).status_code == 200
    before = tenant_storage_totals(details["integrador_id"])
    assert send(c, url, 2, replace_sha256="0" * 64).status_code == 409
    locks = []
    get = guided_flow.get_owned_project_or_403
    save = guided_flow.save_uploaded_file

    def read(*args, **kwargs):
        locks.append(kwargs.get("lock", False))
        return get(*args, **kwargs)

    async def changed(*args, **kwargs):
        assert locks == [False]
        saved = await save(*args, **kwargs)
        db = kwargs["db"]
        db.get(Project, kwargs["projeto_id"]).uc_number = "123000"
        db.flush()
        return saved

    monkeypatch.setattr(guided_flow, "get_owned_project_or_403", read)
    monkeypatch.setattr(guided_flow, "save_uploaded_file", changed)
    assert send(c, url, 3).status_code == 409
    assert locks == [False, True]
    assert tenant_storage_totals(details["integrador_id"]) == before


def test_neo_falha_expurgo_preserva_atual(project, monkeypatch):
    from types import SimpleNamespace
    from app.services.attachment_retention import drain_project_pending_purges
    from app.services.utility_modules.neo_gd import retention

    c, engine, url, details = project
    first = send(c, url, 0).json()["file_url"]
    current = first
    for i in range(1, 6):
        current = send(c, url, i).json()["file_url"]
    monkeypatch.setattr(retention, "delete_private_file", lambda *_a, **_kw: False)
    res7 = send(c, url, 6)
    assert res7.status_code == 200, res7.text
    latest = res7.json()["file_url"]
    assert c.get(current).status_code == 200
    assert c.get(latest).status_code == 200
    with Session(engine) as db:
        proj = db.get(Project, details["id"])
        pending = (proj.homologation_config or {}).get("guided_flow", {}).get("pending_purges") or []
        assert len(pending) == 1
        queued_key = pending[0]["storage_key"]
    # Recupera storage e drena via caller de produção fora de lock
    orig_delete = retention.delete_private_file
    monkeypatch.undo()
    ctx = SimpleNamespace(integrador_id=details["integrador_id"], usuario_id=None, client_ip=None)
    with Session(engine) as db:
        failed = drain_project_pending_purges(db, ctx, details["id"])
        assert failed == []
    with Session(engine) as db:
        proj = db.get(Project, details["id"])
        assert not ((proj.homologation_config or {}).get("guided_flow", {}).get("pending_purges") or [])
        assert queued_key
    assert c.get(first).status_code == 404
    assert c.get(current).status_code == 200
    assert c.get(latest).status_code == 200
    del orig_delete


def test_neo_troca_expurga_por_tipo_e_recusa_chave_alheia(project, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.services.attachment_retention import drain_project_pending_purges
    from app.services.guided_flow_service import handle_utility_switch
    from app.services.utility_modules.neo_gd import retention

    c, engine, url, details = project
    for i in range(6):
        assert send(c, url, i).status_code == 200
    ctx = SimpleNamespace(integrador_id=details["integrador_id"], usuario_id=None, client_ip=None)
    with Session(engine) as db:
        p = db.get(Project, details["id"])
        state = p.homologation_config["guided_flow"]
        oldest = state["neo_history"][0]
        original = oldest["storage_key"]
        oldest["storage_key"] = original.replace(details["id"], "outro")
        with pytest.raises(HTTPException) as exc:
            retention.archive(db, ctx, p, state, [state["uploads"]["neo_lista"]])
        assert exc.value.status_code == 409
        oldest["storage_key"] = original
        removed = []
        monkeypatch.setattr(retention, "delete_private_file", lambda key, **kw: removed.append(key) or True)
        handle_utility_switch(p, "Neoenergia Elektro", "Neoenergia Brasília", db=db, ctx=ctx)
        # Sem I/O remoto durante a troca/lock de banco: apenas enfileira
        assert removed == []
        pending = p.homologation_config["guided_flow"].get("pending_purges") or []
        assert [item["storage_key"] for item in pending] == [original]
        assert len(p.homologation_config["guided_flow"]["neo_history"]) == 5
        db.commit()
    with Session(engine) as db:
        failed = drain_project_pending_purges(db, ctx, details["id"], delete_fn=retention.delete_private_file)
        assert failed == []
        assert removed == [original]
    with Session(engine) as db:
        p_after = db.get(Project, details["id"])
        assert not (p_after.homologation_config["guided_flow"].get("pending_purges") or [])

