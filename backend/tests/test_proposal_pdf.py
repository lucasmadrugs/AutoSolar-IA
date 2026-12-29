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
from app.services.financial_engine import detect_solar_location, get_fio_b_transition_factor
from app.services.invoice_extractor import generate_sample_invoice_pdf
from _project_version import url_version_headers


def _make_transparent_png() -> bytes:
    img = Image.new("RGBA", (220, 70), (0, 0, 0, 0))
    for x in range(25, 195):
        img.putpixel((x, 35), (15, 23, 42, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_location_hsp_and_lei_14300_rules():
    loc, uf, hsp, region = detect_solar_location(
        "Rua Barão de Jaguara, 845 - Cambuí, Campinas - SP, CEP 13015-001", "CPFL"
    )
    assert uf == "SP"
    assert "Campinas" in loc
    assert 4.8 <= hsp <= 5.2
    assert region == "SE"

    loc_mg, uf_mg, hsp_mg, _ = detect_solar_location(
        "Av. Afonso Pena, 1480 - Centro, Belo Horizonte - MG", "Cemig"
    )
    assert uf_mg == "MG"
    assert "Belo Horizonte" in loc_mg
    assert hsp_mg > hsp

    # Regras oficiais Art. 27 Lei 14.300/2022
    assert get_fio_b_transition_factor(2024) == 0.30
    assert get_fio_b_transition_factor(2025) == 0.45
    assert get_fio_b_transition_factor(2026) == 0.60
    assert get_fio_b_transition_factor(2027) == 0.75
    assert get_fio_b_transition_factor(2028) == 0.90
    assert get_fio_b_transition_factor(2029) == 1.00


def test_commercial_proposal_financial_engine_and_pdf_generation(tmp_path: Path):
    test_db_path = tmp_path / "test_proposal.db"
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
            _reg = client.post(
                    "/api/v1/auth/register",
                    headers={"X-Declaracao": "privacidade-v1"},
                    json={
                        "nome_empresa": "SolBrasil Engenharia Fotovoltaica Ltda",
                        "cnpj": "41.829.310/0001-52",
                        "nome_usuario": "Eng. Lucas Madruga",
                        "email": "proposta@solbrasil.com.br",
                        "password": "Solar@2026",
                    },
            )
            assert _reg.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(test_engine, _reg.json()["user"]["integrador_id"])
            # 1. Cadastra Perfil Técnico com logo e assinatura PNG transparente
            png_bytes = _make_transparent_png()
            logo_res = client.post(
                "/api/v1/profile/upload/logo",
                files={"file": ("logo_integradora.png", png_bytes, "image/png")},
            )
            sig_res = client.post(
                "/api/v1/profile/upload/signature",
                files={"file": ("assinatura_eng.png", png_bytes, "image/png")},
            )
            assert logo_res.status_code == 200
            assert sig_res.status_code == 200

            prof_res = client.put(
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
            assert prof_res.status_code == 200

            # 2. Extrai fatura CPFL e cria projeto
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

            # 3. Consulta análise financeira inicial da proposta
            prop_res = client.get(f"/api/v1/projects/{pid}/proposal")
            assert prop_res.status_code == 200
            prop = prop_res.json()
            card = client.get("/api/v1/projects").json()[0]
            assert card["project_price_is_estimate"] is True
            assert card["project_price_brl"] == prop["final_price_brl"]
            assert prop["detected_location"] == "Campinas - SP"
            assert prop["performance_ratio"] == project["sizing_details"]["performance_ratio"]
            assert prop["system_losses_pct"] == 22.0
            assert len(prop["monthly_comparison"]) == 12
            assert len(prop["cash_flow_25y"]) == 25
            assert len(prop["equipment_scope"]) == 5
            assert len(prop["financing_options"]) == 4
            assert prop["avg_monthly_savings_brl"] > 350.0
            assert prop["annual_savings_year1_brl"] > 4200.0
            assert 1.5 <= prop["simple_payback_years"] <= 7.0
            assert prop["discounted_payback_years"] is not None
            assert prop["discounted_payback_years"] >= prop["simple_payback_years"]
            assert prop["irr_annual_pct"] > 15.0
            assert prop["npv_brl"] > 0
            assert 50.0 <= prop["bill_reduction_pct"] <= 95.0

            # 4. Ajusta margem / preço final e persiste configuração comercial
            cfg_res = client.put(
                f"/api/v1/projects/{pid}/proposal/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/proposal/config"),
                json={
                    "margin_percent": 32.0,
                    "cash_discount_percent": 6.0,
                    "cip_monthly_brl": 35.0,
                    "energy_inflation_annual_pct": 8.5,
                    "validity_days": 20,
                },
            )
            assert cfg_res.status_code == 200
            cfg_body = cfg_res.json()
            assert cfg_body["margin_percent"] == 32.0
            assert cfg_body["cash_discount_percent"] == 6.0
            assert cfg_body["cip_monthly_brl"] == 35.0
            assert cfg_body["validity_days"] == 20
            assert cfg_body["final_price_brl"] > prop["final_price_brl"]
            card = client.get("/api/v1/projects").json()[0]
            assert card["project_price_is_estimate"] is False
            assert card["project_price_brl"] == cfg_body["final_price_brl"]

            # 5. Gera PDF A4 da Proposta Comercial e valida páginas e conteúdo textual
            pdf_res = client.post(f"/api/v1/projects/{pid}/proposal/pdf")
            assert pdf_res.status_code == 200
            assert pdf_res.headers["content-type"] == "application/pdf"
            assert pdf_res.content.startswith(b"%PDF-")
            assert len(pdf_res.content) > 20_000

            reader = PdfReader(io.BytesIO(pdf_res.content))
            assert len(reader.pages) == 5, f"Esperado 5 páginas A4 limpas, obtido {len(reader.pages)}"

            full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            assert "CARLOS EDUARDO MENDES FERREIRA" in full_text
            assert "SolBrasil Engenharia Fotovoltaica Ltda" in full_text
            assert "Resumo Executivo" in full_text
            assert "Escopo Técnico" in full_text
            assert "Lei 14.300" in full_text
            assert "8.078/1990" in full_text
            assert "13.709/2018" in full_text
            assert "INMETRO" in full_text
            assert "TERMO DE ACEITE" in full_text.upper()

            # 6. Salva identidade visual padrão da integradora no Perfil Técnico e valida herança automática
            brand_res = client.put(
                "/api/v1/profile/proposal-branding",
                json={
                    "proposal_type": "simple",
                    "design_template": "bold_energy",
                    "primary_color": "#14532D",
                    "accent_color": "#FACC15",
                    "highlight_color": "#16A34A",
                    "show_company_logo": True,
                },
            )
            assert brand_res.status_code == 200
            assert brand_res.json()["proposal_branding"]["design_template"] == "bold_energy"
            assert brand_res.json()["proposal_branding"]["proposal_type"] == "simple"

            # 7. Gera Proposta Simples (2 páginas exatas) com cores e design customizados + conformidade legal
            simple_pdf_res = client.post(
                f"/api/v1/projects/{pid}/proposal/pdf",
                json={
                    "proposal_type": "simple",
                    "design_template": "bold_energy",
                    "primary_color": "#7C2D12",
                    "accent_color": "#F59E0B",
                    "highlight_color": "#059669",
                    "show_company_logo": True,
                },
            )
            assert simple_pdf_res.status_code == 200
            assert simple_pdf_res.headers["X-Proposal-Filename"].startswith("Proposta_Simples_")
            simple_reader = PdfReader(io.BytesIO(simple_pdf_res.content))
            assert len(simple_reader.pages) == 2, f"Esperado 2 páginas na Proposta Simples, obtido {len(simple_reader.pages)}"
            simple_text = "\n".join(page.extract_text() or "" for page in simple_reader.pages)
            assert "8.078/1990" in simple_text
            assert "14.300/2022" in simple_text
            assert "140/2022" in simple_text
            assert "13.709/2018" in simple_text
            assert "TERMO DE ACEITE" in simple_text.upper()

            # 8. Valida demais templates de design (executive_clean e technical_classic) em modo detalhado (5 págs)
            for tpl, p_hex, a_hex, h_hex in (
                ("executive_clean", "#1E3A8A", "#0EA5E9", "#059669"),
                ("technical_classic", "#334155", "#EA580C", "#0D9488"),
            ):
                tpl_res = client.post(
                    f"/api/v1/projects/{pid}/proposal/pdf",
                    json={
                        "proposal_type": "detailed",
                        "design_template": tpl,
                        "primary_color": p_hex,
                        "accent_color": a_hex,
                        "highlight_color": h_hex,
                        "show_company_logo": False,
                    },
                )
                assert tpl_res.status_code == 200
                tpl_reader = PdfReader(io.BytesIO(tpl_res.content))
                assert len(tpl_reader.pages) == 5, f"Template {tpl} detalhado gerou {len(tpl_reader.pages)} páginas"
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()
