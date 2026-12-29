"""Isolamento da geração individual, evidências e publicação do manifesto ESS."""

import hashlib
import io
import json
from zipfile import ZipFile

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session
from test_art_evidence import pdf
from test_dossier_crosscheck_manifest import env, _create_ess_project
from test_energisa_official_api import account, _prepared

from app.api.v1 import guided_flow
from app.models.audit_log import AuditLog
from app.models.project import Project
from app.services import homologation_service as hom, storage_service
from _project_version import url_version_headers


def test_ess_individual_uses_only_saved_data(account):
    client, root = _prepared(account)
    url = root + "/homologation/document/"
    for key, payload in [
        ("official_sheet", {"entrance_breaker_a": 63}),
        ("official_compensation", {"credit_allocations": []}),
        ("official_print", {"official_forms": None}),
        ("memorial", {"site_survey": None}),
        ("access_form", {"official_forms": {}}),
        ("cad_dxf", {"include_trifilar": True}),
        ("site_pdf", {"site_survey": {"uc": "0000"}}),
    ]:
        res = client.post(url + key, json=payload)
        assert res.status_code == 422 and "CONFIG_NAO_SALVA" in res.text, key
    for key in ("official_sheet", "official_compensation"):
        assert client.post(url + key, json={}).status_code == 200


def test_early_zip_refusal(env, monkeypatch):
    client, engine = env
    pid = _create_ess_project(client)["id"]

    def forbidden(*args, **kwargs):
        pytest.fail("Não deve gerar artefatos")

    monkeypatch.setattr(hom, "_build_all_dossier_artifacts", forbidden)
    with Session(engine) as db, pytest.raises(HTTPException) as error:
        p = db.get(Project, pid)
        hom.generate_homologation_zip(db, p, p.technical_profile, export_mode="pronto")
    assert error.value.status_code == 422 and "ESS_ESTUDO" in str(error.value.detail)


def test_zip_manifest_discards_sensitive_divergences(env):
    client, engine = env
    pid = _create_ess_project(client)["id"]
    with Session(engine) as db:
        p = db.get(Project, pid)
        overrides = {
            "art": {"engineer_name": "RT-privado-ABCDE", "contract_value_brl": 876543.21},
            "proposal": {"contract_value_brl": 213456.78},
        }
        raw, _ = hom.generate_homologation_zip(db, p, p.technical_profile, crosscheck_overrides=overrides)
    with ZipFile(io.BytesIO(raw)) as z:
        exported = z.read("00_Manifesto_Dossie.json").decode()
    man = json.loads(exported)
    assert {"art_rt", "contract_value_brl"} <= {d["field"] for d in man["crosscheck"]["divergences"]}
    for private in ("RT-privado-ABCDE", "Eng. Manifesto", "876543", "213456"):
        assert private not in exported
    assert "fingerprint" not in man["ess_review"] and not man.get("input_fingerprint")


def send(c, root, data, old=None):
    return c.post(
        root + "/guided-flow/upload/ess_ensaio", headers=url_version_headers(c, root + "/guided-flow/upload/ess_ensaio"),
        files={"file": ("doc.pdf", data, "application/pdf")},
        data={"replace_sha256": old} if old else {},
    )


def test_metadata_only_until_export(env, monkeypatch):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    root = "/api/v1/projects/" + pid
    assert send(c, root, pdf("Laudo")).status_code == 200
    reads = []

    def changed(key):
        reads.append(key)
        return b"alterado"

    monkeypatch.setattr(storage_service, "read_private_file_bytes", changed)
    result = c.get(root + "/guided-flow").json()["ess_review"]
    assert not reads
    response = c.post(
        root + "/guided-flow/ess-confirmations", headers=url_version_headers(c, root + "/guided-flow/ess-confirmations"),
        json={"item": "ensaio", "choice": "confirmar", "fingerprint": result["fingerprint"]},
    )
    assert response.status_code == 200
    assert c.get(root + "/homologation/manifest").status_code == 200
    assert not reads
    with Session(engine) as db:
        p = db.get(Project, pid)
        raw, _ = hom.generate_homologation_zip(db, p, p.technical_profile)
    with ZipFile(io.BytesIO(raw)) as z:
        man = json.loads(z.read("00_Manifesto_Dossie.json"))
    assert len(reads) == 1
    item = next(i for i in man["ess_review"]["items"] if i["id"] == "ensaio")
    assert item["stale"] and not item["confirmed"]


def test_stale_upload_rechecks_project_after_unlocked_io(env, monkeypatch):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    root = "/api/v1/projects/" + pid
    fetch = guided_flow.get_owned_project_or_403
    save = guided_flow.save_uploaded_file
    events = []
    staged = []

    def capture(*args, **kwargs):
        events.append("lock" if kwargs.get("lock") else "read")
        return fetch(*args, **kwargs)

    async def interleaved(*args, **kwargs):
        events.append("io")
        with Session(engine) as db:
            p = db.get(Project, pid)
            p.client_name = "Alterado em outra sessão"
            db.commit()
        result = await save(*args, **kwargs)
        staged.append(result["storage_key"])
        return result

    monkeypatch.setattr(guided_flow, "get_owned_project_or_403", capture)
    monkeypatch.setattr(guided_flow, "save_uploaded_file", interleaved)
    res = send(c, root, pdf("Concorrência"))
    assert events[:3] == ["read", "io", "lock"]
    assert res.status_code == 409
    assert not storage_service.read_private_file_bytes(staged[0])
    with Session(engine) as db:
        assert db.get(Project, pid).client_name == "Alterado em outra sessão"


def test_replaced_pdf_cleanup_is_durable_and_retried(env, monkeypatch):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    root = "/api/v1/projects/" + pid
    first, second = pdf("Anterior"), pdf("Vigente")
    assert send(c, root, first).status_code == 200

    def state():
        with Session(engine) as db:
            return db.get(Project, pid).homologation_config["guided_flow"]

    key = state()["uploads"]["ess_ensaio"]["storage_key"]
    with monkeypatch.context() as mp:
        mp.setattr(guided_flow, "delete_private_file", lambda *a, **kw: False)
        res = send(c, root, second, hashlib.sha256(first).hexdigest())
        assert res.status_code == 503
        assert key in state()["ess_pending_deletes"]
    assert send(c, root, pdf("Substituição"), hashlib.sha256(second).hexdigest()).status_code == 200
    assert not state().get("ess_pending_deletes")
    assert not storage_service.read_private_file_bytes(key)
    with Session(engine) as db:
        events = {log.acao for log in db.query(AuditLog).filter_by(entidade_id=pid)}
        assert {"ESS_DELETE_PENDING", "ESS_DELETE_DONE"} <= events


@pytest.mark.parametrize("action", ["delete", "anonymize"])
def test_pending_cleanup_participates_in_erasure(env, monkeypatch, action):
    c, engine = env
    project = _create_ess_project(c)
    pid = project["id"]
    root = "/api/v1/projects/" + pid
    data = pdf("Versão anterior")
    assert send(c, root, data).status_code == 200

    def unavailable(*args, **kwargs):
        raise OSError("cofre indisponível")

    with monkeypatch.context() as mp:
        mp.setattr(guided_flow, "delete_private_file", unavailable)
        assert send(c, root, pdf("Atual"), hashlib.sha256(data).hexdigest()).status_code == 503
    with Session(engine) as db:
        state = db.get(Project, pid).homologation_config["guided_flow"]
        (previous,) = state["ess_pending_deletes"]
        current = state["uploads"]["ess_ensaio"]["storage_key"]
        assert previous != current
        assert storage_service.read_private_file_bytes(previous) == data
        assert storage_service.read_private_file_bytes(current)
    if action == "delete":
        assert c.delete(root).status_code == 204
    else:
        assert c.post("/api/clientes/" + project["cliente_id"] + "/anonimizar").status_code == 200
    assert not storage_service.read_private_file_bytes(previous)
    assert not storage_service.read_private_file_bytes(current)


def test_cleanup_never_targets_current_or_foreign_objects(env):
    from app.services.ess_review import pending_deletes

    c, engine = env
    pid = _create_ess_project(c)["id"]
    with Session(engine) as db:
        p = db.get(Project, pid)
        active = f"tenants/{p.integrador_id}/projetos/{pid}/ess_ensaio/" + "a" * 32 + ".pdf"
        for key in (active, active.replace(pid, "outro"), active.replace(p.integrador_id, "fora")):
            with pytest.raises(HTTPException) as exc:
                pending_deletes(
                    p, {"uploads": {"ess_ensaio": {"storage_key": active}}, "ess_pending_deletes": [key]}
                )
            assert exc.value.status_code == 422


def test_non_ess_individual_override_preserved(account):
    from test_energisa_v9 import create

    c, _ = account
    root = create(account, utility_company="CPFL Paulista")
    res = c.post(root + "/homologation/document/plaque", json={"entrance_breaker_a": 63})
    assert res.status_code == 200 and res.content.startswith(b"%PDF")
