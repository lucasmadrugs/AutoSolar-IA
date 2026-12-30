"""Testes obrigatórios P0.1 — Separação entre admin da empresa (tenant) e papéis de plataforma."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.audit_log import AuditLog
from app.models.integrador import Usuario
from app.models.normas import NormaConcessionariaDocumento
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import ensure_normas_concessionarias_seeded

PRIVACY_HEADERS = {"X-Declaracao": "privacidade-v1"}
CREATE_PROJECT_HEADERS = {"X-Declaracao": "dados-cliente-v1"}


@pytest.fixture
def env(tmp_path: Path):
    db_file = tmp_path / "p01_platform_roles.db"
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


def _register(client: TestClient, *, empresa: str, email: str, password: str = "SolarSegura2026") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        headers=PRIVACY_HEADERS,
        json={
            "nome_empresa": empresa,
            "cnpj": "41.829.310/0001-52",
            "nome_usuario": f"Resp {empresa}",
            "email": email,
            "password": password,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _promote(engine, usuario_id: str, platform_role: str | None) -> None:
    with Session(engine) as db:
        u = db.get(Usuario, usuario_id)
        assert u is not None
        u.platform_role = platform_role
        db.commit()


def test_p01_new_user_and_tenant_admin_blocked_on_all_global_actions(env):
    """Usuário recém-cadastrado e admin/owner da empresa recebem 403 em qualquer mutação global."""
    with TestClient(app) as client:
        reg = _register(client, empresa="Integradora Alfa", email=f"alfa-{uuid4().hex[:6]}@example.org")
        user = reg["user"]
        assert user["role"] == "admin"
        assert user["platform_role"] is None
        assert user["platform_permissions"] == []

        # Lista uma norma global e uma concessionária existentes
        normas_res = client.get("/api/biblioteca/normas/concessionarias", params={"busca": "CPFL"})
        assert normas_res.status_code == 200
        concs = normas_res.json()["concessionarias"]
        assert concs
        conc_id = concs[0]["id"]
        global_doc = next(d for c in concs for d in c["documentos"] if d["escopo"] == "global")
        assert global_doc["pode_editar"] is False
        assert global_doc["pode_excluir"] is False

        # 1. Criar documento global -> 403
        r_create = client.post(
            "/api/biblioteca/normas",
            data={
                "concessionaria_id": conc_id,
                "categoria": "norma_mmgd",
                "titulo": "Tentativa Global Indevida",
                "escopo": "global",
            },
        )
        assert r_create.status_code == 403

        # 2. Editar documento global -> 403
        r_edit = client.put(
            f"/api/biblioteca/normas/{global_doc['id']}",
            data={"titulo": "Título Hackeado Global"},
        )
        assert r_edit.status_code == 403

        # 3. Excluir documento global -> 403
        r_del = client.delete(f"/api/biblioteca/normas/{global_doc['id']}")
        assert r_del.status_code == 403

        # 4. Alterar regra/checklist global -> 403
        r_rule = client.put(
            f"/api/biblioteca/normas/concessionarias/{conc_id}/regras",
            json={"escopo": "global", "formatos_aceitos": ["PDF"], "obs_padrao_entrada": "Hack"},
        )
        assert r_rule.status_code == 403

        # 5. Sincronizar catálogo global de equipamentos -> 403
        r_sync = client.post("/api/v1/equipment-library/sync-suppliers")
        assert r_sync.status_code == 403

        # 6. Tentar promover a si mesmo via API de plataforma -> 403
        r_prom = client.put(
            f"/api/v1/platform/users/{user['usuario_id']}/role",
            json={"platform_role": "platform_admin"},
        )
        assert r_prom.status_code == 403

        # 7. Usuário comum continua criando/editando/excluindo documentos PRIVADOS do próprio tenant
        r_priv = client.post(
            "/api/biblioteca/normas",
            data={
                "concessionaria_id": conc_id,
                "categoria": "norma_mmgd",
                "titulo": "Nota Interna da Empresa Alfa",
                "escopo": "privado",
            },
        )
        assert r_priv.status_code == 201, r_priv.text
        priv_id = r_priv.json()["id"]
        assert r_priv.json()["escopo"] == "privado"
        assert r_priv.json()["pode_editar"] is True
        assert r_priv.json()["pode_excluir"] is True

        r_priv_edit = client.put(f"/api/biblioteca/normas/{priv_id}", data={"titulo": "Nota Interna Atualizada"})
        assert r_priv_edit.status_code == 200
        r_priv_del = client.delete(f"/api/biblioteca/normas/{priv_id}")
        assert r_priv_del.status_code == 200


def test_p01_platform_admin_executes_global_actions_and_guards_last_admin_and_self_change(env):
    """platform_admin executa ações globais com auditoria, não altera próprio papel e não remove último admin."""
    with TestClient(app) as admin_client, TestClient(app) as other_client:
        reg_admin = _register(admin_client, empresa="Plataforma Socio 1", email=f"s1-{uuid4().hex[:6]}@example.org")
        reg_other = _register(other_client, empresa="Integradora Beta", email=f"beta-{uuid4().hex[:6]}@example.org")
        admin_id = reg_admin["user"]["usuario_id"]
        other_id = reg_other["user"]["usuario_id"]

        _promote(env, admin_id, "platform_admin")

        me = admin_client.get("/api/v1/auth/me").json()["user"]
        assert me["platform_role"] == "platform_admin"
        assert "global_norma:delete" in me["platform_permissions"]
        assert "global_catalog:sync" in me["platform_permissions"]

        concs = admin_client.get("/api/biblioteca/normas/concessionarias", params={"busca": "CPFL"}).json()["concessionarias"]
        conc_id = concs[0]["id"]

        # 1. Criar, editar e excluir documento global + atualizar regra global + sync catálogo global
        r_create = admin_client.post(
            "/api/biblioteca/normas",
            data={
                "concessionaria_id": conc_id,
                "categoria": "norma_mmgd",
                "titulo": "Norma Global Oficial Validada",
                "escopo": "global",
            },
        )
        assert r_create.status_code == 201, r_create.text
        gdoc_id = r_create.json()["id"]
        assert r_create.json()["escopo"] == "global"

        r_edit = admin_client.put(
            f"/api/biblioteca/normas/{gdoc_id}",
            data={"titulo": "Norma Global Oficial Revisada"},
        )
        assert r_edit.status_code == 200

        r_rule = admin_client.put(
            f"/api/biblioteca/normas/concessionarias/{conc_id}/regras",
            json={"escopo": "global", "formatos_aceitos": ["PDF"], "obs_padrao_entrada": "Regra oficial revisada"},
        )
        assert r_rule.status_code == 200

        r_sync = admin_client.post("/api/v1/equipment-library/sync-suppliers")
        assert r_sync.status_code == 200

        r_del = admin_client.delete(f"/api/biblioteca/normas/{gdoc_id}")
        assert r_del.status_code == 200

        # 2. Proteção contra auto-alteração de papel de plataforma
        r_self = admin_client.put(
            f"/api/v1/platform/users/{admin_id}/role",
            json={"platform_role": None},
        )
        assert r_self.status_code == 403

        # 3. platform_admin pode conceder platform_editor a outro usuário (que NÃO pode excluir norma global)
        r_grant_editor = admin_client.put(
            f"/api/v1/platform/users/{other_id}/role",
            json={"platform_role": "platform_editor"},
        )
        assert r_grant_editor.status_code == 200
        assert r_grant_editor.json()["new_platform_role"] == "platform_editor"

        # platform_editor consegue criar norma global, mas recebe 403 ao tentar EXCLUIR norma global
        r_ed_create = other_client.post(
            "/api/biblioteca/normas",
            data={
                "concessionaria_id": conc_id,
                "categoria": "norma_mmgd",
                "titulo": "Norma Criada Pelo Editor",
                "escopo": "global",
            },
        )
        assert r_ed_create.status_code == 201
        ed_doc_id = r_ed_create.json()["id"]
        assert other_client.delete(f"/api/biblioteca/normas/{ed_doc_id}").status_code == 403

        # 4. Proteção contra remoção do último platform_admin ativo (via serviço)
        from fastapi import HTTPException
        from app.core.permissions import set_user_platform_role

        with Session(env) as db:
            target = db.get(Usuario, admin_id)
            assert target is not None
            with pytest.raises(HTTPException) as exc_info:
                set_user_platform_role(
                    db,
                    target_user=target,
                    new_role=None,
                    actor_user_id=other_id,
                    actor_integrador_id=reg_other["user"]["integrador_id"],
                    via="test",
                )
            assert exc_info.value.status_code == 409

        # 5. Verifica trilha de auditoria das ações globais e da concessão de papel (sem segredos)
        with Session(env) as db:
            actions = {a for a in db.scalars(select(AuditLog.acao)).all()}
            assert "GLOBAL_NORMA_DOCUMENTO_CRIADO" in actions
            assert "GLOBAL_NORMA_DOCUMENTO_ATUALIZADO" in actions
            assert "GLOBAL_NORMA_DOCUMENTO_EXCLUIDO" in actions
            assert "GLOBAL_NORMA_REGRAS_ATUALIZADAS" in actions
            assert "GLOBAL_CATALOG_SYNC" in actions
            assert "PLATFORM_ROLE_GRANTED" in actions


def test_p01_cross_tenant_isolation_preserved(env):
    """Empresa A continua isolada e sem acesso aos projetos ou documentos privados da empresa B."""
    with TestClient(app) as client_a, TestClient(app) as client_b:
        _register(client_a, empresa="Empresa A", email=f"a-{uuid4().hex[:6]}@example.org")
        _register(client_b, empresa="Empresa B", email=f"b-{uuid4().hex[:6]}@example.org")

        concs = client_a.get("/api/biblioteca/normas/concessionarias", params={"busca": "CPFL"}).json()["concessionarias"]
        conc_id = concs[0]["id"]

        # Empresa A cria norma privada e projeto
        priv_a = client_a.post(
            "/api/biblioteca/normas",
            data={
                "concessionaria_id": conc_id,
                "categoria": "norma_mmgd",
                "titulo": "Documento Secreto Empresa A",
                "escopo": "privado",
            },
        )
        assert priv_a.status_code == 201
        doc_a_id = priv_a.json()["id"]

        proj_a = client_a.post(
            "/api/v1/projects",
            headers=CREATE_PROJECT_HEADERS,
            json={
                "client_name": "Cliente Privado A",
                "installation_address": "Campinas - SP",
                "utility_company": "CPFL Paulista",
                "connection_type": "Bifásico",
                "tariff_brl_kwh": 0.92,
                "consumption_history": [{"month": "JAN/26", "kwh": 500}],
            },
        )
        assert proj_a.status_code == 201
        pid_a = proj_a.json()["id"]

        # Empresa B não enxerga nem edita/exclui documento privado nem projeto de A
        assert client_b.put(f"/api/biblioteca/normas/{doc_a_id}", data={"titulo": "Alterado por B"}).status_code == 403
        assert client_b.delete(f"/api/biblioteca/normas/{doc_a_id}").status_code == 403
        assert client_b.get(f"/api/v1/projects/{pid_a}").status_code == 403


def test_p01_bootstrap_cli_promotes_first_admin_and_blocks_second_bootstrap(tmp_path: Path):
    """CLI seguro concede o primeiro platform_admin em --bootstrap e recusa --bootstrap quando já existe admin."""
    from scripts import manage_platform_role as cli
    from sqlalchemy.orm import sessionmaker

    db_file = tmp_path / "p01_cli.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)
    local_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    def override_get_db():
        with local_session() as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cli, "SessionLocal", local_session)
        patch.setattr(cli, "init_db", lambda: None)
        patch.setitem(app.dependency_overrides, database.get_db, override_get_db)

        email1 = f"socio1-{uuid4().hex[:6]}@example.org"
        email2 = f"socio2-{uuid4().hex[:6]}@example.org"
        with TestClient(app) as c1, TestClient(app) as c2:
            _register(c1, empresa="Socio 1", email=email1)
            _register(c2, empresa="Socio 2", email=email2)

        from app.core.config import settings
        with pytest.MonkeyPatch.context() as prod:
            prod.setattr(settings, "app_env", "production")
            assert cli.main(["--email", email1, "--role", "platform_admin", "--bootstrap"]) == 1
        # Primeiro bootstrap local concede platform_admin
        assert cli.main(["--email", email1, "--role", "platform_admin", "--bootstrap"]) == 0
        # Segundo bootstrap é recusado pois já existe platform_admin ativo
        assert cli.main(["--email", email2, "--role", "platform_admin", "--bootstrap"]) == 1
        # A indicação do ator por e-mail não autentica o operador.
        patch.setattr("builtins.input", lambda _: "PROMOVER")
        patch.setattr(cli, "getpass", lambda _: "incorreta")
        assert cli.main(["--email", email2, "--role", "platform_admin", "--actor-email", email1]) == 1
        patch.setattr(cli, "getpass", lambda _: "SolarSegura2026")
        # Promoção do segundo sócio exige a senha do administrador indicado.
        assert cli.main(["--email", email2, "--role", "platform_admin", "--actor-email", email1]) == 0
        # Auto-rebaixamento pelo CLI também é bloqueado
        assert cli.main(["--email", email1, "--role", "none", "--actor-email", email1]) == 1

    engine.dispose()

