from __future__ import annotations

import io
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from _project_version import url_version_headers
from _proposal_fixture import TERMS, example_data, install_catalog, install_kit
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.services.financial_engine import (
    build_commercial_proposal_analysis,
    detect_solar_location,
    get_fio_b_transition_factor,
)
from app.services.invoice_extractor import generate_sample_invoice_pdf
from app.services.irradiation import DAYS_IN_MONTH, KEY
from app.services.pdf_service import _fmt_num, generate_commercial_proposal_pdf
from app.services.proposal_review import review_proposal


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


@pytest.mark.parametrize("manual", [False, True])
def test_commercial_proposal_financial_engine_and_pdf_generation(tmp_path: Path, monkeypatch, manual):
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
            assert all("Tier 1" not in item["brand"] for item in prop["equipment_scope"])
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

            url = f"/api/v1/projects/{pid}/proposal"
            # Uma simulação financeira e um preço por margem não conferem procedência ao kit.
            for denied in [client.get(url + "/pdf"), client.post(url + "/pdf", json=TERMS)]:
                assert denied.status_code == 422
                assert "módulo" in denied.text and "inversor" in denied.text and "catálogo" in denied.text
            # A partir da instalação do catálogo fictício o caminho positivo só usa a API.
            ids = install_catalog(test_engine, tmp_path, monkeypatch, module_registry=False)
            if manual:
                from _manual_module import module, sheet
                from hashlib import sha256
                from app.models.audit_log import AuditLog

                files = sheet()
                uploaded = client.post("/api/v1/equipment-library", data=module(), files=files)
                assert uploaded.status_code == 201, uploaded.text
                doc = uploaded.json()
                ids["module_doc_id"] = doc["id"]
                digest = sha256(files["datasheet_file"][1]).hexdigest()
                with TestingSessionLocal() as db:
                    log = db.query(AuditLog).filter_by(entidade_id=doc["id"], acao="CREATE_CUSTOM_EQUIPMENT").one()
                    assert log.usuario_id and log.timestamp and log.integrador_id == doc["integrador_id"]
                    assert log.detalhes == {"datasheet_sha256": digest}
            created = client.post(
                "/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    **ids, "client_name": ext["extracted"]["client_name"],
                    "installation_address": "Campinas - SP", "utility_company": "CPFL Paulista",
                    "connection_type": "Bifásico", "grid_voltage": "127/220", "tariff_brl_kwh": 0.98,
                    "consumption_history": [{"month": "JAN/26", "kwh": 820}],
                    "module_count_override": 12, "inverter_quantity": 1,
                },
            )
            assert created.status_code == 201
            project = created.json()
            pid = project["id"]
            url = f"/api/v1/projects/{pid}/proposal"
            pending = client.get(url + "/pdf")
            assert pending.status_code == 422
            assert "preço final" in pending.text and "modalidade" in pending.text
            assert "consultor" in pending.text and "garantia" in pending.text
            saved = client.put(url + "/config", headers=url_version_headers(client, url + "/config"), json=TERMS)
            assert saved.status_code == 200
            assert not saved.json()["export_issues"]
            assert "INMETRO do módulo" in saved.json()["export_warnings"][0]
            review = client.get(f"/api/v1/projects/{pid}/guided-flow").json()["revisao_final"]
            assert review["avisos_equipamentos"] == saved.json()["export_warnings"]
            assert not any(i["codigo"] == "CHK_INMETRO_DOCS" for i in review["pendencias"])
            for bad in ["Retorno garantido", "dividendos", "LUCRO certo", "Melhor que o CDI", "aprovação garantida"]:
                denied = client.post(url + "/pdf", json={"commercial_notes": bad})
                assert denied.status_code == 422 and "observações" in denied.text
            assert client.post(url + "/pdf", json={"offer_cash": False}).status_code == 422
            assert client.post(url + "/pdf", json={"sales_consultant": "   "}).status_code == 422
            # 5. Gera PDF A4 da Proposta Comercial e valida páginas e conteúdo textual
            pdf_res = client.post(f"/api/v1/projects/{pid}/proposal/pdf")
            assert pdf_res.status_code == 200, pdf_res.text[:500]
            assert pdf_res.headers["content-type"] == "application/pdf"
            assert pdf_res.content.startswith(b"%PDF-")
            assert len(pdf_res.content) > 20_000

            reader = PdfReader(io.BytesIO(pdf_res.content))
            assert len(reader.pages) == 6, f"Esperado 6 páginas A4 limpas, obtido {len(reader.pages)}"

            full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            assert "DEMO-LX-550" not in full_text and "DEMO-CX-6000" in full_text
            assert "CARLOS EDUARDO MENDES FERREIRA" in full_text
            assert "SolBrasil Engenharia Fotovoltaica Ltda" in full_text
            assert "Resumo Executivo" in full_text
            assert "Escopo Técnico" in full_text
            assert "Lei 14.300" in full_text
            assert "8.078/1990" in full_text
            assert "13.709/2018" in full_text
            assert "INMETRO" in full_text
            assert "TERMO DE ACEITE" in full_text.upper()

            pages = [" ".join(page.extract_text().split()) for page in reader.pages]
            analysis = saved.json()
            assert reader.metadata.title == f"Proposta comercial | {project['code']}"
            assert len(pdf_res.content) < 600_000
            for i, text in enumerate(pages, 1):
                assert project["code"] in text and analysis["valid_until_br"] in text
                assert f"Página {i} de 6" in text and len(text) > 150
                if "payback" in text.lower() or "25 anos" in text:
                    assert all(x in text for x in ("HSP", "PR", "Fio B", "Tarifa", "Degradação", "Reajuste"))
            assert "Iara Exemplo" in pages[0] and "Campinas" in pages[0]
            assert "payback" not in pages[0].lower()
            assert "6,60 kWp" in pages[1] and "24.750,00" in pages[1]
            assert f"{analysis['avg_monthly_savings_brl']:.2f}".replace(".", ",") in pages[1]
            assert analysis["simple_payback_label"] in pages[1]
            assert all(x in pages[2] for x in ("LX-550", "CX-6000", "550 Wp", "6 kW", "30,00 m²", "324 kg", "8 anos", "12 anos"))
            assert "Estimativa regional" in pages[3] and "NASA" not in full_text
            assert "Conservador" in pages[3] and "24.007,50" in pages[4]
            assert "Autorização de vistoria" in pages[5]
            assert "aprovação é da concessionária" in pages[5]
            assert not any(term in full_text.lower() for term in (
                "autosolar", "dividendos", "lucro certo", "garantido", "financiamento", "cartão", "árvores", "tier 1",
            ))

            if manual:
                from app.services import equipment_library as library
                assert "cadastrado pelo integrador" in pages[2].lower()
                with TestingSessionLocal() as db:
                    p = db.get(Project, pid)
                    bundle = library.build_datasheets_and_inmetro_bundle_pdf(p, *library.match_project_equipment_docs(db, p))
                    assert "Ficha sintetica MAN-LX-550" in " ".join(
                        page.extract_text() for page in PdfReader(io.BytesIO(bundle)).pages)
                from app.models.equipment_document import EquipmentDocument
                with TestingSessionLocal() as db:
                    record = db.get(EquipmentDocument, doc["id"])
                    record.model_name = ""
                    db.commit()
                    denied = client.get(url + "/pdf")
                    assert denied.status_code == 422 and "código" in denied.text.lower()
                    record.model_name = doc["model_name"]
                    db.commit()
                for raw in (None, files["datasheet_file"][1] + b"changed"):
                    monkeypatch.setattr(library, "_read_equipment_asset_bytes", lambda _: raw)
                    # A consulta usa metadados. Ambas as emissões conferem o PDF privado.
                    current = client.get(url)
                    assert current.status_code == 200
                    denied = client.get(url + "/pdf")
                    assert denied.status_code == 422 and "datasheet" in denied.text.lower()
                    contract = client.post(
                        url + "/contract/pdf", headers={"X-Requested-With": "XMLHttpRequest"},
                        json={"project_versao": current.json()["project_versao"]},
                    )
                    assert contract.status_code == 422 and "datasheet" in contract.text.lower(), contract.text[:300]
                return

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

            # 7. Gera Proposta Simples (5 páginas exatas) com cores e design customizados + conformidade legal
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
            assert simple_pdf_res.status_code == 200, simple_pdf_res.text[:500]
            assert simple_pdf_res.headers["X-Proposal-Filename"].startswith("Proposta_Simples_")
            simple_reader = PdfReader(io.BytesIO(simple_pdf_res.content))
            assert len(simple_reader.pages) == 5, f"Esperado 5 páginas na Proposta Simples, obtido {len(simple_reader.pages)}"
            simple_text = "\n".join(page.extract_text() or "" for page in simple_reader.pages)
            assert "8.078/1990" in simple_text
            assert "14.300/2022" in simple_text
            assert "140/2022" in simple_text
            assert "13.709/2018" in simple_text
            assert "TERMO DE ACEITE" in simple_text.upper()

            # 8. Os identificadores de layout legados continuam aceitos com papel claro.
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
                assert len(tpl_reader.pages) == 6, f"Template {tpl} detalhado gerou {len(tpl_reader.pages)} páginas"

            # Aplicar o orçamento de Equipamentos substitui o preço anterior sem redigitação.
            bom = client.post(f"/api/v1/bom/{pid}/preview").json()["bom"]
            config = bom["config"]
            config["lines"] = {
                row["chave"]: {"preco_unitario": 1000 if row["subcategoria"] == "module" else 250}
                for row in bom["items"]
            }
            project_url = f"/api/v1/projects/{pid}"
            updated = client.patch(project_url, headers=url_version_headers(client, project_url), json={"bom": config})
            assert updated.status_code == 200
            price = updated.json()["project_price_brl"]
            assert price != TERMS["final_price_brl"]
            refreshed = client.get(url + "/pdf")
            assert refreshed.status_code == 200, refreshed.text[:350]
            refreshed_text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(refreshed.content)).pages)
            assert _fmt_num(price, 2) in refreshed_text and "24.750,00" not in refreshed_text
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()


@pytest.fixture
def commercial_case(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            p = Project(
                client_name="Exemplo", code="DEMO", utility_company="CPFL Paulista", connection_type="Bifásico",
                integrador_id="DEMO", installation_address="Campinas - SP",
            )
            db.add(p)
            db.commit()
            install_kit(engine, p.id, tmp_path, monkeypatch)
            db.refresh(p)
            example_data(p)
            profile = TechnicalProfile(
                company_name="Aurora Engenharia | Empresa fictícia", phone="(00) 00000-0000",
                proposal_branding={"accent_color": "#087C73"},
            )
            yield db, p, profile
    finally:
        engine.dispose()


def _render_case(db, project, profile):
    analysis = build_commercial_proposal_analysis(project, profile=profile)
    kit = review_proposal(db, project, profile, analysis)
    assert not analysis.export_issues
    conservative = None
    if analysis.downside_pct:
        conservative = build_commercial_proposal_analysis(
            project, profile=profile, generation_reduction_pct=analysis.downside_pct,
        )
    return generate_commercial_proposal_pdf(project, profile, analysis, kit, conservative)


@pytest.mark.parametrize("mode, count", [("simple", 5), ("detailed", 6)])
def test_fictional_offer_text_numbers_and_light_paper(commercial_case, tmp_path, mode, count):
    db, project, profile = commercial_case
    project.proposal_config = dict(project.proposal_config, proposal_type=mode)
    pdf = _render_case(db, project, profile)
    path = tmp_path / f"proposta-{mode}.pdf"
    path.write_bytes(pdf)
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == count
    assert reader.root_object["/MarkInfo"]["/Marked"]
    assert "/StructTreeRoot" in reader.root_object
    text = " ".join(" ".join(page.extract_text().split()) for page in reader.pages)
    assert "DADOS FICTÍCIOS" in text and "DEMO-026" in text and "Marina Exemplo" in text
    assert "NASA POWER" in text and "série fictícia" in text
    assert "48 parcelas" in text and "36 parcelas" not in text and "Cartão" not in text
    assert "24.007,50" in text and "24.750,00" in text
    # Cálculo independente a partir do kit, PR e das doze leituras fictícias.
    hsp = project.homologation_config[KEY]["data"]["monthly"]
    generation = [12 * 550 / 1000 * .80 * h * d for h, d in zip(hsp, DAYS_IN_MONTH, strict=True)]
    assert _fmt_num(round(sum(generation)), 0) + " kWh/ano" in text
    assert _fmt_num(sum(generation) / 12, 1) + " kWh/mês" in text
    assert "80%" in text and "35%" in text and "0,98/kWh" in text
    assert all(abs(float(page.mediabox.width) - 595.28) < .1 and
               abs(float(page.mediabox.height) - 841.89) < .1 for page in reader.pages)
    subprocess.run(["pdftoppm", "-scale-to", "480", "-png", str(path), str(tmp_path / "folha")], check=True)
    pages = sorted(tmp_path.glob("folha-*.png"))
    assert len(pages) == count
    for png in pages:
        with Image.open(png) as page:
            pixels = page.convert("L")
            assert sum(pixels.histogram()[220:]) > .80 * page.width * page.height
            assert pixels.getpixel((1, 1)) == 255


def test_only_catalog_model_and_matching_power_can_be_offered(commercial_case, tmp_path):
    db, project, profile = commercial_case
    def issues():
        a = build_commercial_proposal_analysis(project, profile=profile)
        review_proposal(db, project, profile, a)
        return " ".join(a.export_issues)
    assert not issues()
    project.sizing_details["module_brand"] = ""
    assert "fabricante" in issues()
    project.sizing_details["module_brand"] = "Lume Demo"
    project.sizing_details["module_model"] += " PLUS"
    assert "modelo exato" in issues()
    project.sizing_details["module_model"] = project.sizing_details["module_model"].removesuffix(" PLUS")
    project.module_count += 1
    assert "Potência" in issues()
    project.module_count -= 1
    profile.phone = ""
    assert "telefone" in issues()
    profile.phone = "(00) 00000-0000"
    project.grid_voltage = ""
    assert "tensão" in issues()
    project.grid_voltage = "127/220"
    assert not issues()
    (tmp_path / "catalogo-ficticio" / "official_module.pdf").write_bytes(b"%PDF-alterado")
    assert "módulo" in issues()


@pytest.mark.parametrize("problem", ["module_registry", "inverter_registry", "sku", "sheet", "suffix"])
def test_offer_checks_sheet_identity_and_registry_separately(commercial_case, tmp_path, problem):
    from app.services import equipment_library as library

    db, project, profile = commercial_case
    mod, inv = library.match_project_equipment_docs(db, project)
    assert library.equipment_documents_linked(project, mod, inv) == (True, True)
    a = build_commercial_proposal_analysis(project, profile=profile)
    review_proposal(db, project, profile, a)
    assert not a.export_issues and not a.export_warnings
    folder = tmp_path / "catalogo-ficticio"
    if problem == "sku":
        library.ALL_SYNCED_EQUIPMENT[0]["provenance"]["sku"] = ""
    elif problem == "suffix":
        library.ALL_SYNCED_EQUIPMENT[0]["provenance"]["modelo"] += "-PLUS"
    elif problem == "sheet":
        (folder / "official_module.pdf").unlink()
    else:
        (folder / f"inmetro_consulta_{problem.split('_')[0]}.pdf").write_bytes(b"%PDF-adulterado")
    kit = review_proposal(db, project, profile, a)
    if problem == "module_registry":
        assert not a.export_issues and "INMETRO do módulo" in a.export_warnings[0]
        assert not kit[0].registry and kit[1].registry
        assert library.equipment_documents_linked(project, mod, inv) == (True, True)
        card = library.equipment_response(mod)
        assert not card.inmetro_url and not card.inmetro_registry
        assert card.specs_json["inmetro_warning"] == a.export_warnings[0]
        pdf = PdfReader(io.BytesIO(_render_case(db, project, profile)))
        assert "DEMO-LX-550" not in pdf.pages[2].extract_text()
        bundle = PdfReader(io.BytesIO(library.build_datasheets_and_inmetro_bundle_pdf(project, mod, inv)))
        assert len(bundle.pages) == 4
        assert "INMETRO do módulo" in bundle.pages[0].extract_text()
        assert "LX-550 - official" in bundle.pages[1].extract_text()
        assert "CX-6000 - inmetro_consulta" in bundle.pages[-1].extract_text()
    elif problem == "inverter_registry":
        assert any("inversor" in msg and "INMETRO" in msg for msg in a.export_issues)
        assert library.equipment_documents_linked(project, mod, inv) == (True, False)
    else:
        assert any("módulo" in msg and "ficha" in msg for msg in a.export_issues)
        assert library.equipment_documents_linked(project, mod, inv) == (False, True)


def test_complete_budget_grid_zero_price_and_exclusions(commercial_case):
    db, project, profile = commercial_case
    from app.schemas.bom import FIELDS
    s = project.sizing_details
    rows = [
        dict(
            chave=f"{role}:{s['selected_' + role + '_doc_id']}", categoria="Geração",
            subcategoria=role, descricao=s[role + "_model"], modelo=s[role + "_model"],
            fabricante="Lume Demo", quantidade=qty, unidade="un", especificacoes_json={power: value},
            incluir_na_proposta=True,
        )
        for role, qty, power, value in [("module", 12, "power_wp", 550), ("inverter", 1, "power_kw", 6)]
    ]
    rows.append(dict(subcategoria="freight", descricao="Frete", incluir_na_proposta=False))
    values = {k: field["default"] for k, field in FIELDS.items()}
    values.update(roof="Carport", zero=True, pr=80, simultaneity=35)
    s["bom"] = dict(
        items=rows, values=values, config={}, totals=dict(cost=900, final=1000, unpriced=0),
    )
    project.proposal_config.update(offer_cash=False, finance_months=None, card_terms="Duas parcelas sem juros")
    pdf = _render_case(db, project, profile)
    text = " ".join(" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(pdf)).pages)
    assert all(t in text for t in ("Carport", "Exclusões", "Frete", "1.000,00", "Grid Zero", "Duas parcelas"))
    assert all(t not in text for t in ("24.750,00", "CRESESB", "GD II", "À vista", "Financiamento"))


def test_legacy_cover_and_unrecovered_investment(commercial_case):
    db, project, profile = commercial_case
    project.proposal_config.update(
        proposal_title="Sistema Fotovoltaico Conectado à Rede — 3,55 kWp",
        final_price_brl=5000000, offer_cash=True, finance_months=None,
        downside_pct=None, commercial_notes="", cash_discount_percent=0,
    )
    a = build_commercial_proposal_analysis(project, profile=profile)
    assert "3,55 kWp" not in a.proposal_title
    assert a.simple_payback_years is None
    pdf = _render_case(db, project, profile)
    text = " ".join(" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(pdf)).pages)
    assert "Não atingido em 25 anos" in text
    assert "3,55 kWp" not in text and "Conservador" not in text and "Observações comerciais" not in text


def test_proposal_rejects_array_above_inverter_datasheet(commercial_case):
    db, project, profile = commercial_case
    project.module_count = 18
    project.system_power_kwp = 9.9
    project.sizing_details.update(module_count=18, system_power_kwp=9.9)
    analysis = build_commercial_proposal_analysis(project, profile=profile)
    review_proposal(db, project, profile, analysis)
    assert any("máximo CC" in issue for issue in analysis.export_issues)


def test_fio_b_follows_issue_date_in_brasilia(commercial_case, monkeypatch):
    from datetime import datetime, timezone
    from app.services import financial_engine

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 1, 1, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(financial_engine, "datetime", Clock)
    _, project, profile = commercial_case
    analysis = build_commercial_proposal_analysis(project, profile=profile)
    assert analysis.generated_at_br == "31/12/2026"
    assert analysis.valid_until_br == "20/01/2027"
    assert analysis.base_year == 2026 and analysis.fio_b_year1_transition_pct == 60


def test_proposal_company_identity_and_named_missing_fields(commercial_case, monkeypatch):
    import base64
    from app.services import pdf_service

    db, project, profile = commercial_case
    profile.integrador_id = project.integrador_id
    profile.logo_url = "logo-sintetico"
    profile.proposal_branding = {
        "primary_color": "#301060", "accent_color": "#FAC310", "highlight_color": "#124734",
    }
    image = "data:image/png;base64," + base64.b64encode(_make_transparent_png()).decode()

    def private_logo(ref, tenant):
        assert (ref, tenant) == ("logo-sintetico", project.integrador_id)
        return image

    monkeypatch.setattr(pdf_service, "_load_upload_as_data_uri", private_logo)
    analysis = build_commercial_proposal_analysis(project, profile=profile)
    products = review_proposal(db, project, profile, analysis)
    html = pdf_service._render_proposal_html(project, profile, analysis, products)
    assert image in html
    assert "--primary: #301060" in html and "--accent: #FAC310" in html and "--ink: #124734" in html
    assert "background: white" in html and "autosolar" not in html.lower()
    pdf = PdfReader(io.BytesIO(_render_case(db, project, profile)))
    cover = " ".join(pdf.pages[0].extract_text().split())
    assert profile.company_name in cover and profile.phone in cover
    assert len(pdf.pages[0].images) >= 1
    assert "autosolar" not in str(pdf.metadata).lower()
    analysis.branding.show_company_logo = False
    assert image not in pdf_service._render_proposal_html(project, profile, analysis, products)
    profile.company_name = ""
    profile.phone = ""
    analysis.included_services = ""
    review_proposal(db, project, profile, analysis)
    for field in ("nome da integradora", "telefone de contato", "serviços inclusos"):
        assert any(field in issue for issue in analysis.export_issues)
