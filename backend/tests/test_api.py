from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.services.invoice_extractor import generate_sample_invoice_pdf


def _make_transparent_png() -> bytes:
    img = Image.new("RGBA", (180, 60), (0, 0, 0, 0))
    for x in range(20, 160):
        img.putpixel((x, 30), (15, 23, 42, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_full_stage1_api_flow(tmp_path: Path):
    test_db_path = tmp_path / "test_autosolar.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    original_upload_dir = settings.upload_dir
    original_private_dir = settings.private_storage_dir
    settings.upload_dir = str(tmp_path / "uploads")
    settings.private_storage_dir = str(tmp_path / "private_storage")

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            # 1. Healthcheck + registro de integrador
            health = client.get("/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            reg = client.post(
                "/api/v1/auth/register",
                headers={"X-Declaracao": "privacidade-v1"},
                json={
                    "nome_empresa": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-52",
                    "nome_usuario": "Eng. Lucas Madruga",
                    "email": "lucas.stage1@solbrasil.com.br",
                    "password": "Solar@2026",
                },
            )
            assert reg.status_code == 201

            # 2. Upload de logo e assinatura PNG transparente + salvar Perfil Técnico
            png_bytes = _make_transparent_png()
            sig_upload = client.post(
                "/api/v1/profile/upload/signature",
                files={"file": ("assinatura_rt.png", png_bytes, "image/png")},
            )
            assert sig_upload.status_code == 200
            sig_data = sig_upload.json()
            assert sig_data["has_transparency"] is True
            assert sig_data["warning"] is None

            logo_upload = client.post(
                "/api/v1/profile/upload/logo",
                files={"file": ("logo_empresa.png", png_bytes, "image/png")},
            )
            assert logo_upload.status_code == 200

            profile_res = client.put(
                "/api/v1/profile",
                json={
                    "company_name": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-52",
                    "logo_url": logo_upload.json()["file_url"],
                    "phone": "(19) 99812-4400",
                    "address": "Av. Norte-Sul, 1200 - Campinas/SP",
                    "engineer_name": "Eng. Lucas Madruga",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP 5069184210",
                    "rnp": "2614987321",
                    "signature_url": sig_data["file_url"],
                },
            )
            assert profile_res.status_code == 200
            assert profile_res.json()["is_complete"] is True

            # 3. Extração inteligente a partir de fatura PDF real (CPFL)
            sample_pdf, sample_name = generate_sample_invoice_pdf("cpfl_residencial")
            ext_res = client.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": (sample_name, sample_pdf, "application/pdf")},
                data={"module_power_wp": "555"},
            )
            assert ext_res.status_code == 200
            ext_body = ext_res.json()
            assert ext_body["extraction_status"] == "partial"
            assert ext_body["field_provenance"]["client_document"]["estado"] == "bloqueado"
            assert ext_body["extraction_method"] == "pdf_text"
            assert ext_body["extracted"]["utility_company"] == "CPFL Paulista"
            assert ext_body["extracted"]["connection_type"] == "Bifásico"
            assert "CARLOS EDUARDO" in ext_body["extracted"]["client_name"]
            assert len(ext_body["extracted"]["consumption_history"]) == 12
            # O CEP de Campinas usa sua própria HSP em vez da referência da distribuidora.
            quick = ext_body["quick_sizing"]
            assert quick["hsp_kwh_m2_day"] == 5.04
            assert quick["module_count"] == 9
            assert quick["system_power_kwp"] == 4.995

            # 4. Criação de projeto com a fatura extraída
            create_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": ext_body["extracted"]["client_name"],
                    "client_document": "",
                    "field_provenance": ext_body["field_provenance"],
                    "installation_address": ext_body["extracted"]["installation_address"],
                    "utility_company": ext_body["extracted"]["utility_company"],
                    "connection_type": ext_body["extracted"]["connection_type"],
                    "tariff_brl_kwh": ext_body["extracted"]["tariff_brl_kwh"],
                    "consumption_history": ext_body["extracted"]["consumption_history"],
                    "module_power_wp": 555,
                    "attachments": [ext_body["attachment"]],
                },
            )
            assert create_res.status_code == 201
            created_project = create_res.json()
            assert created_project["system_power_kwp"] == quick["system_power_kwp"]
            assert created_project["estimated_monthly_generation_kwh"] == quick["estimated_monthly_generation_kwh"]
            assert created_project["estimated_monthly_savings_brl"] == quick["estimated_monthly_savings_brl"]
            assert created_project["code"].startswith("AS-")
            assert len(created_project["attachments"]) == 1

            # 5. Dashboard reflete o projeto criado
            dash = client.get("/api/v1/projects/dashboard/summary")
            assert dash.status_code == 200
            dash_body = dash.json()
            assert dash_body["total_projects"] == 1
            assert dash_body["profile_complete"] is True

            # 6. Exclusão do projeto
            del_res = client.delete(f"/api/v1/projects/{created_project['id']}")
            assert del_res.status_code == 204
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()


def test_image_ocr_and_fallback_extraction(tmp_path: Path):
    from PIL import ImageDraw

    test_db_path = tmp_path / "test_ocr.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    original_upload_dir = settings.upload_dir
    original_private_dir = settings.private_storage_dir
    settings.upload_dir = str(tmp_path / "uploads")
    settings.private_storage_dir = str(tmp_path / "private_storage")

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            reg = client.post(
                "/api/v1/auth/register",
                headers={"X-Declaracao": "privacidade-v1"},
                json={
                    "nome_empresa": "OCR Solar Ltda",
                    "nome_usuario": "Eng. Teste",
                    "email": "ocr@solbrasil.com.br",
                    "password": "Solar@2026",
                },
            )
            assert reg.status_code == 201

            # 1. Imagem em branco -> deve acionar modo fallback seguro sem quebrar
            blank = Image.new("RGB", (300, 120), (255, 255, 255))
            blank_buf = io.BytesIO()
            blank.save(blank_buf, format="PNG")
            fb_res = client.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": ("fatura_ilegivel.png", blank_buf.getvalue(), "image/png")},
            )
            assert fb_res.status_code == 200
            fb_body = fb_res.json()
            assert fb_body["extraction_status"] == "fallback"
            assert fb_body["extraction_method"] == "manual_fallback"
            assert len(fb_body["extracted"]["consumption_history"]) == 12
            assert fb_body["quick_sizing"] is None  # estimativa não autoriza cálculo

            # No beta, a foto permanece disponível para preenchimento manual.
            ocr_img = Image.new("RGB", (900, 340), (255, 255, 255))
            draw = ImageDraw.Draw(ocr_img)
            draw.text((30, 30), "ENEL DISTRIBUICAO SAO PAULO", fill=(0, 0, 0))
            draw.text((30, 70), "CLIENTE: MARIA CLARA SOUZA", fill=(0, 0, 0))
            draw.text((30, 110), "TIPO DE LIGACAO: MONOFASICO", fill=(0, 0, 0))
            draw.text((30, 150), "TARIFA: R$ 0,94/kWh", fill=(0, 0, 0))
            draw.text((30, 190), "JAN/26 320 kWh", fill=(0, 0, 0))
            ocr_buf = io.BytesIO()
            ocr_img.save(ocr_buf, format="PNG")

            ocr_res = client.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": ("fatura_enel.png", ocr_buf.getvalue(), "image/png")},
            )
            assert ocr_res.status_code == 200
            ocr_body = ocr_res.json()
            assert ocr_body["extraction_method"] == "manual_fallback"
            assert ocr_body["extracted"]["codes"] == ["ocr_disabled"]
            assert len(ocr_body["extracted"]["consumption_history"]) == 12
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()

