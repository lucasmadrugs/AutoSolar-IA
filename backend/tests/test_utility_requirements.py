"""Testes de contrato, fonte oficial, isolamento e disponibilidade do guia 'O que a concessionária exige'."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from test_admin_panel import _register, _set_roles, env

CATALOG_URL = "/api/v1/concessionarias/exigencias/catalog"
GUIDE_URL = "/api/v1/concessionarias/exigencias"
FLAGS_URL = "/api/admin/utility-flags"
HEADERS = {"X-Requested-With": "XMLHttpRequest"}

CPFL_SP_KEYS = ("CPFL Paulista", "CPFL Piratininga", "CPFL Santa Cruz")
PENDING_KEYS = (
    "RGE Sul",
    "Enel RJ",
    "Enel CE",
    "Energisa Sul-Sudeste",
    "Neoenergia Elektro",
    "Cemig-D",
    "EDP SP",
    "Equatorial GO",
    "Copel-DIS",
)
EXPECTED_PHASES = {"antes_comprar_instalar", "instalacao", "vistoria"}


def _assert_all_citations_complete(guide: dict) -> None:
    assert guide["normas_base"], "Guia validado precisa declarar normas_base."
    for base in guide["normas_base"]:
        for field in ("norma", "versao", "item", "pagina"):
            assert str(base.get(field) or "").strip(), f"normas_base sem '{field}': {base}"

    assert guide["itens"], "Guia validado precisa ter itens."
    assert {item["fase"] for item in guide["itens"]} == EXPECTED_PHASES

    for item in guide["itens"]:
        assert item["fontes"], f"Item {item['id']} sem fontes oficiais."
        for fonte in item["fontes"]:
            for field in ("norma", "versao", "item", "pagina"):
                assert str(fonte.get(field) or "").strip(), (
                    f"Item {item['id']} com fonte sem '{field}': {fonte}"
                )

    placa = guide["placa_advertencia"]
    assert placa is not None
    assert placa["fontes"], "Placa de advertência sem fontes oficiais."
    for fonte in placa["fontes"]:
        for field in ("norma", "versao", "item", "pagina"):
            assert str(fonte.get(field) or "").strip(), f"Placa sem '{field}': {fonte}"


def test_requirements_endpoints_require_auth_and_no_store(env):
    with TestClient(app) as anon:
        r_cat = anon.get(CATALOG_URL)
        assert r_cat.status_code == 401
        r_guide = anon.get(GUIDE_URL, params={"utility": "CPFL Paulista"})
        assert r_guide.status_code == 401

    with TestClient(app) as client:
        _register(client, empresa="Integradora Guia", email="guia-auth@example.org")
        r_cat = client.get(CATALOG_URL)
        assert r_cat.status_code == 200
        assert r_cat.headers.get("cache-control") == "private, no-store"
        cat = r_cat.json()
        assert cat["envio_email_disponivel"] is False
        assert cat["envio_email_status"] == "pendente"
        assert {item["utility_key"] for item in cat["itens"]} == {
            *CPFL_SP_KEYS,
            "Enel SP",
        }

        r_unknown = client.get(GUIDE_URL, params={"utility": "Concessionaria Inexistente"})
        assert r_unknown.status_code == 404
        assert r_unknown.headers.get("cache-control") == "private, no-store"


@pytest.mark.parametrize("utility_key", CPFL_SP_KEYS)
def test_cpfl_sp_requirements_guide_validated_and_honest(env, utility_key):
    with TestClient(app) as client:
        _register(client, empresa=f"Solar {utility_key}", email=f"cpfl-{utility_key.lower().replace(' ', '')}@example.org")
        res = client.get(GUIDE_URL, params={"utility": utility_key})
        assert res.status_code == 200
        assert res.headers.get("cache-control") == "private, no-store"
        guide = res.json()

        assert guide["status"] == "validado_norma_oficial"
        assert guide["distribuidora_chave"] == utility_key
        assert guide["envio_email"]["disponivel"] is False
        assert guide["envio_email"]["status"] == "pendente"
        _assert_all_citations_complete(guide)

        # Placa 13 × 13 cm com rebites
        placa = guide["placa_advertencia"]
        assert placa["modelo_visual"] == "cpfl_quadrada_13x13"
        assert "13 × 13 cm" in placa["dimensoes"]
        assert placa["quantidade_minima"] == 2
        assert "rebit" in placa["fixacao"].lower()

        by_id = {item["id"]: item for item in guide["itens"]}
        assert by_id["cpfl-pre-inversor-inmetro-afci"]["obrigatoriedade"] == "obrigatorio"
        assert "afci" in by_id["cpfl-pre-inversor-inmetro-afci"]["resumo"].lower()
        assert by_id["cpfl-pre-fotos-padrao-disjuntor"]["obrigatoriedade"] == "recomendado"

        # Particularidade Lins/Piratininga somente em CPFL Paulista
        serialized = json.dumps(guide, ensure_ascii=False)
        if utility_key == "CPFL Paulista":
            assert "Lins" in serialized and "Piratininga" in serialized
        else:
            assert "Lins" not in serialized

        # Tópicos ausentes na norma não entram em itens e são declarados
        item_titles = " ".join(item["titulo"].lower() for item in guide["itens"])
        assert "relatório fotográfico" not in item_titles
        assert "vídeo" not in item_titles
        omitted = " ".join(p["topico"].lower() for p in guide["pontos_nao_previstos_na_norma"])
        assert "relatório fotográfico" in omitted
        assert "vídeo" in omitted

        # Sem vazamento de outra concessionária
        for forbidden in ("GRI-EDBR", "GRI-0005", "GRI-0017", "Enel SP", "NDU-001", "DIS-NOR", "25 × 18"):
            assert forbidden not in serialized, f"Vazamento '{forbidden}' em {utility_key}"


def test_enel_sp_requirements_guide_validated_and_honest(env):
    with TestClient(app) as client:
        _register(client, empresa="Solar Enel SP", email="enelsp-guia@example.org")
        res = client.get(GUIDE_URL, params={"utility": "ENEL-SP"})
        assert res.status_code == 200
        assert res.headers.get("cache-control") == "private, no-store"
        guide = res.json()

        assert guide["status"] == "validado_norma_oficial"
        assert guide["distribuidora_chave"] == "Enel SP"
        assert guide["envio_email"]["disponivel"] is False
        assert guide["envio_email"]["status"] == "pendente"
        _assert_all_citations_complete(guide)

        placa = guide["placa_advertencia"]
        assert placa["modelo_visual"] == "enel_adesivo_ou_retangular"
        assert "adesiv" in placa["fixacao"].lower() or "adesiv" in placa["material"].lower()
        assert "perfur" in " ".join(placa["proibicoes"]).lower()
        assert placa["observacao_divergencia"]
        assert "25 × 18 cm" in placa["observacao_divergencia"]
        assert "140 × 270 mm" in placa["observacao_divergencia"]

        by_id = {item["id"]: item for item in guide["itens"]}
        assert by_id["enelsp-pre-inversor-inmetro"]["obrigatoriedade"] == "obrigatorio"
        assert "140/2022" in by_id["enelsp-pre-inversor-inmetro"]["resumo"]
        assert by_id["enelsp-pre-afci-recomendado"]["obrigatoriedade"] == "recomendado"
        assert "afci" in by_id["enelsp-pre-afci-recomendado"]["resumo"].lower()
        assert "515/2023" in by_id["enelsp-pre-afci-recomendado"]["resumo"]
        assert "virtual" in by_id["enelsp-vist-presencial-ou-virtual"]["titulo"].lower()
        anti_text = by_id["enelsp-inst-protecoes-anti-ilhamento"]["resumo"].lower()
        assert "2 s" in anti_text and "180 s" in anti_text

        # Tópicos ausentes na norma não entram em itens e são declarados
        item_titles = " ".join(item["titulo"].lower() for item in guide["itens"])
        assert "foto" not in item_titles
        assert "relatório fotográfico" not in item_titles
        assert "vídeo" not in item_titles
        omitted = " ".join(p["topico"].lower() for p in guide["pontos_nao_previstos_na_norma"])
        assert "foto prévia do disjuntor" in omitted
        assert "relatório fotográfico" in omitted
        assert "vídeo" in omitted

        # Sem vazamento de outra concessionária
        serialized = json.dumps(guide, ensure_ascii=False)
        for forbidden in ("GED 15303", "GED 13", "CPFL", "13 × 13", "NDU-001", "DIS-NOR", "Lins"):
            assert forbidden not in serialized, f"Vazamento '{forbidden}' em Enel SP"


@pytest.mark.parametrize("utility_key", PENDING_KEYS)
def test_unvalidated_utilities_return_pending_without_leaking_rules(env, utility_key):
    with TestClient(app) as client:
        _register(client, empresa=f"Solar Pend", email=f"pend-{utility_key.lower().replace(' ', '').replace('-', '')}@example.org")
        res = client.get(GUIDE_URL, params={"utility": utility_key})
        assert res.status_code == 200
        assert res.headers.get("cache-control") == "private, no-store"
        guide = res.json()

        assert guide["status"] == "pendente_levantamento"
        assert guide["itens"] == []
        assert guide["placa_advertencia"] is None
        assert guide["normas_base"] == []
        assert guide["pontos_nao_previstos_na_norma"] == []
        assert guide["envio_email"]["disponivel"] is False
        assert guide["envio_email"]["status"] == "pendente"

        serialized = json.dumps(guide, ensure_ascii=False)
        for forbidden in ("GED 15303", "GED 13", "GRI-EDBR", "GRI-0005", "13 × 13", "25 × 18"):
            assert forbidden not in serialized, f"Vazamento '{forbidden}' em {utility_key}"


def test_paused_utility_is_removed_from_catalog_and_returns_423(env):
    with TestClient(app) as admin, TestClient(app) as client:
        user = _register(admin, empresa="Admin Guia", email="admin-guia264@example.org")["user"]
        _set_roles(env, user["usuario_id"], platform_role="platform_admin")
        _register(client, empresa="User Guia", email="user-guia264@example.org")

        assert admin.patch(f"{FLAGS_URL}/Enel SP", headers=HEADERS, json={"enabled": False}).status_code == 200
        cat_keys = {item["utility_key"] for item in client.get(CATALOG_URL).json()["itens"]}
        assert "Enel SP" not in cat_keys
        assert "CPFL Paulista" in cat_keys
        assert client.get(GUIDE_URL, params={"utility": "Enel SP"}).status_code == 423
        assert client.get(GUIDE_URL, params={"utility": "ENEL-SP"}).status_code == 423

        assert admin.patch(f"{FLAGS_URL}/Enel SP", headers=HEADERS, json={"enabled": True}).status_code == 200
        assert client.get(GUIDE_URL, params={"utility": "Enel SP"}).status_code == 200


def test_requirements_modules_ast_isolation():
    base = Path(__file__).resolve().parents[1] / "app" / "services" / "utility_modules"
    cpfl_tree = ast.parse((base / "cpfl_gd" / "requirements.py").read_text(encoding="utf-8"))
    enel_tree = ast.parse((base / "enel_gd" / "requirements.py").read_text(encoding="utf-8"))

    def imported_names(tree: ast.AST) -> set[str]:
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
        return names

    cpfl_imports = imported_names(cpfl_tree)
    enel_imports = imported_names(enel_tree)
    assert not any("enel" in name for name in cpfl_imports), f"cpfl importa enel: {cpfl_imports}"
    assert not any("cpfl" in name for name in enel_imports), f"enel importa cpfl: {enel_imports}"
