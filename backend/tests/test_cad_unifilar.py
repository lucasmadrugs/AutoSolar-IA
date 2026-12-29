from __future__ import annotations

import io
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.services.invoice_extractor import generate_sample_invoice_pdf

EXPECTED_LAYERS = {
    "0-BORDA",
    "1-CARIMBO",
    "2-CABOS-CC",
    "3-CABOS-CA",
    "4-EQUIPAMENTOS",
    "5-PROTECOES",
    "6-TEXTOS",
}


def test_cad_unifilar_modes_layers_utilities_and_dxf_validity(tmp_path: Path):
    test_db_path = tmp_path / "test_cad.db"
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
                        "email": "cad@solbrasil.com.br",
                        "password": "Solar@2026",
                    },
            )
            assert _reg.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(test_engine, _reg.json()["user"]["integrador_id"])
            client.put(
                "/api/v1/profile",
                json={
                    "company_name": "SolBrasil Engenharia Fotovoltaica Ltda",
                    "cnpj": "41.829.310/0001-52",
                    "phone": "(19) 99812-4400",
                    "address": "Av. Norte-Sul, 1200 - Campinas/SP",
                    "engineer_name": "Eng. Lucas Madruga",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP 5069184210",
                    "rnp": "2614987321",
                },
            )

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

            # 1. Modo Completo — CPFL (GED 13)
            prev_complete = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/preview",
                json={"mode": "complete", "sheet_format": "A3"},
            )
            assert prev_complete.status_code == 200
            pc = prev_complete.json()
            assert pc["mode"] == "complete"
            assert pc["utility_company"] == "CPFL Paulista"
            assert "GED 13" in pc["norm_code"]
            assert "<svg" in pc["svg_preview"]
            assert len(pc["strings"]) >= 2
            assert {l["name"] for l in pc["layers"]} == EXPECTED_LAYERS

            # Baixa e valida arquivo DXF nativo com ezdxf.read()
            dxf_res = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/dxf",
                json={"mode": "complete", "sheet_format": "A3"},
            )
            assert dxf_res.status_code == 200
            assert dxf_res.headers["content-type"] == "application/dxf"
            dxf_text = dxf_res.content.decode("utf-8")
            loaded_doc = ezdxf.read(io.StringIO(dxf_text))

            doc_layers = {layer.dxf.name for layer in loaded_doc.layers}
            assert EXPECTED_LAYERS.issubset(doc_layers)

            msp = loaded_doc.modelspace()
            used_layers = {e.dxf.layer for e in msp}
            assert EXPECTED_LAYERS.issubset(used_layers)

            all_texts = [e.dxf.text for e in msp.query("TEXT")]
            joined_texts = "\n".join(all_texts)
            assert "CARLOS EDUARDO MENDES FERREIRA" in joined_texts
            assert "SolBrasil Engenharia" in joined_texts
            assert "Eng. Lucas Madruga" in joined_texts
            assert "CREA-SP 5069184210" in joined_texts
            assert "GED 13" in joined_texts
            assert "STRING BOX CC" in joined_texts
            assert "MALHA DE ATERRAMENTO PE" in joined_texts

            # 2. Modo Simplificado — Enel SP (opção explícita de seccionadora visível CA)
            dxf_enel = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/dxf",
                json={"mode": "simplified", "sheet_format": "A3", "utility_override": "Enel SP", "force_visible_ac_disconnect": True},
            )
            assert dxf_enel.status_code == 200
            doc_enel = ezdxf.read(io.StringIO(dxf_enel.content.decode("utf-8")))
            enel_texts = "\n".join(e.dxf.text for e in doc_enel.modelspace().query("TEXT"))
            assert "ENEL" in enel_texts.upper()
            assert "SECC. VISÍVEL CA" in enel_texts

            # 3. Cemig — a referência cadastrada não valida o modelo universal.
            dxf_cemig = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/dxf",
                json={"mode": "complete", "sheet_format": "A4", "utility_override": "Cemig"},
            )
            assert dxf_cemig.status_code == 200
            doc_cemig = ezdxf.read(io.StringIO(dxf_cemig.content.decode("utf-8")))
            cemig_texts = "\n".join(e.dxf.text for e in doc_cemig.modelspace().query("TEXT"))
            assert dxf_cemig.headers["X-Cad-Utility-Slug"] == "cemig-d"
            assert dxf_cemig.headers["X-Cad-Evidence"] == "pendente_documento"
            assert doc_cemig.ezdxf_metadata()["tipo_evidencia"] == "pendente_documento"
            assert "REFERÊNCIA CADASTRADA: ND-5.30  |  PROJETO:" in cemig_texts
            assert "NOTAS NÃO VALIDADAS" in cemig_texts
            assert "DPG" in cemig_texts
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir
        test_engine.dispose()
