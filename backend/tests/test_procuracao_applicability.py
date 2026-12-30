"""Testes de regressão — Item 251 (procuração condicional) e nomes limpos no checklist CPFL."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.project import Project
from app.services.equipment_library import ensure_default_equipment_library
from app.services.utility_modules.cpfl_gd import FILES as CPFL_FILES
from _project_version import url_version_headers
from legal_fixtures import accepted_documents

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


def _minimal_pdf_bytes() -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture
def isolated_env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/proc_test.db", connect_args={"check_same_thread": False})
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
        reg = c.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Procuracao Teste",
                "nome_usuario": "Eng. Teste",
                "email": f"proc-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
                "acceptances": accepted_documents(),
            },
        )
        assert reg.status_code == 201, reg.text
        from _entitlement_test_helper import grant_test_access_window

        grant_test_access_window(engine, reg.json()["user"]["integrador_id"])
        yield c, engine
        c.close()
    engine.dispose()


def _create_cpfl_project(client: TestClient) -> str:
    p = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Cliente Titular CPFL",
            "client_document": "390.533.447-05",
            "installation_address": "Rua das Flores, 100 - Campinas - SP 13010-000",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "tariff_brl_kwh": 0.9,
            "consumption_history": [{"month": "JAN/26", "kwh": 450}],
            "module_count_override": 8,
        },
    ).json()
    pid = p["id"]
    cfg_url = f"/api/v1/projects/{pid}/homologation/config"
    r = client.put(
        cfg_url,
        headers=url_version_headers(client, cfg_url),
        json={
            "uc_number": "400981234",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 63,
        },
    )
    assert r.status_code == 200, r.text
    return pid


def test_procuracao_nao_aplicavel_quando_solicitante_igual_titular_e_legado_none(isolated_env):
    client, engine = isolated_env
    pid = _create_cpfl_project(client)

    for legacy_mode in ("default_true", "explicit_none"):
        if legacy_mode == "explicit_none":
            with Session(engine) as db:
                proj = db.get(Project, pid)
                cfg = dict(proj.homologation_config or {})
                gf = dict(cfg.get("guided_flow") or {})
                gf["applicant_is_holder"] = None
                cfg["guided_flow"] = gf
                proj.homologation_config = cfg
                db.commit()

        flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
        assert flow["applicant_is_holder"] is True, legacy_mode
        assert flow["uploads"]["procuracao_assinada"]["aplicavel"] is False, legacy_mode

        checklist = {item["doc_kind"]: item for item in flow["cpfl_portal"]["checklist_anexos"]}
        assert checklist["procuracao_assinada"]["aplicavel"] is False, legacy_mode
        assert checklist["procuracao_assinada"]["status"] == "nao_aplicavel", legacy_mode

        # Rótulos do checklist CPFL são legíveis (sem nome técnico quebrado)
        for kind in ("cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1", "cpfl_anexo_g2"):
            assert "Formul_rio__" not in checklist[kind]["rotulo"]
            assert ".docx" not in checklist[kind]["rotulo"].lower()
            assert ".xlsx" not in checklist[kind]["rotulo"].lower()

        pend_codes = {p["codigo"] for p in flow["revisao_final"]["pendencias"]}
        assert "PROCURACAO_TERCEIRO_PENDENTE" not in pend_codes, legacy_mode

        dossier = client.get(f"/api/v1/projects/{pid}/homologation").json()
        pkg_names = {item["filename"] for item in dossier["package_files"]}
        assert "06_Procuracao_Cliente.pdf" not in pkg_names, legacy_mode

        zip_res = client.post(
            f"/api/v1/projects/{pid}/homologation/dossier/zip",
            headers=EXPORT_HEADERS,
        )
        assert zip_res.status_code == 200, zip_res.text
        with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
            names = set(zf.namelist())
            assert "06_Procuracao_Cliente.pdf" not in names, legacy_mode
            # Nomes técnicos de download/ZIP permanecem inalterados
            assert CPFL_FILES["anexo_e"] in names
            assert CPFL_FILES["anexo_f"] in names

        from pypdf import PdfReader

        uni_res = client.post(
            f"/api/v1/projects/{pid}/homologation/dossier/unified-pdf",
            headers=EXPORT_HEADERS,
        )
        assert uni_res.status_code == 200, uni_res.text
        uni_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(uni_res.content)).pages)
        assert "PROCURAÇÃO PARTICULAR" not in uni_text, legacy_mode


def test_procuracao_exigida_e_incluida_quando_solicitante_diferente_do_titular(isolated_env):
    client, _ = isolated_env
    pid = _create_cpfl_project(client)

    state_url = f"/api/v1/projects/{pid}/guided-flow/state"
    upd = client.put(
        state_url,
        headers=url_version_headers(client, state_url),
        json={"applicant_is_holder": False},
    )
    assert upd.status_code == 200, upd.text
    flow = upd.json()

    assert flow["applicant_is_holder"] is False
    assert flow["uploads"]["procuracao_assinada"]["aplicavel"] is True
    checklist = {item["doc_kind"]: item for item in flow["cpfl_portal"]["checklist_anexos"]}
    assert checklist["procuracao_assinada"]["aplicavel"] is True
    assert checklist["procuracao_assinada"]["status"] == "pendente"
    assert "PROCURACAO_TERCEIRO_PENDENTE" in {p["codigo"] for p in flow["revisao_final"]["pendencias"]}

    dossier = client.get(f"/api/v1/projects/{pid}/homologation").json()
    assert "06_Procuracao_Cliente.pdf" in {item["filename"] for item in dossier["package_files"]}

    zip_res = client.post(
        f"/api/v1/projects/{pid}/homologation/dossier/zip",
        headers=EXPORT_HEADERS,
    )
    assert zip_res.status_code == 200, zip_res.text
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        assert "06_Procuracao_Cliente.pdf" in zf.namelist()

    from pypdf import PdfReader

    uni_res = client.post(
        f"/api/v1/projects/{pid}/homologation/dossier/unified-pdf",
        headers=EXPORT_HEADERS,
    )
    assert uni_res.status_code == 200, uni_res.text
    uni_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(uni_res.content)).pages)
    assert "PROCURAÇÃO PARTICULAR" in uni_text

    # Após anexar procuração, status vira "pronto" e pendência desaparece
    up_url = f"/api/v1/projects/{pid}/guided-flow/upload/procuracao_assinada"
    up_res = client.post(
        up_url,
        headers=url_version_headers(client, up_url),
        files={"file": ("procuracao.pdf", _minimal_pdf_bytes(), "application/pdf")},
    )
    assert up_res.status_code == 200, up_res.text
    after = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    after_cl = {item["doc_kind"]: item for item in after["cpfl_portal"]["checklist_anexos"]}
    assert after_cl["procuracao_assinada"]["status"] == "pronto"
    assert "PROCURACAO_TERCEIRO_PENDENTE" not in {p["codigo"] for p in after["revisao_final"]["pendencias"]}


def test_resolve_applicant_is_holder_precedencia_canonical_role_e_none():
    from app.services.canonical_source import resolve_applicant_is_holder

    # Legado None -> True
    p_none = SimpleNamespace(
        canonical_data={},
        homologation_config={"guided_flow": {"applicant_is_holder": None}},
    )
    assert resolve_applicant_is_holder(p_none) is True

    # canonical_data.applicant_role tem precedência sobre guided_flow=True
    p_rt = SimpleNamespace(
        canonical_data={"applicant_role": "rt"},
        homologation_config={"guided_flow": {"applicant_is_holder": True}},
    )
    assert resolve_applicant_is_holder(p_rt) is False

    # official_forms.applicant_role="titular" tem precedência sobre guided_flow=False
    p_titular = SimpleNamespace(
        canonical_data={},
        homologation_config={
            "official_forms": {"applicant_role": "titular"},
            "guided_flow": {"applicant_is_holder": False},
        },
    )
    assert resolve_applicant_is_holder(p_titular) is True
