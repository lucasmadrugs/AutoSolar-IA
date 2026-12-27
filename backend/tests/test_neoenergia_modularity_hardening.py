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
        patch.setattr(settings, "storage_backend", "local_private")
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

    from app.api.v1 import guided_flow as gf_api
    from app.api.v1 import projects as projects_api

    orig_proj_del = projects_api.delete_private_file
    monkeypatch.setattr(projects_api, "delete_private_file", lambda *a, **kw: False)
    del_res = client.delete(url)
    assert del_res.status_code == 503
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        assert proj is not None
        gf_cfg = (proj.homologation_config or {}).get("guided_flow") or {}
        assert gf_cfg.get("pending_purges")
        attempted_live_deletes: list[str] = []
        fake_ctx = SimpleNamespace(integrador_id=proj.integrador_id, usuario_id="test-user", client_ip="127.0.0.1")
        attachment_retention.drain_pending_purges(
            db, fake_ctx, proj, delete_fn=lambda key, **kw: (attempted_live_deletes.append(key) or True)
        )
        assert attempted_live_deletes == []

    # Agora força um órfão real (8º upload com falha transitória) e drena via caller de produção
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        hist_before = [
            e for e in (((proj.homologation_config or {}).get("guided_flow") or {}).get("attachment_history") or [])
            if e.get("doc_kind") == "identificacao_titular"
        ]
        orphan_key = hist_before[0]["storage_key"]
    orig_gf_del = gf_api.delete_private_file
    monkeypatch.setattr(gf_api, "delete_private_file", lambda *a, **kw: False)
    res8 = client.post(
        url + "/guided-flow/upload/identificacao_titular",
        files={"file": ("rg_8.pdf", pdf("RG versao 8"), "application/pdf")},
    )
    assert res8.status_code == 200, res8.text
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        gf_after = (proj.homologation_config or {}).get("guided_flow") or {}
        pending = gf_after.get("pending_purges") or []
        hist_after_keys = {e.get("storage_key") for e in (gf_after.get("attachment_history") or [])}
        assert orphan_key not in hist_after_keys
        assert orphan_key in {p["storage_key"] for p in pending}
    monkeypatch.setattr(gf_api, "delete_private_file", orig_gf_del)
    drained_keys: list[str] = []
    with SessionMaker() as db:
        fake_ctx = SimpleNamespace(integrador_id=item["integrador_id"], usuario_id="test-user", client_ip="127.0.0.1")
        failed = attachment_retention.drain_project_pending_purges(
            db,
            fake_ctx,
            pid,
            delete_fn=lambda key, **kw: (drained_keys.append(key) or orig_proj_del(key, **kw)),
        )
        assert failed == []
        assert orphan_key in drained_keys
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        assert not ((proj.homologation_config or {}).get("guided_flow") or {}).get("pending_purges")

    monkeypatch.setattr(projects_api, "delete_private_file", orig_proj_del)
    assert client.delete(url).status_code == 204
    assert storage_service.tenant_storage_totals(item["integrador_id"]) == (0, 0)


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
    assert len(sheet["lembretes_portal"]) == 7
    assert any(item["id"] == "carga_instalada" for item in sheet["lembretes_portal"])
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
    assert any(c.get("target_subetapa") == "neo_conferencia_docs" for c in inmetro_checks)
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


def _prepare_ready_elektro(client, *, host_prefix: str = "SafeDoc"):
    res_p = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente Elektro Allowlist",
            "client_document": "390.533.447-05",
            "installation_address": "Rua Boa Morte, 100 - Limeira - SP",
            "client_phone": "19999998888",
            "client_email": "allowlist@example.org",
            "utility_company": "Neoenergia Elektro",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.91,
            "uc_number": "8800112244",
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
    assert client.put(
        url + "/homologation/config",
        json={
            "uc_number": "8800112244",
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
            files={"file": (f"{host_prefix}_{kind}.png", _png_bytes(color), "image/png")},
        ).status_code == 200
    for kind in [*profiles.UPLOADS, "identificacao_titular"]:
        if kind == "neo_contrato":
            continue
        assert client.post(
            guided + "/upload/" + kind,
            files={"file": (f"{host_prefix}_{kind}.pdf", pdf("Doc sintetico", kind), "application/pdf")},
        ).status_code == 200
    art_data = pdf("ART - CREA", "Numero da ART: ALLOW-1", "Titular: Cliente Elektro Allowlist")
    assert upload_art(client, url, art_data).status_code == 200
    review = client.put(url + "/art/config", json={"protocol_number": "ALLOW-1"}).json()["review"]
    assert client.put(
        url + "/art/config",
        json={
            "protocol_number": "ALLOW-1",
            "review_sha256": hashlib.sha256(art_data).hexdigest(),
            "review_fingerprint": review["fingerprint"],
            "confirm_review": True,
        },
    ).status_code == 200
    flow = client.get(guided).json()
    assert client.put(guided + "/state", json={"neo_confirm_hash": flow["neo_review"]["digest"]}).status_code == 200
    return item, url, flow


def test_pronto_zip_positive_allowlist_excludes_bom_study_dxf_prices_and_pii(env):
    import re as _re

    client, _ = env
    uc = "8800112244"
    cpf_digits = "39053344705"
    hostile = f"NomeHostil_{cpf_digits}_{uc}"
    _item, url, _flow = _prepare_ready_elektro(client, host_prefix=hostile)
    res = client.post(url + "/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert res.status_code == 200, res.text[:400]
    safe_annex_re = _re.compile(r"^Anexos/[a-z0-9_]+/[a-z0-9_]+\.(pdf|jpg|jpeg|png|webp)$")
    with zipfile.ZipFile(io.BytesIO(res.content)) as pkg:
        names = set(pkg.namelist())
        assert "bom_materiais.csv" not in names
        assert "Localizacao_SIRGAS2000_Estudo.dxf" not in names
        assert "00_Pendencias.txt" not in names
        for name in names:
            assert hostile not in name and cpf_digits not in name and uc not in name
            if name.startswith("Anexos/"):
                assert safe_annex_re.fullmatch(name), name
        manifest_raw = pkg.read("00_Manifesto_Dossie.json").decode("utf-8")
        assert "bom_materiais" not in manifest_raw
        assert "Localizacao_SIRGAS2000_Estudo" not in manifest_raw
        assert "R$" not in manifest_raw
        assert cpf_digits not in manifest_raw and uc not in manifest_raw and hostile not in manifest_raw


def test_no_remote_io_under_project_lock_on_uploads_and_art_confirm(env, monkeypatch):
    from app.api.v1 import art as art_api
    from app.api.v1 import guided_flow as gf_api
    from app.api.v1 import homologation as hom_api
    from app.services import art_evidence

    client, _ = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    held = {"lock": False}

    def wrap_get(orig):
        def _wrapped(*args, **kwargs):
            held["lock"] = bool(kwargs.get("lock", False))
            return orig(*args, **kwargs)
        return _wrapped

    monkeypatch.setattr(art_api, "get_owned_project_or_403", wrap_get(art_api.get_owned_project_or_403))
    monkeypatch.setattr(gf_api, "get_owned_project_or_403", wrap_get(gf_api.get_owned_project_or_403))
    monkeypatch.setattr(hom_api, "get_owned_project_or_403", wrap_get(hom_api.get_owned_project_or_403))

    orig_read = art_evidence.verified_bytes
    orig_del = storage_service.delete_private_file

    def guarded_read(*args, **kwargs):
        assert held["lock"] is False, "verified_bytes executado sob lock!"
        return orig_read(*args, **kwargs)

    def guarded_del(*args, **kwargs):
        assert held["lock"] is False, "delete_private_file executado sob lock!"
        return orig_del(*args, **kwargs)

    monkeypatch.setattr(art_evidence, "verified_bytes", guarded_read)
    monkeypatch.setattr("app.services.utility_modules.neo_gd.retention.delete_private_file", guarded_del)
    monkeypatch.setattr(gf_api, "delete_private_file", guarded_del)
    monkeypatch.setattr(hom_api, "delete_private_file", guarded_del)

    art_data = pdf("ART - CREA", "Numero da ART: LOCK-1")
    assert upload_art(client, url, art_data).status_code == 200
    review = client.put(url + "/art/config", json={"protocol_number": "LOCK-1"}).json()["review"]
    confirm = client.put(
        url + "/art/config",
        json={
            "protocol_number": "LOCK-1",
            "review_sha256": hashlib.sha256(art_data).hexdigest(),
            "review_fingerprint": review["fingerprint"],
            "confirm_review": True,
        },
    )
    assert confirm.status_code == 200, confirm.text

    for i in range(7):
        res = client.post(
            url + "/guided-flow/upload/neo_lista",
            files={"file": (f"lista_{i}.pdf", pdf(f"L-{i}"), "application/pdf")},
        )
        assert res.status_code == 200, res.text
        res_ph = client.post(
            url + "/homologation/photo/entrance_photo",
            files={"file": (f"ph_{i}.png", _png_bytes("blue" if i % 2 else "green"), "image/png")},
        )
        assert res_ph.status_code == 200, res_ph.text


def test_utility_switch_clears_neo_photos_without_resurrection_and_neo_save_never_writes_energisa_fields(env):
    client, SessionMaker = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    assert client.post(
        url + "/homologation/photo/entrance_photo",
        files={"file": ("padrao.png", _png_bytes("blue"), "image/png")},
    ).status_code == 200
    assert client.put(
        url + "/homologation/config",
        json={
            "uc_number": "8800112233",
            "grid_voltage": "127/220",
            "official_forms_draft": {"signing_city": "Palmas"},
            "site_survey": {"uc": "8800112233", "conduit": "PVC 32mm"},
            "ac_spd_side": "rede",
            "include_trifilar": True,
            "mono_fv_single_pole": True,
            "entrance_environment": "rural",
            "generation_installed": True,
        },
    ).status_code == 200
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        cfg = proj.homologation_config or {}
        assert "neo_photos" in cfg and "entrance_photo" in cfg["neo_photos"]
        for forbidden in (
            "official_forms",
            "official_forms_draft",
            "site_survey",
            "ac_spd_side",
            "include_trifilar",
            "mono_fv_single_pole",
            "entrance_environment",
            "generation_installed",
        ):
            assert forbidden not in cfg, forbidden

    assert client.patch(url, json={"utility_company": "Energisa Sul-Sudeste"}).status_code == 200
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        assert "neo_photos" not in (proj.homologation_config or {})
    assert client.patch(url, json={"utility_company": "Neoenergia Elektro"}).status_code == 200
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        assert not (proj.homologation_config or {}).get("neo_photos")


def test_production_caller_drains_pending_purges_and_caps_all_histories(env):
    from app.models.audit_log import AuditLog

    client, SessionMaker = env
    item = _create_cpfl(client)
    pid = item["id"]
    url = f"/api/v1/projects/{pid}"
    for i in range(8):
        assert client.post(
            url + "/guided-flow/upload/identificacao_titular",
            files={"file": (f"id_{i}.pdf", pdf(f"ID-{i}"), "application/pdf")},
        ).status_code == 200
        assert client.post(
            url + "/homologation/photo/breaker_photo",
            files={"file": (f"br_{i}.png", _png_bytes("grey" if i % 2 else "white"), "image/png")},
        ).status_code == 200
    with SessionMaker() as db:
        proj = db.get(Project, pid)
        cfg = proj.homologation_config or {}
        gf = cfg.get("guided_flow") or {}
        assert not (gf.get("pending_purges") or [])
        assert len(cfg.get("photo_history") or []) <= attachment_retention.MAX_PREVIOUS
        from collections import Counter
        by_kind = Counter(e.get("doc_kind") for e in (gf.get("attachment_history") or []))
        assert all(v <= attachment_retention.MAX_PREVIOUS for v in by_kind.values())
        done_audits = db.query(AuditLog).filter_by(entidade_id=pid, acao="STORAGE_PURGE_DONE").all()
        assert len(done_audits) >= 4

    # Também cobre cap + enfileiramento no photo_history legado
    legacy_cfg = {
        "photo_history": [
            {"doc_kind": "entrance_photo", "file_url": f"tenants/{item['integrador_id']}/projetos/{pid}/entrance_photo/{i:032x}.png"}
            for i in range(5)
        ]
    }
    kept, evicted = attachment_retention.cap_photo_history_with_evicted(
        legacy_cfg,
        "entrance_photo",
        {"file_url": f"tenants/{item['integrador_id']}/projetos/{pid}/entrance_photo/{99:032x}.png"},
    )
    assert len(kept) == 5 and len(evicted) == 1


def test_export_manifest_preserves_ready_energisa_and_cpfl_without_downgrade():
    from app.services.dossier_manifest import export_manifest

    ready_input = {
        "manifest_version": "1.0",
        "export_mode": "pronto",
        "apto_para_protocolo": True,
        "platform_version": "1.0",
        "engineering_schema_version": "1",
        "engineering_rules_version": "1",
        "input_fingerprint": "fp-abc-123",
        "project_code": "PRJ-01",
        "utility_company": "Energisa Sul-Sudeste",
        "norm": {"code": "NDU-013"},
        "templates": {"code": "ENERGISA", "documents": {"01_Form.pdf": "a" * 64}},
        "equipment": {"modules": 8},
        "readiness_reasons": [],
        "alerts": [],
        "art_trt": {"state": "conferido"},
        "ess_review": {"status": "ok"},
        "blockers": [],
        "crosscheck": {"status": "ok"},
        "approval": {"approved_by": "Eng. Responsável", "at": "2026-12-26T12:00:00Z"},
        "files": [{"filename": "01_Form.pdf", "sha256": "a" * 64, "size_bytes": 100}],
    }
    exported = export_manifest(ready_input)
    assert exported["compartilhavel"] is True
    assert exported["apto_para_protocolo"] is True
    assert exported["aviso_interno"] is None
    assert exported["input_fingerprint"] == "fp-abc-123"
    assert exported["approval"]["approved_by"] == "Eng. Responsável"

    cpfl_ready = {**ready_input, "utility_company": "CPFL Paulista", "templates": {"code": "CPFL", "documents": {}}}
    exported_cpfl = export_manifest(cpfl_ready)
    assert exported_cpfl["compartilhavel"] is True
    assert exported_cpfl["apto_para_protocolo"] is True
    assert exported_cpfl["aviso_interno"] is None


def test_portal_sheet_transcribes_beneficiaries_and_diagram_without_portal_only_fields(env):
    client, _ = env
    pid = _create_elektro(client)["id"]
    url = f"/api/v1/projects/{pid}"
    assert client.put(
        url + "/homologation/config",
        json={
            "uc_number": "8800112233",
            "grid_voltage": "127/220",
            "entrance_breaker_a": 63,
            "remote_self_consumption": True,
            "credit_allocations": [
                {"uc_number": "8800999111", "holder_name": "Cliente A", "address": "Rua 1", "document": "39053344705", "percentage": 60},
                {"uc_number": "8800999222", "holder_name": "Cliente A", "address": "Rua 2", "document": "39053344705", "percentage": 40},
            ],
        },
    ).status_code == 200
    assert client.put(
        url + "/guided-flow/state",
        json={"module_fields": survey()},
    ).status_code == 200
    flow = client.get(url + "/guided-flow").json()
    sheet = flow["neo_portal"]
    assert len(sheet["beneficiarias"]) == 2
    assert {b["uc_number"] for b in sheet["beneficiarias"]} == {"8800999111", "8800999222"}
    assert sum(b["percentage"] for b in sheet["beneficiarias"]) == 100
    fv_sec = next(s for s in sheet["sections"] if s["id"] == "sistema_fv")
    fv_ids = {c["id"] for c in fv_sec["campos"]}
    assert {"cables", "strings", "diagrama_ordem"} <= fv_ids
    rt_sec = next(s for s in sheet["sections"] if s["id"] == "rt_art")
    assert any(c["id"] == "art_state" for c in rt_sec["campos"])
    all_ids = {c["id"] for s in sheet["sections"] for c in s["campos"]}
    assert not ({"neo_carga_instalada_kw", "neo_bitola", "neo_demanda_kva", "neo_cnae"} & all_ids)


def test_rateio_backend_and_study_neo_no_elektro_modalities(env):
    from pydantic import ValidationError
    from app.schemas.homologation import HomologationConfigInput
    from app.services.utility_modules import neoenergia
    from app.services.utility_modules.neo_gd import validation as neo_val

    with pytest.raises(ValidationError):
        HomologationConfigInput(
            remote_self_consumption=True,
            credit_allocations=[{"uc_number": "101", "holder_name": "A", "address": "Rua X", "document": "39053344705", "percentage": 100}],
        )
    for bad_row in (
        SimpleNamespace(uc_number="101", holder_name="A", address="Rua X", document="39053344705", percentage=100),
        SimpleNamespace(uc_number="101", holder_name="Titular Valido", address="   ", document="39053344705", percentage=100),
        SimpleNamespace(uc_number="101", holder_name="Titular Valido", address="Rua X", document="39053344705", percentage=70),
    ):
        bad_cfg = SimpleNamespace(remote_self_consumption=True, credit_allocations=[bad_row])
        assert neo_val.rateio_errors(bad_cfg, "39053344705", "999")

    for slug in ("neoenergia-coelba", "neoenergia-celpe", "neoenergia-cosern", "neoenergia-brasilia"):
        assert neoenergia.available_modalities(slug) == []
    assert len(neoenergia.available_modalities("neoenergia-elektro")) >= 2

    client, _ = env
    res_coelba = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente Coelba Estudo",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Tancredo Neves, 100 - Salvador - BA",
            "utility_company": "Neoenergia Coelba",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.90,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    )
    assert res_coelba.status_code == 201, res_coelba.text
    cpid = res_coelba.json()["id"]
    dossier = client.get(f"/api/v1/projects/{cpid}/homologation").json()
    assert dossier["available_modalities"] == []
    flow = client.get(f"/api/v1/projects/{cpid}/guided-flow").json()
    assert flow["manifesto"]["identidade"]["status_modulo"] == "estacionado"
    assert flow["neo_portal"] is None


def test_normas_bt_structured_applicability_and_strict_oficial_verificado(env):
    from datetime import datetime, timezone
    from app.services import normas_service

    client, SessionMaker = env
    with SessionMaker() as db:
        normas_seed.ensure_normas_concessionarias_seeded(db)
        fake_doc = NormaConcessionariaDocumento(
            id="unseeded-dis-nor-031-trick",
            tenant_id=None,
            concessionaria_id="neoenergia-elektro",
            categoria="norma_mmgd",
            titulo="DIS-NOR-031 falso no titulo",
            codigo_norma="DIS-NOR-031",
            url_oficial="https://example.com/unseeded.pdf",
            status_verificacao="link_portal_sem_pdf",
        )
        nivel, pot_max, aplic, _digest = normas_service._classify_norma_metadata(fake_doc)
        assert nivel == "todos" and pot_max is None and "Confirmar" in aplic

    now = datetime.now(timezone.utc)
    assert normas_service._has_verified_evidence(
        url_oficial="https://example.com/a.pdf", revisao="Rev 01", ultima_verificacao_em=now, versao_hash="abc123"
    ) is False
    assert normas_service._has_verified_evidence(
        url_oficial="https://example.com/a.pdf", revisao="Rev 01", ultima_verificacao_em=now, versao_hash="a" * 64
    ) is True
    assert normas_service._has_verified_evidence(
        url_oficial="http://example.com/a.pdf", revisao="Rev 01", ultima_verificacao_em=now, versao_hash="a" * 64
    ) is False
    assert normas_service._has_verified_evidence(
        url_oficial="https://example.com/a.pdf", revisao="", ultima_verificacao_em=now, versao_hash="a" * 64
    ) is False
    assert normas_service._has_verified_evidence(
        url_oficial="https://example.com/a.pdf", revisao="Rev 01", ultima_verificacao_em=None, versao_hash="a" * 64
    ) is False

    res = client.get(
        "/api/biblioteca/normas/concessionarias",
        params={"concessionaria_id": "Neoenergia Elektro", "nivel_tensao": "BT", "potencia_kw": 10},
    )
    assert res.status_code == 200
    docs = res.json()["concessionarias"][0]["documentos"]
    assert docs and all(d["nivel_tensao"] == "BT" for d in docs)


def test_audit_checklist_explicit_buckets_no_default_across_utilities(env):
    from pydantic import ValidationError
    from app.schemas.homologation import ComplianceCheckItem

    with pytest.raises(ValidationError):
        ComplianceCheckItem(code="NO_BUCKET", title="Sem bucket", status="error", detail="faltou")

    client, _ = env
    valid = {"bloqueia_exportacao", "bloqueia_protocolo", "confirmacao_rt", "informacao"}
    for utility, addr in (
        ("Neoenergia Elektro", "Limeira - SP"),
        ("CPFL Paulista", "Campinas - SP"),
        ("Energisa Sul-Sudeste", "Presidente Prudente - SP"),
    ):
        res_p = client.post(
            "/api/v1/projects",
            headers={"X-Declaracao": "dados-cliente-v1"},
            json={
                "client_name": f"Cliente {utility}",
                "client_document": "390.533.447-05",
                "installation_address": addr,
                "utility_company": utility,
                "connection_type": "Bifásico",
                "tariff_brl_kwh": 0.90,
                "consumption_history": [{"month": "JAN/26", "kwh": 450}],
                "module_count_override": 8,
            },
        )
        assert res_p.status_code == 201, res_p.text
        dossier = client.get(f"/api/v1/projects/{res_p.json()['id']}/homologation").json()
        assert dossier["checklist"]
        assert all(item.get("bucket") in valid for item in dossier["checklist"])


def test_structured_meter_breaker_evidence_validation_and_dxf(env):
    from app.schemas.cad import UnifilarRequest
    from app.services.cad_service import generate_unifilar_bundle
    from app.services.utility_modules.neo_gd import validation as neo_val

    bad = dict(survey(), neo_ordem_disposicao="livre", neo_ordem_data="2026-12-26")
    errs = neo_val.meter_breaker_evidence_errors(bad)
    assert len(errs) >= 2
    assert neo_val.has_structured_meter_breaker_evidence(survey()) is True

    client, SessionMaker = env
    item, url, flow = _prepare_ready_elektro(client, host_prefix="Evid")
    assert flow["neo_review"]["meter_breaker_evidence"]["confirmed"] is True
    with SessionMaker() as db:
        proj = db.get(Project, item["id"])
        from app.models.technical_profile import TechnicalProfile
        prof = db.query(TechnicalProfile).first()
        dxf_bytes, _preview = generate_unifilar_bundle(
            proj,
            prof,
            UnifilarRequest(mode="complete"),
            neo_review_digest=flow["neo_review"]["digest"],
        )
        dxf_text = dxf_bytes.decode("utf-8", errors="ignore")
        assert "ORDEM CONFERIDA" in dxf_text
        assert "PROT-2026-01" not in dxf_text

