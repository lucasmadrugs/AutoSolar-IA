"""Testes TDD do Motor Transversal de Fluxo Guiado Universal (Fase 1)."""
from __future__ import annotations

import io
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.project import Project
from app.services.equipment_library import ensure_default_equipment_library

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXPORT_HEADERS = {"X-Declaracao": "revisao-tecnica-v1"}


def _png_bytes(color=(17, 24, 43)) -> bytes:
    img = Image.new("RGB", (64, 64), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/guided.db", connect_args={"check_same_thread": False})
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

        def register_client(name: str):
            c = TestClient(app)
            res = c.post(
                "/api/v1/auth/register",
                headers={"X-Declaracao": "privacidade-v1"},
                json={
                    "nome_empresa": f"Empresa {name}",
                    "nome_usuario": f"Eng {name}",
                    "email": f"{name}-{uuid4().hex[:6]}@example.org",
                    "password": "SolarPassword123!",
                },
            )
            assert res.status_code == 201
            prof = c.put(
                "/api/v1/profile",
                json={
                    "company_name": f"Empresa {name}",
                    "cnpj": "12.345.678/0001-90",
                    "phone": "(18) 99999-0000",
                    "address": "Presidente Prudente - SP",
                    "engineer_name": f"Eng {name}",
                    "professional_title": "Engenheiro Eletricista",
                    "registration_number": "CREA-SP 506999111",
                    "rnp": "2614000999",
                },
            )
            assert prof.status_code == 200
            return c

        c1 = register_client("TenantA")
        c2 = register_client("TenantB")
        yield c1, c2, engine
        c1.close()
        c2.close()
    engine.dispose()


def _create_project(client: TestClient, utility: str = "Energisa Sul-Sudeste", connection: str = "Bifásico") -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=CREATE_HEADERS,
        json={
            "client_name": "Maria Clara Solar",
            "client_document": "390.533.447-05",
            "installation_address": "Rua XV de Novembro, 120 - Presidente Prudente - SP",
            "utility_company": utility,
            "connection_type": connection,
            "tariff_brl_kwh": 0.92,
            "consumption_history": [{"month": "JAN/26", "kwh": 520}],
            "module_count_override": 8,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_sequential_navigation_no_skip_and_resume_state(env):
    client, _, _ = env
    project = _create_project(client)
    pid = project["id"]

    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["etapa_atual"] == "visao_geral"
    assert flow["maior_etapa_desbloqueada"] == 1
    etapas_by_id = {e["id"]: e for e in flow["etapas"]}
    assert etapas_by_id["cliente_uc"]["desbloqueada"] is True
    assert etapas_by_id["equipamentos"]["desbloqueada"] is False
    assert etapas_by_id["revisao_final"]["desbloqueada"] is False

    # Não pode pular diretamente para uma etapa nunca visitada (ex.: etapa 4)
    skip = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        json={"etapa_atual": "documentos_concessionaria"},
    )
    assert skip.status_code == 422

    # Avançar etapa 1 -> desbloqueia etapa 2
    step1 = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        json={"etapa_atual": "cliente_uc", "avancar": True},
    )
    assert step1.status_code == 200
    data1 = step1.json()
    assert data1["etapa_atual"] == "equipamentos"
    assert data1["maior_etapa_desbloqueada"] == 2

    # Voltar para etapa 1 é livre e preserva maior_etapa_desbloqueada == 2
    back = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        json={"etapa_atual": "cliente_uc"},
    )
    assert back.status_code == 200
    assert back.json()["etapa_atual"] == "cliente_uc"
    assert back.json()["maior_etapa_desbloqueada"] == 2

    # Recarregar retoma na etapa salva
    reloaded = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert reloaded["etapa_atual"] == "cliente_uc"
    assert reloaded["maior_etapa_desbloqueada"] == 2


def test_steps_1_to_5_never_enumerate_missing_warnings_only_revisao_final_does(env):
    client, _, _ = env
    project = _create_project(client)
    pid = project["id"]

    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    # Etapas 1..5 e Visão geral trazem apenas estado neutro (nunca lista de pendências/faltas)
    for etapa in flow["etapas"]:
        assert "pendencias" not in etapa
        assert "warnings" not in etapa
        assert "erros" not in etapa

    # A lista completa de pendências existe exclusivamente em revisao_final
    rev = flow["revisao_final"]
    assert rev["apto_para_protocolo"] is False
    assert isinstance(rev["pendencias"], list) and len(rev["pendencias"]) > 0
    for item in rev["pendencias"]:
        assert item["severidade"] in ("erro_grave", "pendencia")
        assert item["o_que_falta"]
        assert item["por_que_exigido"]
        assert item["norma_ref"]
        assert item["etapa_destino"] in {
            "cliente_uc",
            "equipamentos",
            "rt_art",
            "documentos_concessionaria",
            "diagramas",
            "revisao_final",
        }


def test_single_source_sirgas_coordinates_decimal_gms_utm(env):
    client, _, _ = env
    project = _create_project(client)
    pid = project["id"]

    # Salvar coordenada confirmada pelo fluxo guiado (Etapa 1)
    res = client.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        json={
            "latitude": "-22.125600",
            "longitude": "-51.388900",
            "coordenada_confirmada": True,
        },
    )
    assert res.status_code == 200
    coords = res.json()["coordenadas_sirgas"]
    assert coords["confirmada"] is True
    assert coords["decimal"]["latitude"] == pytest.approx(-22.1256, abs=1e-6)
    assert coords["decimal"]["longitude"] == pytest.approx(-51.3889, abs=1e-6)
    assert "°" in coords["gms"]["latitude"] and "S" in coords["gms"]["latitude"]
    assert "°" in coords["gms"]["longitude"] and "W" in coords["gms"]["longitude"]
    assert coords["utm"]["datum"] == "SIRGAS 2000"
    assert coords["utm"]["fuso"] == 22

    # ART/TRT lê exatamente a mesma fonte única (sem duplicar campo)
    art = client.get(f"/api/v1/projects/{pid}/art").json()
    assert art["client_site"]["latitude"] == "-22.12560000"
    assert art["client_site"]["longitude"] == "-51.38890000"
    assert art["client_site"]["coordinates_source"] == "confirmada"


def test_stale_invalidation_on_base_data_change_and_utility_switch_preserves_canonical(env):
    client, _, _ = env
    project = _create_project(client, utility="Energisa Sul-Sudeste")
    pid = project["id"]

    # Configura entrada válida da Energisa e gera dossiê de estudo
    cfg_res = client.put(
        f"/api/v1/projects/{pid}/homologation/config",
        json={
            "uc_number": "99887766",
            "grid_voltage": "127/220",
            "inverter_phases": "L1-L2",
            "entrance_breaker_a": 50,
            "generation_installed": False,
            "entrance_environment": "urbano_sem_pda",
        },
    )
    assert cfg_res.status_code == 200

    # Salva um campo extra específico do módulo Energisa
    client.put(
        f"/api/v1/projects/{pid}/guided-flow/state",
        json={"module_fields": {"declaracao_gerador_existente": "Não possui"}},
    )

    zip_res = client.post(f"/api/v1/projects/{pid}/homologation/dossier/zip", headers=EXPORT_HEADERS)
    assert zip_res.status_code == 200

    flow_fresh = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow_fresh["invalidation"]["desatualizados"] == []

    # Alterar UC invalida o dossiê gerado -> marca como desatualizado (stale)
    client.put(
        f"/api/v1/projects/{pid}/homologation/config",
        json={"uc_number": "11223344", "grid_voltage": "127/220", "inverter_phases": "L1-L2", "entrance_breaker_a": 50, "generation_installed": False, "entrance_environment": "urbano_sem_pda"},
    )
    flow_stale = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert "dossie" in flow_stale["invalidation"]["desatualizados"]

    # Trocar concessionária preserva dados canônicos (UC, cliente, endereço, módulos) e arquiva só o delta anterior
    patch_res = client.patch(f"/api/v1/projects/{pid}", json={"utility_company": "CPFL Paulista"})
    assert patch_res.status_code == 200
    flow_switched = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow_switched["aviso_troca_concessionaria"] is not None
    assert flow_switched["aviso_troca_concessionaria"]["anterior"] == "Energisa Sul-Sudeste"
    assert flow_switched["aviso_troca_concessionaria"]["atual"] == "CPFL Paulista"
    assert "declaracao_gerador_existente" in flow_switched["aviso_troca_concessionaria"]["campos_descartados"]

    # Dados canônicos preservados!
    proj_after = client.get(f"/api/v1/projects/{pid}").json()
    assert proj_after["client_name"] == "Maria Clara Solar"
    assert proj_after["homologation_config"]["uc_number"] == "11223344"
    assert proj_after["module_count"] == 8


def test_guided_flow_uploads_tenant_isolation_and_lgpd_anonymization(env):
    c1, c2, _ = env
    project = _create_project(c1)
    pid = project["id"]
    cliente_id = project["cliente_id"]

    from io import BytesIO
    from pypdf import PdfWriter

    pdf_buf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf_buf)

    # Upload privado na etapa 4 (ex.: procuração assinada)
    up = c1.post(
        f"/api/v1/projects/{pid}/guided-flow/upload/procuracao_assinada",
        files={"file": ("procuracao.pdf", pdf_buf.getvalue(), "application/pdf")},
    )
    assert up.status_code == 200
    file_url = up.json()["file_url"]

    # Outro tenant NÃO pode acessar fluxo, upload nem asset (403)
    assert c2.get(f"/api/v1/projects/{pid}/guided-flow").status_code == 403
    assert c2.put(f"/api/v1/projects/{pid}/guided-flow/state", json={"etapa_atual": "cliente_uc"}).status_code == 403
    assert c2.get(file_url).status_code == 403

    # Anonimização LGPD remove inclusive o upload do fluxo guiado
    anon = c1.post(f"/api/clientes/{cliente_id}/anonimizar")
    assert anon.status_code == 200
    assert c1.get(file_url).status_code == 404


def test_legacy_project_without_guided_flow_opens_in_equivalent_step(env):
    client, _, engine = env
    project = _create_project(client, utility="CPFL Paulista")
    pid = project["id"]

    # Simula projeto antigo com UC, equipamentos e ART preenchidos, mas sem chave guided_flow
    with Session(engine) as db:
        p = db.get(Project, pid)
        assert p is not None
        p.homologation_config = {"uc_number": "400981234", "entrance_breaker_a": 63}
        p.art_config = {"protocol_number": "ART-2026-001", "latitude": "-22.9056", "longitude": "-47.0608"}
        db.commit()

    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    # Projeto legado com dados já preenchidos abre com etapas equivalentes desbloqueadas
    assert flow["maior_etapa_desbloqueada"] >= 4
    assert flow["coordenadas_sirgas"]["decimal"]["latitude"] == pytest.approx(-22.9056, abs=1e-4)
