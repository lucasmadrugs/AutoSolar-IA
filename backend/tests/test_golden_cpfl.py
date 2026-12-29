"""Projetos dourados — Grupo CPFL Energia (GED 15303 v13.0 / GED 13 v46.0 tab. conf. v44.0 / GED 15578)."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from uuid import uuid4

import ezdxf
import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.services.equipment_library import ensure_default_equipment_library
from app.services.utility_modules.cpfl_gd import FILES
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


@pytest.fixture
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/golden_cpfl.db", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def get_session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
        patch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
        patch.setitem(app.dependency_overrides, database.get_db, get_session)
        with Session(engine) as db:
            ensure_default_equipment_library(db)
        c = TestClient(app)
        res = c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "CPFL Golden Engenharia",
                "nome_usuario": "Eng. CPFL",
                "email": f"cpfl-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201
        prof = c.put(
            "/api/v1/profile",
            json={
                "company_name": "CPFL Golden Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(19) 99999-0000",
                "address": "Campinas - SP",
                "engineer_name": "Eng. CPFL",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506999111",
                "rnp": "2614000999",
            },
        )
        assert prof.status_code == 200
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()['user']['integrador_id'])
        yield c
        c.close()
    engine.dispose()


def _create_cpfl(client: TestClient, *, utility: str = "CPFL Paulista", connection: str = "Bifásico", modules: int = 8, kwh: int = 480) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente CPFL Dourado",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Brasil, 500 - Campinas - SP 13000-000",
            "utility_company": utility,
            "connection_type": connection,
            "tariff_brl_kwh": 0.92,
            "consumption_history": [{"month": "JAN/26", "kwh": kwh}],
            "module_count_override": modules,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_golden_cpfl_official_templates_e_f_replace_memorial_and_hide_g(client: TestClient):
    """Dourado CPFL 1: E e F oficiais preenchidos (F substitui memorial genérico); G some sem beneficiárias."""
    proj = _create_cpfl(client, connection="Bifásico", modules=8, kwh=450)
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400981234",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
            "remote_self_consumption": False,
            "credit_allocations": [],
        },
    )
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"cpfl_categoria_ged13": "B1", "cpfl_tipo_atendimento": "Aéreo"}},
    )

    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["manifesto"]["identidade"]["id"] == "cpfl/ged-15303-v13"
    assert flow["cpfl_portal"] is not None
    subs = {s["id"]: s for s in flow["subetapas_avaliadas"]}
    assert subs["cpfl_anexo_e"]["aplicavel"] is True
    assert subs["cpfl_anexo_f"]["aplicavel"] is True
    assert subs["cpfl_anexo_g"]["aplicavel"] is False
    assert "cpfl_anexo_h" not in subs  # Anexo H é tabela normativa, não formulário

    anexo_f_doc = next(d for d in flow["manifesto"]["documentos"] if d["id"] == "cpfl_anexo_f_doc")
    assert anexo_f_doc["status_template"] == "oficial_preenchido"
    assert "memorial_generico" in anexo_f_doc["substitui"]

    # ZIP de estudo contém Anexos E e F oficiais, sem memorial genérico duplicado e sem G vazio
    zip_res = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert zip_res.status_code == 200, zip_res.text
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        names = set(zf.namelist())
        assert FILES["anexo_e"] in names
        assert FILES["anexo_f"] in names
        assert FILES["anexo_g1"] not in names
        assert "02_Memorial_Descritivo_Tecnico.pdf" not in names
        assert "01_Formulario_Solicitacao_Acesso.pdf" not in names
        wb = openpyxl.load_workbook(io.BytesIO(zf.read(FILES["anexo_f"])), data_only=False)
        assert wb["Suspensa"].sheet_state == "hidden"
        assert wb["Anexo F - GED 15303"]["B6"].value == "400981234"
        assert wb["Anexo F - GED 15303"]["B21"].value == "B1"


def test_golden_cpfl_monofasico_renderer_uses_cpfl_layout_with_anexo_c_plaque(client: TestClient):
    """Dourado CPFL 2: Monofásico usa renderer próprio cpfl.render (1F+N+PE, 1P) com placa 13 × 13 cm."""
    proj = _create_cpfl(client, connection="Monofásico", modules=6, kwh=320)
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400112233",
            "grid_voltage": "220/380",
            "inverter_phases": "L1",
            "entrance_breaker_a": 63,
        },
    )
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"cpfl_categoria_ged13": "A4"}},
    )
    prev = client.post(f"/api/v1/projects/{pid}/cad/unifilar/preview", json={"mode": "complete", "sheet_format": "A3"})
    assert prev.status_code == 200
    data = prev.json()
    assert data["usa_base_universal"] is False
    assert data["tipo_evidencia"] == "conforme_texto_norma"

    dxf = client.post(f"/api/v1/projects/{pid}/cad/unifilar/dxf", json={"mode": "complete", "sheet_format": "A3"})
    assert dxf.status_code == 200
    doc = ezdxf.read(io.StringIO(dxf.content.decode("utf-8")))
    assert not doc.audit().errors
    texts = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
    assert "13 × 13 cm" in texts
    assert "ANEXO B.1" in texts
    assert "MONOFÁSICO" in texts
    assert "1F+N+PE" in texts
    assert "1P" in texts


def test_golden_cpfl_mono_inverter_in_trifasico_anexo_h_and_severe_blocks(client: TestClient):
    """Dourado CPFL 3: Anexo H bloqueia inversor acima do limite FN/FF/FFFN; DJ > 100 A bloqueia citando GED 13."""
    proj = _create_cpfl(client, connection="Trifásico", modules=8, kwh=450)
    pid = proj["id"]
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400556677",
            "grid_voltage": "127/220",
            "inverter_phases": "L1",  # inversor monofásico em UC trifásica
            "entrance_breaker_a": 63,
        },
    )
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state", headers=url_version_headers(client, f"/api/v1/projects/{pid}/guided-flow/state"),
        json={"module_fields": {"cpfl_categoria_ged13": "C1"}},
    )
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["cpfl_portal"]["anexo_h"]["inv_conn_kind"] == "FN"
    assert flow["cpfl_portal"]["anexo_h"]["limit_kw"] == 6.0

    # Erro grave: DJ > 100 A bloqueia exportação citando GED 13
    client.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400556677",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2-L3",
            "entrance_breaker_a": 125,
        },
    )
    blocked = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert blocked.status_code == 422
    assert "GED 13" in blocked.text
