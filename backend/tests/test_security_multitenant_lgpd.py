from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from legal_fixtures import accepted_documents
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security_crypto import ANONYMIZED_PLACEHOLDER, FERNET_PREFIX
from app.main import app
from app.services.invoice_extractor import generate_sample_invoice_pdf


def _register(client: TestClient, *, empresa: str, nome: str, email: str, marketing: bool = False, password: str = "Solar@2026"):
    res = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "acceptances": accepted_documents(),
            "nome_empresa": empresa,
            "cnpj": "41.829.310/0001-52",
            "nome_usuario": nome,
            "email": email,
            "password": password,
            "marketing_email": marketing,
        },
    )
    assert res.status_code == 201, res.text
    return res


def test_multitenant_isolation_lgpd_encryption_signed_urls_audit_and_anonymization(tmp_path: Path):
    test_db_path = tmp_path / "test_security.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    orig_private = settings.private_storage_dir
    orig_equip = settings.equipment_assets_dir
    orig_key = settings.lgpd_encryption_key
    orig_backend = settings.storage_backend

    settings.private_storage_dir = str(tmp_path / "private_storage")
    settings.equipment_assets_dir = str(tmp_path / "equipamentos")
    settings.lgpd_encryption_key = Fernet.generate_key().decode("utf-8")
    settings.storage_backend = "local_private"

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        # 1. Verifica bloqueio sem autenticação (HTTP 401)
        with TestClient(app) as anon_client:
            assert anon_client.get("/api/v1/projects").status_code == 401
            assert anon_client.get("/api/v1/profile").status_code == 401
            assert anon_client.get("/api/clientes").status_code == 401

        # 2. Cria dois clientes HTTP isolados (dois integradores distintos com cookies HttpOnly separados)
        with TestClient(app) as client_a, TestClient(app) as client_b:
            assert client_a.post("/api/v1/auth/register", json={
                "nome_empresa": "Teste", "nome_usuario": "Teste", "email": "teste@example.org",
                "password": "Teste@123",
            }).status_code == 422
            reg_a = _register(
                client_a,
                empresa="SolBrasil Engenharia Ltda",
                nome="Eng. Lucas A",
                email="lucas@solbrasil.com.br",
            )
            assert "autosolar_access_token" in reg_a.cookies
            assert "autosolar_refresh_token" in reg_a.cookies
            integrador_a_id = reg_a.json()["user"]["integrador_id"]

            assert client_a.get("/api/v1/auth/marketing").json() == {"marketing_email": False}
            for enabled in (True, False):
                preference = {"marketing_email": enabled}
                assert client_a.put("/api/v1/auth/marketing", json=preference).status_code == 200
                assert client_a.get("/api/v1/auth/marketing").json() == preference
            assert client_a.post("/api/v1/extraction/invoice", files={
                "file": ("data.pdf", b"test", "application/pdf")
            }).status_code == 422

            # Testa renovação de sessão via Refresh Token HttpOnly
            ref_res = client_a.post("/api/v1/auth/refresh")
            assert ref_res.status_code == 200
            assert ref_res.json()["user"]["integrador_id"] == integrador_a_id

            reg_b = _register(
                client_b,
                empresa="HelioNorte Solar Ltda",
                nome="Eng. Marina B",
                marketing=True,
                email="marina@helionorte.com.br",
            )
            integrador_b_id = reg_b.json()["user"]["integrador_id"]
            assert integrador_a_id != integrador_b_id
            assert client_b.get("/api/v1/auth/marketing").json() == {"marketing_email": True}
            assert client_a.get("/api/v1/auth/marketing").json() == {"marketing_email": False}

            # 3. Integrador A sobe fatura privada, cadastra equipamento customizado e cria projeto
            sample_pdf, sample_name = generate_sample_invoice_pdf("cpfl_residencial")
            ext_res = client_a.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": (sample_name, sample_pdf, "application/pdf")},
            )
            assert ext_res.status_code == 200
            ext_data = ext_res.json()
            assert ext_data["attachment"]["storage_key"].startswith(f"tenants/{integrador_a_id}/projetos/rascunho/invoice/")

            from _manual_module import specs
            custom_eq = client_a.post(
                "/api/v1/equipment-library",
                data={
                    "category": "module",
                    "brand": "SolarExclusivo A",
                    "model_name": "Exclusivo-A-590",
                    "power_label": "590 Wp",
                    "specs_json": specs(590),
                    "inmetro_registry": "009999/2026",
                },
                files={"datasheet_file": ("ds_a.pdf", sample_pdf, "application/pdf")},
            )
            assert custom_eq.status_code == 201
            custom_eq_id = custom_eq.json()["id"]

            proj_res = client_a.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "CARLOS EDUARDO MENDES FERREIRA",
                    "client_document": "390.533.447-05",
                    "client_phone": "(19) 99123-4567",
                    "client_email": "carlos.mendes@exemplo.com.br",
                    "installation_address": "Rua Barao de Jaguara, 845 - Cambui, Campinas - SP",
                    "utility_company": "CPFL Paulista",
                    "connection_type": "Bifásico",
                    "tariff_brl_kwh": 0.94,
                    "consumption_history": ext_data["extracted"]["consumption_history"],
                    "module_power_wp": 555,
                    "field_provenance": ext_data["field_provenance"],
                    "attachments": [ext_data["attachment"]],
                },
            )
            assert proj_res.status_code == 201, proj_res.text
            proj_a = proj_res.json()
            project_a_id = proj_a["id"]
            cliente_a_id = proj_a["cliente_id"]
            doc_a_id = proj_a["attachments"][0]["id"]
            storage_key_a = proj_a["attachments"][0]["storage_key"]
            expected_kwp = proj_a["system_power_kwp"]

            # Valida caminho padronizado no bucket privado
            assert storage_key_a.startswith(f"tenants/{integrador_a_id}/projetos/{project_a_id}/invoice/")
            stored_file_path = Path(settings.private_storage_dir) / storage_key_a
            assert stored_file_path.is_file()
            assert stored_file_path.read_bytes().startswith(b"autosolar:fernet:v1:")

            # 4. Valida criptografia Fernet EM REPOUSO diretamente no SQLite (sem texto puro!)
            with test_engine.connect() as conn:
                for query in (
                    "SELECT nome_empresa, cnpj FROM integradores",
                    "SELECT nome, email FROM usuarios",
                    "SELECT nome FROM clientes",
                    "SELECT client_name, consumption_history, homologation_config FROM projects",
                    "SELECT ip, detalhes FROM audit_logs",
                    "SELECT original_filename FROM project_attachments",
                    "SELECT engineer_name, company_name, cnpj FROM technical_profiles",
                ):
                    rows = conn.execute(text(query)).all()
                    assert rows
                    for row in rows:
                        assert all(str(v).strip('"').startswith(FERNET_PREFIX) for v in row)
                raw_cli = conn.execute(
                    text("SELECT cpf_cnpj, telefone, email, endereco_completo, cpf_cnpj_hash FROM clientes WHERE id = :cid"),
                    {"cid": cliente_a_id},
                ).fetchone()
                assert raw_cli is not None
                for encrypted_col in raw_cli[:4]:
                    assert str(encrypted_col).startswith(FERNET_PREFIX)
                assert "390.533.447-05" not in str(raw_cli[0])
                assert "99123-4567" not in str(raw_cli[1])
                assert "carlos.mendes@exemplo.com.br" not in str(raw_cli[2])
                assert "Barao de Jaguara" not in str(raw_cli[3])
                assert len(str(raw_cli[4])) == 64  # HMAC-SHA256 hex digest

                raw_proj = conn.execute(
                    text("SELECT client_document, installation_address FROM projects WHERE id = :pid"),
                    {"pid": project_a_id},
                ).fetchone()
                assert raw_proj is not None
                assert str(raw_proj[0]).startswith(FERNET_PREFIX)
                assert str(raw_proj[1]).startswith(FERNET_PREFIX)

            # Busca cliente por CPF/CNPJ via HMAC-SHA256 sem expor documento em texto puro
            search_cli = client_a.get("/api/clientes", params={"cpf_cnpj": "390.533.447-05"})
            assert search_cli.status_code == 200
            found_clients = search_cli.json()
            assert len(found_clients) == 1
            assert found_clients[0]["id"] == cliente_a_id
            assert found_clients[0]["cpf_cnpj"] == "390.533.447-05"
            assert found_clients[0]["email"] == "carlos.mendes@exemplo.com.br"

            # 5. Valida Signed URL temporária (10 min / 600s) para Integrador A
            dl_meta_res = client_a.get(f"/api/documentos/{doc_a_id}/download-url")
            assert dl_meta_res.status_code == 200
            dl_meta = dl_meta_res.json()
            assert dl_meta["expires_in_seconds"] == 600
            assert dl_meta["storage_key"] == storage_key_a

            signed_resp = client_a.get(dl_meta["download_url"])
            assert signed_resp.status_code == 200
            assert signed_resp.content == sample_pdf

            # Token adulterado deve ser bloqueado com HTTP 403
            tampered_resp = client_a.get("/api/v1/storage/signed?token=token_adulterado_invalido")
            assert tampered_resp.status_code == 403

            # 6. VALIDA ISOLAMENTO MULTI-TENANT: Integrador B NÃO acessa NADA do Integrador A!
            assert client_b.get("/api/v1/projects").json() == []
            assert client_b.get("/api/v1/projects/dashboard/summary").json()["total_projects"] == 0
            assert client_b.get("/api/clientes").json() == []
            # Equipamento customizado de A não aparece na lista de B
            lib_b_ids = {item["id"] for item in client_b.get("/api/v1/equipment-library").json()}
            assert custom_eq_id not in lib_b_ids

            # Todas as tentativas diretas por ID do Integrador A devem retornar HTTP 403 Forbidden
            assert client_b.get(f"/api/v1/projects/{project_a_id}").status_code == 403
            assert client_b.get(f"/api/v1/projects/{project_a_id}/proposal").status_code == 403
            assert client_b.get(f"/api/v1/projects/{project_a_id}/art").status_code == 403
            assert client_b.post(f"/api/v1/projects/{project_a_id}/cad/unifilar/preview", json={}).status_code == 403
            assert client_b.get(f"/api/v1/projects/{project_a_id}/homologation").status_code == 403
            assert client_b.get(f"/api/documentos/{doc_a_id}/download-url").status_code == 403
            assert client_b.get(f"/api/v1/storage/asset?key={storage_key_a}").status_code == 403
            assert client_b.post(f"/api/clientes/{cliente_a_id}/anonimizar").status_code == 403
            assert client_b.delete(f"/api/v1/equipment-library/{custom_eq_id}").status_code == 403

            # Verifica que as tentativas indevidas de B foram registradas em audit_logs
            logs_b = client_b.get("/api/audit-logs").json()
            assert any(log["acao"] == "CROSS_TENANT_ACCESS_BLOCKED" for log in logs_b)

            # 7. Valida Direito ao Esquecimento LGPD (POST /api/clientes/{id}/anonimizar)
            with patch("app.api.v1.security_lgpd.delete_private_file", return_value=False):
                failed = client_a.post(f"/api/clientes/{cliente_a_id}/anonimizar")
                assert failed.status_code == 503
                pending = client_a.get(f"/api/v1/projects/{project_a_id}").json()
                assert not pending["anonimizado_lgpd"]
                assert pending["attachments"][0]["id"] == doc_a_id
                assert stored_file_path.exists()

            anon_res = client_a.post(f"/api/clientes/{cliente_a_id}/anonimizar")
            assert anon_res.status_code == 200, anon_res.text
            anon_data = anon_res.json()
            assert anon_data["anonimizado_lgpd"] is True
            assert anon_data["projetos_afetados"] == 1
            assert anon_data["arquivos_excluidos"] == 1

            # Arquivo físico foi excluído permanentemente do bucket privado
            assert not stored_file_path.exists()
            assert client_a.get(dl_meta["download_url"]).status_code == 404

            # Dados pessoais viraram [ANONIMIZADO_LGPD], mas métricas técnicas (kWp, concessionária, data) foram preservadas!
            proj_after = client_a.get(f"/api/v1/projects/{project_a_id}").json()
            assert proj_after["anonimizado_lgpd"] is True
            assert proj_after["client_name"] == ANONYMIZED_PLACEHOLDER
            assert proj_after["client_document"] == ANONYMIZED_PLACEHOLDER
            assert proj_after["installation_address"] == ANONYMIZED_PLACEHOLDER
            assert proj_after["attachments"] == []
            assert proj_after["system_power_kwp"] == expected_kwp
            assert proj_after["utility_company"] == "CPFL Paulista"
            assert proj_after["created_at"] is not None

            # Verifica trilha completa de auditoria LGPD do Integrador A
            logs_a = client_a.get("/api/audit-logs").json()
            acoes_a = {log["acao"] for log in logs_a}
            assert "REGISTER_INTEGRADOR" in acoes_a
            assert "CREATE_PROJECT" in acoes_a
            assert "VIEW_SENSITIVE_DATA" in acoes_a
            assert "DOWNLOAD_DOCUMENT" in acoes_a
            assert "ANONYMIZE_CLIENT_LGPD" in acoes_a
    finally:
        app.dependency_overrides.clear()
        settings.private_storage_dir = orig_private
        settings.equipment_assets_dir = orig_equip
        settings.lgpd_encryption_key = orig_key
        settings.storage_backend = orig_backend
        test_engine.dispose()
