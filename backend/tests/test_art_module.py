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
from _project_version import version_headers


def _make_transparent_png() -> bytes:
    img = Image.new("RGBA", (220, 70), (0, 0, 0, 0))
    for x in range(20, 200):
        img.putpixel((x, 35), (15, 23, 42, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_art_mirror_uses_profile_and_rejects_legacy_pdf_generation(tmp_path: Path):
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
                headers=version_headers(client, pid),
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
            assert "signature_url" not in art["responsible"]
            assert art["client_site"]["client_name"] == "CARLOS EDUARDO MENDES FERREIRA"
            assert art["client_site"]["installation_address"] == project["installation_address"]
            assert not art["client_site"]["latitude"]
            assert art["quantification"]["system_power_kwp"] == project["system_power_kwp"]
            assert art["quantification"]["inverter_power_kw"] == project["inverter_power_kw"]
            assert "assinatura" not in art["technical_observations"].lower()
            # O contrato e a tensão não podem ser sobrescritos pelo cliente do espelho antigo.
            saved_res = client.put(
                f"/api/v1/projects/{pid}/art/config",
                headers=version_headers(client, pid),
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
            assert saved["contract_value_brl"] == 18500.0
            assert saved["client_site"]["coordinates_source"] == "manual"

            for mode in ("digitalized", "icp_brasil"):
                assert (
                    client.post(f"/api/v1/projects/{pid}/art/pdf", json={"signature_mode": mode}).status_code
                    == 404
                )
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()
