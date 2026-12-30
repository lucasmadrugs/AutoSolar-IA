"""Regressões dos bugs achados no teste logado pós-publicação (2026-12-29)."""
from __future__ import annotations

import base64
import io


def test_preview_watermark_png_legivel_mas_sem_vetor_limpo():
    """Bug 8: prévia degradada demais (~720px) — alvo ~1400px, PNG com marca."""
    from PIL import Image

    from app.services.entitlement_service import render_burned_watermark_preview_data_uri

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1682" height="1190" '
        'viewBox="0 0 1682 1190"><rect width="1682" height="1190" fill="white"/>'
        '<text x="40" y="60" font-size="28">UNIFILAR</text></svg>'
    )
    uri = render_burned_watermark_preview_data_uri(svg)
    assert uri.startswith("data:image/png;base64,")
    img = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
    assert 1300 <= max(img.size) <= 1500, img.size


# --- Bugs 4/6/7 (navegação, anexo ART, pendências por etapa) ---
import pytest
from sqlalchemy.orm import Session

from test_guided_flow_engine import env, _create_project  # noqa: F401  (fixture env)


@pytest.fixture(autouse=True)
def _geo_sem_asset(monkeypatch):
    """Sparse-checkout local não traz backend/assets/geo/*.zip; sem ele, geo degrada vazio."""
    from app.services import geo_index, irradiation, location

    if (geo_index.ROOT / "municipios.zip").exists():
        return
    monkeypatch.setattr(geo_index, "boundaries", lambda key: {})
    monkeypatch.setattr(irradiation, "boundaries", lambda key: {})
    monkeypatch.setattr(location, "boundaries", lambda key: {})
    geo_index._cities.cache_clear()


def _put_state(client, pid, payload):
    from _project_version import url_version_headers

    url = f"/api/v1/projects/{pid}/guided-flow/state"
    return client.put(url, headers=url_version_headers(client, url), json=payload)


def test_bug4_subetapa_null_limpa_e_omissao_preserva(env):
    client, _, _ = env
    pid = _create_project(client)["id"]
    r = _put_state(client, pid, {"etapa_atual": "cliente_uc", "subetapa_atual": "dados_uc"})
    assert r.status_code == 200, r.text
    assert r.json()["subetapa_atual"] == "dados_uc"
    # Omitir subetapa preserva a atual (fields_set).
    r = _put_state(client, pid, {"etapa_atual": "cliente_uc"})
    assert r.json()["subetapa_atual"] == "dados_uc"
    # null explícito limpa (antes: draft_subetapa velho ressuscitava).
    r = _put_state(client, pid, {"etapa_atual": "cliente_uc", "subetapa_atual": None})
    assert r.status_code == 200, r.text
    assert r.json()["subetapa_atual"] is None
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    assert flow["subetapa_atual"] is None


def test_bug4_etapa_bloqueada_422_com_causa_real(env):
    client, _, _ = env
    pid = _create_project(client)["id"]
    r = _put_state(client, pid, {"etapa_atual": "documentos_concessionaria", "subetapa_atual": None})
    assert r.status_code == 422
    assert "ainda não foi desbloqueada" in r.json()["detail"]


def test_bug6_review_sem_anexo_nao_trava_upload(env):
    """art_config.review órfão (sem anexo) não pode exigir replace_sha256 impossível."""
    from io import BytesIO

    from reportlab.pdfgen.canvas import Canvas

    from app.models.project import Project
    from _project_version import url_version_headers

    client, _, engine = env
    pid = _create_project(client)["id"]
    with Session(engine) as db:
        project = db.get(Project, pid)
        project.art_config = {**(project.art_config or {}), "review": {"sha256": "0" * 64, "fingerprint": "x"}}
        db.commit()
    buf = BytesIO()
    doc = Canvas(buf)
    doc.drawString(40, 800, "ART - CREA")
    doc.drawString(40, 778, "Numero da ART: TESTE123")
    doc.save()
    url = f"/api/v1/projects/{pid}/guided-flow/upload/art_assinada"
    r = client.post(
        url,
        headers=url_version_headers(client, url),
        files={"file": ("art.pdf", buf.getvalue(), "application/pdf")},
    )
    assert r.status_code == 200, r.text


def test_bug6_checked_result_preserva_reason_sanitizado():
    from fastapi import HTTPException

    from app.services.art_evidence import checked_result

    with pytest.raises(HTTPException) as exc:
        checked_result({"error": "ocr_unavailable"})
    assert exc.value.headers["X-Art-Error"] == "art_pdf_unavailable"
    assert "indisponível" in str(exc.value.detail)
    # Reason interno desconhecido nunca vaza para o cliente.
    with pytest.raises(HTTPException) as exc:
        checked_result({"error": "segredo_interno_xyz"})
    assert exc.value.headers["X-Art-Error"] == "art_pdf_invalid"
    assert "segredo_interno_xyz" not in str(exc.value.detail)
    with pytest.raises(HTTPException) as exc:
        checked_result({"error": "dimensions"})
    assert exc.value.headers["X-Art-Error"] == "art_pdf_dimensions"
    assert "dimens" in str(exc.value.detail).lower()


def test_bug7_etapa_incompleta_tem_pendencia_ou_motivo(env):
    from app.models.project import Project

    client, _, engine = env
    pid = _create_project(client)["id"]
    ids = ["cliente_uc", "equipamentos", "rt_art", "documentos_concessionaria", "diagramas", "revisao_final", "dossie"]
    with Session(engine) as db:
        project = db.get(Project, pid)
        hom = dict(project.homologation_config or {})
        hom["guided_flow"] = {
            **(hom.get("guided_flow") or {}),
            "maior_etapa_desbloqueada": 7,
            "visitadas": ids,
            "etapa_atual": "cliente_uc",
        }
        project.homologation_config = hom
        project.draft_etapa = "cliente_uc"
        db.commit()
    flow = client.get(f"/api/v1/projects/{pid}/guided-flow").json()
    pend = flow.get("pendencias_por_etapa") or {}
    for etapa in flow["etapas"]:
        assert isinstance(etapa.get("motivos"), list), etapa
        if etapa["numero"] and etapa["desbloqueada"] and etapa["visitada"] and not etapa["concluida"]:
            assert pend.get(etapa["id"]) or etapa["motivos"], (
                f"etapa {etapa['id']} incompleta sem pendência nomeada nem motivo"
            )
    dossie = next(e for e in flow["etapas"] if e["id"] == "dossie")
    if not dossie["concluida"] and not pend.get("dossie"):
        assert any("dossiê" in m.lower() for m in dossie["motivos"])


# --- Bug 2: UC some no F5 (save parcial de localização apaga a UC canônica) ---

def _project_with_site(**overrides):
    from types import SimpleNamespace

    project = SimpleNamespace(
        uc_number="102938475",
        canonical_data={},
        installation_address="Rua do Teste, 10 - Centro, Presidente Prudente - SP",
        anonimizado_lgpd=False,
        homologation_config={
            "uc_number": "102938475",
            "localizacao_v1": {
                "version": "v1",
                "address": "Rua do Teste, 10 - Centro, Presidente Prudente - SP",
                "mailing": "Caixa Postal 10 - Presidente Prudente - SP",
                "uc": "102938475",
                "points": {"entrada": {"lat": -22.12, "lon": -51.38, "confirm": True}},
            },
        },
    )
    for key, value in overrides.items():
        setattr(project, key, value)
    return project


def test_bug2_save_parcial_sem_uc_preserva_uc_ponto_e_mailing():
    """Confirmar ponto / salvar localização sem enviar uc não pode apagar a UC."""
    from app.services.location import DraftSiteUpdate, read_site, save_site

    project = _project_with_site()
    # Save parcial: só a versão (ex.: confirmar ponto manda version+points).
    save_site(project, DraftSiteUpdate(version="v1"), "user")
    site = read_site(project)
    assert site["uc"] == "102938475"
    assert project.uc_number == "102938475"
    assert project.homologation_config["uc_number"] == "102938475"
    assert site["points"]["entrada"]["lat"] == -22.12
    assert site["mailing"] == "Caixa Postal 10 - Presidente Prudente - SP"


def test_bug2_uc_vazia_explicita_limpa_e_invalida_ponto():
    """uc presente e vazia é limpeza explícita: apaga canônico e o ponto vinculado."""
    from app.services.location import DraftSiteUpdate, read_site, save_site

    project = _project_with_site()
    save_site(project, DraftSiteUpdate(version="v1", uc=""), "user")
    site = read_site(project)
    assert site["uc"] == ""
    assert project.uc_number == ""
    assert project.homologation_config["uc_number"] == ""
    assert "uc_number" in project.canonical_data["cleared_fields"]
    assert site["points"] == {}


def test_bug2_legado_location_uc_lido_sem_perder_e_migra_no_save():
    """Projeto legado só com localizacao_v1.uc: leitura não perde UC nem ponto,
    e o próximo save parcial migra para a fonte canônica (etapa 1 lê hom_cfg)."""
    from app.services.canonical_source import read_canonical_source
    from app.services.location import DraftSiteUpdate, read_site, save_site

    project = _project_with_site(uc_number="")
    project.homologation_config = {
        "localizacao_v1": {
            "version": "v1",
            "address": project.installation_address,
            "mailing": None,
            "uc": "998877665",
            "points": {"entrada": {"lat": -22.12, "lon": -51.38, "confirm": True}},
        }
    }
    site = read_site(project)
    assert site["uc"] == "998877665"
    assert site["points"]["entrada"]["lat"] == -22.12
    assert read_canonical_source(project).uc_number == "998877665"

    save_site(project, DraftSiteUpdate(version="v1"), "user")
    assert project.uc_number == "998877665"
    assert project.homologation_config["uc_number"] == "998877665"
    assert read_site(project)["points"]["entrada"]["lat"] == -22.12


def test_bug2_uc_limpa_explicitamente_nao_ressuscita_do_legado():
    """Se a UC foi limpa (cleared_fields), o location.uc antigo não volta."""
    from app.services.canonical_source import read_canonical_source
    from app.services.location import read_site

    project = _project_with_site(uc_number="", canonical_data={"cleared_fields": ["uc_number"]})
    project.homologation_config["uc_number"] = ""
    assert read_site(project)["uc"] == ""
    assert read_canonical_source(project).uc_number == ""


def test_bug2_patch_parcial_de_localizacao_preserva_uc_apos_releitura(client_bug2):
    """F5: PATCH só com location.version não apaga a UC; uc='' explícito apaga."""
    from _project_version import url_version_headers

    proj = _create_bug2_project(client_bug2)
    pid = proj["id"]
    url = f"/api/v1/projects/{pid}"
    assert proj["location"]["uc"] == "102938475"

    res = client_bug2.patch(
        url,
        headers=url_version_headers(client_bug2, url),
        json={"draft_mode": True, "location": {"version": proj["location"]["version"]}},
    )
    assert res.status_code == 200, res.text
    after = client_bug2.get(url).json()
    assert after["location"]["uc"] == "102938475"
    assert after["homologation_config"]["uc_number"] == "102938475"

    res = client_bug2.patch(
        url,
        headers=url_version_headers(client_bug2, url),
        json={
            "draft_mode": True,
            "location": {"version": after["location"]["version"], "uc": ""},
        },
    )
    assert res.status_code == 200, res.text
    cleared = client_bug2.get(url).json()
    assert cleared["location"]["uc"] == ""
    assert cleared["homologation_config"]["uc_number"] == ""


def _create_bug2_project(client):
    payload = {
        "client_name": "Titular Bug UC",
        "client_document": "390.533.447-05",
        "installation_address": "Av. Washington Luiz, 450 - Presidente Prudente - SP",
        "utility_company": "Energisa Sul-Sudeste",
        "connection_type": "Bifásico",
        "tariff_brl_kwh": 0.94,
        "uc_number": "102938475",
        "consumer_class": "B1 — Residencial",
        "subgroup": "B1",
        "grid_voltage": "127/220",
        "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        "module_count_override": 8,
    }
    res = client.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json=payload)
    assert res.status_code == 201, res.text
    return res.json()


import pytest as _pytest


@_pytest.fixture
def client_bug2(tmp_path):
    from pathlib import Path
    from uuid import uuid4

    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core import database
    from app.core.config import settings
    from app.main import app
    from app.services.equipment_library import ensure_default_equipment_library

    engine = create_engine(
        f"sqlite:///{Path(tmp_path) / 'bug2.db'}", connect_args={"check_same_thread": False}
    )
    database.Base.metadata.create_all(engine)

    def get_session():
        with Session(engine, autoflush=False) as db:
            yield db

    from app.core.beta import beta

    with _pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "app_env", "test")
        patch.setattr(beta, "auth_captcha_disabled_local", True)
        patch.setattr(beta, "beta_closed", False)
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
                "nome_empresa": "Solar Bug UC Ltda",
                "nome_usuario": "Eng. Bug UC",
                "email": f"buguc-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert reg.status_code == 201, reg.text
        from _entitlement_test_helper import DEFAULT_TEST_CNPJ, grant_test_access_window

        grant_test_access_window(engine, reg.json()["user"]["integrador_id"])
        assert c.put(
            "/api/v1/profile",
            json={
                "company_name": "Solar Bug UC Ltda",
                "cnpj": DEFAULT_TEST_CNPJ,
                "phone": "(18) 99123-4567",
                "address": "Presidente Prudente - SP",
                "engineer_name": "Eng. Bug UC",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 5069123456",
                "rnp": "2614123456",
            },
        ).status_code == 200
        yield c
        c.close()
    engine.dispose()


# ===== Bug 1: layout universal silencioso =====
import pytest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from _project_version import url_version_headers


@pytest.fixture
def client_bug1(tmp_path: Path):
    from app.core import database
    from app.core.config import settings
    from app.main import app
    from app.services.equipment_library import ensure_default_equipment_library

    engine = create_engine(f"sqlite:///{tmp_path}/bug1.db", connect_args={"check_same_thread": False})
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
                "nome_empresa": "Bug1 Engenharia",
                "nome_usuario": "Eng. Bug1",
                "email": f"bug1-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        )
        assert res.status_code == 201, res.text
        prof = c.put(
            "/api/v1/profile",
            json={
                "company_name": "Bug1 Engenharia",
                "cnpj": "12.345.678/0001-90",
                "phone": "(19) 99999-0000",
                "address": "Campinas - SP",
                "engineer_name": "Eng. Bug1",
                "professional_title": "Engenheiro Eletricista",
                "registration_number": "CREA-SP 506999111",
                "rnp": "2614000999",
            },
        )
        assert prof.status_code == 200, prof.text
        from _entitlement_test_helper import grant_test_access_window
        grant_test_access_window(engine, res.json()["user"]["integrador_id"])
        yield c
        c.close()
    engine.dispose()


def _create_bug1(client, *, utility, connection="Bifásico", modules=4, kwh=300):
    res = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": "Cliente Bug1",
            "client_document": "390.533.447-05",
            "installation_address": "Av. Brasil, 500 - Campinas - SP 13000-000",
            "utility_company": utility,
            "connection_type": connection,
            "tariff_brl_kwh": 0.92,
            "consumption_history": [{"month": "JAN/26", "kwh": kwh}],
            "module_count_override": modules,
            "module_power_wp": 555,
        },
    )
    assert res.status_code == 201, res.text
    proj = res.json()
    pid = proj["id"]
    phases = {"Monofásico": "L1", "Bifásico": "L1-L2", "Trifásico": "L1-L2-L3"}[connection]
    cfg = client.put(
        f"/api/v1/projects/{pid}/homologation/config",
        headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
        json={
            "uc_number": "400981234",
            "consumer_class": "Residencial",
            "subgroup": "B1",
            "grid_voltage": "127/220",
            "inverter_phases": phases,
            "entrance_breaker_a": 63,
        },
    )
    assert cfg.status_code == 200, cfg.text
    return proj


def _preview_bug1(client, pid, **extra):
    payload = {"mode": "complete", "include_string_box": True, **extra}
    res = client.post(f"/api/v1/projects/{pid}/cad/unifilar/preview", json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def test_bug1_cpfl_bifasico_padrao_usa_layout_nativo(client_bug1):
    """Projeto comum CPFL (4x555 Wp, bifásico 127/220, DJ 63, B1): prancha CPFL, não universal."""
    proj = _create_bug1(client_bug1, utility="CPFL Paulista")
    data = _preview_bug1(client_bug1, proj["id"], sheet_format="A3", utility_override="CPFL Paulista")
    assert data["usa_base_universal"] is False, data.get("pendencias_entrada")
    assert data["tipo_evidencia"] == "conforme_texto_norma"
    assert not data.get("motivo_base_universal")


def test_bug1_elektro_bifasico_padrao_usa_layout_nativo(client_bug1):
    proj = _create_bug1(client_bug1, utility="Neoenergia Elektro", modules=8, kwh=480)
    data = _preview_bug1(client_bug1, proj["id"], sheet_format="A3", utility_override="Neoenergia Elektro")
    assert data["usa_base_universal"] is False, data.get("pendencias_entrada")
    assert not data.get("motivo_base_universal")


def test_bug1_energisa_a3_explicito_forca_a1_e_usa_layout_nativo(client_bug1):
    """Tela pedindo A3: backend força A1 (único formato do renderer Energisa complete)."""
    proj = _create_bug1(client_bug1, utility="Energisa Sul-Sudeste", modules=8, kwh=480)
    data = _preview_bug1(client_bug1, proj["id"], sheet_format="A3", utility_override="Energisa Sul-Sudeste")
    assert data["sheet_format"] == "A1"
    assert data["usa_base_universal"] is False, data.get("pendencias_entrada")
    assert not data.get("motivo_base_universal")


def test_bug1_elektro_monofasico_fallback_com_motivo_exposto(client_bug1):
    """Sem renderer mono Elektro: universal só com motivo exato na API e nas notas da prancha."""
    proj = _create_bug1(client_bug1, utility="Neoenergia Elektro")
    # mesmo projeto, ligação monofásica não tem renderer Elektro registrado
    from engine.unifilar import select_layout
    layout = select_layout("neoenergia-elektro", "complete", "A3", "Monofásico")
    assert layout.render is None
    assert layout.motivo_fallback and "Monofásico" in layout.motivo_fallback
    assert "Bifásico" in layout.motivo_fallback  # combinações registradas nomeadas

    mono = _create_bug1(client_bug1, utility="Neoenergia Elektro", connection="Monofásico")
    data = _preview_bug1(client_bug1, mono["id"], sheet_format="A3", utility_override="Neoenergia Elektro")
    assert data["usa_base_universal"] is True
    motivo = data.get("motivo_base_universal") or ""
    assert "Monofásico" in motivo and "neoenergia-elektro" in motivo
    assert any(motivo in nota for nota in data["mandatory_notes"]), data["mandatory_notes"]

    # Motivo impresso nas notas da prancha universal (DXF), sem inventar norma.
    import io as _io
    import ezdxf
    dxf = client_bug1.post(
        f"/api/v1/projects/{mono['id']}/cad/unifilar/dxf",
        json={"mode": "complete", "sheet_format": "A3", "utility_override": "Neoenergia Elektro"},
    )
    assert dxf.status_code == 200, dxf.text
    doc = ezdxf.read(_io.StringIO(dxf.content.decode("utf-8")))
    texts = "\n".join(e.dxf.text for e in doc.modelspace().query("TEXT"))
    assert "BASE UNIVERSAL DE ESTUDO" in texts
    assert "Monofásico" in texts


def test_bug1_cpfl_sem_string_box_motivo_nomeia_condicao(client_bug1):
    """2ª trava: condição que falhou é nomeada, não queda silenciosa."""
    proj = _create_bug1(client_bug1, utility="CPFL Paulista")
    data = _preview_bug1(
        client_bug1, proj["id"], sheet_format="A3", utility_override="CPFL Paulista",
        include_string_box=False,
    )
    assert data["usa_base_universal"] is True
    motivo = (data.get("motivo_base_universal") or "").lower()
    assert "string box" in motivo


def test_bug1_fallback_vira_pendencia_grave_na_revisao_final(client_bug1):
    mono = _create_bug1(client_bug1, utility="Neoenergia Elektro", connection="Monofásico")
    flow = client_bug1.get(f"/api/v1/projects/{mono['id']}/guided-flow")
    assert flow.status_code == 200, flow.text
    pendencias = flow.json()["revisao_final"]["pendencias"]
    layout_pend = [p for p in pendencias if p["codigo"] == "LAYOUT_BASE_UNIVERSAL"]
    assert layout_pend, [p["codigo"] for p in pendencias]
    assert layout_pend[0]["severidade"] == "erro_grave"
    assert "Monofásico" in layout_pend[0]["o_que_falta"]
