"""Contratos da revisão ESS. Projetos e PDFs sintéticos, sem dados reais."""

import hashlib
import io
import json
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session
from test_art_evidence import pdf
from test_dossier_crosscheck_manifest import env, _create_ess_project, EXPORT_HEADERS
from test_ess_review import project, items, accept, reasons, _base_eng

from app.models.audit_log import AuditLog
from app.models.integrador import Usuario
from app.models.project import Project
from app.services.ess_review import build_ess_review, effective_pronto
from app.services.engineering_validations import evaluate_electrical_validations
from app.services.utility_modules import manifest_for, energisa
from _project_version import url_version_headers


def test_no_unsaved_export(env):
    c, _ = env
    root = "/api/v1/projects/" + _create_ess_project(c)["id"] + "/homologation/dossier/"
    for path in ("zip", "unified-pdf"):
        url = root + path + "?export_mode=pronto"
        for body in (
            {"site_survey": None},
            {"official_forms": None},
            {"site_survey": {}},
            {"site_survey": {"uc": "999999"}},
            {"official_forms": {"city": "Município sintético"}},
            {"credit_allocations": [{"uc_number": "999999", "holder_name": "Teste", "percentage": 50}]},
            {"official_forms": {}},
            {"credit_allocations": []},
            {"credit_allocations": None},
            {"entrance_photo_url": None},
            {"module_doc_id": None},
            {"inverter_doc_id": None},
        ):
            result = c.post(url, json=body, headers=EXPORT_HEADERS)
            assert result.status_code == 422
            if body.get("credit_allocations", False) is not None:
                assert "CONFIG_NAO_SALVA" in result.text, body
        for body in ({}, None):
            result = c.post(url, json=body, headers=EXPORT_HEADERS)
            assert result.status_code == 422 and "ESS_ESTUDO" in result.text


def test_study_only_zip(env):
    c, _ = env
    root = "/api/v1/projects/" + _create_ess_project(c)["id"]
    report = c.get(root + "/guided-flow").json()["ess_review"]
    assert report["study_only"]
    assert "somente estudo" in manifest_for("ESS").identidade.promessa_honesta
    assert "somente estudo" not in manifest_for("EMT").identidade.promessa_honesta
    result = c.post(root + "/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert result.status_code == 200
    with ZipFile(io.BytesIO(result.content)) as z:
        man = json.loads(z.read("00_Manifesto_Dossie.json"))
        assert man["ess_review"]["study_only"] and man["export_mode"] == "estudo"
        assert "somente estudo" in z.read("00_Pendencias.txt").decode().lower()
        assert not man["apto_para_protocolo"]


def test_13A_never_waived():
    p = project()
    string = _base_eng().strings[0].model_copy(update={"fuse_spec": "13A"})
    eng = _base_eng(equipment={"module_isc_a": 10}, strings=[string] * 3)
    eng.blockers, eng.pronto_blockers, _ = evaluate_electrical_validations(p, eng, {})
    with pytest.raises(HTTPException) as err:
        accept(p, eng, "gpv")
    assert err.value.status_code == 422
    assert any("FUSIVEL_GPV" in r for r in reasons(p, eng))
    # Mesmo um relatório antigo que já indique aceite não dispensa o piso.
    legacy = {"items": [{"id": "gpv", "confirmed": True}]}
    assert any(f.code == "FUSIVEL_GPV_INSUFICIENTE" for f in effective_pronto(eng, legacy))


def test_canonical_applicant_modality_and_dps():
    p = project(guided_flow={"applicant_is_holder": True}, official_forms={"modality": "multiplas"})
    p.canonical_data = {"applicant_role": "rt"}
    eng = _base_eng(
        ac_circuit={"ac_spd_in_ka": 10, "ac_spd_imax_ka": 20},
        dc_circuit={"dc_cable_distance_m": 9, "dc_spd_in_ka": 0.1, "dc_spd_imax_ka": 0.2},
    )
    ids = items(p, eng)
    assert {"procuracao", "compensacao", "dps"} <= ids.keys()
    assert "interpretacoes" not in ids
    assert "prancha" not in ids
    assert "desenho" in build_ess_review(project(grid_voltage="127/254"), None, eng)["scope_notice"]


@pytest.mark.parametrize(
    "field",
    [
        "company_name",
        "cnpj",
        "engineer_name",
        "rnp",
        "registration_number",
        "email",
        "phone",
        "logo_url",
        "signature_url",
        "address",
        "professional_title",
    ],
)
def test_profile_invalidates(field):
    p = project()
    eng = _base_eng()
    accept(p, eng, "portal")
    report = build_ess_review(p, SimpleNamespace(**{field: "outra origem"}), eng)
    assert next(i for i in report["items"] if i["id"] == "portal")["stale"]


def test_revision_receipt_and_replay(env, monkeypatch):
    c, engine = env
    url = "/api/v1/projects/" + _create_ess_project(c)["id"] + "/guided-flow"

    def get():
        return c.get(url).json()["ess_review"]

    def post(report):
        return c.post(
            url + "/ess-confirmations",
            headers=url_version_headers(c, url + "/ess-confirmations"),
            json={"choice": "confirmar", "item": "portal", "fingerprint": report["fingerprint"]},
        )

    norm = manifest_for("ESS").identidade.normas[0]
    assert "26/10/2026" in norm.vigencia and not norm.vigencia_confirmada
    old = get()
    assert post(old).status_code == 200
    assert post(old).status_code == 200
    with Session(engine) as db:
        assert db.query(AuditLog).filter_by(acao="CONFIRM_ESS_ITEM").count() == 1
    monkeypatch.setitem(energisa.MANIFEST, "sha256_ndu013", "f" * 64)
    assert get()["revision_changed"] and post(old).status_code == 409
    assert post(get()).status_code == 200
    assert not get()["revision_changed"]
    portal = next(i for i in get()["items"] if i["id"] == "portal")
    assert portal["role"] == "admin" and portal["by"]
    with Session(engine) as db:
        db.get(Usuario, portal["by"]).role = "viewer"
        db.commit()
    assert post(get()).status_code == 403


def test_corruption_422(env):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    for updates in (
        {"credit_allocations": [None]},
        {"credit_allocations": "x"},
        {"guided_flow": {"ess_confirmations": {"portal": ["x"]}}},
    ):
        with Session(engine) as db:
            p = db.get(Project, pid)
            p.homologation_config = updates
            db.commit()
        for suffix in ("guided-flow", "homologation/manifest"):
            assert c.get(f"/api/v1/projects/{pid}/" + suffix).status_code == 422


def test_requires_typed_evidence(env):
    c, engine = env
    pid = _create_ess_project(c)["id"]
    url = f"/api/v1/projects/{pid}/guided-flow"

    def report():
        return c.get(url).json()["ess_review"]

    def send(item):
        return c.post(
            url + "/ess-confirmations",
            headers=url_version_headers(c, url + "/ess-confirmations"),
            json={
                "choice": "inmetro" if item == "certificado" else "confirmar",
                "item": item,
                "fingerprint": report()["fingerprint"],
            },
        )

    assert send("ensaio").status_code == 422
    assert send("certificado").status_code == 422
    data = pdf("Ensaio sintetico")
    result = c.post(url + "/upload/ess_ensaio", headers=url_version_headers(c, url + "/upload/ess_ensaio"), files={"file": ("doc.pdf", data, "application/pdf")})
    assert result.status_code == 200
    assert send("ensaio").status_code == 200 and send("certificado").status_code == 422
    item = next(i for i in report()["items"] if i["id"] == "ensaio")
    assert item["confirmed"] and item["evidence"]["sha256"] == hashlib.sha256(data).hexdigest()
    with Session(engine) as db:
        p = db.get(Project, pid)
        cfg = p.homologation_config
        cfg["guided_flow"]["uploads"]["ess_ensaio"]["sha256"] = "0" * 64
        p.homologation_config = dict(cfg)
        from sqlalchemy.orm.attributes import flag_modified

        flag_modified(p, "homologation_config")
        db.commit()
    assert send("ensaio").status_code == 422


def test_signed_pdf_and_replacement(env):
    from test_golden_energisa import _create_energisa_project

    c, _ = env
    pid = _create_energisa_project(c, connection="Trifásico", modules=24, kwh=1800)["id"]
    root = f"/api/v1/projects/{pid}"
    url = root + "/guided-flow"

    def review():
        return c.get(url).json()["ess_review"]

    def sign(ref=None):
        return c.post(
            url + "/ess-confirmations",
            headers=url_version_headers(c, url + "/ess-confirmations"),
            json={
                "choice": "gov_br_aceite",
                "reference": ref,
                "item": "assinatura",
                "fingerprint": review()["fingerprint"],
            },
        )

    def upload(kind, data, old=None):
        return c.post(
            url + "/upload/" + kind,
            headers=url_version_headers(c, url + "/upload/" + kind),
            files={"file": ("doc.pdf", data, "application/pdf")},
            data={"replace_sha256": old} if old else {},
        )

    def signature():
        return next(i for i in review()["items"] if i["id"] == "assinatura")

    ref = "referencia-restrita-53"
    assert signature()["evidence"]["kind"] == "ess_assinatura"
    assert sign(ref).status_code == 422
    assert upload("ess_prancha", pdf("Prancha sintetica")).status_code == 200
    assert sign(ref).status_code == 422
    data = pdf("Assinatura sintetica")
    assert upload("ess_assinatura", data).status_code == 200
    assert sign().status_code == 422
    assert sign(ref).status_code == 200
    item = signature()
    assert item["confirmed"] and item["reference"] == ref and item["actor_name"]
    old = item["evidence"]["stored_sha256"]
    assert old == hashlib.sha256(data).hexdigest()
    manifest = c.get(root + "/homologation/manifest")
    assert manifest.status_code == 200
    assert all(v not in manifest.text for v in [old, ref, item["by"], item["actor_name"]])
    public = next(i for i in manifest.json()["ess_review"]["items"] if i["id"] == "assinatura")
    assert public["confirmed"] and public["evidence"]["kind"] == "ess_assinatura"
    assert upload("ess_assinatura", data, "0" * 64).status_code == 409
    assert upload("ess_assinatura", b"invalid", old).status_code in (400, 415, 422)
    assert signature()["confirmed"]
    assert upload("ess_assinatura", pdf("Outra versao"), old).status_code == 200
    assert signature()["stale"] and not signature()["confirmed"]


def test_unknown_slug_controlled():
    from app.services.utility_modules import code_for

    with pytest.raises(HTTPException) as err:
        code_for(energisa, "inexistente")
    assert err.value.status_code == 422
