"""Testes do painel admin MVP somente leitura (/api/admin/*) e minimização LGPD."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.audit_log import AuditLog
from app.models.integrador import Integrador, UserSession, Usuario
from app.models.project import Project
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.services.admin_service import (
    escape_like,
    mask_cnpj_lgpd,
    open_admin_read_session,
    sanitize_audit_metadata,
)
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import ensure_normas_concessionarias_seeded

PRIVACY_HEADERS = {"X-Declaracao": "privacidade-v1"}
CREATE_PROJECT_HEADERS = {"X-Declaracao": "dados-cliente-v1"}

ADMIN_ENDPOINTS = (
    "/api/admin/overview",
    "/api/admin/companies",
    "/api/admin/users",
    "/api/admin/projects",
    "/api/admin/audit",
)

FORBIDDEN_KEYS = {
    "password",
    "password_hash",
    "reset_digest",
    "token",
    "access_token",
    "refresh_token",
    "client_name",
    "client_document",
    "cpf",
    "cpf_cnpj",
    "cnpj",
    "uc_number",
    "installation_address",
    "consumption_history",
    "proposal_config",
    "art_config",
    "homologation_config",
    "canonical_data",
    "notes",
    "attachments",
    "download_url",
    "signed_url",
    "storage_key",
    "ip",
    "email_hash",
    "current_refresh_jti_hash",
}

SENSITIVE_SYNTHETIC_VALUES = (
    "41.829.310/0001-52",
    "41829310000152",
    "Titular Final Secreto",
    "123.456.789-00",
    "12345678900",
    "UC-9988776655",
    "Rua Secreta 999",
    "Nota confidencial do integrador",
    "secret-token-value",
    "198.51.100.77",
)


def _walk_keys_and_strings(node: object, *, keys: set[str], strings: list[str]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            keys.add(str(k).lower())
            _walk_keys_and_strings(v, keys=keys, strings=strings)
    elif isinstance(node, list):
        for item in node:
            _walk_keys_and_strings(item, keys=keys, strings=strings)
    elif isinstance(node, str):
        strings.append(node)


@pytest.fixture
def env(tmp_path: Path):
    db_file = tmp_path / "admin_panel_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def override_get_db():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
        patch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
        patch.setattr(settings, "equipment_assets_dir", str(tmp_path / "equipamentos"))
        patch.setitem(app.dependency_overrides, database.get_db, override_get_db)
        with Session(engine) as db:
            ensure_default_equipment_library(db)
            ensure_normas_concessionarias_seeded(db)
        yield engine
    engine.dispose()


def _register(
    client: TestClient,
    *,
    empresa: str,
    email: str,
    cnpj: str = "41.829.310/0001-52",
    password: str = "SolarAdmin2026!",
) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        headers=PRIVACY_HEADERS,
        json={
            "nome_empresa": empresa,
            "cnpj": cnpj,
            "nome_usuario": f"Resp {empresa}",
            "email": email,
            "password": password,
            "marketing_email": False,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _set_roles(engine, user_id: str, *, role: str | None = None, platform_role: str | None = None) -> None:
    with Session(engine) as db:
        user = db.get(Usuario, user_id)
        assert user is not None
        if role is not None:
            user.role = role
        user.platform_role = platform_role
        db.commit()


def _create_project(client: TestClient, *, utility: str = "CPFL Paulista") -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_PROJECT_HEADERS,
        json={
            "client_name": "Titular Final Secreto",
            "client_document": "123.456.789-00",
            "uc_number": "UC-9988776655",
            "installation_address": "Rua Secreta 999, Campinas - SP",
            "utility_company": utility,
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.95,
            "notes": "Nota confidencial do integrador",
            "consumption_history": [{"month": "JAN/26", "kwh": 520}],
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_admin_helpers_masking_escaping_and_metadata_allowlist():
    assert mask_cnpj_lgpd("41.829.310/0001-52") == "41.***.***/****-52"
    assert mask_cnpj_lgpd("123.456.789-00") == "123.***.***-00"
    assert mask_cnpj_lgpd("") is None
    assert mask_cnpj_lgpd("[ANONIMIZADO_LGPD]") is None
    assert mask_cnpj_lgpd("12345") == "***"

    assert escape_like(r"a%b_c\d") == r"a\%b\_c\\d"

    sanitized = sanitize_audit_metadata(
        {
            "escopo": "global",
            "total_synced": 12,
            "has_file": True,
            "secret": "nao-pode-sair",
            "cpf_cnpj": "41.829.310/0001-52",
            "nested": {"token": "abc"},
        }
    )
    assert sanitized == {"escopo": "global", "total_synced": 12, "has_file": True}


def test_admin_permission_matrix_and_read_only_methods(env):
    with (
        TestClient(app) as anon,
        TestClient(app) as user_client,
        TestClient(app) as tenant_admin,
        TestClient(app) as tenant_owner,
        TestClient(app) as platform_editor,
        TestClient(app) as platform_support,
        TestClient(app) as platform_billing,
        TestClient(app) as platform_admin,
    ):
        u_common = _register(user_client, empresa="Empresa Comum", email=f"u-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_common["usuario_id"], role="user", platform_role=None)

        _register(tenant_admin, empresa="Empresa Admin", email=f"ta-{uuid4().hex[:6]}@example.org")

        u_owner = _register(tenant_owner, empresa="Empresa Owner", email=f"to-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_owner["usuario_id"], role="owner", platform_role=None)

        u_editor = _register(platform_editor, empresa="Equipe Editor", email=f"pe-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_editor["usuario_id"], role="admin", platform_role="platform_editor")

        u_support = _register(platform_support, empresa="Equipe Support", email=f"ps-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_support["usuario_id"], role="admin", platform_role="platform_support")

        u_billing = _register(platform_billing, empresa="Equipe Billing", email=f"pb-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_billing["usuario_id"], role="admin", platform_role="platform_billing")

        u_admin = _register(platform_admin, empresa="Plataforma Root", email=f"pa-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, u_admin["usuario_id"], role="admin", platform_role="platform_admin")

        _create_project(tenant_admin, utility="CPFL Paulista")

        for path in ADMIN_ENDPOINTS:
            assert anon.get(path).status_code == 401

            for denied in (
                user_client,
                tenant_admin,
                tenant_owner,
                platform_editor,
                platform_support,
                platform_billing,
            ):
                resp = denied.get(path)
                assert resp.status_code == 403, (path, resp.status_code, resp.text)
                assert "Empresa Admin" not in resp.text
                assert "CPFL Paulista" not in resp.text
                assert "Titular Final Secreto" not in resp.text

            ok = platform_admin.get(path)
            assert ok.status_code == 200, (path, ok.text)
            assert ok.headers.get("cache-control") == "private, no-store"

            for method in ("post", "put", "patch", "delete"):
                assert getattr(platform_admin, method)(path).status_code == 405


def test_admin_overview_pagination_filters_sorting_and_lgpd_minimization(env):
    with (
        TestClient(app) as admin_client,
        TestClient(app) as alpha_client,
        TestClient(app) as beta_client,
        TestClient(app) as gamma_client,
    ):
        admin_reg = _register(admin_client, empresa="AutoSolar Gestao", email=f"adm-{uuid4().hex[:6]}@example.org")
        alpha_reg = _register(alpha_client, empresa="Solar Alfa", email=f"alfa-{uuid4().hex[:6]}@example.org")
        beta_reg = _register(beta_client, empresa="Solar Beta_100%", email=f"beta-{uuid4().hex[:6]}@example.org")
        gamma_reg = _register(gamma_client, empresa="Solar Gama Sem Projeto", email=f"gama-{uuid4().hex[:6]}@example.org")

        _set_roles(env, admin_reg["user"]["usuario_id"], role="admin", platform_role="platform_admin")

        p_recent = _create_project(alpha_client, utility="CPFL Paulista")
        p_stale_open = _create_project(alpha_client, utility="Energisa MT")
        p_stale_done = _create_project(beta_client, utility="CPFL Paulista")

        now = datetime.now(timezone.utc)
        old_10d = now - timedelta(days=10)
        old_40d = now - timedelta(days=40)

        with Session(env) as db:
            # Ajustar datas sintéticas para janelas 7d/30d e projetos sem atualização há 7+ dias
            gamma_company = db.get(Integrador, gamma_reg["user"]["integrador_id"])
            assert gamma_company is not None
            gamma_company.created_at = old_40d

            gamma_user = db.get(Usuario, gamma_reg["user"]["usuario_id"])
            assert gamma_user is not None
            gamma_user.created_at = old_10d

            proj_open = db.get(Project, p_stale_open["id"])
            assert proj_open is not None
            proj_open.updated_at = old_10d
            proj_open.created_at = old_10d

            proj_done = db.get(Project, p_stale_done["id"])
            assert proj_done is not None
            proj_done.updated_at = old_10d
            proj_done.created_at = old_40d
            db.add(
                ProjetoAcompanhamento(
                    tenant_id=beta_reg["user"]["integrador_id"],
                    projeto_id=proj_done.id,
                    concluido=True,
                )
            )

            # Registrar exportações reais de dossiê e eventos privados/globais sintéticos
            db.add(
                AuditLog(
                    integrador_id=alpha_reg["user"]["integrador_id"],
                    usuario_id=alpha_reg["user"]["usuario_id"],
                    acao="DOWNLOAD_DOSSIER_ZIP",
                    entidade="dossie",
                    entidade_id=p_recent["id"],
                    ip="198.51.100.77",
                    detalhes={"export_mode": "estudo"},
                )
            )
            db.add(
                AuditLog(
                    integrador_id=alpha_reg["user"]["integrador_id"],
                    usuario_id=alpha_reg["user"]["usuario_id"],
                    acao="DOWNLOAD_DOSSIER_UNIFIED_PDF",
                    entidade="dossie",
                    entidade_id=p_recent["id"],
                    ip="198.51.100.77",
                    detalhes={"export_mode": "pronto"},
                )
            )
            db.add(
                AuditLog(
                    integrador_id=admin_reg["user"]["integrador_id"],
                    usuario_id=admin_reg["user"]["usuario_id"],
                    acao="GLOBAL_NORMA_DOCUMENTO_CRIADO",
                    entidade="normas_concessionaria_documentos",
                    entidade_id="norma-sintetica-1",
                    ip="198.51.100.77",
                    detalhes={
                        "escopo": "global",
                        "categoria": "norma_mmgd",
                        "secret_leak": "secret-token-value",
                        "cpf_cnpj": "123.456.789-00",
                    },
                )
            )
            # Garantir sessão presente para verificar last_login_at
            db.add(
                UserSession(
                    family_id=str(uuid4()),
                    usuario_id=gamma_reg["user"]["usuario_id"],
                    integrador_id=gamma_reg["user"]["integrador_id"],
                    current_refresh_jti_hash="hash-sintetico",
                    expires_at=now + timedelta(days=1),
                )
            )
            db.commit()

        # 1. Visão geral
        ov_res = admin_client.get("/api/admin/overview")
        assert ov_res.status_code == 200
        ov = ov_res.json()
        assert ov["totals"]["companies"] == 4
        assert ov["totals"]["active_companies"] == 4
        assert ov["totals"]["users"] == 4
        assert ov["totals"]["projects"] == 3
        assert ov["totals"]["companies_without_projects"] == 2  # Gestao + Gama
        assert ov["totals"]["stale_projects_7d"] == 1  # apenas p_stale_open (p_stale_done está concluído)
        assert ov["totals"]["dossier_exports_total"] == 2
        assert ov["totals"]["projects_with_dossier_export"] == 1
        assert ov["signups"]["companies_7d"] == 3
        assert ov["signups"]["companies_30d"] == 3
        assert ov["signups"]["users_7d"] == 3
        assert ov["signups"]["users_30d"] == 4
        assert ov["signups"]["projects_7d"] == 1
        assert ov["signups"]["projects_30d"] == 2
        assert {b["label"]: b["count"] for b in ov["projects_by_utility"]} == {
            "CPFL Paulista": 2,
            "Energisa MT": 1,
        }
        assert {b["label"]: b["count"] for b in ov["projects_by_stage"]} == {
            "Dimensionado": 2,
            "Concluído": 1,
        }

        # 2. Empresas: paginação, ordenação, busca com escape de curingas e CNPJ mascarado
        comp_p1 = admin_client.get("/api/admin/companies", params={"page": 1, "page_size": 2, "sort_by": "projects_count", "sort_dir": "desc"})
        assert comp_p1.status_code == 200
        c1 = comp_p1.json()
        assert c1["total"] == 4
        assert c1["total_pages"] == 2
        assert len(c1["items"]) == 2
        assert c1["items"][0]["nome_empresa"] == "Solar Alfa"
        assert c1["items"][0]["projects_count"] == 2
        assert c1["items"][0]["cnpj_masked"] == "41.***.***/****-52"

        comp_escape = admin_client.get("/api/admin/companies", params={"search": "Beta_100%"})
        assert comp_escape.status_code == 200
        assert [i["nome_empresa"] for i in comp_escape.json()["items"]] == ["Solar Beta_100%"]

        assert admin_client.get("/api/admin/companies", params={"page_size": 101}).status_code == 422
        assert admin_client.get("/api/admin/companies", params={"sort_by": "cnpj"}).status_code == 422

        # 3. Usuários: busca, filtro de papel da plataforma e last_login_at
        u_adm = admin_client.get("/api/admin/users", params={"platform_role": "platform_admin"})
        assert u_adm.status_code == 200
        assert len(u_adm.json()["items"]) == 1
        assert u_adm.json()["items"][0]["platform_role"] == "platform_admin"
        assert u_adm.json()["items"][0]["last_login_at"] is not None

        u_none = admin_client.get("/api/admin/users", params={"platform_role": "none", "search": "alfa-"})
        assert u_none.status_code == 200
        assert len(u_none.json()["items"]) == 1
        assert u_none.json()["items"][0]["company_name"] == "Solar Alfa"
        assert admin_client.get("/api/admin/users", params={"sort_by": "password_hash"}).status_code == 422

        # 4. Projetos: filtros, stale_only, escape LIKE e exportação de dossiê
        proj_stale = admin_client.get("/api/admin/projects", params={"stale_only": True})
        assert proj_stale.status_code == 200
        assert [i["id"] for i in proj_stale.json()["items"]] == [p_stale_open["id"]]
        assert proj_stale.json()["items"][0]["is_stale_7d"] is True

        proj_cpfl = admin_client.get("/api/admin/projects", params={"utility": "CPFL Paulista", "stage": "Dimensionado"})
        assert proj_cpfl.status_code == 200
        assert len(proj_cpfl.json()["items"]) == 1
        assert proj_cpfl.json()["items"][0]["id"] == p_recent["id"]
        assert proj_cpfl.json()["items"][0]["dossier_exports_count"] == 2
        assert proj_cpfl.json()["items"][0]["dossier_exported_at"] is not None

        proj_wildcard = admin_client.get("/api/admin/projects", params={"search": "%_"})
        assert proj_wildcard.status_code == 200
        assert proj_wildcard.json()["total"] == 0
        assert admin_client.get("/api/admin/projects", params={"sort_by": "client_name"}).status_code == 422

        # 5. Auditoria: apenas ações globais, metadados allowlisted, sem ações privadas nem IP
        aud_res = admin_client.get("/api/admin/audit")
        assert aud_res.status_code == 200
        aud = aud_res.json()
        assert aud["total"] == 1
        entry = aud["items"][0]
        assert entry["acao"] == "GLOBAL_NORMA_DOCUMENTO_CRIADO"
        assert entry["resultado"] == "registrado"
        assert entry["metadata"] == {"escopo": "global", "categoria": "norma_mmgd"}
        assert admin_client.get("/api/admin/audit", params={"sort_by": "ip"}).status_code == 422
        assert admin_client.get("/api/admin/audit", params={"action": "CREATE_PROJECT"}).json()["total"] == 0

        # 6. Varredura recursiva LGPD em todas as 5 respostas
        for path in ADMIN_ENDPOINTS:
            payload = admin_client.get(path).json()
            keys: set[str] = set()
            strings: list[str] = []
            _walk_keys_and_strings(payload, keys=keys, strings=strings)
            leaked_keys = keys & FORBIDDEN_KEYS
            assert not leaked_keys, f"Chaves proibidas em {path}: {leaked_keys}"
            joined = "\n".join(strings)
            for secret in SENSITIVE_SYNTHETIC_VALUES:
                assert secret not in joined, f"Valor sensível vazado em {path}: {secret}"


def test_admin_global_mutations_are_audited_and_visible(env):
    with TestClient(app) as admin_client, TestClient(app) as other_client:
        adm = _register(admin_client, empresa="Admin Global", email=f"ag-{uuid4().hex[:6]}@example.org")["user"]
        other = _register(other_client, empresa="Outro Tenant", email=f"ot-{uuid4().hex[:6]}@example.org")["user"]
        _set_roles(env, adm["usuario_id"], role="admin", platform_role="platform_admin")

        concs = admin_client.get("/api/biblioteca/normas/concessionarias", params={"busca": "CPFL"}).json()["concessionarias"]
        conc_id = concs[0]["id"]

        assert (
            admin_client.post(
                "/api/biblioteca/normas",
                data={
                    "concessionaria_id": conc_id,
                    "categoria": "norma_mmgd",
                    "titulo": "Norma Global Auditada",
                    "escopo": "global",
                },
            ).status_code
            == 201
        )
        assert admin_client.post("/api/v1/equipment-library/sync-suppliers").status_code == 200
        assert (
            admin_client.put(
                f"/api/v1/platform/users/{other['usuario_id']}/role",
                json={"platform_role": "platform_editor"},
            ).status_code
            == 200
        )
        # Mutação privada não deve aparecer na auditoria global
        _create_project(other_client, utility="CPFL Paulista")

        resp = admin_client.get("/api/admin/audit", params={"page_size": 50})
        assert resp.status_code == 200
        actions = {item["acao"] for item in resp.json()["items"]}
        assert "GLOBAL_NORMA_DOCUMENTO_CRIADO" in actions
        assert "GLOBAL_CATALOG_SYNC" in actions
        assert "PLATFORM_ROLE_GRANTED" in actions
        assert "CREATE_PROJECT" not in actions
        assert all(item["actor_user_id"] == adm["usuario_id"] for item in resp.json()["items"])


@pytest.mark.skipif(
    not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"),
    reason="PostgreSQL de teste não configurado",
)
def test_admin_panel_postgres_rls_and_read_only_transaction(monkeypatch):
    pg_engine = create_engine(
        database.normalize_database_url(os.environ["AUTOSOLAR_TEST_POSTGRES_URL"]),
        pool_size=1,
        max_overflow=1,
    )
    assert pg_engine.dialect.name == "postgresql"
    monkeypatch.setattr(database, "engine", pg_engine)
    try:
        database.init_db()
        sql_root = Path(__file__).resolve().parents[1] / "migrations/sql"
        with pg_engine.begin() as conn:
            for num in range(4, 9):
                conn.execute(text(next(sql_root.glob(f"{num:03d}_*.sql")).read_text(encoding="utf-8")))
            conn.execute(text((sql_root / "rls_autosolar.sql").read_text(encoding="utf-8")))

        def test_db():
            with Session(pg_engine, autoflush=False) as session:
                yield session

        monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)

        with (
            TestClient(app, base_url="https://testserver", client=(f"2001:db8::{uuid4().hex[:4]}", 50000)) as c_admin,
            TestClient(app, base_url="https://testserver", client=(f"2001:db8::{uuid4().hex[:4]}", 50000)) as c_other,
        ):
            reg_a = _register(c_admin, empresa=f"PG Admin {uuid4().hex[:4]}", email=f"pga-{uuid4().hex[:6]}@example.org")
            reg_b = _register(c_other, empresa=f"PG Tenant {uuid4().hex[:4]}", email=f"pgb-{uuid4().hex[:6]}@example.org")
            _set_roles(pg_engine, reg_a["user"]["usuario_id"], role="admin", platform_role="platform_admin")

            proj_a = _create_project(c_admin, utility="CPFL Paulista")
            proj_b = _create_project(c_other, utility="Energisa MT")

            # Tenant comum recebe 403 no painel admin e permanece isolado por RLS em /api/v1/projects
            assert c_other.get("/api/admin/overview").status_code == 403
            assert c_other.get(f"/api/v1/projects/{proj_a['id']}").status_code in (403, 404)

            # platform_admin enxerga ambas empresas e ambos projetos via sessão READ ONLY
            comp_ids = {i["id"] for i in c_admin.get("/api/admin/companies", params={"page_size": 100}).json()["items"]}
            assert reg_a["user"]["integrador_id"] in comp_ids
            assert reg_b["user"]["integrador_id"] in comp_ids

            proj_ids = {i["id"] for i in c_admin.get("/api/admin/projects", params={"page_size": 100}).json()["items"]}
            assert proj_a["id"] in proj_ids
            assert proj_b["id"] in proj_ids

            # Confirmar que open_admin_read_session impõe READ ONLY no Postgres
            with Session(pg_engine) as req_db:
                database.apply_postgres_rls_context(
                    req_db,
                    reg_a["user"]["integrador_id"],
                    user_role="admin",
                    platform_role="platform_admin",
                    user_id=reg_a["user"]["usuario_id"],
                )
                assert len(req_db.scalars(select(Project.id)).all()) == 1
                with open_admin_read_session(req_db) as ro_db:
                    assert len(ro_db.scalars(select(Project.id)).all()) >= 2
                    with pytest.raises(DBAPIError):
                        ro_db.execute(
                            text("INSERT INTO integradores (id, nome_empresa, cnpj, plano, ativo, created_at, updated_at) "
                                 "VALUES (:id, 'X', '', 'free_dev', true, now(), now())"),
                            {"id": str(uuid4())},
                        )
                        ro_db.flush()
    finally:
        with Session(pg_engine) as cleanup_db:
            cleanup_db.execute(text("UPDATE usuarios SET platform_role = NULL WHERE platform_role IS NOT NULL"))
            cleanup_db.commit()
        pg_engine.dispose()
