"""Testes de regressão do Livro de Concessões (migration 012), deriva 5D, prévia queimada,
antifraude normalizado, suspensão por CNPJ, modo degradado e acesso Admin.

Executar SEMPRE com banco SQLite em memória isolado:
  env -u DATABASE_URL -u TEST_POSTGRES_URL -u AUTOSOLAR_TEST_POSTGRES_URL \\
    -u SUPABASE_URL -u SUPABASE_SECRET_KEY -u SUPABASE_SERVICE_ROLE_KEY \\
    DATABASE_URL=sqlite:///:memory: \\
    PYTHONPATH=backend /tmp/autosolar-venv/bin/pytest -q backend/tests/test_entitlement_ledger.py
"""
from __future__ import annotations

import base64
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.entitlement import (
    EntitlementConsumptionSignal,
    EntitlementLedgerEvent,
    ExtractionLedgerEvent,
    ProjectIdentitySnapshot,
)
from app.models.integrador import Integrador, Usuario
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.services.entitlement_service import (
    ProjectIdentityDigest,
    evaluate_identity_drift,
    format_cnpj,
    hash_entitlement_cnpj,
    is_valid_cnpj,
    normalize_br_phone,
    normalize_rt_registration,
    normalize_signal_email,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import ensure_normas_concessionarias_seeded


def _assert_no_store(resp) -> None:
    cc = (resp.headers.get("cache-control") or "").lower()
    assert "private" in cc and "no-store" in cc, resp.headers


def _make_valid_cnpj(seed: int) -> str:
    """Gera CNPJ sintético com dígitos verificadores módulo 11 válidos."""
    base = f"{(seed % 89) + 10:02d}{((seed * 73) % 899) + 100:03d}{((seed * 137) % 899) + 100:03d}0001"
    digits = [int(ch) for ch in base]
    for pos in (12, 13):
        weights = [*range(pos - 7, 1, -1), *range(9, 1, -1)]
        rem = sum(d * w for d, w in zip(digits, weights)) % 11
        digits.append(0 if rem < 2 else 11 - rem)
    formatted = format_cnpj("".join(str(d) for d in digits))
    assert is_valid_cnpj(formatted), formatted
    return formatted


@pytest.fixture
def env(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    import app.main as main_mod

    test_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", test_session_local)
    monkeypatch.setattr(main_mod, "engine", engine)
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    monkeypatch.setattr(settings, "auth_register_uniform_response", False)
    monkeypatch.setattr(settings, "entitlement_hmac_key", "unit-test-hmac-secret-v1")
    monkeypatch.setattr(settings, "entitlement_hmac_key_version", "v1")
    monkeypatch.setattr(settings, "entitlement_hmac_legacy_keys", "")
    database.set_runtime_schema_status(None)
    database.init_db()
    with Session(engine) as db:
        ensure_default_equipment_library(db)
        ensure_normas_concessionarias_seeded(db)

    def override_db():
        with Session(engine, autoflush=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, database.get_db, override_db)
    try:
        yield engine
    finally:
        database.set_runtime_schema_status(None)
        app.dependency_overrides.pop(database.get_db, None)
        engine.dispose()


def _register(client: TestClient, *, empresa: str, email: str, cnpj: str, password: str = "SolarTeste123!"):
    res = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "nome_empresa": empresa,
            "nome_usuario": "Resp " + empresa,
            "cnpj": cnpj,
            "email": email,
            "password": password,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["user"]


def _set_roles(engine, user_id: str, *, role: str | None = None, platform_role: str | None = "KEEP"):
    with Session(engine) as db:
        u = db.get(Usuario, user_id)
        if role is not None:
            u.role = role
        if platform_role != "KEEP":
            u.platform_role = platform_role
        db.commit()


def _set_profile(
    engine,
    integrador_id: str,
    *,
    cnpj: str | None = None,
    rt: str = "CREA-SP-100200",
    phone: str = "11988887777",
):
    with Session(engine) as db:
        profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id))
        if cnpj is not None:
            profile.cnpj = cnpj
        profile.engineer_name = "Eng. Teste Sintetico"
        profile.registration_number = rt
        profile.phone = phone
        profile.address = "Rua das Flores, 100"
        profile.professional_title = "Engenheiro Eletricista"
        profile.rnp = "2614987321"
        db.commit()


def _create_project(
    client: TestClient,
    *,
    client_name: str = "Titular Sintetico Um",
    client_document: str = "111.222.333-44",
    uc_number: str = "100200300",
    address: str = "Rua Exemplo, 10 - Campinas/SP",
    utility_company: str = "CPFL Paulista",
) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": client_name,
            "client_document": client_document,
            "uc_number": uc_number,
            "installation_address": address,
            "utility_company": utility_company,
            "connection_type": "Bifásico",
            "grid_voltage": "127/220",
            "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _csrf(origin: str | None = None) -> dict[str, str]:
    headers = {"X-Requested-With": "XMLHttpRequest"}
    if origin:
        headers["Origin"] = origin
    return headers


def test_blocker1_cnpj_dv_validation_freeze_integrador_binding_and_admin_correction(env):
    """Bloqueio 1: DV válido obrigatório, CNPJ congelado após consumo, vínculo por integrador_id e correção admin."""
    bad_cnpj = "12.345.678/0001-90"
    cnpj_a = _make_valid_cnpj(11)
    cnpj_b = _make_valid_cnpj(12)
    cnpj_adm = _make_valid_cnpj(13)

    with TestClient(app) as c, TestClient(app) as admin_c:
        adm = _register(admin_c, empresa="Admin Co", email=f"{uuid4().hex[:8]}@adm.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")

        u = _register(c, empresa="Alfa Solar", email=f"{uuid4().hex[:8]}@alfa.example", cnpj=bad_cnpj)
        _set_profile(env, u["integrador_id"], cnpj=bad_cnpj)
        p1 = _create_project(c, uc_number="1001", client_document="111.111.111-01")
        p2 = _create_project(c, uc_number="1002", client_document="222.222.222-02")

        inv = c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", json={})
        assert inv.status_code == 422, inv.text
        assert inv.json()["detail"]["code"] == "CNPJ_INVALID"

        # Atualiza para CNPJ válido antes do consumo (ainda editável).
        with Session(env) as db:
            db.get(Integrador, u["integrador_id"]).cnpj = cnpj_a
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u["integrador_id"])).cnpj = cnpj_a
            db.commit()

        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", json={}).status_code == 409
        ok = c.post(
            f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert ok.status_code == 200 and ok.content.startswith(b"%PDF-"), ok.text
        assert c.get(f"/api/v1/projects/{p1['id']}/entitlement").json()["cnpj_locked"] is True

        # Troca de CNPJ no perfil após consumo é bloqueada (403 CNPJ_LOCKED).
        chg = c.put(
            "/api/v1/profile",
            json={
                "company_name": "Alfa Solar",
                "cnpj": cnpj_b,
                "phone": "11988887777",
                "address": "Rua das Flores, 100",
                "engineer_name": "Eng. Teste Sintetico",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP-100200",
                "rnp": "2614987321",
            },
        )
        assert chg.status_code == 403, chg.text
        assert chg.json()["detail"]["code"] == "CNPJ_LOCKED"

        # Mesmo forçando novo CNPJ direto no banco, o vínculo por integrador_id impede novo projeto grátis.
        with Session(env) as db:
            db.get(Integrador, u["integrador_id"]).cnpj = cnpj_b
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u["integrador_id"])).cnpj = cnpj_b
            db.commit()
        still_blocked = c.post(
            f"/api/v1/projects/{p2['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert still_blocked.status_code == 403, still_blocked.text
        assert still_blocked.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Correção manual exclusiva de platform_admin registra evento no livro.
        cnpj_c = _make_valid_cnpj(14)
        fix = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/correct-cnpj",
            headers=_csrf(),
            json={"new_cnpj": cnpj_c, "reason": "Erro de digitação comprovado"},
        )
        assert fix.status_code == 200, fix.text
        _assert_no_store(fix)
        assert fix.json()["event_type"] == "correct_company_cnpj"
        assert fix.json()["detail"]["free_slots_used"] == 1


def test_blocker2_burned_raster_preview_on_cad_and_editor_save_true_and_degraded_json_previews(env):
    """Bloqueio 2: prévia raster queimada (PNG) no CAD e no editor (save=True/replay/False) + JSON degradado em ART/homologação."""
    cnpj = _make_valid_cnpj(21)
    cnpj_adm = _make_valid_cnpj(22)
    with TestClient(app) as c, TestClient(app) as admin_c:
        adm = _register(admin_c, empresa="Admin Prev", email=f"{uuid4().hex[:8]}@admprev.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Gamma Solar", email=f"{uuid4().hex[:8]}@gamma.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="3001", client_document="111.222.333-44")

        # 1. CAD preview retorna PNG rasterizado queimado, nunca SVG limpo.
        prev = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev.status_code == 200, prev.text
        body = prev.json()
        assert body["preview_watermark_applied"] is True
        uri = body["svg_preview"]
        assert uri.startswith("data:image/png;base64,")
        assert "<svg" not in uri.lower() and "<path" not in uri.lower()
        png_bytes = base64.b64decode(uri.split(",", 1)[1])
        assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n" and len(png_bytes) > 5000

        # 2. Editor GET, PUT save=False, PUT save=True e replay devolvem PNG rasterizado queimado.
        editor_path = f"/api/projetos/{p['id']}/diagrama/editor"
        ed_get = c.get(editor_path)
        assert ed_get.status_code == 200, ed_get.text
        ed_body = ed_get.json()
        assert ed_body["preview_watermark_applied"] is True
        assert ed_body["preview"]["data"].startswith("data:image/png;base64,")

        ed_preview = c.post(
            f"{editor_path}/preview",
            json={
                "revisao": 0,
                "variante": ed_body["variante"],
                "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Teste"}}},
            },
        )
        assert ed_preview.status_code == 200, ed_preview.text
        assert ed_preview.json()["preview_watermark_applied"] is True
        assert ed_preview.json()["preview"]["data"].startswith("data:image/png;base64,")

        ed_save = c.put(
            editor_path,
            headers={"X-Project-Version": str(p["versao"]), "X-Mutation-Id": "mut-burned-save-1"},
            json={
                "revisao": 0,
                "variante": ed_body["variante"],
                "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Salvo"}}},
            },
        )
        assert ed_save.status_code == 200, ed_save.text
        assert ed_save.json()["preview_watermark_applied"] is True
        assert ed_save.json()["preview"]["data"].startswith("data:image/png;base64,")

        # Replay idempotente do PUT também não vaza vetor limpo.
        ed_replay = c.put(
            editor_path,
            headers={"X-Project-Version": str(p["versao"]), "X-Mutation-Id": "mut-burned-save-1"},
            json={
                "revisao": 0,
                "variante": ed_body["variante"],
                "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Salvo"}}},
            },
        )
        assert ed_replay.status_code == 200, ed_replay.text
        assert ed_replay.json()["preview_watermark_applied"] is True
        assert ed_replay.json()["preview"]["data"].startswith("data:image/png;base64,")

        # 3. Prévias JSON de ART e Homologação saem degradadas.
        art_get = c.get(f"/api/v1/projects/{p['id']}/art")
        assert art_get.status_code == 200, art_get.text
        assert art_get.json()["preview_watermark_applied"] is True
        assert art_get.json()["structured_json"]["preview_only"] is True

        art_prev = c.post(f"/api/v1/projects/{p['id']}/art/preview", json={})
        assert art_prev.status_code == 200, art_prev.text
        assert art_prev.json()["preview_watermark_applied"] is True
        assert art_prev.json()["structured_json"]["preview_only"] is True

        hom_get = c.get(f"/api/v1/projects/{p['id']}/homologation")
        assert hom_get.status_code == 200, hom_get.text
        assert hom_get.json()["preview_watermark_applied"] is True
        assert "PRÉVIA" in hom_get.json()["calculations"]["dc_formula_text"]
        assert hom_get.json()["entregaveis"] == {}

        # Nenhuma prévia consumiu o projeto grátis.
        assert c.get(f"/api/v1/projects/{p['id']}/entitlement").json()["free_slots_used"] == 0

        # Após consumir PDF grátis: JSON libera, mas prévia de diagrama continua PNG queimado até concessão DXF.
        assert c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        prev_pdf_only = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev_pdf_only.status_code == 200
        assert prev_pdf_only.json()["preview_watermark_applied"] is True
        assert prev_pdf_only.json()["svg_preview"].startswith("data:image/png;base64,")
        assert c.get(f"/api/v1/projects/{p['id']}/art").json()["preview_watermark_applied"] is False
        assert c.get(f"/api/v1/projects/{p['id']}/homologation").json()["preview_watermark_applied"] is False

        # Após concessão DXF, prévia de diagrama libera SVG vetorial.
        assert admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_dxf_access", "reason": "Liberação DXF de teste"},
        ).status_code == 200
        prev_after = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev_after.status_code == 200
        assert prev_after.json()["preview_watermark_applied"] is False
        assert "<svg" in prev_after.json()["svg_preview"].lower()


def test_blocker3_commercial_proposal_pdf_free_without_consuming_or_snapshot(env, tmp_path, monkeypatch):
    """Bloqueio 3: proposta comercial (pré-venda) é livre, não consome projeto grátis e não cria snapshot."""
    with TestClient(app) as c:
        u = _register(c, empresa="PreVenda Solar", email=f"{uuid4().hex[:8]}@pre.example", cnpj="")
        p = _create_project(c, uc_number="", client_document="", client_name="Lead Sem UC")

        from _proposal_fixture import install_kit, TERMS
        from _project_version import url_version_headers

        _set_profile(env, u["integrador_id"])
        install_kit(env, p["id"], tmp_path, monkeypatch)
        config_url = f"/api/v1/projects/{p['id']}/proposal/config"
        assert c.put(config_url, headers=url_version_headers(c, config_url), json=TERMS).status_code == 200
        r_post = c.post(f"/api/v1/projects/{p['id']}/proposal/pdf", json={})
        assert r_post.status_code == 200 and r_post.content.startswith(b"%PDF-"), r_post.text
        r_get = c.get(f"/api/v1/projects/{p['id']}/proposal/pdf")
        assert r_get.status_code == 200 and r_get.content.startswith(b"%PDF-"), r_get.text

        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).all() == []
            assert db.scalars(select(ExtractionLedgerEvent).where(ExtractionLedgerEvent.project_id == p["id"])).all() == []


def test_blocker4_empty_identity_blocked_and_admin_snapshot_correction(env):
    """Bloqueio 4: UC/titular/(doc ou endereço) mínimos obrigatórios antes de consumir; janela não grava snapshot vazio; correção append-only."""
    cnpj_adm = _make_valid_cnpj(31)
    cnpj = _make_valid_cnpj(32)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin Snap", email=f"{uuid4().hex[:8]}@admsnap.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Snap Solar", email=f"{uuid4().hex[:8]}@snap.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)

        p_empty = _create_project(c, uc_number="", client_name="Titular Sem UC", client_document="111.222.333-44")
        blocked_empty = c.post(
            f"/api/v1/projects/{p_empty['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blocked_empty.status_code == 422, blocked_empty.text
        assert blocked_empty.json()["detail"]["code"] == "IDENTITY_INCOMPLETE"
        assert "uc" in blocked_empty.json()["detail"]["missing_fields"]
        with Session(env) as db:
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p_empty["id"])).all() == []

        # Projeto completo consome e cria snapshot inicial.
        p = _create_project(c, uc_number="4001", client_name="Titular Real", client_document="444.555.666-77")
        assert c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        with Session(env) as db:
            old_snap = db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).one()
            old_snap_id = old_snap.id

        # Deriva de 2 campos (UC + titular) bloqueia.
        upd = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(p["versao"])},
            json={"uc_number": "9999", "client_document": "999.888.777-66"},
        )
        assert upd.status_code == 200
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 403

        # Admin registra nova foto append-only (supersedes_snapshot_id).
        corr = admin_c.post(
            f"/api/admin/entitlements/projects/{p['id']}/correct-snapshot",
            headers=_csrf(),
            json={"reason": "Correção comprovada de titularidade"},
        )
        assert corr.status_code == 200, corr.text
        assert corr.json()["event_type"] == "correct_identity_snapshot"
        with Session(env) as db:
            snaps = db.scalars(
                select(ProjectIdentitySnapshot)
                .where(ProjectIdentitySnapshot.project_id == p["id"])
                .order_by(ProjectIdentitySnapshot.captured_at.asc(), ProjectIdentitySnapshot.id.asc())
            ).all()
            assert len(snaps) == 2
            assert snaps[1].supersedes_snapshot_id == old_snap_id

        # Reextração após correção da foto passa com 200.
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 200


def test_blocker5_cumulative_drift_counts_address_coords_and_utility_at_two_fields(env):
    """Bloqueio 5 + Furo 2: deriva 5D (UC, titular, endereço, coordenada, concessionária); vazio->preenchido também conta."""
    snap = ProjectIdentitySnapshot(
        project_id="p",
        integrador_id="i",
        cnpj_hash="c",
        uc_hash="u1",
        holder_doc_hash="",
        holder_name_hash="n1",
        utility_company_norm="cpfl",
        address_hash="a1",
        coords_hash="",
    )
    # 1 campo vazio -> preenchido (holder_doc) passa e registra.
    drift_fill_one, blocked_fill_one = evaluate_identity_drift(
        snap,
        ProjectIdentityDigest("u1", "doc_new", "n1", "cpfl", "a1", ""),
    )
    assert drift_fill_one == ["holder_doc"] and blocked_fill_one is False

    # 2 campos vazio -> preenchido (holder_doc + coords) bloqueiam (Furo 2).
    drift_fill_two, blocked_fill_two = evaluate_identity_drift(
        snap,
        ProjectIdentityDigest("u1", "doc_new", "n1", "cpfl", "a1", "coord_new"),
    )
    assert set(drift_fill_two) == {"holder_doc", "coords"} and blocked_fill_two is True

    # 2 campos (UC + coordenada já preenchida) bloqueiam.
    snap_with_coords = ProjectIdentitySnapshot(
        project_id="p",
        integrador_id="i",
        cnpj_hash="c",
        uc_hash="u1",
        holder_doc_hash="d1",
        holder_name_hash="n1",
        utility_company_norm="cpfl",
        address_hash="a1",
        coords_hash="c1",
    )
    drift_two, blocked_two = evaluate_identity_drift(
        snap_with_coords,
        ProjectIdentityDigest("u2", "d1", "n1", "cpfl", "a1", "c2"),
    )
    assert set(drift_two) == {"uc", "coords"} and blocked_two is True

    # Fluxo E2E acumulado: endereço -> passa; depois concessionária -> bloqueia 403.
    cnpj = _make_valid_cnpj(41)
    with TestClient(app) as c:
        u = _register(c, empresa="Drift Solar", email=f"{uuid4().hex[:8]}@drift.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="5101", address="Rua Um, 10", utility_company="CPFL Paulista")
        assert c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        upd1 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(p["versao"])},
            json={"installation_address": "Rua Dois, 999"},
        )
        assert upd1.status_code == 200
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 200
        upd2 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(upd1.json()["versao"])},
            json={"utility_company": "Enel SP"},
        )
        assert upd2.status_code == 200
        blocked = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={})
        assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "IDENTITY_DRIFT_BLOCKED"
        assert set(blocked.json()["detail"]["drift_fields"]) == {"address", "utility_company"}


def test_blocker6_grant_expiration_consumed_revoke_refusal_no_orphan_and_beta_removed(env):
    """Bloqueio 6: sem grant_beta_invite, sem concessão órfã, validade em extra, consumo vinculado e recusa de revogar consumido."""
    cnpj_adm = _make_valid_cnpj(51)
    cnpj_ok = _make_valid_cnpj(52)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin Grant", email=f"{uuid4().hex[:8]}@admgrant.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u_orphan = _register(c, empresa="Sem CNPJ", email=f"{uuid4().hex[:8]}@nocnpj.example", cnpj="")
        base = "/api/admin/entitlements"

        # grant_beta_invite removido da v1 -> 422.
        beta = admin_c.post(
            f"{base}/companies/{u_orphan['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_beta_invite", "reason": "Beta antigo"},
        )
        assert beta.status_code == 422

        # Empresa sem CNPJ verificado não pode receber concessão órfã.
        orphan = admin_c.post(
            f"{base}/companies/{u_orphan['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_extra_free_project", "reason": "Sem CNPJ"},
        )
        assert orphan.status_code == 422

        # Configura CNPJ válido.
        with Session(env) as db:
            db.get(Integrador, u_orphan["integrador_id"]).cnpj = cnpj_ok
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u_orphan["integrador_id"])).cnpj = cnpj_ok
            db.commit()

        # Extra vencido inserido no livro aparece como expired e não soma slot.
        expired_id = str(uuid4())
        with Session(env) as db:
            db.add(
                EntitlementLedgerEvent(
                    id=expired_id,
                    cnpj_hash=hash_entitlement_cnpj(cnpj_ok),
                    event_type="grant_extra_free_project",
                    integrador_id=u_orphan["integrador_id"],
                    expires_at=datetime.now(timezone.utc) - timedelta(days=2),
                    reason="Extra já vencido",
                    metadata_json={},
                )
            )
            db.commit()
        det = admin_c.get(f"{base}/companies/{u_orphan['integrador_id']}").json()
        assert det["free_slots_total"] == 1
        assert {g["id"]: g["status"] for g in det["grants"]}[expired_id] == "expired"

        # Concede extra ativo com validade futura e consome p1 (base) + p2 (extra).
        future = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
        g_res = admin_c.post(
            f"{base}/companies/{u_orphan['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_extra_free_project", "expires_at": future, "reason": "Extra válido"},
        )
        assert g_res.status_code == 200, g_res.text
        extra_id = g_res.json()["event_id"]

        p1 = _create_project(c, uc_number="6101", client_document="111.111.111-11")
        p2 = _create_project(c, uc_number="6202", client_document="222.222.222-22")
        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c.post(f"/api/v1/projects/{p2['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200

        with Session(env) as db:
            consumes = db.scalars(
                select(EntitlementLedgerEvent).where(
                    EntitlementLedgerEvent.event_type == "consume_free_project",
                    EntitlementLedgerEvent.project_id == p2["id"],
                )
            ).all()
            assert len(consumes) == 1 and consumes[0].reference_event_id == extra_id

        # Revogar extra já consumido é recusado com 409 GRANT_ALREADY_CONSUMED.
        rev_used = admin_c.post(
            f"{base}/grants/{extra_id}/revoke",
            headers=_csrf(),
            json={"reason": "Tentativa após consumo"},
        )
        assert rev_used.status_code == 409, rev_used.text
        assert rev_used.json()["detail"]["code"] == "GRANT_ALREADY_CONSUMED"

        det2 = admin_c.get(f"{base}/companies/{u_orphan['integrador_id']}").json()
        grant_map = {g["id"]: g for g in det2["grants"]}
        assert grant_map[extra_id]["status"] == "consumed"
        assert grant_map[extra_id]["consumed_project_id"] == p2["id"]


def test_blocker7_degraded_mode_when_011_or_012_tables_missing_without_crashing_app(env):
    """Bloqueio 7: ausência de tabelas 011/012 degrada só CRM/concessões/extrações com 503 sem derrubar a app."""
    cnpj_adm = _make_valid_cnpj(61)
    with TestClient(app) as admin_c:
        adm = _register(admin_c, empresa="Admin Degradado", email=f"{uuid4().hex[:8]}@deg.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        p = _create_project(admin_c, uc_number="7101")

        with env.begin() as conn:
            for tbl in (
                "entitlement_consumption_signals",
                "extraction_ledger_events",
                "project_identity_snapshots",
                "entitlement_ledger_events",
                "admin_crm_events",
                "admin_crm_cards",
            ):
                conn.execute(text(f"DROP TABLE IF EXISTS {tbl}"))

        # Rotas base continuam funcionando.
        assert admin_c.get("/live").status_code == 200
        assert admin_c.get("/health").status_code == 503
        assert admin_c.get("/ready").status_code == 503
        assert admin_c.get("/api/v1/projects").status_code == 200

        # CRM, concessões e extração respondem 503 limpo.
        assert admin_c.get("/api/admin/crm").status_code == 503
        assert admin_c.get("/api/admin/entitlements/companies").status_code == 503
        assert admin_c.get(f"/api/v1/projects/{p['id']}/entitlement").status_code == 503
        assert admin_c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 503
        assert admin_c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={}).status_code == 503


def test_ressalva1_fraud_signal_normalization_and_other_company_identification(env):
    """Ressalva 1: normalização BR telefone/RT/email e identificação de outras empresas no alerta e no CRM."""
    assert normalize_br_phone("(11) 98888-7777") == normalize_br_phone("+55 11 8888-7777")
    assert normalize_br_phone("011988887777") == normalize_br_phone("11988887777")
    assert normalize_rt_registration("CREA-SP 000506918") == normalize_rt_registration("crea/sp 506918")
    assert normalize_signal_email("Eng.Solar+alias@gmail.com") == normalize_signal_email("engsolar@gmail.com")

    cnpj_adm, cnpj_a, cnpj_b = _make_valid_cnpj(71), _make_valid_cnpj(72), _make_valid_cnpj(73)
    with TestClient(app) as admin_c, TestClient(app) as c_a, TestClient(app) as c_b:
        adm = _register(admin_c, empresa="Admin Fraud", email=f"{uuid4().hex[:8]}@admf.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")

        ua = _register(c_a, empresa="Empresa Alfa", email="resp.a+1@gmail.com", cnpj=cnpj_a)
        ub = _register(c_b, empresa="Empresa Beta", email="resp.b+2@gmail.com", cnpj=cnpj_b)
        _set_profile(env, ua["integrador_id"], cnpj=cnpj_a, rt="CREA-SP 000999111", phone="(11) 97777-6666")
        _set_profile(env, ub["integrador_id"], cnpj=cnpj_b, rt="crea/sp 999111", phone="+55 11 7777-6666")

        pa = _create_project(c_a, uc_number="6101", client_document="111.111.111-11")
        pb = _create_project(c_b, uc_number="6201", client_document="222.222.222-22")

        # Mesmo e-mail de RT (variação Gmail dots/+tag) em art_config.
        with Session(env) as db:
            db.get(Project, pa["id"]).art_config = {"rt_email": "rt.compartilhado+a@gmail.com"}
            db.get(Project, pb["id"]).art_config = {"rt_email": "rtcompartilhado@gmail.com"}
            db.commit()

        assert c_a.post(f"/api/v1/projects/{pa['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c_b.post(f"/api/v1/projects/{pb['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200

        det_a = admin_c.get(f"/api/admin/entitlements/companies/{ua['integrador_id']}").json()
        assert len(det_a["fraud_alerts"]) == 3
        for alert in det_a["fraud_alerts"]:
            assert any(o["company_id"] == ub["integrador_id"] and o["company_name"] == "Empresa Beta" for o in alert["other_companies"])
        raw_json = str(det_a)
        for leak in ("999111", "77776666", "rtcompartilhado"):
            assert leak not in raw_json.lower()

        # Também vincula ao CRM e valida contagem deduplicada e ausência de PII.
        card = admin_c.post(
            "/api/admin/crm",
            json={
                "name": "Card Empresa Alfa",
                "city": "Campinas",
                "uf": "SP",
                "owner_id": adm["usuario_id"],
                "source": "indicacao",
                "utilities": ["CPFL"],
            },
        )
        assert card.status_code == 201, card.text
        linked = admin_c.patch(
            f"/api/admin/crm/{card.json()['id']}",
            json={"version": 1, "action": "link", "company_id": ua["integrador_id"], "confirmed": True},
        )
        assert linked.status_code == 200, linked.text
        crm_comp = linked.json()["company"]
        assert crm_comp["fraud_alerts_count"] == 3
        assert {a["signal_type"] for a in crm_comp["fraud_alerts"]} == {
            "rt_registration",
            "responsible_phone",
            "responsible_email",
        }
        listing = admin_c.get("/api/admin/crm")
        assert listing.status_code == 200
        assert listing.json()["items"][0]["fraud_alerts_count"] == 3
        for leak in ("999111", "77776666", "rtcompartilhado"):
            assert leak not in listing.text.lower()


def test_ressalva2_cnpj_bound_suspension_survives_reregister_history_without_company_and_private_reason(env):
    """Ressalva 2: suspensão amarrada ao CNPJ impede recadastro, separa motivo interno do público e preserva histórico sem empresa."""
    cnpj_adm, cnpj_susp = _make_valid_cnpj(81), _make_valid_cnpj(82)
    email = f"{uuid4().hex[:8]}@susp.example"
    secret_reason = "Indício interno confidencial XYZ"
    public_reason = "Conta temporariamente em verificação de suporte."
    with TestClient(app) as admin_c, TestClient(app) as c, TestClient(app) as c2:
        adm = _register(admin_c, empresa="Admin Susp", email=f"{uuid4().hex[:8]}@admsusp.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Susp Solar", email=email, cnpj=cnpj_susp)
        _set_profile(env, u["integrador_id"], cnpj=cnpj_susp)

        susp = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": secret_reason, "public_reason": public_reason},
        )
        assert susp.status_code == 200, susp.text
        cnpj_hash = susp.json()["detail"]["cnpj_hash"]

        # Senha errada continua 401; senha certa retorna 403 apenas com public_reason.
        assert c.post("/api/v1/auth/login", json={"email": email, "password": "wrong"}).status_code == 401
        r403 = c.post("/api/v1/auth/login", json={"email": email, "password": "SolarTeste123!"})
        assert r403.status_code == 403
        assert public_reason in r403.text and secret_reason not in r403.text

        # Recadastro com o mesmo CNPJ não nasce livre.
        rereg = c2.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Nova Empresa Mesmo CNPJ",
                "nome_usuario": "Resp",
                "cnpj": cnpj_susp,
                "email": f"{uuid4().hex[:8]}@novo.example",
                "password": "SolarTeste123!",
            },
        )
        assert rereg.status_code == 403, rereg.text
        assert secret_reason not in rereg.text and public_reason in rereg.text

        # Remove a empresa do banco e confirma histórico acessível por hash e por X-Admin-Cnpj (sem URL).
        with Session(env) as db:
            db.execute(text("DELETE FROM usuarios WHERE integrador_id=:tid"), {"tid": u["integrador_id"]})
            db.execute(text("DELETE FROM technical_profiles WHERE integrador_id=:tid"), {"tid": u["integrador_id"]})
            db.execute(text("DELETE FROM integradores WHERE id=:tid"), {"tid": u["integrador_id"]})
            db.commit()

        by_hash = admin_c.get(f"/api/admin/entitlements/ledger/{cnpj_hash}")
        assert by_hash.status_code == 200 and by_hash.json()["company_deleted"] is True
        assert by_hash.json()["suspension_scope"] == "login"
        by_hdr = admin_c.get("/api/admin/entitlements/by-cnpj", headers={"X-Admin-Cnpj": cnpj_susp})
        assert by_hdr.status_code == 200 and by_hdr.json()["company_deleted"] is True
        assert cnpj_susp not in str(by_hdr.request.url)


def test_ressalva3_all_six_extraction_routes_strict_409_403_and_no_storage_bypass(env, tmp_path):
    """Ressalva 3: rotas PDF devolvem 409 FREE_PROJECT_CONFIRMATION_REQUIRED; DXF/SVG/Biblioteca devolvem 403 DXF_REQUIRES_GRANT; storage sem bypass."""
    cnpj = _make_valid_cnpj(91)
    with TestClient(app) as c:
        u = _register(c, empresa="Epsilon Solar", email=f"{uuid4().hex[:8]}@eps.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="5001", client_document="555.444.333-22", utility_company="CPFL Paulista")

        pdf_routes = (
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", {"json": {}}),
            ("POST", f"/api/v1/projects/{p['id']}/homologation/document/procuracao", {"json": {}}),
            (
                "POST",
                f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
                {"headers": {"X-Declaracao": "revisao-tecnica-v1"}, "json": {}},
            ),
            (
                "POST",
                f"/api/v1/projects/{p['id']}/homologation/dossier/unified-pdf?export_mode=estudo",
                {"headers": {"X-Declaracao": "revisao-tecnica-v1"}, "json": {}},
            ),
            ("POST", f"/api/v1/projects/{p['id']}/guided-flow/module-summary/cpfl_anexo_e", {}),
        )
        for method, path, kwargs in pdf_routes:
            r = c.request(method, path, **kwargs)
            assert r.status_code == 409, (path, r.status_code, r.text)
            assert r.json()["detail"]["code"] == "FREE_PROJECT_CONFIRMATION_REQUIRED", path

        dxf_routes = (
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", {"json": {}}),
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/svg", {"json": {}}),
            ("GET", "/api/v1/concessionarias/diagram-library/dxf", {}),
            ("POST", f"/api/v1/projects/{p['id']}/homologation/document/official_sheet", {"json": {}}),
            ("POST", f"/api/v1/projects/{p['id']}/homologation/document/cpfl_anexo_e", {"json": {}}),
            ("POST", f"/api/v1/projects/{p['id']}/homologation/document/cpfl_anexo_f", {"json": {}}),
        )
        for method, path, kwargs in dxf_routes:
            r = c.request(method, path, **kwargs)
            assert r.status_code == 403, (path, r.status_code, r.text)
            assert r.json()["detail"]["code"] == "DXF_REQUIRES_GRANT", path

        # Nenhum snapshot/consumo nem artefato gravado no storage privado.
        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).all() == []
        assert list(Path(tmp_path).rglob("*")) == []
        asset_r = c.get("/api/v1/storage/asset", params={"key": f"tenants/{u['integrador_id']}/projetos/{p['id']}/unifilar.dxf"})
        assert asset_r.status_code in (403, 404)
        signed_r = c.get("/api/v1/storage/signed", params={"token": "invalid-token-12345"})
        assert signed_r.status_code in (401, 403, 404)
        doc_r = c.get(f"/api/v1/documentos/{uuid4()}/download-url")
        assert doc_r.status_code in (403, 404)


def test_ressalva4_versioned_hmac_key_rotation_preserves_rights_and_snapshots(env, monkeypatch):
    """Ressalva 4: rotação da chave HMAC versionada preserva consumo, bloqueio de 2º projeto e deriva da foto."""
    cnpj = _make_valid_cnpj(95)
    with TestClient(app) as c:
        u = _register(c, empresa="Rotate Solar", email=f"{uuid4().hex[:8]}@rot.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p1 = _create_project(c, uc_number="9101", client_document="111.222.333-44")
        p2 = _create_project(c, uc_number="9202", client_document="222.333.444-55")

        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        with Session(env) as db:
            snap = db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p1["id"])).one()
            assert snap.cnpj_hash.startswith("v1:") and snap.uc_hash.startswith("v1:")

        # Rotaciona para v2 mantendo v1 no keyring legado.
        monkeypatch.setattr(settings, "entitlement_hmac_key", "unit-test-hmac-secret-v2")
        monkeypatch.setattr(settings, "entitlement_hmac_key_version", "v2")
        monkeypatch.setattr(settings, "entitlement_hmac_legacy_keys", "v1:unit-test-hmac-secret-v1")

        # p2 continua bloqueado, p1 continua livre.
        assert c.post(f"/api/v1/projects/{p2['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 403
        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", json={}).status_code == 200

        # Deriva contra snapshot v1 continua funcionando após rotação para v2.
        upd = c.patch(
            f"/api/v1/projects/{p1['id']}",
            headers={"X-Project-Version": str(p1["versao"])},
            json={"uc_number": "9999", "client_document": "999.888.777-66"},
        )
        assert upd.status_code == 200
        drift = c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", json={})
        assert drift.status_code == 403 and drift.json()["detail"]["code"] == "IDENTITY_DRIFT_BLOCKED"


def test_append_only_sqlite_triggers_and_orm_guard(env):
    """Confirma que ORM e triggers SQLite recusam UPDATE/DELETE no livro de concessões."""
    cnpj = _make_valid_cnpj(98)
    with Session(env) as db:
        ev = EntitlementLedgerEvent(
            cnpj_hash=hash_entitlement_cnpj(cnpj),
            event_type="grant_extra_free_project",
            integrador_id=str(uuid4()),
            reason="Teste append-only",
            metadata_json={},
        )
        db.add(ev)
        db.commit()
        ev_id = ev.id
        ev.reason = "Adulterado"
        with pytest.raises(ValueError, match="append-only"):
            db.flush()
        db.rollback()
    with env.begin() as conn:
        with pytest.raises(IntegrityError, match="append-only"):
            conn.execute(text("UPDATE entitlement_ledger_events SET reason='x' WHERE id=:id"), {"id": ev_id})
        with pytest.raises(IntegrityError, match="append-only"):
            conn.execute(text("DELETE FROM entitlement_ledger_events WHERE id=:id"), {"id": ev_id})


def test_core_same_cnpj_second_account_designation_switch_and_delete_duplicate(env):
    """Cobertura core: troca pré-extração, bloqueio pós-extração, 2ª conta mesmo CNPJ, CNPJ divergente/ausente e delete/duplicate."""
    shared_cnpj = _make_valid_cnpj(101)
    other_cnpj = _make_valid_cnpj(102)
    with TestClient(app) as c1, TestClient(app) as c2:
        u1 = _register(c1, empresa="Alfa Core", email=f"{uuid4().hex[:8]}@alfac.example", cnpj=shared_cnpj)
        u2 = _register(c2, empresa="Alfa Filial", email=f"{uuid4().hex[:8]}@alfa2c.example", cnpj=shared_cnpj)
        _set_profile(env, u1["integrador_id"], cnpj=shared_cnpj)
        _set_profile(env, u2["integrador_id"], cnpj=shared_cnpj)

        p1 = _create_project(c1, uc_number="1001", client_document="111.111.111-01")
        p2 = _create_project(c1, uc_number="1002", client_document="222.222.222-02")
        p_other = _create_project(c2, uc_number="1003", client_document="333.333.333-03")

        # Troca livre de designação antes da primeira extração.
        d1 = c1.post(f"/api/v1/projects/{p1['id']}/entitlement/designate")
        assert d1.status_code == 200 and d1.json()["designated_project_id"] == p1["id"]
        d2 = c1.post(f"/api/v1/projects/{p2['id']}/entitlement/designate")
        assert d2.status_code == 200 and d2.json()["designated_project_id"] == p2["id"]

        # Consumo no p1 trava neste projeto e bloqueia troca posterior.
        assert c1.post(
            f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        desig_after = c1.post(f"/api/v1/projects/{p2['id']}/entitlement/designate")
        assert desig_after.status_code == 403 and desig_after.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # 2º projeto e 2ª conta com mesmo CNPJ -> 403 FREE_QUOTA_EXHAUSTED.
        blk_p2 = c1.post(
            f"/api/v1/projects/{p2['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blk_p2.status_code == 403 and blk_p2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"
        blk_c2 = c2.post(
            f"/api/v1/projects/{p_other['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blk_c2.status_code == 403 and blk_c2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Duplicar p1 não herda direito de extração.
        dup_res = c1.post(f"/api/v1/projects/{p1['id']}/duplicate")
        assert dup_res.status_code == 201, dup_res.text
        dup = dup_res.json()
        assert c1.post(
            f"/api/v1/projects/{dup['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 403

        # Arquivar e excluir p1 não devolve o direito nem apaga consumo do livro.
        c1.patch(
            f"/api/v1/projects/{p1['id']}",
            headers={"X-Project-Version": str(p1["versao"])},
            json={"status": "arquivado"},
        )
        del_res = c1.delete(f"/api/v1/projects/{p1['id']}")
        assert del_res.status_code in (200, 204), del_res.text
        p_new = _create_project(c1, uc_number="1099", client_document="987.654.321-09")
        assert c1.post(
            f"/api/v1/projects/{p_new['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 403
        with Session(env) as db:
            consumed = db.scalars(
                select(EntitlementLedgerEvent).where(
                    EntitlementLedgerEvent.cnpj_hash == hash_entitlement_cnpj(shared_cnpj),
                    EntitlementLedgerEvent.event_type == "consume_free_project",
                )
            ).all()
            assert len(consumed) == 1

        # CNPJ divergente/ausente -> 422.
        with Session(env) as db:
            db.get(Integrador, u2["integrador_id"]).cnpj = other_cnpj
            db.commit()
        div = c2.post(f"/api/v1/projects/{p_other['id']}/cad/unifilar/pdf", json={})
        assert div.status_code == 422 and div.json()["detail"]["code"] == "CNPJ_DIVERGENT"

        with Session(env) as db:
            db.get(Integrador, u2["integrador_id"]).cnpj = ""
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u2["integrador_id"])).cnpj = ""
            db.commit()
        miss = c2.post(f"/api/v1/projects/{p_other['id']}/cad/unifilar/pdf", json={})
        assert miss.status_code == 422 and miss.json()["detail"]["code"] == "CNPJ_REQUIRED"


def test_core_admin_rbac_csrf_nostore_access_window_user_suspend_and_autosave(env):
    """Cobertura core: RBAC 401/403, no-store, CSRF, janela sem snapshot vazio, suspensão empresa/usuário, timeline e autosave."""
    cnpj_adm, cnpj_t = _make_valid_cnpj(111), _make_valid_cnpj(112)
    tenant_email = f"{uuid4().hex[:8]}@tencore.example"
    tenant_pwd = "SolarTeste123!"
    with TestClient(app) as anon, TestClient(app) as admin_c, TestClient(app) as tenant_c:
        adm = _register(admin_c, empresa="Admin Core", email=f"{uuid4().hex[:8]}@admcore.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        tu = _register(tenant_c, empresa="Tenant Core", email=tenant_email, cnpj=cnpj_t, password=tenant_pwd)
        _set_profile(env, tu["integrador_id"], cnpj=cnpj_t)

        base = "/api/admin/entitlements"
        r401 = anon.get(f"{base}/companies")
        assert r401.status_code == 401
        _assert_no_store(r401)

        for role, p_role in (("user", None), ("admin", None), ("admin", "platform_editor")):
            _set_roles(env, tu["usuario_id"], role=role, platform_role=p_role)
            r403 = tenant_c.get(f"{base}/companies")
            assert r403.status_code == 403
            _assert_no_store(r403)
        _set_roles(env, tu["usuario_id"], role="admin", platform_role=None)

        # CSRF obrigatório nas rotas de mutação Admin.
        no_csrf = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            json={"event_type": "grant_extra_free_project", "reason": "Sem CSRF"},
        )
        assert no_csrf.status_code == 403
        _assert_no_store(no_csrf)
        bad_origin = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(origin="https://evil.example"),
            json={"event_type": "grant_extra_free_project", "reason": "Origem inválida"},
        )
        assert bad_origin.status_code == 403

        # Grant extra ativo e revogação devolve slot.
        g_extra = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_extra_free_project", "reason": "Cortesia beta"},
        )
        assert g_extra.status_code == 200 and g_extra.json()["detail"]["free_slots_total"] == 2
        _assert_no_store(g_extra)
        grant_id = g_extra.json()["event_id"]
        rev = admin_c.post(
            f"{base}/grants/{grant_id}/revoke",
            headers=_csrf(),
            json={"reason": "Ajuste administrativo"},
        )
        assert rev.status_code == 200 and rev.json()["detail"]["free_slots_total"] == 1

        # Tenant não enxerga auditoria interna entitlement_ledger.
        t_logs = tenant_c.get("/api/audit-logs")
        assert t_logs.status_code == 200 and "entitlement_ledger" not in t_logs.text

        # Auto-suspensão bloqueada.
        assert admin_c.post(
            f"{base}/users/{adm['usuario_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": "Auto bloqueio"},
        ).status_code == 422

        # Janela passada -> 422; janela futura libera múltiplos projetos em PDF sem consumir slot e sem snapshot vazio.
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        assert admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_access_window", "expires_at": past, "reason": "Passada"},
        ).status_code == 422
        future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        win = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_access_window", "expires_at": future, "reason": "Janela 7 dias"},
        )
        assert win.status_code == 200 and win.json()["detail"]["has_active_access_window"] is True
        win_id = win.json()["event_id"]

        p_empty = _create_project(tenant_c, uc_number="", client_document="", client_name="Sem UC Janela")
        p_full = _create_project(tenant_c, uc_number="7101", client_document="777.888.999-00")
        assert tenant_c.post(f"/api/v1/projects/{p_empty['id']}/cad/unifilar/pdf", json={}).status_code == 200
        assert tenant_c.post(f"/api/v1/projects/{p_full['id']}/cad/unifilar/pdf", json={}).status_code == 200
        # Janela de acesso não libera DXF editável sem concessão DXF.
        dxf_win = tenant_c.post(f"/api/v1/projects/{p_full['id']}/cad/unifilar/dxf", json={})
        assert dxf_win.status_code == 403 and dxf_win.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"
        with Session(env) as db:
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p_empty["id"])).all() == []
            assert tenant_c.get(f"/api/v1/projects/{p_full['id']}/entitlement").json()["free_slots_used"] == 0
        assert admin_c.post(
            f"{base}/grants/{win_id}/revoke",
            headers=_csrf(),
            json={"reason": "Encerrar janela"},
        ).status_code == 200

        # Autosave (428/409) intacto.
        assert tenant_c.patch(f"/api/v1/projects/{p_full['id']}", json={"module_power_wp": 600}).status_code == 428
        assert tenant_c.patch(
            f"/api/v1/projects/{p_full['id']}",
            headers={"X-Project-Version": "99"},
            json={"module_power_wp": 600},
        ).status_code == 409

        # Empresa extraction + usuário login -> login deve continuar bloqueado (prioridade de escopo).
        assert admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/suspend",
            headers=_csrf(),
            json={"scope": "extraction", "reason": "Interno empresa"},
        ).status_code == 200
        assert admin_c.post(
            f"{base}/users/{tu['usuario_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": "Interno usuário", "public_reason": "Acesso do usuário pausado."},
        ).status_code == 200
        u_login_blocked = tenant_c.post("/api/v1/auth/login", json={"email": tenant_email, "password": tenant_pwd})
        assert u_login_blocked.status_code == 403
        assert "Acesso do usuário pausado." in u_login_blocked.text and "Interno usuário" not in u_login_blocked.text

        # Reativar usuário e empresa restaura acesso (nova sessão necessária após revogação por login).
        assert admin_c.post(
            f"{base}/users/{tu['usuario_id']}/reactivate",
            headers=_csrf(),
            json={"reason": "Usuário liberado"},
        ).status_code == 200
        assert tenant_c.get(f"/api/v1/projects/{p_full['id']}").status_code == 401
        assert tenant_c.post("/api/v1/auth/login", json={"email": tenant_email, "password": tenant_pwd}).status_code == 200
        assert tenant_c.get(f"/api/v1/projects/{p_full['id']}").status_code == 200
        assert tenant_c.post(f"/api/v1/projects/{p_full['id']}/cad/unifilar/pdf", json={}).status_code == 403

        react = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/reactivate",
            headers=_csrf(),
            json={"reason": "Empresa liberada"},
        )
        assert react.status_code == 200
        detail = react.json()["detail"]
        assert detail["suspension_scope"] is None
        assert "price" not in str(detail).lower() and "valor_cobrado" not in str(detail).lower()
        assert [ev["event_type"] for ev in detail["timeline"] if ev["kind"] == "ledger"] == [
            "grant_extra_free_project",
            "revoke_grant",
            "grant_access_window",
            "revoke_grant",
            "suspend_company",
            "suspend_user",
            "reactivate_user",
            "reactivate_company",
        ]


def _assert_pdf_only_archive(zf: zipfile.ZipFile) -> None:
    """Nestas fixtures sem uploads, só o manifesto e as pendências são metadados."""
    names = zf.namelist()
    assert len(names) == len(set(names))
    manifest = json.loads(zf.read("00_Manifesto_Dossie.json"))
    assert manifest["apto_para_protocolo"] is False
    assert {item["filename"] for item in manifest["files"]} == set(names) - {"00_Manifesto_Dossie.json"}
    pdfs = set(names) - {"00_Manifesto_Dossie.json", "00_Pendencias.txt"}
    assert "03_Diagrama_Unifilar.pdf" in pdfs
    for name in pdfs:
        content = zf.read(name)
        assert name.lower().endswith(".pdf") and content.startswith(b"%PDF-"), name
        reader = PdfReader(io.BytesIO(content))
        assert reader.pages and not reader.attachments, name


def test_dxf_rule_free_project_allows_pdf_blocks_dxf_svg_library_and_omits_dxf_in_zip(env):
    """Decisão 29/12: projeto grátis libera PDF; DXF/SVG/Biblioteca exigem projeto pago ou grant_dxf_access; ZIP sem .dxf no grátis."""

    cnpj = _make_valid_cnpj(121)
    cnpj_adm = _make_valid_cnpj(122)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin DXF", email=f"{uuid4().hex[:8]}@admdxf.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="PDF Only Solar", email=f"{uuid4().hex[:8]}@pdfonly.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="12101", client_document="111.222.333-44", utility_company="CPFL Paulista")

        # 1. Prévia da Biblioteca sem direito sai queimada em PNG; download DXF bloqueia sem consumir.
        lib_prev = c.get("/api/v1/concessionarias/diagram-library/preview")
        assert lib_prev.status_code == 200, lib_prev.text
        assert lib_prev.json()["preview_watermark_applied"] is True
        assert lib_prev.json()["svg_preview"].startswith("data:image/png;base64,")
        lib_dxf_blk = c.get("/api/v1/concessionarias/diagram-library/dxf")
        assert lib_dxf_blk.status_code == 403 and lib_dxf_blk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"

        # 2. Tentativas DXF/SVG no projeto antes do PDF também retornam 403 DXF_REQUIRES_GRANT sem consumir nem gravar foto.
        for path in (
            f"/api/v1/projects/{p['id']}/cad/unifilar/dxf",
            f"/api/v1/projects/{p['id']}/cad/unifilar/svg",
            f"/api/v1/projects/{p['id']}/homologation/document/cad_dxf",
        ):
            blk = c.post(path, headers={"X-Confirm-Free-Project": "1"}, json={})
            assert blk.status_code == 403, (path, blk.status_code, blk.text)
            assert blk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"
        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).all() == []

        # 3. Consumo via PDF grátis libera reextração PDF, mantém DXF bloqueado e ZIP omite .dxf.
        pdf1 = c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert pdf1.status_code == 200 and pdf1.content.startswith(b"%PDF-"), pdf1.text
        _assert_no_store(pdf1)
        pdf2 = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={})
        assert pdf2.status_code == 200 and pdf2.content.startswith(b"%PDF-")

        zip_free = c.post(
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
            json={},
        )
        assert zip_free.status_code == 200, zip_free.text
        with zipfile.ZipFile(io.BytesIO(zip_free.content)) as zf:
            _assert_pdf_only_archive(zf)
            names = zf.namelist()
            assert "03_Diagrama_Unifilar.pdf" in names
            assert not any(n.lower().endswith(".dxf") for n in names), names
            assert "00_Pendencias.txt" in names
            assert "dxf" in zf.read("00_Pendencias.txt").decode("utf-8", errors="ignore").lower()

        ent_status = c.get(f"/api/v1/projects/{p['id']}/entitlement").json()
        assert ent_status["can_extract_now"] is True
        assert ent_status["can_extract_dxf"] is False
        assert ent_status["has_active_dxf_grant"] is False

        # Prévia no projeto PDF-only continua PNG queimado.
        cad_prev = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert cad_prev.status_code == 200
        assert cad_prev.json()["preview_watermark_applied"] is True
        assert cad_prev.json()["svg_preview"].startswith("data:image/png;base64,")

        # 4. Admin concede grant_dxf_access -> libera DXF/SVG/ZIP .dxf/Biblioteca DXF e registra library_dxf com project_id=None.
        grant = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_dxf_access", "reason": "Liberação DXF homologada"},
        )
        assert grant.status_code == 200, grant.text
        _assert_no_store(grant)
        dxf_grant_id = grant.json()["event_id"]
        assert grant.json()["detail"]["has_active_dxf_grant"] is True

        dxf_ok = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={})
        assert dxf_ok.status_code == 200 and len(dxf_ok.content) > 100, dxf_ok.text
        _assert_no_store(dxf_ok)
        svg_ok = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/svg", json={})
        assert svg_ok.status_code == 200 and b"<svg" in svg_ok.content.lower()
        lib_dxf_ok = c.get("/api/v1/concessionarias/diagram-library/dxf")
        assert lib_dxf_ok.status_code == 200 and len(lib_dxf_ok.content) > 100, lib_dxf_ok.text
        _assert_no_store(lib_dxf_ok)

        zip_paid = c.post(
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
            json={},
        )
        assert zip_paid.status_code == 200, zip_paid.text
        with zipfile.ZipFile(io.BytesIO(zip_paid.content)) as zf:
            assert "03_Diagrama_Unifilar.dxf" in zf.namelist()

        with Session(env) as db:
            lib_events = db.scalars(
                select(ExtractionLedgerEvent).where(
                    ExtractionLedgerEvent.integrador_id == u["integrador_id"],
                    ExtractionLedgerEvent.extraction_type == "library_dxf",
                )
            ).all()
            assert len(lib_events) == 1
            assert lib_events[0].project_id is None
            assert lib_events[0].entitlement_source == "dxf_grant"

        # 5. Revogar grant_dxf_access volta a bloquear DXF imediatamente.
        rev = admin_c.post(
            f"/api/admin/entitlements/grants/{dxf_grant_id}/revoke",
            headers=_csrf(),
            json={"reason": "Encerrar acesso DXF"},
        )
        assert rev.status_code == 200, rev.text
        reblocked = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={})
        assert reblocked.status_code == 403 and reblocked.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"


def test_hole1_grant_and_window_lock_cnpj_prevent_double_use(env):
    """Furo 1: concessão (extra/janela/DXF) antes da designação congela CNPJ e impede duplicação ao trocar CNPJ."""
    cnpj_adm = _make_valid_cnpj(131)
    cnpj_orig = _make_valid_cnpj(132)
    cnpj_new = _make_valid_cnpj(133)

    for grant_type in ("grant_extra_free_project", "grant_access_window", "grant_dxf_access"):
        with TestClient(app) as admin_c, TestClient(app) as c1, TestClient(app) as c2:
            adm = _register(admin_c, empresa=f"Adm H1 {grant_type}", email=f"{uuid4().hex[:8]}@admh1.example", cnpj=cnpj_adm)
            _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
            c_orig = _make_valid_cnpj(134 + hash(grant_type) % 40)
            c_alt = _make_valid_cnpj(175 + hash(grant_type) % 40)
            u1 = _register(c1, empresa="H1 Solar", email=f"{uuid4().hex[:8]}@h1a.example", cnpj=c_orig)
            _set_profile(env, u1["integrador_id"], cnpj=c_orig)

            payload = {"event_type": grant_type, "reason": "Teste furo 1"}
            if grant_type == "grant_access_window":
                payload["expires_at"] = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
            g = admin_c.post(
                f"/api/admin/entitlements/companies/{u1['integrador_id']}/grants",
                headers=_csrf(),
                json=payload,
            )
            assert g.status_code == 200, g.text

            # CNPJ imediatamente travado pela concessão (403 CNPJ_LOCKED).
            chg = c1.put(
                "/api/v1/profile",
                json={
                    "company_name": "H1 Solar",
                    "cnpj": c_alt,
                    "phone": "11988887777",
                    "address": "Rua das Flores, 100",
                    "engineer_name": "Eng. Teste Sintetico",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP-100200",
                    "rnp": "2614987321",
                },
            )
            assert chg.status_code == 403 and chg.json()["detail"]["code"] == "CNPJ_LOCKED"

            # Mesmo alterando direto no banco, o grant permanece amarrado ao CNPJ original (não migra para c_alt).
            with Session(env) as db:
                db.get(Integrador, u1["integrador_id"]).cnpj = c_alt
                db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u1["integrador_id"])).cnpj = c_alt
                db.commit()

            p_alt = _create_project(c1, uc_number="1301", client_document="111.222.333-44")
            st_alt = c1.get(f"/api/v1/projects/{p_alt['id']}/entitlement").json()
            if grant_type == "grant_extra_free_project":
                assert st_alt["extra_free_granted"] == 0 and st_alt["free_slots_total"] == 1
            elif grant_type == "grant_access_window":
                assert st_alt["has_active_access_window"] is False
            else:
                assert st_alt["has_active_dxf_grant"] is False
                assert st_alt["can_extract_dxf"] is False

    # Evita variáveis não usadas; garante também que c2 não recebe grant em dobro se CNPJ for consumido antes.
    with TestClient(app) as admin_c, TestClient(app) as c1, TestClient(app) as c2:
        adm = _register(admin_c, empresa="Adm H1b", email=f"{uuid4().hex[:8]}@admh1b.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u1 = _register(c1, empresa="H1b One", email=f"{uuid4().hex[:8]}@h1b1.example", cnpj=cnpj_orig)
        u2 = _register(c2, empresa="H1b Two", email=f"{uuid4().hex[:8]}@h1b2.example", cnpj=cnpj_orig)
        _set_profile(env, u1["integrador_id"], cnpj=cnpj_orig)
        _set_profile(env, u2["integrador_id"], cnpj=cnpj_orig)
        admin_c.post(
            f"/api/admin/entitlements/companies/{u1['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_extra_free_project", "reason": "1 extra compartilhado no CNPJ"},
        )
        p1 = _create_project(c1, uc_number="1311", client_document="111.111.111-11")
        p2 = _create_project(c1, uc_number="1312", client_document="222.222.222-22")
        p3 = _create_project(c2, uc_number="1313", client_document="333.333.333-33")
        assert c1.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c1.post(f"/api/v1/projects/{p2['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c2.post(f"/api/v1/projects/{p3['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 403
        assert cnpj_new != cnpj_orig


def test_hole2_empty_to_filled_completion_counts_in_drift_and_blocks_swap(env):
    """Furo 2: exige CPF/CNPJ ou endereço na foto mínima e conta complementação vazio->preenchido na deriva acumulada."""
    cnpj_adm = _make_valid_cnpj(141)
    cnpj = _make_valid_cnpj(142)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin H2", email=f"{uuid4().hex[:8]}@admh2.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="H2 Solar", email=f"{uuid4().hex[:8]}@h2.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)

        # Sem CPF/CNPJ E sem endereço (limpando no banco para contornar min_length=5 do POST) -> 422 IDENTITY_INCOMPLETE.
        p_incomplete = _create_project(c, uc_number="14001", client_name="Nome Genérico", client_document="", address="Rua Temporaria, 1")
        with Session(env) as db:
            db.get(Project, p_incomplete["id"]).installation_address = ""
            db.commit()
        inc = c.post(
            f"/api/v1/projects/{p_incomplete['id']}/cad/unifilar/pdf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert inc.status_code == 422, inc.text
        assert inc.json()["detail"]["code"] == "IDENTITY_INCOMPLETE"
        assert "holder_doc_or_address" in inc.json()["detail"]["missing_fields"]

        # Com UC + nome + endereço (doc e coordenadas vazios) -> consome.
        p = _create_project(c, uc_number="14002", client_name="Titular Inicial", client_document="", address="Rua A, 10 - Campinas/SP")
        ok = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={})
        assert ok.status_code == 200, ok.text

        # Complementar 1 campo (CPF) -> passa com deriva registrada.
        upd1 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(p["versao"])},
            json={"client_document": "111.222.333-44"},
        )
        assert upd1.status_code == 200
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 200
        with Session(env) as db:
            last_ext = db.scalars(
                select(ExtractionLedgerEvent)
                .where(ExtractionLedgerEvent.project_id == p["id"])
                .order_by(ExtractionLedgerEvent.created_at.desc(), ExtractionLedgerEvent.id.desc())
            ).first()
            assert "holder_doc" in last_ext.drift_fields

        # Acumular 2º campo (trocar UC) -> bloqueia 403 IDENTITY_DRIFT_BLOCKED.
        upd2 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(upd1.json()["versao"])},
            json={"uc_number": "999888"},
        )
        assert upd2.status_code == 200
        blk = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={})
        assert blk.status_code == 403 and blk.json()["detail"]["code"] == "IDENTITY_DRIFT_BLOCKED"
        assert {"holder_doc", "uc"}.issubset(set(blk.json()["detail"]["drift_fields"]))

        # Correção legítima de foto pelo admin libera novamente.
        corr = admin_c.post(
            f"/api/admin/entitlements/projects/{p['id']}/correct-snapshot",
            headers=_csrf(),
            json={"reason": "Complementação legítima conferida pelo suporte"},
        )
        assert corr.status_code == 200
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 200


def test_hole3_put_config_and_replays_degrade_deeply_without_document_reconstruction(env):
    """Furo 3: PUT /art/config e PUT /homologation/config (e replays) degradam profundamente preservando campos editáveis do usuário."""
    cnpj = _make_valid_cnpj(151)
    with TestClient(app) as c:
        u = _register(c, empresa="H3 Solar", email=f"{uuid4().hex[:8]}@h3.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="15001", client_document="111.222.333-44", utility_company="Energisa MS")

        # ART GET, preview, PUT e replay degradam structured_json/technical_observations mas preservam activity_description.
        user_desc = "Minha descrição de rascunho ART"
        art_put = c.put(
            f"/api/v1/projects/{p['id']}/art/config",
            headers={"X-Project-Version": str(p["versao"]), "X-Mutation-Id": "mut-art-h3-1"},
            json={"activity_description": user_desc},
        )
        assert art_put.status_code == 200, art_put.text
        art_replay = c.put(
            f"/api/v1/projects/{p['id']}/art/config",
            headers={"X-Project-Version": str(p["versao"]), "X-Mutation-Id": "mut-art-h3-1"},
            json={"activity_description": user_desc},
        )
        assert art_replay.status_code == 200, art_replay.text
        assert art_replay.headers.get("x-idempotent-replay") == "true"

        for resp in (
            c.get(f"/api/v1/projects/{p['id']}/art"),
            c.post(f"/api/v1/projects/{p['id']}/art/preview", json={}),
            art_put,
            art_replay,
        ):
            data = resp.json()
            assert data["preview_watermark_applied"] is True
            assert data["structured_json"]["preview_only"] is True
            assert list(data["structured_json"].keys()) == ["preview_only", "notice"] or set(data["structured_json"].keys()) == {"preview_only", "notice"}
            assert "PRÉVIA" in data["technical_observations"]
            assert data["activity_description"] == user_desc

        # Homologation GET, preview, PUT e replay degradam profundamente sem perder declarações estáticas.
        p_ver = art_put.json()["project_versao"]
        hom_put = c.put(
            f"/api/v1/projects/{p['id']}/homologation/config",
            headers={"X-Project-Version": str(p_ver), "X-Mutation-Id": "mut-hom-h3-1"},
            json={"entrance_breaker_a": 63},
        )
        assert hom_put.status_code == 200, hom_put.text
        hom_replay = c.put(
            f"/api/v1/projects/{p['id']}/homologation/config",
            headers={"X-Project-Version": str(p_ver), "X-Mutation-Id": "mut-hom-h3-1"},
            json={"entrance_breaker_a": 63},
        )
        assert hom_replay.status_code == 200, hom_replay.text
        assert hom_replay.headers.get("x-idempotent-replay") == "true"

        for resp in (
            c.get(f"/api/v1/projects/{p['id']}/homologation"),
            c.post(f"/api/v1/projects/{p['id']}/homologation/preview", json={}),
            hom_put,
            hom_replay,
        ):
            d = resp.json()
            assert d["preview_watermark_applied"] is True
            assert "PRÉVIA" in d["calculations"]["dc_formula_text"]
            assert "PRÉVIA" in d["calculations"]["ac_formula_text"]
            assert d["calculations"]["dps_specification"] == "PRÉVIA"
            assert d["calculations"]["grounding_specification"] == "PRÉVIA"
            assert d["calculations"]["ac_breaker_specification"] == "PRÉVIA"
            assert d["calculations"]["irradiation_detail"] is None
            assert d["entregaveis"] == {}
            assert d["official_forms"] is None
            assert d["official_forms_draft"] is None
            assert d["package_files"] == []
            assert d["applicable_norms"] == []
            assert all("PRÉVIA" in item["detail"] and item["recommendation"] is None for item in d["checklist"])
            if d["form_options"] is not None:
                assert d["form_options"]["filenames"] == {}
                assert "declarations" in d["form_options"]

        # Após consumir PDF grátis (projeto CPFL exportável), prévia libera; ao derivar 2+ campos, prévia volta a degradar.
        p_cpfl = _create_project(c, uc_number="15002", client_document="222.333.444-55", utility_company="CPFL Paulista")
        pdf_ok = c.post(f"/api/v1/projects/{p_cpfl['id']}/cad/unifilar/pdf", headers={"X-Confirm-Free-Project": "1"}, json={})
        assert pdf_ok.status_code == 200, pdf_ok.text
        assert c.get(f"/api/v1/projects/{p_cpfl['id']}/art").json()["preview_watermark_applied"] is False
        upd_drift = c.patch(
            f"/api/v1/projects/{p_cpfl['id']}",
            headers={"X-Project-Version": str(p_cpfl["versao"])},
            json={"uc_number": "99999", "client_document": "999.888.777-66"},
        )
        assert upd_drift.status_code == 200
        assert c.get(f"/api/v1/projects/{p_cpfl['id']}/art").json()["preview_watermark_applied"] is True
        assert c.get(f"/api/v1/projects/{p_cpfl['id']}/homologation").json()["preview_watermark_applied"] is True


def test_hole4_degraded_mode_without_012_fails_closed_on_all_previews(env):
    """Furo 4: sem tabelas 012, TODAS as prévias falham fechadas (PNG queimado ou JSON degradado) e extrações devolvem 503."""
    cnpj = _make_valid_cnpj(161)
    with TestClient(app) as c:
        u = _register(c, empresa="H4 Solar", email=f"{uuid4().hex[:8]}@h4.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="16001", client_document="111.222.333-44")

        with env.begin() as conn:
            for tbl in (
                "entitlement_consumption_signals",
                "extraction_ledger_events",
                "project_identity_snapshots",
                "entitlement_ledger_events",
            ):
                conn.execute(text(f"DROP TABLE IF EXISTS {tbl}"))

        cad_p = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert cad_p.status_code == 200 and cad_p.json()["preview_watermark_applied"] is True
        assert cad_p.json()["svg_preview"].startswith("data:image/png;base64,")

        ed_p = c.get(f"/api/projetos/{p['id']}/diagrama/editor")
        assert ed_p.status_code == 200 and ed_p.json()["preview_watermark_applied"] is True
        assert ed_p.json()["preview"]["data"].startswith("data:image/png;base64,")

        lib_p = c.get("/api/v1/concessionarias/diagram-library/preview")
        assert lib_p.status_code == 200 and lib_p.json()["preview_watermark_applied"] is True
        assert lib_p.json()["svg_preview"].startswith("data:image/png;base64,")

        art_g = c.get(f"/api/v1/projects/{p['id']}/art")
        assert art_g.status_code == 200 and art_g.json()["preview_watermark_applied"] is True
        assert art_g.json()["structured_json"]["preview_only"] is True

        art_put = c.put(
            f"/api/v1/projects/{p['id']}/art/config",
            headers={"X-Project-Version": str(p["versao"])},
            json={"activity_description": "Rascunho sem 012"},
        )
        assert art_put.status_code == 200 and art_put.json()["preview_watermark_applied"] is True
        assert art_put.json()["structured_json"]["preview_only"] is True

        hom_g = c.get(f"/api/v1/projects/{p['id']}/homologation")
        assert hom_g.status_code == 200 and hom_g.json()["preview_watermark_applied"] is True
        assert hom_g.json()["package_files"] == []

        hom_put = c.put(
            f"/api/v1/projects/{p['id']}/homologation/config",
            headers={"X-Project-Version": str(art_put.json()["project_versao"])},
            json={"entrance_breaker_a": 63},
        )
        assert hom_put.status_code == 200 and hom_put.json()["preview_watermark_applied"] is True
        assert hom_put.json()["entregaveis"] == {}

        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/pdf", json={}).status_code == 503
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={}).status_code == 503


def test_minor_hmac_production_fail_fast_and_dev_fallback_label(monkeypatch, caplog):
    """Menor: em produção ou cookie_secure sem ENTITLEMENT_HMAC_KEY falha rápido; em local/teste usa sufixo -devfallback e loga aviso."""
    import logging
    import app.services.entitlement_service as ent_svc

    monkeypatch.setattr(settings, "entitlement_hmac_key", "")
    monkeypatch.setattr(settings, "entitlement_hmac_key_version", "v1")
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "cookie_secure", False)
    with pytest.raises(ValueError, match="ENTITLEMENT_HMAC_KEY"):
        ent_svc.validate_entitlement_hmac_config()

    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "cookie_secure", True)
    with pytest.raises(ValueError, match="ENTITLEMENT_HMAC_KEY"):
        ent_svc.validate_entitlement_hmac_config()

    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "cookie_secure", False)
    monkeypatch.setattr(ent_svc, "_HMAC_FALLBACK_WARNED", False)
    with caplog.at_level(logging.WARNING):
        digest = hash_entitlement_cnpj(_make_valid_cnpj(171))
    assert digest.startswith("v1-devfallback:")
    assert any("ENTITLEMENT_HMAC_KEY ausente" in r.message for r in caplog.records)


def test_minor_quota_and_entitlement_reject_before_cpu_generation(env, monkeypatch):
    """Menor: direito e quota recusam (409/403/429) ANTES de consumir CPU de geração em CAD, homologação, fluxo guiado e Biblioteca."""
    from fastapi import HTTPException
    import app.api.v1.cad as cad_api
    import app.api.v1.concessionarias as conc_api
    import app.api.v1.guided_flow as gf_api
    import app.api.v1.homologation as hom_api
    import app.services.quota_service as quota_svc
    from contextlib import contextmanager

    cnpj = _make_valid_cnpj(181)
    with TestClient(app) as c:
        u = _register(c, empresa="NoCpu Solar", email=f"{uuid4().hex[:8]}@nocpu.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="18001", client_document="111.222.333-44", utility_company="CPFL Paulista")

        def _boom(*_args, **_kwargs):
            raise AssertionError("CPU generation should NOT have run")

        monkeypatch.setattr(cad_api, "generate_unifilar_bundle", _boom)
        monkeypatch.setattr(conc_api, "generate_unifilar_bundle", _boom)
        monkeypatch.setattr(hom_api, "evaluate_homologation_dossier", _boom)
        monkeypatch.setattr(hom_api, "generate_homologation_zip", _boom)
        monkeypatch.setattr(hom_api, "generate_unified_dossier_pdf", _boom)
        monkeypatch.setattr(gf_api, "evaluate_homologation_dossier", _boom)

        # Sem confirmação/direito -> 409 ou 403 antes de gerar.
        for path in (
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            f"/api/v1/projects/{p['id']}/homologation/document/procuracao",
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            f"/api/v1/projects/{p['id']}/homologation/dossier/unified-pdf?export_mode=estudo",
            f"/api/v1/projects/{p['id']}/guided-flow/module-summary/cpfl_anexo_e",
        ):
            r = c.post(path, headers={"X-Declaracao": "revisao-tecnica-v1"}, json={})
            assert r.status_code == 409, (path, r.status_code, r.text)

        for method, path in (
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/dxf"),
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/svg"),
            ("GET", "/api/v1/concessionarias/diagram-library/dxf"),
        ):
            r = c.request(method, path)
            assert r.status_code == 403 and r.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"

        # Quota esgotada (429) também bloqueia antes de gerar CPU (mesmo confirmando projeto grátis).
        def _quota_429(*_args, **_kwargs):
            raise HTTPException(status_code=429, detail="Quota esgotada")

        @contextmanager
        def _metered_429(*_args, **_kwargs):
            raise HTTPException(status_code=429, detail="Quota esgotada")
            yield  # pragma: no cover

        monkeypatch.setattr(quota_svc, "enforce_operation_quota", _quota_429)
        monkeypatch.setattr(hom_api, "metered_operation", _metered_429)
        monkeypatch.setattr(gf_api, "metered_operation", _metered_429)

        for path in (
            f"/api/v1/projects/{p['id']}/cad/unifilar/pdf",
            f"/api/v1/projects/{p['id']}/homologation/document/procuracao",
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            f"/api/v1/projects/{p['id']}/homologation/dossier/unified-pdf?export_mode=estudo",
            f"/api/v1/projects/{p['id']}/guided-flow/module-summary/cpfl_anexo_e",
        ):
            r = c.post(
                path,
                headers={"X-Confirm-Free-Project": "1", "X-Declaracao": "revisao-tecnica-v1"},
                json={},
            )
            assert r.status_code == 429, (path, r.status_code, r.text)


def test_minor_editor_replay_preserves_options_and_matches_saved(env):
    """Menor: replay idempotente do editor preserva options e overrides_ativos sem divergir para ZoneRegistry() vazio."""
    cnpj = _make_valid_cnpj(191)
    with TestClient(app) as c:
        u = _register(c, empresa="Replay Solar", email=f"{uuid4().hex[:8]}@rep.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="19001", client_document="111.222.333-44")

        editor_path = f"/api/projetos/{p['id']}/diagrama/editor"
        initial = c.get(editor_path).json()
        payload = {
            "revisao": 0,
            "variante": initial["variante"],
            "overrides_ativos": {"bloco_nota_extra": {"ativo": True, "values": {"descricao": "Override replay"}}},
        }
        headers = {"X-Project-Version": str(p["versao"]), "X-Mutation-Id": "mut-editor-replay-eq-1"}

        saved_r = c.put(editor_path, headers=headers, json=payload)
        assert saved_r.status_code == 200, saved_r.text
        saved = saved_r.json()

        replay_r = c.put(editor_path, headers=headers, json=payload)
        assert replay_r.status_code == 200, replay_r.text
        assert replay_r.headers.get("x-idempotent-replay") == "true"
        replayed = replay_r.json()

        assert replayed["revisao"] == saved["revisao"] == 1
        assert replayed["variante"] == saved["variante"]
        assert replayed["overrides_ativos"] == saved["overrides_ativos"]
        assert replayed["overrides_ativos"]["bloco_nota_extra"]["values"]["descricao"] == "Override replay"
        assert replayed["preview_watermark_applied"] == saved["preview_watermark_applied"] is True


def test_editables_outside_free_energisa_zip_and_official_sheet(env):
    """Decisão 29/12: Energisa grátis omite .dxf e Excel do memorial (.xlsx/.xlsm) e recusa official_sheet; com concessão libera e registra."""
    import shutil
    from app.models.equipment_document import EquipmentDocument
    from app.services.utility_modules.energisa_anexos import COMPENSATION, PRINT, SHEET
    from test_energisa_forms import fixture as energisa_fixture

    editable_exts = (".dxf", ".svg", ".dwg", ".xlsx", ".xlsm", ".xls", ".docx", ".doc", ".csv")
    cnpj = _make_valid_cnpj(211)
    cnpj_adm = _make_valid_cnpj(212)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin Eng Ed", email=f"{uuid4().hex[:8]}@admeng.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Energisa Free", email=f"{uuid4().hex[:8]}@engfree.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(
            c,
            uc_number="21101",
            client_document="529.982.247-25",
            address="Rua dos Testes, 46 - Presidente Prudente/SP",
            utility_company="Energisa Sul-Sudeste",
        )
        p_cfg = c.put(
            f"/api/v1/projects/{p['id']}/homologation/config",
            headers={"X-Project-Version": str(p["versao"])},
            json={
                "uc_number": "21101",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 50,
                "generation_installed": False,
                "entrance_environment": "urbano_sem_pda",
            },
        )
        assert p_cfg.status_code == 200, p_cfg.text

        # 1. Tentar baixar official_sheet sem direito retorna 403 sem consumir slot nem gravar snapshot.
        blk = c.post(
            f"/api/v1/projects/{p['id']}/homologation/document/official_sheet",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blk.status_code == 403, blk.text
        assert blk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"
        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).all() == []

        # 2. ZIP grátis Energisa (genérico com INCLUDES_EXCEL_MEMORIAL=True) omite .dxf e 02_Memorial_Generico.xlsx, mantendo PDFs.
        zip_free = c.post(
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1", "X-Confirm-Free-Project": "1"},
            json={},
        )
        assert zip_free.status_code == 200, zip_free.text
        with zipfile.ZipFile(io.BytesIO(zip_free.content)) as zf:
            _assert_pdf_only_archive(zf)
            names = zf.namelist()
            for pdf_name in (
                "01_Formulario_Solicitacao_Acesso.pdf",
                "02_Memorial_Descritivo_Tecnico.pdf",
                "03_Diagrama_Unifilar.pdf",
                "05_Datasheets_e_Inmetro.pdf",
                "07_Placa_Advertencia_Padrao.pdf",
                "00_Pendencias.txt",
                "00_Manifesto_Dossie.json",
            ):
                assert pdf_name in names, (pdf_name, names)
            assert "06_Procuracao_Cliente.pdf" not in names, names
            assert "02_Memorial_Generico.xlsx" not in names, names
            pendencias = zf.read("00_Pendencias.txt").decode("utf-8", errors="ignore").lower()
            assert "somente em pdf" in pendencias and "excel" in pendencias

        # 3. Preparar projeto Energisa Sul-Sudeste com official_forms válidos para testar official_sheet (.xlsm).
        ep, ecfg = energisa_fixture()
        ep_res = c.post(
            "/api/v1/projects",
            headers={"X-Declaracao": "dados-cliente-v1"},
            json={
                "client_name": ep.client_name,
                "client_document": ep.client_document,
                "uc_number": ecfg.uc_number,
                "installation_address": "Rua dos Testes, 46 - Presidente Prudente/SP",
                "utility_company": "Energisa Sul-Sudeste",
                "connection_type": ep.connection_type,
                "grid_voltage": ecfg.grid_voltage,
                "consumption_history": [{"month": "JAN/26", "kwh": 500}],
                "module_count_override": ep.module_count,
            },
        )
        assert ep_res.status_code == 201, ep_res.text
        epid = ep_res.json()["id"]
        preview = c.post(f"/api/v1/bom/{epid}/preview")
        assert preview.status_code == 200, preview.text
        conf = preview.json()["bom"]["config"]
        conf["values"].update(
            dc_breaker=20, polarized=True, dc_in_ka=20, dc_max=40, up=2, topology="String Box CC externa"
        )
        with Session(env) as db:
            proj_obj = db.get(Project, epid)
            for category, brand, model in (
                ("module", "Canadian Solar Brasil", "CS6W-555MS"),
                ("inverter", "Sungrow", ep.inverter_model),
            ):
                key = category + "_doc_id"
                reference = "Jinko Tiger Neo N-Type 555W TOPCon" if category == "module" else proj_obj.inverter_model
                orig = db.query(EquipmentDocument).filter_by(category=category, model_name=reference).one()
                doc = EquipmentDocument(
                    integrador_id=proj_obj.integrador_id,
                    category=category,
                    brand=brand,
                    model_name=model,
                    power_label=orig.power_label,
                    specs_json=orig.specs_json,
                    inmetro_registry="",
                )
                db.add(doc)
                db.flush()
                conf[key] = doc.id
            db.commit()
        cur_v = c.get(f"/api/v1/projects/{epid}").json()["versao"]
        assert c.patch(f"/api/v1/projects/{epid}", headers={"X-Project-Version": str(cur_v)}, json={"bom": conf}).status_code == 200
        cur_v = c.get(f"/api/v1/projects/{epid}").json()["versao"]
        cfg_payload = {"inverter_phases": "L1-L2", **ecfg.model_dump(mode="json", exclude_unset=True)}
        cfg_r = c.put(f"/api/v1/projects/{epid}/homologation/config", headers={"X-Project-Version": str(cur_v)}, json=cfg_payload)
        assert cfg_r.status_code == 200, cfg_r.text

        # Sem grant: official_sheet continua bloqueado mesmo com official_forms válidos.
        blk_off = c.post(f"/api/v1/projects/{epid}/homologation/document/official_sheet", json={})
        assert blk_off.status_code == 403 and blk_off.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"

        # 4. Admin concede grant_dxf_access -> libera ZIP com .dxf + 02_Memorial_Generico.xlsx e official_sheet (.xlsm).
        grant = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_dxf_access", "reason": "Liberação de editáveis Energisa"},
        )
        assert grant.status_code == 200, grant.text
        grant_id = grant.json()["event_id"]

        zip_paid = c.post(
            f"/api/v1/projects/{p['id']}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
            json={},
        )
        assert zip_paid.status_code == 200, zip_paid.text
        with zipfile.ZipFile(io.BytesIO(zip_paid.content)) as zf:
            paid_names = zf.namelist()
            assert "03_Diagrama_Unifilar.dxf" in paid_names, paid_names
            assert "02_Memorial_Generico.xlsx" in paid_names, paid_names

        # Janela para segundo projeto Energisa oficial apenas para exercitar ZIP/official_sheet (mesmo grant_dxf_access).
        win = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={
                "event_type": "grant_access_window",
                "reason": "Janela Energisa oficial",
                "expires_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            },
        )
        assert win.status_code == 200, win.text

        off_ok = c.post(f"/api/v1/projects/{epid}/homologation/document/official_sheet", json={})
        assert off_ok.status_code == 200 and off_ok.content.startswith(b"PK"), off_ok.text
        with Session(env) as db:
            evs = db.scalars(
                select(ExtractionLedgerEvent).where(
                    ExtractionLedgerEvent.project_id == epid,
                    ExtractionLedgerEvent.extraction_type == "homologation_document",
                    ExtractionLedgerEvent.artifact_key == "official_sheet",
                )
            ).all()
            assert len(evs) == 1
            assert evs[0].entitlement_source == "dxf_grant"

        # No CI (com libreoffice-calc instalado), validar também ZIP oficial Energisa com e sem grant.
        if shutil.which("soffice"):
            zip_off_ok = c.post(
                f"/api/v1/projects/{epid}/homologation/dossier/zip?export_mode=estudo",
                headers={"X-Declaracao": "revisao-tecnica-v1"},
                json={},
            )
            assert zip_off_ok.status_code == 200, zip_off_ok.text
            with zipfile.ZipFile(io.BytesIO(zip_off_ok.content)) as zf:
                assert {PRINT, COMPENSATION, SHEET, "03_Diagrama_Unifilar.dxf"} <= set(zf.namelist())

        # 5. Revogar grant_dxf_access volta a bloquear official_sheet e omite .xlsm no ZIP oficial (mantendo PRINT e COMPENSATION PDFs).
        rev = admin_c.post(
            f"/api/admin/entitlements/grants/{grant_id}/revoke",
            headers=_csrf(),
            json={"reason": "Encerrar acesso a editáveis"},
        )
        assert rev.status_code == 200, rev.text
        reblk = c.post(f"/api/v1/projects/{epid}/homologation/document/official_sheet", json={})
        assert reblk.status_code == 403 and reblk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"

        if shutil.which("soffice"):
            zip_off_free = c.post(
                f"/api/v1/projects/{epid}/homologation/dossier/zip?export_mode=estudo",
                headers={"X-Declaracao": "revisao-tecnica-v1"},
                json={},
            )
            assert zip_off_free.status_code == 200, zip_off_free.text
            with zipfile.ZipFile(io.BytesIO(zip_off_free.content)) as zf:
                _assert_pdf_only_archive(zf)
                off_free_names = zf.namelist()
                assert {PRINT, COMPENSATION, "03_Diagrama_Unifilar.pdf"} <= set(off_free_names)
                assert not any(n.lower().endswith(editable_exts) for n in off_free_names), off_free_names
                assert SHEET not in zf.read("00_Pendencias.txt").decode("utf-8", errors="ignore")


def _assert_cpfl_notice(text: str, *, free: bool) -> None:
    normalized = " ".join(text.lower().split())
    assert "espelho não substitui" in normalized
    assert ("pacote grátis não inclui" in normalized) is free
    assert "os anexos são preenchidos aqui" not in normalized


def _assert_cpfl_pdf_notice(content: bytes, *, free: bool) -> None:
    pages = PdfReader(io.BytesIO(content)).pages
    _assert_cpfl_notice(" ".join(page.extract_text() for page in pages), free=free)


def _assert_cpfl_responses(client: TestClient, url: str, *, free: bool) -> None:
    flow = client.get(f"{url}/guided-flow")
    assert flow.status_code == 200
    _assert_cpfl_notice(flow.json()["cpfl_portal"]["aviso"], free=free)
    if not free:
        mirror = client.post(f"{url}/homologation/document/cpfl_portal_mirror", json={})
        assert mirror.status_code == 200
        _assert_cpfl_pdf_notice(mirror.content, free=False)
    unified = client.post(
        f"{url}/homologation/dossier/unified-pdf?export_mode=estudo",
        headers={"X-Declaracao": "revisao-tecnica-v1"},
        json={},
    )
    assert unified.status_code == 200
    _assert_cpfl_pdf_notice(unified.content, free=free)


def test_editables_outside_free_cpfl_zip_and_anexos(env):
    """Decisão 29/12: CPFL grátis bloqueia Anexos E/F/G.1/G.2 sem consumir slot; ZIP omite editáveis com aviso honesto; com concessão libera e registra."""

    editable_exts = (".dxf", ".svg", ".dwg", ".xlsx", ".xlsm", ".xls", ".docx", ".doc", ".csv")
    cnpj = _make_valid_cnpj(221)
    cnpj_adm = _make_valid_cnpj(222)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin CPFL Ed", email=f"{uuid4().hex[:8]}@admcpfl.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="CPFL Free", email=f"{uuid4().hex[:8]}@cpflfree.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(
            c,
            client_name="Cliente CPFL Sintetico",
            client_document="390.533.447-05",
            uc_number="400555111",
            address="Rua Campinas, 10 - Campinas - SP",
            utility_company="CPFL Paulista",
        )
        pid = p["id"]
        cfg_r = c.put(
            f"/api/v1/projects/{pid}/homologation/config",
            headers={"X-Project-Version": str(p["versao"])},
            json={
                "uc_number": "400555111",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 63,
                "remote_self_consumption": True,
                "credit_allocations": [
                    {
                        "uc_number": "400999222",
                        "holder_name": "Cliente CPFL Sintetico",
                        "percentage": 100.0,
                        "document": "390.533.447-05",
                    }
                ],
            },
        )
        assert cfg_r.status_code == 200, cfg_r.text

        # 1. Antes do consumo grátis, todos os anexos editáveis CPFL devolvem 403 DXF_REQUIRES_GRANT sem consumir nem gravar snapshot.
        for key in ("cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1", "cpfl_anexo_g2"):
            blk = c.post(
                f"/api/v1/projects/{pid}/homologation/document/{key}",
                headers={"X-Confirm-Free-Project": "1"},
                json={},
            )
            assert blk.status_code == 403, (key, blk.status_code, blk.text)
            assert blk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"
        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == pid)).all() == []

        # 2. Espelho Serviço 60 em PDF consome o grátis normalmente.
        mirror = c.post(
            f"/api/v1/projects/{pid}/homologation/document/cpfl_portal_mirror",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert mirror.status_code == 200 and mirror.content.startswith(b"%PDF-"), mirror.text

        _assert_cpfl_pdf_notice(mirror.content, free=True)
        _assert_cpfl_responses(c, f"/api/v1/projects/{pid}", free=True)
        preview = c.get(f"/api/v1/projects/{pid}/homologation")
        assert preview.status_code == 200
        dossier = preview.json()
        assert dossier["apto_para_protocolo"] is False
        assert not any(item["filename"].lower().endswith(editable_exts) for item in dossier["package_files"])
        assert "espelho_servico_60" in dossier["entregaveis"]
        assert {"anexo_e", "anexo_f", "anexo_g1", "anexo_g2"}.isdisjoint(dossier["entregaveis"])
        assert any("não compõe dossiê completo" in note for note in dossier["alertas_normativos"])

        for key in ("cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1", "cpfl_anexo_g2"):
            denied = c.post(f"/api/v1/projects/{pid}/homologation/document/{key}", json={})
            assert denied.status_code == 403 and denied.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"

        # 3. ZIP grátis CPFL não contém nenhum editável, traz PDFs e declara honestamente ausência de E/F/G.
        zip_free = c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
            json={},
        )
        assert zip_free.status_code == 200, zip_free.text
        with zipfile.ZipFile(io.BytesIO(zip_free.content)) as zf:
            _assert_pdf_only_archive(zf)
            names = zf.namelist()
            for pdf_name in (
                "08_Espelho_Portal_Servico60_CPFL.pdf",
                "03_Diagrama_Unifilar.pdf",
                "05_Datasheets_e_Inmetro.pdf",
                "07_Placa_Advertencia_Padrao.pdf",
                "00_Pendencias.txt",
                "00_Manifesto_Dossie.json",
            ):
                assert pdf_name in names, (pdf_name, names)
            assert "06_Procuracao_Cliente.pdf" not in names, names
            pendencias = zf.read("00_Pendencias.txt").decode("utf-8", errors="ignore")
            assert "Anexos oficiais E (.docx), F (.xlsx) e G.1/G.2 (.xlsx/.docx)" in pendencias
            assert "não compõe dossiê completo" in pendencias

            _assert_cpfl_pdf_notice(zf.read("08_Espelho_Portal_Servico60_CPFL.pdf"), free=True)
            assert "Anexo G aplicável, ausente do pacote grátis" in pendencias

        # 4. Admin concede grant_dxf_access -> E/F/G.1 liberados e registrados + ZIP com .dxf/.docx/.xlsx.
        grant = admin_c.post(
            f"/api/admin/entitlements/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_dxf_access", "reason": "Liberação editáveis CPFL"},
        )
        assert grant.status_code == 200, grant.text
        grant_id = grant.json()["event_id"]

        unlocked = c.get(f"/api/v1/projects/{pid}/homologation").json()
        assert "anexo_e" in unlocked["entregaveis"]
        assert any(item["filename"].endswith(".docx") for item in unlocked["package_files"])
        assert not any("não compõe dossiê completo" in note for note in unlocked["alertas_normativos"])

        for key in ("cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1"):
            ok = c.post(f"/api/v1/projects/{pid}/homologation/document/{key}", json={})
            assert ok.status_code == 200 and ok.content.startswith(b"PK"), (key, ok.status_code, ok.text)
            with Session(env) as db:
                evs = db.scalars(
                    select(ExtractionLedgerEvent).where(
                        ExtractionLedgerEvent.project_id == pid,
                        ExtractionLedgerEvent.extraction_type == "homologation_document",
                        ExtractionLedgerEvent.artifact_key == key,
                    )
                ).all()
                assert len(evs) == 1
                assert evs[0].entitlement_source == "dxf_grant"

        zip_paid = c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo",
            headers={"X-Declaracao": "revisao-tecnica-v1"},
            json={},
        )
        assert zip_paid.status_code == 200, zip_paid.text
        with zipfile.ZipFile(io.BytesIO(zip_paid.content)) as zf:
            _assert_cpfl_pdf_notice(zf.read("08_Espelho_Portal_Servico60_CPFL.pdf"), free=False)
            paid_names = set(zf.namelist())
            assert {
                "03_Diagrama_Unifilar.dxf",
                "Formul_rio__Anexo_E_-_GED_15303.docx",
                "Formul_rio_Anexo_F_-_GED_15303.xlsx",
                "Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx",
            } <= paid_names, paid_names

        _assert_cpfl_responses(c, f"/api/v1/projects/{pid}", free=False)

        # 5. Revogar grant volta a bloquear cpfl_anexo_f.
        rev = admin_c.post(
            f"/api/admin/entitlements/grants/{grant_id}/revoke",
            headers=_csrf(),
            json={"reason": "Revogar editáveis CPFL"},
        )
        assert rev.status_code == 200, rev.text
        reblk = c.post(f"/api/v1/projects/{pid}/homologation/document/cpfl_anexo_f", json={})
        assert reblk.status_code == 403 and reblk.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"



@pytest.mark.parametrize("utility", ["CPFL Paulista", "Energisa Sul-Sudeste"])
def test_second_account_cannot_repeat_free_zip_and_paid_right_is_project_scoped(env, utility):
    """Mesmo CNPJ em outra conta, sem concessão. Pagamento só vale para o projeto indicado."""
    cnpj = _make_valid_cnpj(231)
    headers = {"X-Declaracao": "revisao-tecnica-v1"}
    confirm = {**headers, "X-Confirm-Free-Project": "1"}
    with TestClient(app) as first, TestClient(app) as second:
        owner = _register(first, empresa="Matriz", email="matriz@teste.example", cnpj=cnpj)
        _set_profile(env, owner["integrador_id"], cnpj=cnpj)
        free = _create_project(first, uc_number="23101")
        free_url = f"/api/v1/projects/{free['id']}"
        pdf = first.post(f"{free_url}/cad/unifilar/pdf", headers=confirm, json={})
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")

        user = _register(second, empresa="Filial", email="filial@teste.example", cnpj=cnpj)
        assert owner["integrador_id"] != user["integrador_id"]
        _set_profile(env, user["integrador_id"], cnpj=cnpj)
        project = _create_project(second, uc_number="23102", utility_company=utility)
        url = f"/api/v1/projects/{project['id']}"
        if utility == "Energisa Sul-Sudeste":
            saved = second.put(
                f"{url}/homologation/config",
                headers={"X-Project-Version": str(project["versao"])},
                json={
                    "uc_number": "23102", "grid_voltage": "127/220", "inverter_phases": "L1-L2",
                    "entrance_breaker_a": 50, "generation_installed": False,
                    "entrance_environment": "urbano_sem_pda",
                },
            )
            assert saved.status_code == 200
        archive = f"{url}/homologation/dossier/zip?export_mode=estudo"
        blocked = second.post(archive, headers=confirm, json={})
        assert blocked.status_code == 403
        assert blocked.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # A API de concessões não registra compra. Semeia apenas o evento de pagamento.
        with Session(env) as db:
            assert not db.scalar(select(ExtractionLedgerEvent.id).where(
                ExtractionLedgerEvent.project_id == project["id"]
            ))
            db.add(EntitlementLedgerEvent(
                event_type="paid_project_right", cnpj_hash=hash_entitlement_cnpj(cnpj),
                integrador_id=user["integrador_id"], project_id=project["id"],
                reason="Direito pago sintético do projeto de teste",
            ))
            db.commit()

        sibling = _create_project(second, uc_number="23103")
        sibling_status = second.get(f"/api/v1/projects/{sibling['id']}/entitlement").json()
        assert not sibling_status["has_paid_project_right"] and not sibling_status["can_extract_dxf"]
        status = second.get(f"{url}/entitlement").json()
        assert status["has_paid_project_right"] and not status["has_active_dxf_grant"]
        svg = second.post(f"{url}/cad/unifilar/svg", json={})
        assert svg.status_code == 200 and b"<svg" in svg.content.lower()
        paid = second.post(archive, headers=headers, json={})
        assert paid.status_code == 200
        with zipfile.ZipFile(io.BytesIO(paid.content)) as zf:
            assert b"SECTION" in zf.read("03_Diagrama_Unifilar.dxf")
            if utility == "CPFL Paulista":
                _assert_cpfl_pdf_notice(zf.read("08_Espelho_Portal_Servico60_CPFL.pdf"), free=False)
                assert zf.read("Formul_rio__Anexo_E_-_GED_15303.docx").startswith(b"PK")
                assert zf.read("Formul_rio_Anexo_F_-_GED_15303.xlsx").startswith(b"PK")
            else:
                assert zf.read("02_Memorial_Generico.xlsx").startswith(b"PK")

        for suffix in ("dxf", "svg"):
            denied = first.post(f"{free_url}/cad/unifilar/{suffix}", json={})
            assert denied.status_code == 403 and denied.json()["detail"]["code"] == "DXF_REQUIRES_GRANT"
        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent.project_id).where(
                EntitlementLedgerEvent.event_type == "consume_free_project"
            )).all() == [free["id"]]
            assert db.scalars(select(ExtractionLedgerEvent.entitlement_source).where(
                ExtractionLedgerEvent.project_id == project["id"]
            )).all() == ["paid_project", "paid_project"]
        if utility == "CPFL Paulista":
            _assert_cpfl_responses(second, url, free=False)
