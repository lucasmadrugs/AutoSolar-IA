"""Testes de endurecimento e modulação por concessionária (PR #54 Neoenergia Elektro)."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.normas import NormaConcessionariaDocumento
from app.models.project import Project
from app.services import attachment_retention, normas_seed, storage_service
from app.services.equipment_library import ensure_default_equipment_library
from app.services.guided_flow_service import handle_utility_switch
from app.services.utility_modules.neo_gd import documents as neo_docs
from app.services.utility_modules.neo_gd import profiles
from test_art_evidence import pdf, upload as upload_art
from test_golden_elektro import EXPORT_HEADERS, _create_elektro
from test_neoenergia_grupo import survey


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path}/hardening.db",
        connect_args={"check_same_thread": False},
    )
    database.Base.metadata.create_all(engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False)

    def get_session():
        with SessionMaker() as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
        patch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
        patch.setitem(app.dependency_overrides, database.get_db, get_session)
        with SessionMaker() as db:
            ensure_default_equipment_library(db)
        client = TestClient(app)
        res = client.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Elektro Hardening Engenharia",
                "nome_usuario": "Eng. Hardening",
                "email": f"hardening-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201, res.text
        client.put(
            "/api/v1/profile",
            json={
                "company_name": "Elektro Hardening Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(19) 99999-0000",
                "address": "Limeira - SP",
                "engineer_name": "Eng. Hardening",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506666111",
                "rnp": "2614000666",
            },
        )
        yield client, SessionMaker
        client.close()
    engine.dispose()


def _png_bytes(color: str = "blue") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, "PNG")
    return buf.getvalue()


def _create_cpfl(client):
    res = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente CPFL Teste",
            "client_document": "390.533.447-05",
            "installation_address": "Rua das Flores, 50 - Campinas - SP",
            "client_phone": "19999990001",
            "client_email": "cpfl@example.org",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.85,
            "uc_number": "7700112233",
            "consumer_class": "B1 — Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "consumption_history": [{"month": "JAN/26", "kwh": 420}],
            "module_count_override": 8,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_pronto_package_hostile_filename_zero_pii(env):
    client, SessionMaker = env
    res_p = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente Elektro Dourado",
            "client_document": "390.533.447-05",
            "installation_address": "Rua Boa Morte, 100 - Limeira - SP",
            "client_phone": "19999998888",
            "client_email": "projeto@example.org",
            "utility_company": "Neoenergia Elektro",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.91,
            "uc_number": "8800112233",
            "consumer_class": "B1 — Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "consumption_history": [{"month": "JAN/26", "kwh": 480}],
            "module_count_override": 8,
        },
    )
    assert res_p.status_code == 201, res_p.text
    item = res_p.json()
    pid = item["id"]
    url = f"/api/v1/projects/{pid}"
    uc = "8800112233"
    cpf_digits = "39053344705"
    assert client.put(
        url + "/homologation/config",
        json={
            "uc_number": uc,
            "grid_voltage": "127/220",
            "subgroup": "B1",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    ).status_code == 200
    guided = url + "/guided-flow"
    assert client.put(
        guided + "/state",
        json={
            "latitude": "-22.5647",
            "longitude": "-47.4017",
            "coordenada_confirmada": True,
            "module_fields": dict(survey(), neo_art_kw=item["inverter_power_kw"]),
        },
    ).status_code == 200
    for kind, color in (("entrance_photo", "blue"), ("breaker_photo", "grey")):
        assert client.post(
            url + "/homologation/photo/" + kind,
            files={"file": (f"Foto_{cpf_digits}_{uc}.png", _png_bytes(color), "image/png")},
        ).status_code == 200
    hostile_marker = "Titular_39053344705_UC_8800112233"
    for kind in profiles.UPLOADS:
        if kind == "neo_contrato":
            continue
        raw = pdf("Documento sintetico", kind)
        res = client.post(
            guided + "/upload/" + kind,
            files={"file": (f"{hostile_marker}_{kind}.pdf", raw, "application/pdf")},
        )
        assert res.status_code == 200, res.text
    raw_id = pdf("Identificacao sintetica")
    assert client.post(
        guided + "/upload/identificacao_titular",
        files={"file": (f"{hostile_marker}_id.pdf", raw_id, "application/pdf")},
    ).status_code == 200

    art_data = pdf("ART - CREA", "Numero da ART: TESTE-PII", "Titular: Cliente Elektro Dourado")
    assert upload_art(client, url, art_data).status_code == 200
    review = client.put(url + "/art/config", json={"protocol_number": "TESTE-PII"}).json()["review"]
    assert client.put(
        url + "/art/config",
        json={
            "protocol_number": "TESTE-PII",
            "review_sha256": hashlib.sha256(art_data).hexdigest(),
            "review_fingerprint": review["fingerprint"],
            "confirm_review": True,
        },
    ).status_code == 200

    flow = client.get(guided).json()
    assert client.put(guided + "/state", json={"neo_confirm_hash": flow["neo_review"]["digest"]}).status_code == 200

    res_zip = client.post(url + "/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert res_zip.status_code == 200, res_zip.text[:400]
    with zipfile.ZipFile(io.BytesIO(res_zip.content)) as pkg:
        names = pkg.namelist()
        assert all(hostile_marker not in n and cpf_digits not in n and uc not in n for n in names)
        manifest_raw = pkg.read("00_Manifesto_Dossie.json").decode("utf-8")
        assert hostile_marker not in manifest_raw
        assert cpf_digits not in manifest_raw
        assert uc not in manifest_raw
        manifest = json.loads(manifest_raw)
        assert set(manifest) == {"review", "rules", "sources", "documents"}
        eq_pdf = pkg.read("05_Datasheets_e_Inmetro.pdf")
        eq_text = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(eq_pdf)).pages)
        assert uc not in eq_text
        assert cpf_digits not in eq_text
        assert hostile_marker not in eq_text


def test_estudo_manifest_sanitized_with_internal_warning_and_no_events(env):
    client, _ = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    secret_event = "DEVOLUTIVA_INTERNA_SIGILOSA_999"
    assert client.put(
        url + "/guided-flow/state",
        json={
            "module_fields": {
                "neo_etapa": "Devolutiva",
                "neo_protocolo": "PROT-999",
                "neo_devolutiva": secret_event,
            }
        },
    ).status_code == 200

    res = client.get(url + "/homologation/manifest?export_mode=estudo")
    assert res.status_code == 200, res.text
    body = res.json()
    raw = json.dumps(body)
    assert body["compartilhavel"] is False
    assert body["aviso_interno"]
    assert body["approval"]["approved_by"] == "Revisão interna de estudo"
    assert secret_event not in raw
    assert "neo_events" not in raw
    assert "events" not in body


def test_concurrent_two_tab_upload_and_export_no_deadlock_and_zero_art_reads_on_common_path(env, monkeypatch):
    client, _ = env
    item = _create_elektro(client)
    pid = item["id"]
    url = f"/api/v1/projects/{pid}"
    art_data = pdf("ART - CREA", "Numero da ART: CONC-1")
    assert upload_art(client, url, art_data).status_code == 200
    review = client.put(url + "/art/config", json={"protocol_number": "CONC-1"}).json()["review"]
    assert client.put(
        url + "/art/config",
        json={
            "protocol_number": "CONC-1",
            "review_sha256": hashlib.sha256(art_data).hexdigest(),
            "review_fingerprint": review["fingerprint"],
            "confirm_review": True,
        },
    ).status_code == 200

    reads: list[str] = []
    orig_read = storage_service.read_private_file_bytes

    def spy_read(key):
        reads.append(key)
        return orig_read(key)

    monkeypatch.setattr(storage_service, "read_private_file_bytes", spy_read)
    monkeypatch.setattr("app.services.art_evidence.read_private_file_bytes", spy_read)

    assert client.get(url + "/art").status_code == 200
    assert client.get(url + "/guided-flow").status_code == 200
    assert client.get(url + "/homologation/manifest").status_code == 200
    assert reads == []

    doc_bytes = pdf("Lista concorrente")

    def do_upload(idx: int):
        return client.post(
            url + "/guided-flow/upload/neo_lista",
            files={"file": (f"lista_{idx}.pdf", doc_bytes, "application/pdf")},
        ).status_code

    def do_manifest():
        return client.get(url + "/homologation/manifest").status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(do_upload, 1),
            pool.submit(do_upload, 2),
            pool.submit(do_manifest),
        ]
        statuses = [f.result() for f in futures]
    assert all(s in (200, 409) for s in statuses)
    assert 200 in statuses
    assert reads == []


def test_universal_retention_and_partial_purge_retry_queue_across_utilities(env, monkeypatch):
    client, SessionMaker = env
    item = _create_cpfl(client)
    pid = item["id"]
    url = f"/api/v1/projects/{pid}"
    for i in range(7):
        res = client.post(
            url + "/guided-flow/upload/identificacao_titular",
            files={"file": (f"rg_{i}.pdf", pdf(f"RG versao {i}"), "application/pdf")},
        )
        assert res.status_code == 200, res.text
        res_photo = client.post(
            url + "/homologation/photo/entrance_photo",
            files={"file": (f"foto_{i}.png", _png_bytes("blue" if i % 2 == 0 else "green"), "image/png")},
        )
        assert res_photo.status_code == 200, res_photo.text

    with SessionMaker() as db:
        proj = db.get(Project, pid)
        cfg = proj.homologation_config or {}
        from collections import Counter
        hist = (cfg.get("guided_flow") or {}).get("attachment_history") or []
        by_kind = Counter(e.get("doc_kind") for e in hist)
        assert by_kind and all(cnt <= attachment_retention.MAX_PREVIOUS for cnt in by_kind.values()), by_kind
        assert len(cfg.get("photo_history") or []) <= attachment_retention.MAX_PREVIOUS

    monkeypatch.setattr("app.api.v1.projects.delete_private_file", lambda *a, **kw: False)
    del_res = client.delete(url)
    assert del_res.status_code == 503
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        assert proj is not None
        gf_cfg = (proj.homologation_config or {}).get("guided_flow") or {}
        assert gf_cfg.get("pending_purges") or (proj.homologation_config or {}).get("pending_purges")

        drained_keys: list[str] = []
        fake_ctx = SimpleNamespace(integrador_id=proj.integrador_id, usuario_id="test-user", client_ip="127.0.0.1")
        failed = attachment_retention.drain_pending_purges(db, fake_ctx, proj, delete_fn=lambda key, **kw: (drained_keys.append(key) or True))
        assert failed == []
        assert not ((proj.homologation_config or {}).get("guided_flow") or {}).get("pending_purges")
        assert drained_keys


def test_no_module_pollution_and_clean_utility_switch(env):
    client, SessionMaker = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    res = client.put(
        url + "/homologation/config",
        json={
            "uc_number": "8800112233",
            "grid_voltage": "127/220",
            "official_forms_draft": {"signing_city": "Palmas"},
            "ac_spd_side": "rede",
            "include_trifilar": True,
        },
    )
    assert res.status_code == 200, res.text
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        cfg = proj.homologation_config or {}
        assert "official_forms_draft" not in cfg
        assert "site_survey" not in cfg
        assert "ac_spd_side" not in cfg
        assert not cfg.get("include_trifilar")

    fake_project = SimpleNamespace(
        homologation_config={
            "uc_number": "8800112233",
            "official_forms_draft": {"signing_city": "Palmas"},
            "site_survey": {"roof": "A"},
            "ac_spd_side": "rede",
            "include_trifilar": True,
            "mono_fv_single_pole": True,
            "credit_allocations": [{"uc_number": "1", "document": "39053344705", "percentage": 100}],
            "guided_flow": {
                "module_fields": {"neoenergia": survey()},
                "ess_confirmations": {"item": True},
                "ess_revision": 2,
                "neo_review": {"digest": "abc"},
                "neo_events": [{"neo_etapa": "Coleta"}],
                "uploads": {"neo_lista": {"storage_key": "old-neo"}},
                "credit_change_requested": True,
            },
        }
    )
    handle_utility_switch(fake_project, "Neoenergia Elektro", "Energisa Tocantins")
    cfg_after = fake_project.homologation_config
    assert cfg_after["uc_number"] == "8800112233"
    assert "official_forms_draft" not in cfg_after
    assert "site_survey" not in cfg_after
    assert "ac_spd_side" not in cfg_after
    assert "include_trifilar" not in cfg_after
    assert "document" not in cfg_after["credit_allocations"][0]
    gf_after = cfg_after["guided_flow"]
    assert not gf_after["module_fields"]
    assert "ess_confirmations" not in gf_after
    assert "ess_revision" not in gf_after
    assert not gf_after.get("neo_review")
    assert not gf_after.get("neo_events")
    assert not gf_after["uploads"]
    assert not gf_after.get("credit_change_requested")


def test_elektro_portal_gd_sheet_isolated_and_no_duplicate_step1_inputs(env):
    client, _ = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}/guided-flow"
    for removed in (
        "neo_cnae",
        "neo_fator_potencia",
        "neo_tipo_ramal",
        "neo_corrente_interrupcao_ka",
        "neo_tecnologia_conexao",
        "neo_declaracoes_portal_gd",
    ):
        assert client.put(url + "/state", json={"module_fields": {removed: "x"}}).status_code == 422

    flow = client.get(url).json()
    sheet = flow["neo_portal"]
    assert sheet is not None
    assert sheet["portal_url"] == "https://gdneoenergiaelektro.neoenergia.com/"
    assert len(sheet["sections"]) == 7
    assert len(sheet["lembretes_portal"]) == 6
    assert sheet["checklist_anexos"]

    cpfl_pid = _create_cpfl(client)["id"]
    assert client.get(f"/api/v1/projects/{cpfl_pid}/guided-flow").json()["neo_portal"] is None


def test_advanced_audit_four_buckets_rt_info_art_states_inmetro_models_and_elektro_normas_filter(env):
    client, SessionMaker = env
    with SessionMaker() as db:
        normas_seed.ensure_normas_concessionarias_seeded(db)

    item = _create_elektro(client)
    pid = item["id"]
    url = f"/api/v1/projects/{pid}"
    assert client.put(
        url + "/homologation/config",
        json={"uc_number": "8800112233", "consumer_class": "B1 — Residencial", "subgroup": "B1", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 63},
    ).status_code == 200
    dossier = client.get(url + "/homologation").json()
    assert dossier["honest_status"]["rotulo"]
    assert dossier["honest_status"]["tom"] in {"error", "ok", "warning"}
    assert dossier["portal_gd_url"] == "https://gdneoenergiaelektro.neoenergia.com/"
    assert dossier["entry_summary"]["consumer_class"]
    assert dossier["entry_summary"]["subgroup"]
    assert dossier["available_modalities"][0]["rotulo"]

    valid_buckets = {"bloqueia_exportacao", "bloqueia_protocolo", "confirmacao_rt", "informacao"}
    for check in dossier["checklist"]:
        assert check["bucket"] in valid_buckets

    rt_checks = [c for c in dossier["checklist"] if c["code"] == "TECHNICAL_PROFILE"]
    assert len(rt_checks) >= 1
    assert rt_checks[0]["status"] == "ok" and rt_checks[0]["bucket"] == "informacao", rt_checks

    art_check = next(c for c in dossier["checklist"] if c["code"] == "CROSS_DOC_CONSISTENCY")
    assert art_check["title"] == "ART/TRT ausente"
    assert art_check["bucket"] == "bloqueia_protocolo"

    inmetro_checks = [c for c in dossier["checklist"] if "INMETRO" in c["code"]]
    assert inmetro_checks
    assert any(c.get("target_subetapa") == "neo_oficiais" for c in inmetro_checks)
    if inmetro_checks[0]["status"] != "ok":
        detail_txt = inmetro_checks[0]["detail"]
        assert "Módulo" in detail_txt or "Inversor" in detail_txt

    with SessionMaker() as db:
        stale = NormaConcessionariaDocumento(
            id="stale-elektro-brasilia-test",
            tenant_id=None,
            concessionaria_id="neoenergia-elektro",
            categoria="formularios",
            titulo="Planilha Brasília indevida",
            codigo_norma="DIS-NOR-033",
            url_oficial="https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd.xlsm",
            status_verificacao="link_portal_sem_pdf",
        )
        db.merge(stale)
        db.commit()
        normas_seed.ensure_normas_concessionarias_seeded(db)
        assert db.get(NormaConcessionariaDocumento, "stale-elektro-brasilia-test") is None

    normas_res = client.get(
        "/api/biblioteca/normas/concessionarias",
        params={"concessionaria_id": "Neoenergia Elektro", "nivel_tensao": "BT", "potencia_kw": 10},
    )
    assert normas_res.status_code == 200, normas_res.text
    docs = normas_res.json()["concessionarias"][0]["documentos"]
    codes = " ".join(d["codigo_norma"] for d in docs)
    urls = " ".join(d.get("url_oficial") or "" for d in docs)
    assert "DIS-NOR-031" in codes
    assert "DIS-NOR-030" in codes
    assert "DIS-NOR-033" not in codes
    assert "DIS-NOR-036" not in codes
    assert "brasilia" not in urls.lower()
    assert ".xlsm" not in urls.lower()

    bad_norma = client.post(
        "/api/biblioteca/normas",
        data={
            "categoria": "norma_mmgd",
            "titulo": "Norma sem hash",
            "url_oficial": "https://example.com/norma.pdf",
            "revisao": "Rev 01",
            "status_verificacao": "oficial_verificado",
            "escopo": "privado",
        },
    )
    assert bad_norma.status_code == 422, bad_norma.text
