"""Testes de autosave, recuperação de rascunho, idempotência e concorrência otimista (item 145)."""
from __future__ import annotations

import io
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.project_mutation import ProjectMutationReceipt
from tests._project_version import version_headers

PRIVACY = {"X-Declaracao": "privacidade-v1"}
CREATE = {"X-Declaracao": "dados-cliente-v1"}
EXPORT = {"X-Declaracao": "revisao-tecnica-v1"}


def _make_env(tmp_path: Path):
    db_path = tmp_path / f"autosave_{uuid.uuid4().hex[:8]}.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    prev_priv = settings.private_storage_dir
    prev_up = settings.upload_dir
    settings.private_storage_dir = str(tmp_path / "private")
    settings.upload_dir = str(tmp_path / "uploads")

    def override_db():
        with SessionLocal() as db:
            yield db

    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_db

    def cleanup():
        if prev_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_override
        settings.private_storage_dir = prev_priv
        settings.upload_dir = prev_up
        engine.dispose()

    return SessionLocal, cleanup


def _register_and_login(tmp_path: Path, email: str, nome_usuario: str, nome_empresa: str) -> TestClient:
    client = TestClient(app, base_url="https://testserver", client=(f"10.0.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}", 50000))
    reg = client.post(
        "/api/v1/auth/register",
        headers=PRIVACY,
        json={"email": email, "password": "TesteSolar123!", "nome_empresa": nome_empresa, "nome_usuario": nome_usuario},
    )
    assert reg.status_code == 201, reg.text
    return client


def _login_existing(email: str) -> TestClient:
    client = TestClient(app, base_url="https://testserver", client=(f"10.1.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}", 50001))
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "TesteSolar123!"})
    assert res.status_code == 200, res.text
    return client


def _create_project(client: TestClient, *, name: str = "Maria Solar Teste") -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE,
        json={
            "client_name": name,
            "client_document": "12345678909",
            "installation_address": "Rua das Palmeiras, 120, Presidente Prudente - SP",
            "utility_company": "Energisa Sul-Sudeste",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.92,
            "consumption_history": [{"month": "JAN/26", "kwh": 520}],
            "uc_number": "100200300",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["versao"] == 1
    assert res.headers.get("X-Project-Version") == "1"
    return res.json()


def _tiny_png() -> io.BytesIO:
    # PNG 1x1 válido mínimo
    return io.BytesIO(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def test_missing_version_returns_428_on_all_project_write_routes(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        c = _register_and_login(tmp_path, f"v428-{uuid.uuid4().hex[:6]}@example.org", "Lucas RT", "Solar Teste")
        p = _create_project(c)
        pid = p["id"]
        editor_get = c.get(f"/api/projetos/{pid}/diagrama/editor")
        assert editor_get.status_code == 200
        variante = editor_get.json()["variante"]

        checks = [
            ("patch", f"/api/v1/projects/{pid}", {"notes": "sem versao"}),
            ("put", f"/api/v1/projects/{pid}/homologation/config", {"uc_number": "999111"}),
            ("put", f"/api/v1/projects/{pid}/art/config", {"protocol_number": "ART-1"}),
            ("put", f"/api/v1/projects/{pid}/proposal/config", {"margin_percent": 32}),
            ("put", f"/api/v1/projects/{pid}/guided-flow/state", {"applicant_is_holder": False}),
            (
                "post",
                f"/api/v1/projects/{pid}/guided-flow/ess-confirmations",
                {"item": "medidor", "choice": "sim", "fingerprint": "a" * 64},
            ),
            ("put", f"/api/projetos/{pid}/diagrama/editor", {"revisao": 0, "variante": variante, "overrides_ativos": {}}),
            ("put", f"/api/v1/projects/{pid}/delivery-checklist", {"protocol_number": "PROT-123"}),
            ("put", f"/api/projetos/{pid}/crm", {"aceite": True}),
            (
                "post",
                f"/api/v1/projects/{pid}/invoice/apply-merge",
                {"extracted": {}, "field_provenance": {}, "decisions": []},
            ),
        ]
        for method, url, body in checks:
            res = getattr(c, method)(url, json=body)
            assert res.status_code == 428, f"{method.upper()} {url} deveria exigir versão base (428), veio {res.status_code}: {res.text}"
            assert res.json()["detail"]["code"] == "VERSION_REQUIRED"

        # Upload routes também exigem X-Project-Version antes de I/O remoto
        photo_res = c.post(
            f"/api/v1/projects/{pid}/homologation/photo/entrance_photo",
            files={"file": ("padrao.png", _tiny_png(), "image/png")},
        )
        assert photo_res.status_code == 428, photo_res.text

        doc_res = c.post(
            f"/api/v1/projects/{pid}/guided-flow/upload/procuracao_assinada",
            files={"file": ("proc.png", _tiny_png(), "image/png")},
        )
        assert doc_res.status_code == 428, doc_res.text
    finally:
        cleanup()


def test_draft_autosave_recovery_and_incomplete_blocking(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        c = _register_and_login(tmp_path, f"draft-{uuid.uuid4().hex[:6]}@example.org", "Ana RT", "Sol Forte")
        p = _create_project(c)
        pid = p["id"]

        # Navegação pura persiste etapa/subetapa sem incrementar versao
        nav = c.put(
            f"/api/v1/projects/{pid}/guided-flow/state",
            json={"etapa_atual": "cliente_uc", "subetapa_atual": "sub_fotos"},
        )
        assert nav.status_code == 200, nav.text
        assert nav.json()["project_versao"] == 1
        assert nav.json()["etapa_atual"] == "cliente_uc"
        assert nav.json()["subetapa_atual"] == "sub_fotos"

        # Autosave de rascunho incompleto salva sem erro e preserva etapa/subetapa
        patch = c.patch(
            f"/api/v1/projects/{pid}",
            headers={
                "X-Project-Version": "1",
                "X-Autosave-Draft": "1",
                "X-Draft-Etapa": "cliente_uc",
                "X-Draft-Subetapa": "sub_endereco",
            },
            json={
                "draft_mode": True,
                "client_name": "",
                "installation_address": "",
                "notes": "Rascunho parcial antes de fechar aba",
            },
        )
        assert patch.status_code == 200, patch.text
        assert patch.json()["versao"] == 2

        # Reabrir projeto recupera valores e etapa/subetapa exatas
        reopened = c.get(f"/api/v1/projects/{pid}")
        assert reopened.status_code == 200
        assert reopened.json()["client_name"] == ""
        assert reopened.json()["notes"] == "Rascunho parcial antes de fechar aba"
        assert reopened.json()["draft_etapa"] == "cliente_uc"
        assert reopened.json()["draft_subetapa"] == "sub_endereco"

        flow = c.get(f"/api/v1/projects/{pid}/guided-flow").json()
        assert flow["etapa_atual"] == "cliente_uc"
        assert flow["subetapa_atual"] == "sub_endereco"
        cliente_step = next(e for e in flow["etapas"] if e["id"] == "cliente_uc")
        assert cliente_step["estado"] != "concluida"
        assert flow["revisao_final"]["apto_para_protocolo"] is False
        assert flow["revisao_final"]["bloqueado_exportacao_pronto"] is True
        codigos = {item["codigo"] for item in flow["revisao_final"]["pendencias"]}
        assert "TITULAR_AUSENTE" in codigos
        assert "ENDERECO_AUSENTE" in codigos

        # Exportação oficial "pronto" continua estritamente bloqueada
        exp = c.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=pronto",
            headers=EXPORT,
        )
        assert exp.status_code == 422, exp.text
    finally:
        cleanup()


def test_optimistic_conflict_disjoint_overlap_and_multiversion_gap(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        email = f"conc-{uuid.uuid4().hex[:6]}@example.org"
        sess_a = _register_and_login(tmp_path, email, "Lucas A", "Solar Equipe")
        sess_b = _login_existing(email)
        p = _create_project(sess_a, name="Cliente Inicial")
        pid = p["id"]

        # A edita notes (v1 -> v2)
        res_a1 = sess_a.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "1"},
            json={"notes": "Nota da sessao A"},
        )
        assert res_a1.status_code == 200 and res_a1.json()["versao"] == 2

        # B (ainda na v1) edita campo DISJUNTO (client_name) -> 409 sem vazar PII desnecessária
        res_b_disjoint = sess_b.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "1"},
            json={"client_name": "Cliente Atualizado B"},
        )
        assert res_b_disjoint.status_code == 409
        d1 = res_b_disjoint.json()["detail"]
        assert d1["code"] == "VERSION_CONFLICT"
        assert d1["versao_base"] == 1
        assert d1["versao_atual"] == 2
        assert d1["updated_by_name"] == "Lucas A"
        assert d1["secao_alterada"] == "cliente_uc"
        assert d1["campos_alterados"] == ["notes"]
        assert d1["campos_em_conflito"] == []
        assert d1["pode_reaplicar_automaticamente"] is True
        assert d1["valores_atuais_conflitantes"] == {}

        # B reaplica alteração sobre v2 -> v3 preservando AMBAS as alterações
        res_b_reapply = sess_b.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "2"},
            json={"client_name": "Cliente Atualizado B"},
        )
        assert res_b_reapply.status_code == 200 and res_b_reapply.json()["versao"] == 3
        assert res_b_reapply.json()["client_name"] == "Cliente Atualizado B"
        assert res_b_reapply.json()["notes"] == "Nota da sessao A"

        # Agora conflito NO MESMO CAMPO com lacuna multi-versão (A salva v3->v4 client_name, v4->v5 notes; B está na v3!)
        res_a2 = sess_a.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "3"},
            json={"client_name": "Cliente Final A"},
        )
        assert res_a2.status_code == 200 and res_a2.json()["versao"] == 4
        res_a3 = sess_a.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "4"},
            json={"notes": "Nota final A"},
        )
        assert res_a3.status_code == 200 and res_a3.json()["versao"] == 5

        res_b_overlap = sess_b.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "3"},
            json={"client_name": "Cliente Conflito B"},
        )
        assert res_b_overlap.status_code == 409
        d2 = res_b_overlap.json()["detail"]
        assert d2["versao_atual"] == 5
        assert d2["pode_reaplicar_automaticamente"] is False
        assert d2["campos_em_conflito"] == ["client_name"]
        assert d2["valores_atuais_conflitantes"] == {"client_name": "Cliente Final A"}
        # Nunca vaza campos sensíveis não conflitantes
        assert "client_document" not in d2["valores_atuais_conflitantes"]
        assert "uc_number" not in d2["valores_atuais_conflitantes"]
    finally:
        cleanup()


def test_idempotent_retry_applies_once_and_receipts_have_no_pii(tmp_path: Path):
    SessionLocal, cleanup = _make_env(tmp_path)
    try:
        c = _register_and_login(tmp_path, f"idem-{uuid.uuid4().hex[:6]}@example.org", "Lucas Idem", "Solar Retry")
        p = _create_project(c, name="Joao Segredo CPF")
        pid = p["id"]
        mut_id = f"mut-{uuid.uuid4()}"

        r1 = c.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "1", "X-Mutation-Id": mut_id},
            json={"client_name": "Maria Confidencial Silva", "client_document": "98765432100"},
        )
        assert r1.status_code == 200 and r1.json()["versao"] == 2
        assert r1.headers.get("X-Idempotent-Replay") is None

        # Retry após queda de rede: mesmo mutation_id e mesma versão base 1 -> replay 200, versao permanece 2
        r2 = c.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "1", "X-Mutation-Id": mut_id},
            json={"client_name": "Maria Confidencial Silva", "client_document": "98765432100"},
        )
        assert r2.status_code == 200
        assert r2.headers.get("X-Idempotent-Replay") == "true"
        assert r2.json()["versao"] == 2

        # Reusar mutation_id com payload diferente -> 422
        r3 = c.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "1", "X-Mutation-Id": mut_id},
            json={"client_name": "Outro Nome"},
        )
        assert r3.status_code == 422

        # Nenhum dado pessoal em texto puro em project_mutation_receipts
        with SessionLocal() as db:
            receipts = db.scalars(select(ProjectMutationReceipt).where(ProjectMutationReceipt.project_id == pid)).all()
            assert len(receipts) == 1
            dump = str((receipts[0].changed_fields, receipts[0].section, receipts[0].payload_sha256, receipts[0].mutation_id))
            for forbidden in ("Maria Confidencial", "98765432100", "100200300", "Palmeiras"):
                assert forbidden not in dump
    finally:
        cleanup()


def test_cross_tenant_cannot_read_write_duplicate_or_see_conflict_metadata(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        a = _register_and_login(tmp_path, f"ta-{uuid.uuid4().hex[:6]}@example.org", "Dono A", "Empresa A")
        b = _register_and_login(tmp_path, f"tb-{uuid.uuid4().hex[:6]}@example.org", "Invasor B", "Empresa B")
        p = _create_project(a, name="Cliente Privado A")
        pid = p["id"]

        assert a.patch(f"/api/v1/projects/{pid}", headers=version_headers(a, pid), json={"notes": "Privado A"}).status_code == 200

        for hdrs in ({}, {"X-Project-Version": "1"}, {"X-Project-Version": "2"}):
            res = b.patch(f"/api/v1/projects/{pid}", headers=hdrs, json={"client_name": "Tentativa B"})
            assert res.status_code == 403
            body = res.text
            for leaked in ("versao_atual", "updated_by_name", "valores_atuais_conflitantes", "Cliente Privado A", "Dono A"):
                assert leaked not in body

        dup_b = b.post(f"/api/v1/projects/{pid}/duplicate")
        assert dup_b.status_code == 403
    finally:
        cleanup()


def test_autosave_base_data_invalidates_artifacts_and_duplicate_isolates_storage(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        c = _register_and_login(tmp_path, f"inv-{uuid.uuid4().hex[:6]}@example.org", "Lucas Inv", "Solar Inv")
        p = _create_project(c, name="Cliente Original")
        pid = p["id"]

        # Preenche perfil técnico mínimo para liberar exportação de estudo ZIP Energisa
        prof = c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Inv Ltda",
                "cnpj": "11.222.333/0001-81",
                "phone": "(18) 99999-0000",
                "address": "Av. Brasil, 500 - Presidente Prudente/SP",
                "engineer_name": "Eng. Lucas Teste",
                "professional_title": "Engenheiro Eletricista",
                "council_name": "CREA-SP",
                "registration_number": "5069999999",
            },
        )
        assert prof.status_code == 200, prof.text

        # Preenche os dados mínimos da entrada Energisa para liberar exportação de estudo SVG/ZIP
        setup = c.put(
            f"/api/v1/projects/{pid}/homologation/config",
            headers={"X-Project-Version": "1"},
            json={
                "uc_number": "100200300",
                "grid_voltage": "127/220",
                "inverter_phases": "L1-L2",
                "entrance_breaker_a": 63,
                "generation_installed": False,
            },
        )
        assert setup.status_code == 200 and setup.json()["project_versao"] == 2, setup.text

        # Exporta diagrama SVG (gera fingerprint de diagramas sem incrementar versao!)
        svg = c.post(f"/api/v1/projects/{pid}/cad/unifilar/svg", headers={"X-Confirm-Free-Project": "1"})
        assert svg.status_code == 200, svg.text
        assert svg.headers.get("X-Project-Version") == "2"

        # Gera dossiê estudo (gera fingerprint de dossie sem incrementar versao!)
        z = c.post(f"/api/v1/projects/{pid}/homologation/dossier/zip?export_mode=estudo", headers=EXPORT)
        assert z.status_code == 200, z.text
        assert z.headers.get("X-Project-Version") == "2"

        flow_before = c.get(f"/api/v1/projects/{pid}/guided-flow").json()
        assert flow_before["project_versao"] == 2
        assert flow_before["invalidation"]["desatualizados"] == []

        # Autosave muda dado-base -> invalida artefatos igualmente à edição manual
        up = c.patch(
            f"/api/v1/projects/{pid}",
            headers={"X-Project-Version": "2", "X-Autosave-Draft": "1"},
            json={"draft_mode": True, "uc_number": "777888999"},
        )
        assert up.status_code == 200 and up.json()["versao"] == 3
        flow_after = c.get(f"/api/v1/projects/{pid}/guided-flow").json()
        assert set(flow_after["invalidation"]["desatualizados"]) >= {"diagramas", "dossie"}

        # Duplicação cria cópia independente (versao=1) sem compartilhar arquivos/fingerprints privados
        dup = c.post(f"/api/v1/projects/{pid}/duplicate")
        assert dup.status_code == 201, dup.text
        dp = dup.json()
        assert dp["id"] != pid
        assert dp["code"] != p["code"]
        assert dp["versao"] == 1
        assert dp["homologation_config"].get("entrance_photo_url") is None
        assert dp["homologation_config"].get("breaker_photo_url") is None
        assert c.patch(
            f"/api/v1/projects/{dp['id']}",
            headers={"X-Project-Version": "1"},
            json={"client_name": "Copia do Integrador"},
        ).json()["versao"] == 2
        # Original intacto
        assert c.get(f"/api/v1/projects/{pid}").json()["client_name"] == "Cliente Original"
    finally:
        cleanup()


def test_partial_proposal_config_preserves_unset_fields(tmp_path: Path):
    _, cleanup = _make_env(tmp_path)
    try:
        c = _register_and_login(tmp_path, f"prop-{uuid.uuid4().hex[:6]}@example.org", "Lucas Prop", "Solar Prop")
        p = _create_project(c, name="Cliente Proposta")
        pid = p["id"]

        r1 = c.put(
            f"/api/v1/projects/{pid}/proposal/config",
            headers={"X-Project-Version": "1"},
            json={"financing_monthly_rate_pct": 2.15, "final_price_brl": 25000},
        )
        assert r1.status_code == 200 and r1.json()["project_versao"] == 2, r1.text
        assert r1.json()["financing_options"][0]["monthly_rate_pct"] == 2.15

        r2 = c.put(
            f"/api/v1/projects/{pid}/proposal/config",
            headers={"X-Project-Version": "2", "X-Autosave-Draft": "1"},
            json={"draft_mode": True, "proposal_title": "Proposta Atualizada"},
        )
        assert r2.status_code == 200 and r2.json()["project_versao"] == 3, r2.text
        body = r2.json()
        assert body["proposal_title"] == "Proposta Atualizada"
        assert body["financing_options"][0]["monthly_rate_pct"] == 2.15
        assert body["final_price_brl"] == 25000

        # Conflito 409 ao reenviar com versao vencida
        stale = c.put(
            f"/api/v1/projects/{pid}/proposal/config",
            headers={"X-Project-Version": "2"},
            json={"proposal_title": "Tentativa Atrasada"},
        )
        assert stale.status_code == 409
        assert stale.json()["detail"]["campos_em_conflito"] == ["proposal_title"]
    finally:
        cleanup()


def test_migration_010_up_and_down_sql_structure():
    root = Path(__file__).resolve().parents[1] / "migrations" / "sql"
    up_sql = (root / "010_project_autosave_concurrency.sql").read_text(encoding="utf-8")
    down_sql = (root / "down" / "010_project_autosave_concurrency.sql").read_text(encoding="utf-8")
    for token in (
        "versao integer NOT NULL DEFAULT 1",
        "updated_by varchar(36)",
        "last_saved_section varchar(48)",
        "last_saved_fields jsonb",
        "draft_etapa varchar(48)",
        "draft_subetapa varchar(80)",
        "ck_projects_versao_pos",
        "CREATE TABLE IF NOT EXISTS public.project_mutation_receipts",
        "ENABLE ROW LEVEL SECURITY",
        "FORCE ROW LEVEL SECURITY",
        "uq_project_mutation_receipt",
    ):
        assert token in up_sql, f"Falta {token} em 010 up"
    for token in (
        "DROP TABLE IF EXISTS public.project_mutation_receipts",
        "DROP COLUMN IF EXISTS versao",
        "DROP COLUMN IF EXISTS draft_etapa",
        "DROP COLUMN IF EXISTS draft_subetapa",
    ):
        assert token in down_sql, f"Falta {token} em 010 down"
