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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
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
    monkeypatch.setattr(main_mod, "SessionLocal", test_session_local)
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
    utility_company: str = "CPFL",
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

        inv = c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", json={})
        assert inv.status_code == 422, inv.text
        assert inv.json()["detail"]["code"] == "CNPJ_INVALID"

        # Atualiza para CNPJ válido antes do consumo (ainda editável).
        with Session(env) as db:
            db.get(Integrador, u["integrador_id"]).cnpj = cnpj_a
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u["integrador_id"])).cnpj = cnpj_a
            db.commit()

        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", json={}).status_code == 409
        ok = c.post(
            f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert ok.status_code == 200, ok.text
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
            f"/api/v1/projects/{p2['id']}/cad/unifilar/dxf",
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
    with TestClient(app) as c:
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
        assert all(v == "preview_only" for v in hom_get.json()["entregaveis"].values())

        # Nenhuma prévia consumiu o projeto grátis.
        assert c.get(f"/api/v1/projects/{p['id']}/entitlement").json()["free_slots_used"] == 0

        # Após consumir o direito, prévia volta a entregar SVG vetorial e JSON completo.
        assert c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        prev_after = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev_after.status_code == 200
        assert prev_after.json()["preview_watermark_applied"] is False
        assert "<svg" in prev_after.json()["svg_preview"].lower()
        assert c.get(f"/api/v1/projects/{p['id']}/art").json()["preview_watermark_applied"] is False
        assert c.get(f"/api/v1/projects/{p['id']}/homologation").json()["preview_watermark_applied"] is False


def test_blocker3_commercial_proposal_pdf_free_without_consuming_or_snapshot(env):
    """Bloqueio 3: proposta comercial (pré-venda) é livre, não consome projeto grátis e não cria snapshot."""
    with TestClient(app) as c:
        u = _register(c, empresa="PreVenda Solar", email=f"{uuid4().hex[:8]}@pre.example", cnpj="")
        p = _create_project(c, uc_number="", client_document="", client_name="Lead Sem UC")

        r_post = c.post(f"/api/v1/projects/{p['id']}/proposal/pdf", json={})
        assert r_post.status_code == 200 and r_post.content.startswith(b"%PDF-"), r_post.text
        r_get = c.get(f"/api/v1/projects/{p['id']}/proposal/pdf")
        assert r_get.status_code == 200 and r_get.content.startswith(b"%PDF-"), r_get.text

        with Session(env) as db:
            assert db.scalars(select(EntitlementLedgerEvent).where(EntitlementLedgerEvent.integrador_id == u["integrador_id"])).all() == []
            assert db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"])).all() == []
            assert db.scalars(select(ExtractionLedgerEvent).where(ExtractionLedgerEvent.project_id == p["id"])).all() == []


def test_blocker4_empty_identity_blocked_and_admin_snapshot_correction(env):
    """Bloqueio 4: UC/titular mínimos obrigatórios antes de consumir; janela não grava snapshot vazio; correção append-only."""
    cnpj_adm = _make_valid_cnpj(31)
    cnpj = _make_valid_cnpj(32)
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin Snap", email=f"{uuid4().hex[:8]}@admsnap.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Snap Solar", email=f"{uuid4().hex[:8]}@snap.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)

        p_empty = _create_project(c, uc_number="", client_name="Titular Sem UC", client_document="111.222.333-44")
        blocked_empty = c.post(
            f"/api/v1/projects/{p_empty['id']}/cad/unifilar/dxf",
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
            f"/api/v1/projects/{p['id']}/cad/unifilar/dxf",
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
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={}).status_code == 403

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
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={}).status_code == 200


def test_blocker5_cumulative_drift_counts_address_coords_and_utility_at_two_fields(env):
    """Bloqueio 5: deriva 5D (UC, titular, endereço, coordenada, concessionária); vazio->preenchido não conta."""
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
    # Preenchimento opcional vazio -> preenchido não é deriva.
    drift_fill, blocked_fill = evaluate_identity_drift(
        snap,
        ProjectIdentityDigest("u1", "doc_new", "n1", "cpfl", "a1", "coord_new"),
    )
    assert drift_fill == [] and blocked_fill is False

    # 1 campo (endereço) passa.
    drift_one, blocked_one = evaluate_identity_drift(
        snap,
        ProjectIdentityDigest("u1", "doc_new", "n1", "cpfl", "a2", "coord_new"),
    )
    assert drift_one == ["address"] and blocked_one is False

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
        p = _create_project(c, uc_number="5101", address="Rua Um, 10", utility_company="CPFL")
        assert c.post(
            f"/api/v1/projects/{p['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        upd1 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(p["versao"])},
            json={"installation_address": "Rua Dois, 999"},
        )
        assert upd1.status_code == 200
        assert c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={}).status_code == 200
        upd2 = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(upd1.json()["versao"])},
            json={"utility_company": "Enel SP"},
        )
        assert upd2.status_code == 200
        blocked = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", json={})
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
        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c.post(f"/api/v1/projects/{p2['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200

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
        assert admin_c.get("/health").status_code == 200
        assert admin_c.get("/api/v1/projects").status_code == 200

        # CRM, concessões e extração respondem 503 limpo.
        assert admin_c.get("/api/admin/crm").status_code == 503
        assert admin_c.get("/api/admin/entitlements/companies").status_code == 503
        assert admin_c.get(f"/api/v1/projects/{p['id']}/entitlement").status_code == 503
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

        assert c_a.post(f"/api/v1/projects/{pa['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        assert c_b.post(f"/api/v1/projects/{pb['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200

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
    """Ressalva 3: todas as 6 rotas técnicas devolvem estritamente 409 (sem 422 técnico) e storage não vaza artefato."""
    cnpj = _make_valid_cnpj(91)
    with TestClient(app) as c:
        u = _register(c, empresa="Epsilon Solar", email=f"{uuid4().hex[:8]}@eps.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="5001", client_document="555.444.333-22", utility_company="CPFL")

        routes = (
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/dxf", {"json": {}}),
            ("POST", f"/api/v1/projects/{p['id']}/cad/unifilar/svg", {"json": {}}),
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
        for method, path, kwargs in routes:
            r = c.request(method, path, **kwargs)
            assert r.status_code == 409, (path, r.status_code, r.text)
            assert r.json()["detail"]["code"] == "FREE_PROJECT_CONFIRMATION_REQUIRED", path

        # Nenhum artefato gerado gravado no storage privado e rotas de storage não devolvem nada.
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

        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 200
        with Session(env) as db:
            snap = db.scalars(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p1["id"])).one()
            assert snap.cnpj_hash.startswith("v1:") and snap.uc_hash.startswith("v1:")

        # Rotaciona para v2 mantendo v1 no keyring legado.
        monkeypatch.setattr(settings, "entitlement_hmac_key", "unit-test-hmac-secret-v2")
        monkeypatch.setattr(settings, "entitlement_hmac_key_version", "v2")
        monkeypatch.setattr(settings, "entitlement_hmac_legacy_keys", "v1:unit-test-hmac-secret-v1")

        # p2 continua bloqueado, p1 continua livre.
        assert c.post(f"/api/v1/projects/{p2['id']}/cad/unifilar/dxf", headers={"X-Confirm-Free-Project": "1"}, json={}).status_code == 403
        assert c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", json={}).status_code == 200

        # Deriva contra snapshot v1 continua funcionando após rotação para v2.
        upd = c.patch(
            f"/api/v1/projects/{p1['id']}",
            headers={"X-Project-Version": str(p1["versao"])},
            json={"uc_number": "9999", "client_document": "999.888.777-66"},
        )
        assert upd.status_code == 200
        drift = c.post(f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf", json={})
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
            f"/api/v1/projects/{p1['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        ).status_code == 200
        desig_after = c1.post(f"/api/v1/projects/{p2['id']}/entitlement/designate")
        assert desig_after.status_code == 403 and desig_after.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # 2º projeto e 2ª conta com mesmo CNPJ -> 403 FREE_QUOTA_EXHAUSTED.
        blk_p2 = c1.post(
            f"/api/v1/projects/{p2['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blk_p2.status_code == 403 and blk_p2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"
        blk_c2 = c2.post(
            f"/api/v1/projects/{p_other['id']}/cad/unifilar/dxf",
            headers={"X-Confirm-Free-Project": "1"},
            json={},
        )
        assert blk_c2.status_code == 403 and blk_c2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Duplicar p1 não herda direito de extração.
        dup_res = c1.post(f"/api/v1/projects/{p1['id']}/duplicate")
        assert dup_res.status_code == 201, dup_res.text
        dup = dup_res.json()
        assert c1.post(
            f"/api/v1/projects/{dup['id']}/cad/unifilar/dxf",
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
            f"/api/v1/projects/{p_new['id']}/cad/unifilar/dxf",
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
        div = c2.post(f"/api/v1/projects/{p_other['id']}/cad/unifilar/dxf", json={})
        assert div.status_code == 422 and div.json()["detail"]["code"] == "CNPJ_DIVERGENT"

        with Session(env) as db:
            db.get(Integrador, u2["integrador_id"]).cnpj = ""
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u2["integrador_id"])).cnpj = ""
            db.commit()
        miss = c2.post(f"/api/v1/projects/{p_other['id']}/cad/unifilar/dxf", json={})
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

        # Janela passada -> 422; janela futura libera múltiplos projetos sem consumir slot e sem snapshot vazio.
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
        assert tenant_c.post(f"/api/v1/projects/{p_empty['id']}/cad/unifilar/dxf", json={}).status_code == 200
        assert tenant_c.post(f"/api/v1/projects/{p_full['id']}/cad/unifilar/dxf", json={}).status_code == 200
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
        assert tenant_c.post(f"/api/v1/projects/{p_full['id']}/cad/unifilar/dxf", json={}).status_code == 403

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
