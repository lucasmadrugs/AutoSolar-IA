from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.services.invoice_extractor import generate_sample_invoice_pdf


def _make_transparent_png() -> bytes:
    img = Image.new("RGBA", (220, 70), (0, 0, 0, 0))
    for x in range(20, 200):
        img.putpixel((x, 35), (15, 23, 42, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_art_autofill_presets_structured_copy_and_both_pdf_signature_modes(tmp_path: Path):
    test_db_path = tmp_path / "test_art.db"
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
            assert (
                client.post(
                    "/api/v1/auth/register",
                    headers={"X-Declaracao": "privacidade-v1"},
                    json={
                        "nome_empresa": "SolBrasil Engenharia Fotovoltaica Ltda",
                        "cnpj": "41.829.310/0001-52",
                        "nome_usuario": "Eng. Lucas Madruga",
                        "email": "art@solbrasil.com.br",
                        "password": "Solar@2026",
                    },
                ).status_code
                == 201
            )
            # 1. Perfil Técnico completo com assinatura PNG transparente
            png_bytes = _make_transparent_png()
            logo_res = client.post(
                "/api/v1/profile/upload/logo",
                files={"file": ("logo.png", png_bytes, "image/png")},
            )
            sig_res = client.post(
                "/api/v1/profile/upload/signature",
                files={"file": ("assinatura.png", png_bytes, "image/png")},
            )
            client.put(
                "/api/v1/profile",
                json={
                    "company_name": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-52",
                    "logo_url": logo_res.json()["file_url"],
                    "phone": "(19) 99812-4400",
                    "address": "Av. Norte-Sul, 1200 - Campinas/SP",
                    "engineer_name": "Eng. Lucas Madruga",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP 5069184210",
                    "rnp": "2614987321",
                    "signature_url": sig_res.json()["file_url"],
                },
            )

            # 2. Projeto CPFL + Proposta salva com preço comercial definido
            sample_pdf, sample_name = generate_sample_invoice_pdf("cpfl_residencial")
            ext = client.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": (sample_name, sample_pdf, "application/pdf")},
            ).json()

            project = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": ext["extracted"]["client_name"],
                    "client_document": "",  # CPF inválido no exemplo CPFL
                    "installation_address": ext["extracted"]["installation_address"],
                    "utility_company": ext["extracted"]["utility_company"],
                    "connection_type": ext["extracted"]["connection_type"],
                    "tariff_brl_kwh": ext["extracted"]["tariff_brl_kwh"],
                    "consumption_history": ext["extracted"]["consumption_history"],
                    "module_power_wp": 555,
                    "field_provenance": ext["field_provenance"],
                    "attachments": [ext["attachment"]],
                },
            ).json()
            pid = project["id"]

            client.put(
                f"/api/v1/projects/{pid}/proposal/config",
                json={"final_price_brl": 18500.0},
            )

            # 3. GET /art — valida preenchimento automático inteligente
            art_res = client.get(f"/api/v1/projects/{pid}/art")
            assert art_res.status_code == 200
            art = art_res.json()
            assert art["document_type"] == "ART"
            assert art["council_name"] == "CREA-SP"
            assert art["contract_value_brl"] == 18500.0
            assert art["responsible"]["engineer_name"] == "Eng. Lucas Madruga"
            assert art["responsible"]["registration_number"] == "CREA-SP 5069184210"
            assert art["responsible"]["rnp"] == "2614987321"
            assert art["responsible"]["has_signature"] is True
            assert art["client_site"]["client_name"] == "CARLOS EDUARDO MENDES FERREIRA"
            assert art["client_site"]["detected_location"] == "Campinas - SP"
            assert art["client_site"]["latitude"] == "-22.9056"
            assert art["quantification"]["service_preset"] == "projeto_execucao"
            assert "Elaboração de Projeto e Execução" in art["quantification"]["service_title"]
            assert art["quantification"]["system_power_kwp"] == project["system_power_kwp"]
            assert art["quantification"]["inverter_power_kw"] == project["inverter_power_kw"]
            assert art["quantification"]["voltage_level"] == "127V/220V"
            assert "DADOS ESTRUTURADOS PARA PORTAL CREA-SP" in art["structured_text"]
            assert art["structured_json"]["atividade_tecnica"]["potencia_instalada_kwp"] == project["system_power_kwp"]

            # 4. PUT /art/config — salva protocolo, coordenadas manuais e modo assinatura digitalizada
            saved_res = client.put(
                f"/api/v1/projects/{pid}/art/config",
                json={
                    "protocol_number": "28027230261234567",
                    "service_preset": "projeto_execucao",
                    "voltage_level": "127V/220V",
                    "contract_value_brl": 18900.0,
                    "latitude": "-22.8991",
                    "longitude": "-47.0524",
                    "signature_mode": "digitalized",
                },
            )
            assert saved_res.status_code == 200
            saved = saved_res.json()
            assert saved["protocol_number"] == "28027230261234567"
            assert saved["contract_value_brl"] == 18900.0
            assert saved["client_site"]["coordinates_source"] == "manual"

            # 5. PDF Modo (a): Assinatura Digitalizada do Perfil Técnico
            pdf_dig = client.post(
                f"/api/v1/projects/{pid}/art/pdf",
                json={"signature_mode": "digitalized"},
            )
            assert pdf_dig.status_code == 200
            assert pdf_dig.headers["content-type"] == "application/pdf"
            assert pdf_dig.content.startswith(b"%PDF-")
            reader_dig = PdfReader(io.BytesIO(pdf_dig.content))
            assert len(reader_dig.pages) == 2
            text_dig = "\n".join(pg.extract_text() or "" for pg in reader_dig.pages)
            assert "28027230261234567" in text_dig
            assert "Assinatura Digitalizada do Responsável Técnico" in text_dig
            assert "Eng. Lucas Madruga" in text_dig
            assert "CARLOS EDUARDO MENDES FERREIRA" in text_dig

            # 6. PDF Modo (b): Campo preparado para Assinatura Digital Gov.br / ICP-Brasil
            pdf_icp = client.post(
                f"/api/v1/projects/{pid}/art/pdf",
                json={"signature_mode": "icp_brasil"},
            )
            assert pdf_icp.status_code == 200
            reader_icp = PdfReader(io.BytesIO(pdf_icp.content))
            assert len(reader_icp.pages) == 2
            text_icp = "\n".join(pg.extract_text() or "" for pg in reader_icp.pages)
            assert "ICP-BRASIL" in text_icp.upper()
            assert "GOV.BR" in text_icp.upper()
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()
