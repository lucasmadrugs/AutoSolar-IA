"""Testes completos do Livro de Concessões (migration 012), deriva acumulada, antifraude e acesso Admin.

Executar SEMPRE com banco SQLite em memória isolado:
  env -u DATABASE_URL -u SUPABASE_URL -u SUPABASE_SECRET_KEY -u SUPABASE_SERVICE_ROLE_KEY \\
    DATABASE_URL=sqlite:///:memory: ... pytest backend/tests/test_entitlement_ledger.py
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.audit_log import AuditLog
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
    apply_preview_watermark_svg,
    evaluate_identity_drift,
    hash_entitlement_cnpj,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import ensure_normas_concessionarias_seeded


def _assert_no_store(resp) -> None:
    cc = (resp.headers.get("cache-control") or "").lower()
    assert "private" in cc and "no-store" in cc, resp.headers


def _make_cnpj(seed: int) -> str:
    return f"{seed % 90 + 10:02d}.{(seed * 7) % 900 + 100:03d}.{(seed * 13) % 900 + 100:03d}/0001-{(seed * 3) % 90 + 10:02d}"


@pytest.fixture
def env(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    monkeypatch.setattr(settings, "auth_register_uniform_response", False)
    from sqlalchemy.orm import sessionmaker
    import app.main as main_mod

    test_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    monkeypatch.setattr(database, "SessionLocal", test_session_local)
    monkeypatch.setattr(main_mod, "engine", engine)
    monkeypatch.setattr(main_mod, "SessionLocal", test_session_local)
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


def _set_profile(engine, integrador_id: str, *, cnpj: str | None = None, rt: str = "CREA-SP-100200", phone: str = "11988887777"):
    with Session(engine) as db:
        profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id))
        if cnpj is not None:
            profile.cnpj = cnpj
        profile.engineer_name = "Eng. Teste Sintetico"
        profile.registration_number = rt
        profile.phone = phone
        profile.address = "Rua das Flores, 100"
        db.commit()


def _create_project(
    client: TestClient,
    *,
    client_name: str = "Titular Sintetico Um",
    client_document: str = "111.222.333-44",
    uc_number: str = "100200300",
    address: str = "Rua Exemplo, 10",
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


def test_cnpj_once_confirmation_designation_and_reextraction(env):
    """Critérios 1 e 3: direito por CNPJ, 409 sem confirmação, troca pré-extração e reextração livre."""
    shared_cnpj = _make_cnpj(11)
    with TestClient(app) as c1, TestClient(app) as c2:
        u1 = _register(c1, empresa="Alfa Solar", email=f"{uuid4().hex[:8]}@alfa.example", cnpj=shared_cnpj)
        u2 = _register(c2, empresa="Alfa Filial", email=f"{uuid4().hex[:8]}@alfa2.example", cnpj=shared_cnpj)
        _set_profile(env, u1["integrador_id"], cnpj=shared_cnpj)
        _set_profile(env, u2["integrador_id"], cnpj=shared_cnpj)

        p1 = _create_project(c1, uc_number="1001", client_document="111.111.111-01")
        p2 = _create_project(c1, uc_number="1002", client_document="222.222.222-02")
        p_other_acct = _create_project(c2, uc_number="1003", client_document="333.333.333-03")

        # Designação pode trocar livremente antes da primeira extração.
        d1 = c1.post(f"/api/v1/projects/{p1['id']}/entitlement/designate")
        assert d1.status_code == 200 and d1.json()["designated_project_id"] == p1["id"]
        d2 = c1.post(f"/api/v1/projects/{p2['id']}/entitlement/designate")
        assert d2.status_code == 200 and d2.json()["designated_project_id"] == p2["id"]

        # Sem X-Confirm-Free-Project -> 409 e não consome slot.
        r409 = c1.post(f"/api/v1/projects/{p1['id']}/proposal/pdf")
        assert r409.status_code == 409, r409.text
        assert r409.json()["detail"]["code"] == "FREE_PROJECT_CONFIRMATION_REQUIRED"
        status_after = c1.get(f"/api/v1/projects/{p1['id']}/entitlement").json()
        assert status_after["free_slots_used"] == 0 and status_after["free_slots_remaining"] == 1

        # Confirmado -> consome no p1 e trava neste projeto.
        ok1 = c1.post(f"/api/v1/projects/{p1['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"})
        assert ok1.status_code == 200, ok1.text

        # Reextrair no mesmo projeto p1 (inclusive via GET /proposal/pdf) é livre sem confirmação.
        ok_again = c1.get(f"/api/v1/projects/{p1['id']}/proposal/pdf")
        assert ok_again.status_code == 200, ok_again.text

        # Outro projeto p2 da mesma empresa -> 403 FREE_QUOTA_EXHAUSTED.
        blocked_p2 = c1.post(f"/api/v1/projects/{p2['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"})
        assert blocked_p2.status_code == 403, blocked_p2.text
        assert blocked_p2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Nova conta com mesmo CNPJ -> 403 FREE_QUOTA_EXHAUSTED.
        blocked_c2 = c2.post(
            f"/api/v1/projects/{p_other_acct['id']}/proposal/pdf",
            headers={"X-Confirm-Free-Project": "1"},
        )
        assert blocked_c2.status_code == 403, blocked_c2.text
        assert blocked_c2.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # CNPJ divergente/ausente -> 422.
        with Session(env) as db:
            db.get(Integrador, u2["integrador_id"]).cnpj = _make_cnpj(99)
            db.commit()
        div = c2.post(f"/api/v1/projects/{p_other_acct['id']}/proposal/pdf")
        assert div.status_code == 422 and div.json()["detail"]["code"] == "CNPJ_DIVERGENT"

        with Session(env) as db:
            db.get(Integrador, u2["integrador_id"]).cnpj = ""
            db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == u2["integrador_id"])).cnpj = ""
            db.commit()
        miss = c2.post(f"/api/v1/projects/{p_other_acct['id']}/proposal/pdf")
        assert miss.status_code == 422 and miss.json()["detail"]["code"] == "CNPJ_REQUIRED"


def test_delete_archive_duplicate_never_restores_or_inherits(env):
    """Critério 2: excluir, arquivar ou duplicar não devolve o direito nem herda extração."""
    cnpj = _make_cnpj(22)
    with TestClient(app) as c:
        u = _register(c, empresa="Beta Solar", email=f"{uuid4().hex[:8]}@beta.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p1 = _create_project(c, uc_number="2001", client_document="123.456.789-01")
        assert c.post(f"/api/v1/projects/{p1['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200

        # Duplicar p1 não herda direito de extração.
        dup_res = c.post(f"/api/v1/projects/{p1['id']}/duplicate")
        assert dup_res.status_code == 201, dup_res.text
        dup = dup_res.json()
        assert c.post(f"/api/v1/projects/{dup['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 403

        # Arquivar e excluir p1 não devolve o direito ao CNPJ.
        c.patch(
            f"/api/v1/projects/{p1['id']}",
            headers={"X-Project-Version": str(p1["versao"])},
            json={"status": "arquivado"},
        )
        del_res = c.delete(f"/api/v1/projects/{p1['id']}")
        assert del_res.status_code in (200, 204), del_res.text

        p_new = _create_project(c, uc_number="2002", client_document="987.654.321-09")
        blocked = c.post(f"/api/v1/projects/{p_new['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"})
        assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Livro continua preservando o evento de consumo mesmo após delete do projeto.
        with Session(env) as db:
            consumed = db.scalars(
                select(EntitlementLedgerEvent).where(
                    EntitlementLedgerEvent.cnpj_hash == hash_entitlement_cnpj(cnpj),
                    EntitlementLedgerEvent.event_type == "consume_free_project",
                )
            ).all()
            assert len(consumed) == 1


def test_preview_watermark_free_and_cleared_after_consume(env):
    """Critério 4: prévia SVG é livre com marca d'água e fica limpa após consumir o projeto grátis."""
    cnpj = _make_cnpj(33)
    with TestClient(app) as c:
        u = _register(c, empresa="Gamma Solar", email=f"{uuid4().hex[:8]}@gamma.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="3001", client_document="111.222.333-44")

        prev = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev.status_code == 200, prev.text
        body = prev.json()
        assert body["preview_watermark_applied"] is True
        assert 'data-preview-watermark="true"' in body["svg_preview"]
        assert "PRÉVIA" in body["svg_preview"]

        editor_prev = c.get(f"/api/projetos/{p['id']}/diagrama/editor")
        assert editor_prev.status_code == 200, editor_prev.text
        assert editor_prev.json()["preview_watermark_applied"] is True
        assert 'data-preview-watermark="true"' in editor_prev.json()["preview"]["data"]

        # Prévia não consome o direito.
        assert c.get(f"/api/v1/projects/{p['id']}/entitlement").json()["free_slots_used"] == 0

        # Após extração confirmada, prévia perde marca d'água.
        assert c.post(f"/api/v1/projects/{p['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200
        prev_after = c.post(f"/api/v1/projects/{p['id']}/cad/unifilar/preview", json={})
        assert prev_after.status_code == 200
        assert prev_after.json()["preview_watermark_applied"] is False
        assert 'data-preview-watermark="true"' not in prev_after.json()["svg_preview"]

    # Helper idempotente não duplica overlay.
    sample = '<svg viewBox="0 0 800 600"></svg>'
    once = apply_preview_watermark_svg(sample)
    twice = apply_preview_watermark_svg(once)
    assert once == twice and once.count('data-preview-watermark="true"') == 1


def test_identity_snapshot_cumulative_drift_and_zero_pii_ledger(env):
    """Critérios 5 e 6: foto imutável, deriva acumulada, correção simples livre e ledger sem PII."""
    cnpj = _make_cnpj(44)
    secret_name = "Carlos Alberto Titular Secreto"
    secret_cpf = "444.555.666-77"
    secret_uc = "400500600"
    secret_addr = "Avenida Paulista, 1578"
    with TestClient(app) as c:
        u = _register(c, empresa="Delta Solar", email=f"{uuid4().hex[:8]}@delta.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(
            c,
            client_name=secret_name,
            client_document=secret_cpf,
            uc_number=secret_uc,
            address=secret_addr,
        )
        # 1ª extração captura foto imutável e registra livro de extrações sem PII.
        assert c.post(f"/api/v1/projects/{p['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200

        with Session(env) as db:
            snap = db.scalar(select(ProjectIdentitySnapshot).where(ProjectIdentitySnapshot.project_id == p["id"]))
            ext = db.scalars(select(ExtractionLedgerEvent).where(ExtractionLedgerEvent.project_id == p["id"])).one()
            assert snap is not None and len(ext.file_sha256) == 64 and ext.file_size_bytes > 0
            raw_joined = f"{snap.uc_hash}|{snap.holder_doc_hash}|{snap.holder_name_hash}|{snap.address_hash}|{ext.uc_hash}|{ext.holder_doc_hash}"
            for pii in (secret_name, secret_cpf, "44455566677", secret_uc, secret_addr):
                assert pii not in raw_joined

        # Alteração só de equipamento/potência passa sem drift.
        upd = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(p["versao"])},
            json={"module_power_wp": 610},
        )
        assert upd.status_code == 200, upd.text
        v = upd.json()["versao"]
        assert c.get(f"/api/v1/projects/{p['id']}/proposal/pdf").status_code == 200

        # Correção de UM campo de identidade (UC) passa e registra drift_fields=["uc"].
        upd_uc = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(v)},
            json={"uc_number": "999888777"},
        )
        assert upd_uc.status_code == 200, upd_uc.text
        v = upd_uc.json()["versao"]
        assert c.get(f"/api/v1/projects/{p['id']}/proposal/pdf").status_code == 200
        with Session(env) as db:
            last_ext = db.scalars(
                select(ExtractionLedgerEvent)
                .where(ExtractionLedgerEvent.project_id == p["id"])
                .order_by(ExtractionLedgerEvent.created_at.desc(), ExtractionLedgerEvent.id.desc())
            ).first()
            assert "uc" in last_ext.drift_fields

        # Passo 2 da deriva acumulada: muda titular mantendo a UC já alterada -> BLOQUEIA 403!
        upd_holder = c.patch(
            f"/api/v1/projects/{p['id']}",
            headers={"X-Project-Version": str(v)},
            json={"client_document": "999.888.777-66", "client_name": "Outro Cliente Total"},
        )
        assert upd_holder.status_code == 200, upd_holder.text  # Rascunho continua editável!
        blocked = c.get(f"/api/v1/projects/{p['id']}/proposal/pdf")
        assert blocked.status_code == 403, blocked.text
        assert blocked.json()["detail"]["code"] == "IDENTITY_DRIFT_BLOCKED"

    # Caso unitário: preencher CPF antes vazio mantendo mesmo nome não bloqueia.
    snap_no_doc = ProjectIdentitySnapshot(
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
    from app.services.entitlement_service import ProjectIdentityDigest

    _, blocked_fill = evaluate_identity_drift(
        snap_no_doc,
        ProjectIdentityDigest("u2", "doc_new", "n1", "cpfl", "a1", ""),
    )
    assert blocked_fill is False


def test_all_seven_extraction_routes_require_entitlement(env):
    """Confirma que nenhuma das 7 rotas de extração fica fora da trava."""
    cnpj = _make_cnpj(55)
    with TestClient(app) as c:
        u = _register(c, empresa="Epsilon Solar", email=f"{uuid4().hex[:8]}@eps.example", cnpj=cnpj)
        _set_profile(env, u["integrador_id"], cnpj=cnpj)
        p = _create_project(c, uc_number="5001", client_document="555.444.333-22")

        # Sem confirmação: 409 nas rotas que passam da validação técnica primeiro (ou 422 técnico antes da trava).
        for method, path, kwargs in (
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
            ("POST", f"/api/v1/projects/{p['id']}/proposal/pdf", {"json": {}}),
            ("GET", f"/api/v1/projects/{p['id']}/proposal/pdf", {}),
        ):
            r = c.request(method, path, **kwargs)
            assert r.status_code in (409, 422), (path, r.status_code, r.text)
            if r.status_code == 409:
                assert r.json()["detail"]["code"] == "FREE_PROJECT_CONFIRMATION_REQUIRED", path


def test_fraud_signals_alert_crm_without_auto_block(env):
    """Critério 7: RT/telefone repetidos entre CNPJs distintos geram alerta no CRM sem bloquear."""
    cnpj_a, cnpj_b = _make_cnpj(61), _make_cnpj(62)
    with TestClient(app) as admin_c, TestClient(app) as c_a, TestClient(app) as c_b:
        adm = _register(admin_c, empresa="Admin Interno", email=f"{uuid4().hex[:8]}@admin.example", cnpj=_make_cnpj(60))
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")

        ua = _register(c_a, empresa="Empresa A", email=f"{uuid4().hex[:8]}@a.example", cnpj=cnpj_a)
        ub = _register(c_b, empresa="Empresa B", email=f"{uuid4().hex[:8]}@b.example", cnpj=cnpj_b)
        _set_profile(env, ua["integrador_id"], cnpj=cnpj_a, rt="CREA-SP-999111", phone="11977776666")
        _set_profile(env, ub["integrador_id"], cnpj=cnpj_b, rt="CREA-SP-999111", phone="11977776666")

        pa = _create_project(c_a, uc_number="6101", client_document="111.111.111-11")
        pb = _create_project(c_b, uc_number="6201", client_document="222.222.222-22")

        # Ambas extraem normalmente — sinal NUNCA bloqueia sozinho.
        assert c_a.post(f"/api/v1/projects/{pa['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200
        assert c_b.post(f"/api/v1/projects/{pb['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200

        # Vincular Empresa A a um card do CRM e checar alertas.
        card = admin_c.post(
            "/api/admin/crm",
            json={
                "name": "Card Empresa A",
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
        usage = linked.json()["company"]
        assert usage["fraud_alerts_count"] >= 2
        signal_types = {a["signal_type"] for a in usage["fraud_alerts"]}
        assert {"rt_registration", "responsible_phone"} <= signal_types

        listing = admin_c.get("/api/admin/crm")
        assert listing.status_code == 200
        assert listing.json()["items"][0]["fraud_alerts_count"] >= 2
        assert "CREA-SP-999111" not in listing.text and "11977776666" not in listing.text


def test_admin_grants_suspensions_auth_csrf_append_only_and_autosave(env):
    """Critérios 8, 9, 10 e 11: concessões, suspensão reversível, 401/403, CSRF, no-store, append-only e autosave."""
    cnpj_adm, cnpj_t = _make_cnpj(70), _make_cnpj(71)
    with TestClient(app) as anon, TestClient(app) as admin_c, TestClient(app) as tenant_c:
        adm = _register(admin_c, empresa="Admin Co", email=f"{uuid4().hex[:8]}@adm.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        tu = _register(tenant_c, empresa="Tenant Co", email=f"{uuid4().hex[:8]}@ten.example", cnpj=cnpj_t)
        _set_profile(env, tu["integrador_id"], cnpj=cnpj_t)

        # Matriz de permissão e no-store em sucesso e erro.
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

        # CSRF: sem X-Requested-With -> 403; Origin não autorizado -> 403.
        no_csrf = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            json={"event_type": "grant_beta_invite", "reason": "Sem CSRF"},
        )
        assert no_csrf.status_code == 403
        _assert_no_store(no_csrf)
        bad_origin = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(origin="https://evil.example"),
            json={"event_type": "grant_beta_invite", "reason": "Origem invalida"},
        )
        assert bad_origin.status_code == 403

        # Grant beta + projeto grátis extra + janela liberada.
        g_extra = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_extra_free_project", "reason": "Cortesia beta fechada"},
        )
        assert g_extra.status_code == 200, g_extra.text
        _assert_no_store(g_extra)
        assert g_extra.json()["detail"]["free_slots_total"] == 2

        # Revogar concessão é append-only e volta para 1 slot.
        grant_id = g_extra.json()["event_id"]
        rev = admin_c.post(
            f"{base}/grants/{grant_id}/revoke",
            headers=_csrf(),
            json={"reason": "Ajuste de concessão"},
        )
        assert rev.status_code == 200 and rev.json()["detail"]["free_slots_total"] == 1

        # Tenant não enxerga auditoria interna entitlement_ledger.
        t_logs = tenant_c.get("/api/audit-logs")
        assert t_logs.status_code == 200 and "entitlement_ledger" not in t_logs.text

        # Não permite suspender a si mesmo nem platform_admin.
        self_susp = admin_c.post(
            f"{base}/users/{adm['usuario_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": "Auto bloqueio"},
        )
        assert self_susp.status_code == 422

        # Criar projeto e testar autosave (428/409 intactos).
        proj = _create_project(tenant_c, uc_number="7101", client_document="777.888.999-00")
        assert tenant_c.patch(f"/api/v1/projects/{proj['id']}", json={"module_power_wp": 600}).status_code == 428
        stale = tenant_c.patch(
            f"/api/v1/projects/{proj['id']}",
            headers={"X-Project-Version": "99"},
            json={"module_power_wp": 600},
        )
        assert stale.status_code == 409

        # Suspensão scope=extraction bloqueia extração mas mantém login e rascunhos.
        s_ext = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/suspend",
            headers=_csrf(),
            json={"scope": "extraction", "reason": "Revisão documental pendente"},
        )
        assert s_ext.status_code == 200
        assert tenant_c.get(f"/api/v1/projects/{proj['id']}").status_code == 200
        ext_blocked = tenant_c.post(
            f"/api/v1/projects/{proj['id']}/proposal/pdf",
            headers={"X-Confirm-Free-Project": "1"},
        )
        assert ext_blocked.status_code == 403 and ext_blocked.json()["detail"]["code"] == "ACCOUNT_SUSPENDED"

        # Suspensão scope=login revoga sessão e bloqueia refresh/API.
        s_log = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": "Conta em pausa"},
        )
        assert s_log.status_code == 200
        assert tenant_c.get(f"/api/v1/projects/{proj['id']}").status_code in (401, 403)
        assert tenant_c.post("/api/v1/auth/refresh").status_code in (401, 403)

        # Reativação restaura acesso preservando projeto e timeline completa.
        react = admin_c.post(
            f"{base}/companies/{tu['integrador_id']}/reactivate",
            headers=_csrf(),
            json={"reason": "Situação regularizada"},
        )
        assert react.status_code == 200
        detail = react.json()["detail"]
        assert detail["suspension_scope"] is None
        assert detail["projects_count"] == 1
        assert [ev["event_type"] for ev in detail["timeline"] if ev["kind"] == "ledger"] == [
            "grant_extra_free_project",
            "revoke_grant",
            "suspend_company",
            "suspend_company",
            "reactivate_company",
        ]
        # Zero campos de preço/cobrança inventados.
        assert "price" not in str(detail).lower() and "valor_cobrado" not in str(detail).lower()

        # Append-only no SQLite (trigger) e no ORM.
        with Session(env) as db:
            ev_id = detail["grants"][0]["id"]
            ev = db.get(EntitlementLedgerEvent, ev_id)
            ev.reason = "Tentativa de adulterar"
            with pytest.raises(ValueError, match="append-only"):
                db.flush()
            db.rollback()
        with env.begin() as conn:
            with pytest.raises(IntegrityError, match="append-only"):
                conn.execute(
                    text("UPDATE entitlement_ledger_events SET reason='x' WHERE id=:id"),
                    {"id": grant_id},
                )
        with env.begin() as conn:
            with pytest.raises(IntegrityError, match="append-only"):
                conn.execute(
                    text("DELETE FROM entitlement_ledger_events WHERE id=:id"),
                    {"id": grant_id},
                )


def test_access_window_beta_invite_user_suspension_and_post_extract_designate(env):
    """Cobre grant_beta_invite, grant_access_window (expirada/futura), suspend_user sem vazar senha e troca pós-extração."""
    cnpj_adm, cnpj_u = _make_cnpj(81), _make_cnpj(82)
    user_email = f"{uuid4().hex[:8]}@janela.example"
    user_pwd = "SolarTeste123!"
    with TestClient(app) as admin_c, TestClient(app) as c:
        adm = _register(admin_c, empresa="Admin Janela", email=f"{uuid4().hex[:8]}@admwin.example", cnpj=cnpj_adm)
        _set_roles(env, adm["usuario_id"], platform_role="platform_admin")
        u = _register(c, empresa="Janela Solar", email=user_email, cnpj=cnpj_u, password=user_pwd)
        _set_profile(env, u["integrador_id"], cnpj=cnpj_u)

        base = "/api/admin/entitlements"
        # Beta invite registrado.
        beta = admin_c.post(
            f"{base}/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_beta_invite", "reason": "Integradora beta convidada"},
        )
        assert beta.status_code == 200 and beta.json()["detail"]["has_beta_invite"] is True

        # Janela no passado rejeitada com 422.
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        bad_win = admin_c.post(
            f"{base}/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_access_window", "expires_at": past, "reason": "Data passada"},
        )
        assert bad_win.status_code == 422

        # Janela futura libera múltiplos projetos sem consumir o slot grátis.
        future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        win = admin_c.post(
            f"{base}/companies/{u['integrador_id']}/grants",
            headers=_csrf(),
            json={"event_type": "grant_access_window", "expires_at": future, "reason": "Acesso beta 7 dias"},
        )
        assert win.status_code == 200 and win.json()["detail"]["has_active_access_window"] is True
        win_id = win.json()["event_id"]

        p1 = _create_project(c, uc_number="8101", client_document="111.000.111-01")
        p2 = _create_project(c, uc_number="8102", client_document="222.000.222-02")
        assert c.post(f"/api/v1/projects/{p1['id']}/proposal/pdf").status_code == 200
        assert c.post(f"/api/v1/projects/{p2['id']}/proposal/pdf").status_code == 200
        assert c.get(f"/api/v1/projects/{p1['id']}/entitlement").json()["free_slots_used"] == 0

        # Revogar a janela volta a exigir o projeto grátis (e p3 após consumo de p1 bloqueia troca de designação).
        assert admin_c.post(
            f"{base}/grants/{win_id}/revoke",
            headers=_csrf(),
            json={"reason": "Encerrar janela"},
        ).status_code == 200
        assert c.post(f"/api/v1/projects/{p1['id']}/proposal/pdf", headers={"X-Confirm-Free-Project": "1"}).status_code == 200
        desig_after = c.post(f"/api/v1/projects/{p2['id']}/entitlement/designate")
        assert desig_after.status_code == 403 and desig_after.json()["detail"]["code"] == "FREE_QUOTA_EXHAUSTED"

        # Suspender usuário (scope=login): senha errada CONTINUA 401; senha correta devolve 403 claro; reativar restaura login.
        su = admin_c.post(
            f"{base}/users/{u['usuario_id']}/suspend",
            headers=_csrf(),
            json={"scope": "login", "reason": "Pausa individual"},
        )
        assert su.status_code == 200
        wrong_pwd = c.post("/api/v1/auth/login", json={"email": user_email, "password": "SenhaErrada999!"})
        assert wrong_pwd.status_code == 401
        right_pwd = c.post("/api/v1/auth/login", json={"email": user_email, "password": user_pwd})
        assert right_pwd.status_code == 403 and "Pausa individual" in right_pwd.text

        ru = admin_c.post(
            f"{base}/users/{u['usuario_id']}/reactivate",
            headers=_csrf(),
            json={"reason": "Usuário liberado"},
        )
        assert ru.status_code == 200
        login_ok = c.post("/api/v1/auth/login", json={"email": user_email, "password": user_pwd})
        assert login_ok.status_code == 200

