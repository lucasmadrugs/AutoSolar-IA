from __future__ import annotations

import io
import zipfile
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.services.invoice_extractor import generate_sample_invoice_pdf

from app.services.utility_modules.cpfl_gd import FILES as CPFL_FILES, PORTAL_MIRROR_PDF
from _project_version import url_version_headers

EXPECTED_ZIP_FILES = {
    CPFL_FILES["anexo_e"],
    CPFL_FILES["anexo_f"],
    CPFL_FILES["anexo_g1"],
    PORTAL_MIRROR_PDF,
    "03_Diagrama_Unifilar.dxf",
    "03_Diagrama_Unifilar.pdf",
    "05_Datasheets_e_Inmetro.pdf",
    "07_Placa_Advertencia_Padrao.pdf",
    "00_Pendencias.txt",
}


def _make_png_bytes(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (320, 200), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_homologation_memorial_checklist_library_zip_and_unified_pdf(tmp_path: Path):
    test_db_path = tmp_path / "test_homologation.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    original_upload_dir = settings.upload_dir
    original_private_dir = settings.private_storage_dir
    original_equip_dir = settings.equipment_assets_dir
    settings.upload_dir = str(tmp_path / "uploads")
    settings.private_storage_dir = str(tmp_path / "private_storage")
    settings.equipment_assets_dir = str(tmp_path / "equipamentos")

    # O lifespan usa a fábrica da aplicação. Prepare também o banco isolado da dependência.
    from app.services.equipment_library import ensure_default_equipment_library
    with TestingSessionLocal() as setup:
        ensure_default_equipment_library(setup)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            reg_res = client.post(
                "/api/v1/auth/register",
                headers={"X-Declaracao": "privacidade-v1"},
                json={
                    "nome_empresa": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-09",
                    "nome_usuario": "Eng. Lucas Madruga",
                    "email": "homologacao@solbrasil.com.br",
                    "password": "Solar@2026",
                },
            )
            assert reg_res.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(test_engine, reg_res.json()['user']['integrador_id'])

            # 1. Configura Perfil Técnico completo com assinatura digitalizada
            profile_res = client.put(
                "/api/v1/profile",
                json={
                    "company_name": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-09",
                    "phone": "(19) 99812-4400",
                    "address": "Av. Norte-Sul, 1200 - Campinas/SP",
                    "engineer_name": "Eng. Lucas Madruga",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP 5069184210",
                    "rnp": "2614987321",
                },
            )
            assert profile_res.status_code == 200

            sig_res = client.post(
                "/api/v1/profile/upload/signature",
                files={"file": ("assinatura.png", _make_png_bytes((15, 23, 42)), "image/png")},
            )
            assert sig_res.status_code == 200

            # 2. Testa Biblioteca de Datasheets e Certificados INMETRO
            lib_list = client.get("/api/v1/equipment-library")
            assert lib_list.status_code == 200
            initial_docs = lib_list.json()
            assert len(initial_docs) >= 7
            assert all(not d["inmetro_url"] or "inmetro_consulta_" in d["inmetro_url"] for d in initial_docs)
            assert any(d["category"] == "inverter" and d["datasheet_url"] for d in initial_docs)

            sample_pdf, _ = generate_sample_invoice_pdf("cpfl_residencial")
            from _manual_module import specs
            created_doc_res = client.post(
                "/api/v1/equipment-library",
                data={
                    "category": "module",
                    "brand": "WEG Solar",
                    "model_name": "WEG-FICTICIO-575",
                    "power_label": "575 Wp",
                    "specs_json": specs(575),
                    "inmetro_registry": "009911/2025 — Portaria INMETRO 140/2022",
                },
                files={
                    "datasheet_file": ("weg_575_datasheet.pdf", sample_pdf, "application/pdf"),
                    "inmetro_file": ("weg_575_inmetro.pdf", sample_pdf, "application/pdf"),
                },
            )
            assert created_doc_res.status_code == 201
            created_doc = created_doc_res.json()
            assert created_doc["datasheet_filename"]
            assert created_doc["inmetro_filename"]
            assert "/api/v1/storage/asset?key=" in created_doc["datasheet_url"]

            # 3. Cria projeto a partir de fatura CPFL (Bifásico, 5,55 kWp / Inversor 5,0 kW)
            ext = client.post(
                "/api/v1/extraction/invoice",
                headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
                files={"file": ("fatura_cpfl.pdf", sample_pdf, "application/pdf")},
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
                    "module_count_override": 10,  # Fixar 5,55 kWp para o ensaio de P_disp.
                    "field_provenance": ext["field_provenance"],
                    "attachments": [ext["attachment"]],
                },
            ).json()
            pid = project["id"]

            # 4. Consulta inicial de Homologação (Checklist e Memória de Cálculo)
            hom_res = client.get(f"/api/v1/projects/{pid}/homologation")
            assert hom_res.status_code == 200
            hom = hom_res.json()
            assert hom["utility_company"] == "CPFL Paulista"
            assert "GED 13" in hom["norm_code"]
            assert hom["calculations"]["power_within_limit"] is True
            assert hom["calculations"]["voc_within_limit"] is True
            assert hom["calculations"]["dc_voltage_drop_pct"] <= 2.0
            assert hom["calculations"]["ac_voltage_drop_pct"] <= 2.0
            assert hom["has_blocking_errors"] is False
            assert hom["linked_module_doc"] is None
            assert hom["linked_inverter_doc"] is None
            assert any(c["code"] == "INMETRO_DOCS" and c["status"] == "warning"
                       and "Modelo não verificado" in c["detail"] for c in hom["checklist"])
            assert len(hom["package_files"]) == 7
            pkg_names = {item["filename"] for item in hom["package_files"]}
            assert "06_Procuracao_Cliente.pdf" not in pkg_names
            assert "02_Memorial_Descritivo_Tecnico.pdf" not in pkg_names
            assert CPFL_FILES["anexo_f"] in pkg_names

            # 5. Testa Checklist Anti-Reprovação: Disjuntor 20A (P_disp = 4,4 kW < 5,0 kW) + Rateio != 100%
            bad_preview = client.post(
                f"/api/v1/projects/{pid}/homologation/preview",
                json={
                    "uc_number": "400981234",
                    "consumer_class": "B1 — Residencial",
                    "subgroup": "Grupo B — Baixa Tensão",
                    "entrance_breaker_a": 20,
                    "dc_cable_distance_m": 12.0,
                    "ac_cable_distance_m": 15.0,
                    "min_ambient_temp_c": 5.0,
                    "remote_self_consumption": True,
                    "credit_allocations": [
                        {"uc_number": "400981235", "holder_name": "Carlos Filho", "address": "Campinas/SP", "percentage": 75.0}
                    ],
                },
            )
            assert bad_preview.status_code == 200
            bad_data = bad_preview.json()
            assert bad_data["has_blocking_errors"] is True
            assert bad_data["calculations"]["power_within_limit"] is False
            checks_by_code = {c["code"]: c for c in bad_data["checklist"]}
            assert checks_by_code["POWER_LIMIT"]["status"] == "error"
            assert checks_by_code["CREDIT_ALLOCATION"]["status"] == "error"

            # 6. Salva configuração válida com Autoconsumo Remoto = 100% + Upload das 2 fotos
            photo1 = client.post(
                f"/api/v1/projects/{pid}/homologation/photo/entrance_photo", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/photo/entrance_photo"),
                files={"file": ("padrao_entrada.png", _make_png_bytes((245, 158, 11)), "image/png")},
            )
            assert photo1.status_code == 200
            photo2 = client.post(
                f"/api/v1/projects/{pid}/homologation/photo/breaker_photo", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/photo/breaker_photo"),
                files={"file": ("disjuntor_geral.png", _make_png_bytes((16, 185, 129)), "image/png")},
            )
            assert photo2.status_code == 200

            saved_cfg = client.put(
                f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
                json={
                    "uc_number": "400981234",
                    "consumer_class": "B1 — Residencial",
                    "subgroup": "Grupo B — Baixa Tensão",
                    "entrance_breaker_a": 63,
                    "dc_cable_distance_m": 14.0,
                    "ac_cable_distance_m": 18.0,
                    "min_ambient_temp_c": 5.0,
                    "remote_self_consumption": True,
                    "credit_allocations": [
                        {"uc_number": "400981235", "holder_name": "Carlos Eduardo (Casa Praia)", "address": "Ubatuba/SP", "percentage": 60.0},
                        {"uc_number": "400981236", "holder_name": "Escritório Mendes", "address": "Campinas/SP", "percentage": 40.0},
                    ],
                    "entrance_photo_url": photo1.json()["file_url"],
                    "breaker_photo_url": photo2.json()["file_url"],
                },
            )
            assert saved_cfg.status_code == 200
            saved_data = saved_cfg.json()
            assert saved_data["has_blocking_errors"] is False
            assert saved_data["credit_allocation_sum_pct"] == 100.0
            saved_checks = {c["code"]: c for c in saved_data["checklist"]}
            assert saved_checks["SITE_PHOTOS"]["status"] == "ok"
            assert saved_checks["CREDIT_ALLOCATION"]["status"] == "ok"

            # 7. Valida Memorial Descritivo PDF (4 páginas A4 com memória de cálculo completa)
            mem_res = client.post(f"/api/v1/projects/{pid}/homologation/document/memorial")
            assert mem_res.status_code == 200
            assert mem_res.headers["content-type"] == "application/pdf"
            mem_reader = PdfReader(io.BytesIO(mem_res.content))
            assert len(mem_reader.pages) == 4
            mem_text = "\n".join(p.extract_text() or "" for p in mem_reader.pages)
            assert "MEMORIAL DESCRITIVO" in mem_text.upper()
            assert "Voc,max" in mem_text
            assert "NBR 16690" in mem_text
            assert "GED 13" in mem_text
            assert "400981234" in mem_text

            # 8. Valida Formulário de Solicitação de Acesso (inclui Rateio de Créditos 100%)
            form_res = client.post(f"/api/v1/projects/{pid}/homologation/document/access_form")
            assert form_res.status_code == 200
            form_text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(form_res.content)).pages)
            assert "RATEIO DE CRÉDITOS" in form_text.upper()
            assert "400981235" in form_text
            assert "100,0%" in form_text

            # 9. Valida Procuração, Placa de Advertência (1 pág exata) e Bundle de Datasheets/INMETRO
            for doc_key in ("procuracao", "plaque", "datasheets"):
                doc_res = client.post(f"/api/v1/projects/{pid}/homologation/document/{doc_key}")
                assert doc_res.status_code == 200
                pages = PdfReader(io.BytesIO(doc_res.content)).pages
                if doc_key == "plaque":
                    assert len(pages) == 1
                else:
                    assert len(pages) >= 1

            # 10. Valida Dossiê Completo (.ZIP) com todos os 7 arquivos padronizados (sem procuração quando solicitante = titular)
            zip_res = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers={"X-Declaracao": "revisao-tecnica-v1"})
            assert zip_res.status_code == 200
            assert zip_res.headers["content-type"] == "application/zip"
            with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
                names = set(zf.namelist())
                assert "06_Procuracao_Cliente.pdf" not in names
                assert names == EXPECTED_ZIP_FILES | {"00_Manifesto_Dossie.json"}

                # Valida DXF dentro do ZIP com ezdxf
                dxf_text = zf.read("03_Diagrama_Unifilar.dxf").decode("utf-8")
                dxf_doc = ezdxf.read(io.StringIO(dxf_text))
                assert len(list(dxf_doc.modelspace())) > 20

                # Conta páginas reais dos PDFs dentro do ZIP
                zip_pdf_pages = 0
                for fname in sorted(EXPECTED_ZIP_FILES):
                    if fname.endswith(".pdf"):
                        r = PdfReader(io.BytesIO(zf.read(fname)))
                        assert len(r.pages) >= 1
                        zip_pdf_pages += len(r.pages)

            # 11. Valida Dossiê Unificado (PDF Único) com capa + índice paginado exato
            unified_res = client.post(f"/api/v1/projects/{pid}/homologation/dossier/unified-pdf", headers={"X-Declaracao": "revisao-tecnica-v1"})
            assert unified_res.status_code == 200
            assert unified_res.headers["content-type"] == "application/pdf"
            unified_reader = PdfReader(io.BytesIO(unified_res.content))
            # Capa/Índice (1 pág) + soma exata de todas as páginas dos PDFs
            assert len(unified_reader.pages) == 1 + zip_pdf_pages
            cover_text = unified_reader.pages[0].extract_text() or ""
            assert "DOSSIÊ CONSOLIDADO VIA AUTOSOLAR IA" in cover_text.upper()
            assert "ÍNDICE PAGINADO" in cover_text.upper()
            assert f"Total: {1 + zip_pdf_pages} páginas" in cover_text

            # 12. Remove documento customizado criado na biblioteca
            del_res = client.delete(f"/api/v1/equipment-library/{created_doc['id']}")
            assert del_res.status_code == 204
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        settings.equipment_assets_dir = original_equip_dir
        test_engine.dispose()


def test_unified_dossier_with_nullable_client_document_and_minimal_profile(tmp_path: Path) -> None:
    """Regressão: garante geração 200 OK do Dossiê Unificado mesmo sem CPF/CNPJ preenchido ou perfil completo."""
    db_file = tmp_path / "test_homologation_nullable.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    original_private_dir = settings.private_storage_dir
    original_equip_dir = settings.equipment_assets_dir
    settings.private_storage_dir = str(tmp_path / "private_storage")
    settings.equipment_assets_dir = str(tmp_path / "equipamentos")
    Path(settings.private_storage_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.equipment_assets_dir).mkdir(parents=True, exist_ok=True)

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
                    "nome_empresa": "Solar Minimalista Teste",
                    "cnpj": "22.333.444/0001-81",
                    "nome_usuario": "Eng. Teste",
                    "email": "minimalista@autosolar.test",
                    "password": "SenhaSegura!2026",
                },
            )
            assert reg.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(test_engine, reg.json()['user']['integrador_id'])

            create_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Cliente Sem Documento",
                    "client_document": "",
                    "installation_address": "Rua das Flores, 10 - Campinas/SP",
                    "utility_company": "CPFL Paulista",
                    "connection_type": "Monofásico",
                    "tariff_brl_kwh": 0.92,
                    "consumption_history": [{"month": "Jan/26", "kwh": 450}],
                    "module_power_wp": 555,
                },
            )
            assert create_res.status_code == 201
            pid = create_res.json()["id"]

            # Simula registro legado com client_document=None direto no banco
            from app.models.project import Project

            db = TestingSessionLocal()
            try:
                proj = db.get(Project, pid)
                assert proj is not None
                proj.client_document = None
                db.commit()
            finally:
                db.close()

            unified_res = client.post(f"/api/v1/projects/{pid}/homologation/dossier/unified-pdf", headers={"X-Declaracao": "revisao-tecnica-v1"}, json={})
            assert unified_res.status_code == 200, unified_res.text
            assert unified_res.content.startswith(b"%PDF-")
            reader = PdfReader(io.BytesIO(unified_res.content))
            # Anexos E/F oficiais são .docx/.xlsx editáveis no ZIP; o PDF unificado inclui 08_Espelho_Portal_Servico60_CPFL.pdf.
            assert len(reader.pages) >= 6
            assert reader.metadata["/ArtEstado"] == "ausente"
            assert reader.metadata["/ArtSHA256"] == ""
    finally:
        app.dependency_overrides.clear()
        settings.private_storage_dir = original_private_dir
        settings.equipment_assets_dir = original_equip_dir
        test_engine.dispose()

