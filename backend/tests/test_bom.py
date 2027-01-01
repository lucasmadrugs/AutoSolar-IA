import csv
import io
import zipfile
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.services.equipment_library import ensure_default_equipment_library
from _project_version import url_version_headers


def register(client):
    result = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "nome_empresa": "Solar",
            "nome_usuario": "Teste",
            "email": f"{uuid4()}@example.org",
            "password": "TesteSolar123",
        },
    )
    assert result.status_code == 201


@pytest.fixture(scope="module")
def users(tmp_path_factory):
    path = tmp_path_factory.mktemp("bom")
    engine = create_engine(f"sqlite:///{path}/db.sqlite", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(path / "private"))
        patch.setitem(app.dependency_overrides, database.get_db, session)
        with Session(engine) as db:
            ensure_default_equipment_library(db)
            # Ficha sintética apenas para os ensaios de DPS e paralelismo.
            module_id = db.query(EquipmentDocument).filter_by(model_name="Jinko Tiger Neo N-Type 555W TOPCon").one().id
            base = db.query(EquipmentDocument).filter_by(model_name="Growatt MIN 5000TL-X (5,0 kW)").one()
            inverter_id = base.id
            db.add(EquipmentDocument(
                id="test-parallel", category="inverter", brand="Teste", model_name="Ensaio de proteções",
                power_label="5 kW", popularity_rank=9999,
                specs_json={**base.specs_json, "mppt_count": 3, "max_input_current_a": 50,
                            "max_dc_voltage_v": 1000, "mppt_max_v": 800, "strings_per_mppt": 3},
            ))
            db.commit()
        a, b = TestClient(app), TestClient(app)
        register(a)
        register(b)
        from _entitlement_test_helper import grant_test_access_window
        from sqlalchemy import select
        from app.models.integrador import Integrador
        with Session(engine) as _db:
            for _tid in _db.scalars(select(Integrador.id)).all():
                grant_test_access_window(engine, _tid)

        def create(utility="CPFL Paulista"):
            response = a.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Teste BOM",
                    "module_doc_id": module_id,
                    "inverter_doc_id": inverter_id,
                    "installation_address": "Campinas - SP",
                    "utility_company": utility,
                    "consumption_history": [{"month": "JAN/26", "kwh": 650}],
                },
            )
            assert response.status_code == 201, response.text
            return response.json()["id"]

        create()
        pid = create()
        with Session(engine) as db:
            p = db.get(Project, pid)
            p.code = "AS-2026-0002"
            db.commit()
        yield a, b, pid, create
        a.close()
        b.close()
    engine.dispose()


def preview(a, pid, config=None):
    response = a.post(f"/api/v1/bom/{pid}/preview", json=config)
    assert response.status_code == 200, response.text
    return response.json()["bom"]


def test_legacy_read_only(users):
    a, _, pid, _ = users
    url = "/api/v1/projects/" + pid
    before = a.get(url).json()
    bom = preview(a, pid)
    assert bom["values"]["modules"] == before["module_count"]
    assert before["code"] == "AS-2026-0002"
    assert "bom" not in before["sizing_details"]
    assert all(row["preco_unitario"] is None for row in bom["items"])
    assert a.get(url).json() == before


@pytest.mark.parametrize(
    "values,code,level",
    [
        (
            {
                "modules": 12,
                "mppt_count": 1,
                "parallel": 3,
                "strings_per_mppt": 3,
                "max_input_current_a": 50,
                "fuse": "Sem fusível",
            },
            "gpv",
            "error",
        ),
        ({"fuse": "Ambos os polos", "fuse_a": 10, "max_fuse": 25}, "fuse_range", "error"),
        ({"fuse": "Ambos os polos", "fuse_a": 32, "max_fuse": 25}, "fuse_range", "error"),
        ({"dc_insulation": "PVC comum"}, "pvc", "error"),
        ({"dc_class": "DPS CA"}, "ucpv", "error"),
        (
            {"modules": 12, "mppt_count": 1, "max_dc_voltage_v": 1000, "mppt_max_v": 800, "ucpv": 600},
            "ucpv",
            "error",
        ),
        ({"dc_distance": 240, "dc_section": 4}, "dc_drop", "error"),
        ({"breaker": 10}, "breaker", "error"),
        ({"breaker": 63, "ac_section": 6, "ac_group": 2, "temperature": 40}, "breaker", "error"),
        ({"male": "A", "female": "B"}, "mixed", "warning"),
        ({"dr_type": "AC", "required_dr": "A"}, "dr", "warning"),
        ({"dr_type": "A", "required_dr": "B"}, "dr", "warning"),
        ({"spda": True, "separated": False, "dc_class": "II"}, "spda", "warning"),
        ({"spda": True, "separated": False, "pe": 6}, "pe", "warning"),
        ({"dr": "Sem DR", "dr_note": ""}, "dr_note", "error"),
        ({"icu": 3, "fault": 5}, "icu", "error"),
    ],
)
def test_alerts(users, values, code, level):
    a, _, pid, _ = users
    config = preview(a, pid)["config"]
    if values.get("max_dc_voltage_v") == 1000 or code == "gpv":
        config["inverter_doc_id"] = "test-parallel"
    config["values"].update(values)
    result = preview(a, pid, config)
    assert any(x["code"] == code and x["level"] == level for x in result["alerts"]), result["alerts"]
    if level == "error":
        assert a.patch("/api/v1/projects/" + pid, headers=url_version_headers(a, "/api/v1/projects/" + pid), json={"bom": config}).status_code == 422


def test_same_mppt_only_and_automatic_fuses(users):
    a, _, pid, _ = users
    config = preview(a, pid)["config"]
    config["inverter_doc_id"] = "test-parallel"
    config["values"].update(
        modules=12, mppt_count=1, parallel=3, strings_per_mppt=3, max_input_current_a=50, max_fuse=25
    )
    result = preview(a, pid, config)
    assert not [x for x in result["alerts"] if x["level"] == "error"]
    assert sum(x["quantidade"] for x in result["items"] if x["subcategoria"] == "gpv") == 6
    config["values"].update(mppt_count=3, parallel=1)
    assert preview(a, pid, config)["values"]["fuse"] == "Sem fusível"


def test_cost_changes(users):
    a, _, pid, _ = users
    config = preview(a, pid)["config"]
    config["values"].update(
        pricing="Kit",
        labor="Por módulo",
        battery="Sim",
        batteries=2,
        freight=True,
        bdi=10,
        margin=20,
        taxes=10,
        discount=5,
    )
    config["lines"] = {}
    # Valores sintéticos restritos ao teste.
    prices = {"frame": 11, "battery": 2, "cable_ac": 3, "cable_dc": 4, "labor": 5, "freight": 6}
    for x in preview(a, pid, config)["items"]:
        config["lines"][x["chave"]] = {"preco_unitario": prices.get(x["subcategoria"], 0)}
    cost = 11 + 2 * 2 + 15 * 3 * 3 + 24 * 2 * 4 + 10 * 5 + 6

    def check(expected):
        totals = preview(a, pid, config)["totals"]
        assert totals["cost"] == expected
        assert totals["per_wp"] == round(expected / 5550, 4)
        assert totals["final"] == float(
            (Decimal(expected) * Decimal("1.1") * Decimal("1.2") * Decimal(".95") / Decimal(".90")).quantize(
                Decimal(".01"), rounding=ROUND_HALF_UP
            )
        )

    check(cost)
    config["values"].update(batteries=3, ac_distance=20, dc_distance=30, freight=False)
    cost += 2 + 5 * 3 * 3 + 6 * 2 * 4 - 6
    check(cost)
    config["values"].update(roof="Metálico trapezoidal", dc_section=10)
    changed = preview(a, pid, config)
    assert changed["totals"]["unpriced"] == 2
    check(cost - 11 - 30 * 2 * 4)


def test_cross_tenant_catalog_and_preset(users):
    a, b, pid, _ = users
    row = {
        "chave": "extra",
        "categoria": "Estrutura",
        "subcategoria": "extra",
        "fabricante": "",
        "modelo": "Serviço",
        "unidade": "vb",
        "preco_unitario": 1.25,
    }
    for client, price in [(a, 1.25), (b, 33)]:
        assert client.get("/api/v1/bom").json()["presets"] == []
        assert client.get("/api/v1/bom").json()["catalog"] == []
        assert client.put("/api/v1/bom/catalogo", json=[dict(row, preco_unitario=price)]).status_code == 200
        assert (
            client.put(
                "/api/v1/bom/presets", json={"nome": "Padrão", "config": {"values": {"margin": price}}}
            ).status_code
            == 200
        )
    for client, price in [(a, 1.25), (b, 33)]:
        data = client.get("/api/v1/bom").json()
        assert data["catalog"][0]["preco_unitario"] == price
        assert data["presets"][0]["config"]["values"]["margin"] == price
    assert b.post(f"/api/v1/bom/{pid}/preview").status_code in (403, 404)
    assert b.patch("/api/v1/projects/" + pid, headers={"X-Project-Version": "1"}, json={"bom": {}}).status_code in (403, 404)


def pdf_text(content):
    return " ".join(" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(content)).pages)


@pytest.mark.parametrize("utility", ["CPFL Paulista", "Light"])
def test_applied_bom_documents(users, utility):
    a, _, _, create = users
    pid = create(utility)
    url = "/api/v1/projects/" + pid
    config = preview(a, pid)["config"]
    config["values"].update(
        roof="Carport",
        curve="D",
        curve_note="Conforme estudo",
        dr_type="B",
        dr_ma=100,
        dc_class="I+II",
        ac_class="I+II",
        pe=16,
        battery="Sim",
        kwh=5,
        backup="ATS",
        entrance="Medição indireta TC/TP",
        relay=True,
        disconnect="Sim",
        freight=True,
        commissioning=True,
    )
    initial = preview(a, pid, config)
    config["lines"] = {
        x["chave"]: {
            "preco_unitario": 100 if x["subcategoria"] == "module" else 0,
            "incluir_na_proposta": x["subcategoria"] != "freight",
        }
        for x in initial["items"]
    }
    result = a.patch(url, headers=url_version_headers(a, url), json={"bom": config})
    assert result.status_code == 200, result.text
    assert result.json()["project_price_brl"] == 1000
    assert a.post(url + "/proposal/preview", json={"margin_percent": 100}).json()["final_price_brl"] == 1000
    proposal = a.get(url + "/proposal/pdf")
    # A simulação admite a bateria de referência, a oferta exige modelo validado.
    assert proposal.status_code == 422
    assert "Bateria" in proposal.text and "catálogo" in proposal.text
    assert "preço final" not in proposal.text
    response = a.post(url + "/homologation/dossier/zip", headers={"X-Declaracao": "revisao-tecnica-v1"})
    if utility == "CPFL Paulista":
        # Bateria e medição indireta não podem acionar o pacote genérico no lugar de E/F.
        assert response.status_code == 422
        assert all(cause in response.text for cause in ("CPFL_ANEXOS_FORA_DO_ESCOPO", "Bateria", "indireta"))
        return
    assert response.status_code == 200, response.text[:400]
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        items = list(csv.DictReader(io.StringIO(z.read("bom_materiais.csv").decode("utf-8-sig")), delimiter=";"))
        assert len(items) == len(initial["items"])
        assert sum(x.startswith("datasheets/") for x in z.namelist()) >= 2
        assert not any(name.startswith("04_") for name in z.namelist())
        memorial = pdf_text(z.read("02_Memorial_Descritivo_Tecnico.pdf"))
        assert "Carport" in memorial and "Rapid Shutdown" in memorial
        dxf = z.read("03_Diagrama_Unifilar.dxf").decode()
        for keyword in ["Curva D", "IDR tipo B", "I+II", "TC/TP", "16 mm²", "BEP", "Relé"]:
            assert keyword in dxf
    config["lines"][initial["items"][0]["chave"]]["preco_unitario"] = 112
    assert preview(a, pid, config)["totals"]["delta"] == 120
    result = a.patch(url, headers=url_version_headers(a, url), json={"tariff_brl_kwh": 1.1})
    assert result.json()["sizing_details"]["bom"]["totals"]["cost"] == 1000


def test_mixed_inverters_and_geometry(users):
    a, _, _, create = users
    pid = create()
    config = preview(a, pid)["config"]
    library = a.get("/api/v1/equipment-library").json()
    extra = next(row["id"] for row in library if "SG4.0RS" in row["model_name"])
    config["values"].update(modules=16, units=1, zero=True, spda=True, separated=False, latitude=-23, tilt=23)
    config["inverters"] = [{"doc_id": extra, "units": 1, "modules": 6}]
    bom = preview(a, pid, config)
    assert sum(size for size, _ in bom["strings"]) == 16
    assert len(bom["values"]["branches"]) == 2
    assert bom["values"]["pe"] == 16
    assert bom["values"]["dc_class"] == bom["values"]["ac_class"] == "I+II"
    assert sum(x["quantidade"] for x in bom["items"] if x["subcategoria"] == "smart") == 1
    config["values"]["azimuth"] = 180
    assert preview(a, pid, config)["values"]["projection"] < bom["values"]["projection"]
    result = a.patch("/api/v1/projects/" + pid, headers=url_version_headers(a, "/api/v1/projects/" + pid), json={"bom": config})
    assert result.status_code == 200, result.text
    assert result.json()["inverter_power_kw"] == 9
    assert result.json()["sizing_details"]["inverter_quantity"] == 2


def test_catalog_pdf_and_price_snapshot(users):
    from pypdf import PdfWriter

    a, b, _, create = users
    pid = create()
    item = {
        "chave": "privado",
        "categoria": "Estrutura",
        "subcategoria": "extra",
        "unidade": "un",
        "modelo": "Item de teste",
        "preco_unitario": 12.34,
    }
    path = "/api/v1/bom/catalogo"
    assert a.put(path, json=[item]).status_code == 200
    pdf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf)
    files = {"file": ("teste.pdf", pdf.getvalue(), "application/pdf")}
    assert b.post(path + "/privado/pdf", files=files).status_code == 404
    response = a.post(path + "/privado/pdf", files=files)
    assert response.status_code == 200
    url = response.json()["datasheet_url"]
    assert a.get(url).content == pdf.getvalue()
    assert b.get(url).status_code in (403, 404)
    config = preview(a, pid)["config"]
    config.update(extras=["privado"])
    path_project = "/api/v1/projects/" + pid
    result = a.patch(path_project, headers=url_version_headers(a, path_project), json={"bom": config})
    assert result.status_code == 200, result.text
    item["preco_unitario"] = 25
    assert a.put(path, json=[item]).status_code == 200
    assert preview(a, pid)["totals"]["cost"] == 12.34
    assert preview(a, pid, config)["totals"]["cost"] == 25
    response = a.post(path_project + "/homologation/dossier/zip", headers={"X-Declaracao": "revisao-tecnica-v1"})
    assert response.status_code == 200, response.text[:400]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert pdf.getvalue() in [archive.read(k) for k in archive.namelist() if k.startswith("datasheets/")]


def test_unpriced_pdf_and_no_fabricated_certificates(users):
    a, _, _, create = users
    pid = create()
    bom = preview(a, pid)
    assert all(not item["certificacao_ref"] for item in bom["items"])
    config = bom["config"]
    result = a.patch("/api/v1/projects/" + pid, headers=url_version_headers(a, "/api/v1/projects/" + pid), json={"bom": config})
    assert result.status_code == 200, result.text
    assert result.json()["project_price_is_estimate"]
    assert result.json()["project_price_brl"] == 0
    response = a.get("/api/v1/projects/" + pid + "/proposal/pdf")
    assert response.status_code == 422
    assert "Orçamento parcial" in response.text and "preços pendentes" in response.text


KITS = "/api/v1/bom/kits"


def test_kit_lifecycle_and_tenants(users):
    a, b, pid, create = users
    before = a.get("/api/v1/projects/" + pid).json()
    config = preview(a, pid)["config"]
    config["values"].update(
        roof="Carport",
        latitude=-24,
        location="Local privado",
        confirmed=True,
        modules=10,
        units=1,
        spda=True,
        separated=False,
        battery="Sim",
        kwh=5,
    )
    payload = {"project_id": pid, "nome": "Residencial", "descricao": "Cobertura", "config": config}
    assert b.post(KITS, json=payload).status_code in (403, 404)
    assert a.post(KITS, json=dict(payload, tenant_id="outro")).status_code == 422
    invalid = dict(config, values={**config["values"], "dc_insulation": "PVC comum"})
    assert a.post(KITS, json=dict(payload, config=invalid)).status_code == 422
    result = a.post(KITS, json=payload)
    assert result.status_code == 201, result.text
    kit = result.json()
    assert kit["resumo"]["kwp"] == 5.55 and kit["resumo"]["bateria"]
    assert kit["resumo"]["sem_preco"] > 0
    assert "Local privado" not in result.text and pid not in result.text
    assert a.get("/api/v1/projects/" + pid).json() == before
    assert b.get(KITS).json() == []
    assert b.get(KITS + "/projetos").json() == []
    choices = a.get(KITS + "/projetos").json()
    assert any(row["id"] == pid for row in choices)
    assert all(set(row) == {"id", "code", "client_name"} for row in choices)
    assert a.post(KITS, json=dict(payload, nome=" RESIDENCIAL ")).status_code == 409
    path = KITS + "/" + kit["id"]
    assert b.patch(path, json={"versao": 1, "nome": "B"}).status_code == 404
    assert b.delete(path + "?versao=1").status_code == 404
    assert b.post(path + "/simular", json={"versao": 1, "project_id": pid}).status_code == 404
    updated = a.patch(path, json={"nome": "Garagem", "versao": 1, "favorito": True}).json()
    assert updated["versao"] == 2 and updated["favorito"]
    assert a.patch(path, json={"versao": 1, "nome": "antigo"}).status_code == 409
    assert a.delete(path + "?versao=1").status_code == 409
    dest = create()
    url = "/api/v1/projects/" + dest
    original = a.get(url).json()
    response = a.post(path + "/simular", json={"versao": 2, "project_id": dest})
    assert response.status_code == 200, response.text
    bom = response.json()["bom"]
    assert bom["values"]["location"] != "Local privado" and not bom["values"]["confirmed"]
    assert not bom["values"]["spda"] and bom["values"]["roof"] != "Carport"
    assert bom["config"]["module_doc_id"] and bom["config"]["inverter_doc_id"]
    assert a.get(url).json() == original
    applied = a.patch(url, headers=url_version_headers(a, url), json={"bom": bom["config"]})
    assert applied.status_code == 200, applied.text
    snapshot = a.get(url).json()
    config["values"]["roof"] = "Solo · tracker"
    replaced = a.patch(path, json={"versao": 2, "origem": {"project_id": pid, "config": config}}).json()
    assert replaced["resumo"]["estrutura"] == "Definir no projeto"
    assert a.delete(path + "?versao=3").status_code == 204
    assert a.get(url).json() == snapshot
    assert not a.get(KITS).json()


def test_kit_price_policy(users):
    a, _, _, create = users
    src, dst = create(), create()
    config = preview(a, src)["config"]
    config["values"].update(modules=10, units=1, dc_distance=30)
    cable = next(x for x in preview(a, src, config)["items"] if x["subcategoria"] == "cable_dc")
    key = cable["chave"]
    config["lines"] = {key: {"preco_unitario": 4}}
    assert a.patch("/api/v1/projects/" + src, headers=url_version_headers(a, "/api/v1/projects/" + src), json={"bom": config}).status_code == 200
    kit = a.post(KITS, json={"project_id": src, "nome": "Teste preços"}).json()
    line = {
        k: cable[k] for k in ("categoria", "subcategoria", "modelo", "unidade", "chave", "especificacoes_json")
    }
    assert a.put("/api/v1/bom/catalogo", json=[dict(line, preco_unitario=5)]).status_code == 200
    # A metragem é a do destino (24 m por string), não os 30 m da origem.
    for policy, total in [("kit", 192), ("catalogo", 240), ("kit", 192)]:
        response = a.post(
            KITS + "/" + kit["id"] + "/simular", json={"project_id": dst, "versao": 1, "precos": policy}
        )
        assert response.status_code == 200, response.text
        assert response.json()["bom"]["totals"]["cost"] == total
    site = {
        "installation_address": "Campinas - SP",
        "utility_company": "CPFL Paulista",
        "consumption_history": [{"month": "JAN/26", "kwh": 710}],
        "kit": {"id": kit["id"], "versao": 1, "precos": "catalogo"},
    }
    review = a.post(KITS + "/prever", json=site).json()
    assert review["bom"]["totals"]["cost"] == 240
    assert a.put("/api/v1/bom/catalogo", json=[dict(line, preco_unitario=6)]).status_code == 200
    site["kit"]["revisao"] = review["revisao"]
    changed = a.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json=dict(site, client_name="Prévia desatualizada"),
    )
    assert changed.status_code == 409 and "preços mudaram" in changed.json()["detail"]
    assert a.delete(KITS + "/" + kit["id"] + "?versao=1").status_code == 204


def test_kit_new_project_preview_and_real_usage(users):
    a, b, pid, _ = users
    config = preview(a, pid)["config"]
    config["values"].update(roof="Carport", modules=10, units=1, confirmed=True, latitude=-23)
    kit = a.post(KITS, json={"project_id": pid, "nome": "Novo projeto", "config": config}).json()
    choice = {"id": kit["id"], "versao": 1, "precos": "kit"}
    site = {
        "kit": choice,
        "installation_address": "Campinas - SP",
        "utility_company": "CPFL Paulista",
        "consumption_history": [{"month": "JAN/26", "kwh": 710}],
    }
    preview_url = KITS + "/prever"
    path = KITS + "/" + kit["id"]
    headers = {"X-Declaracao": "dados-cliente-v1"}
    payload = dict(site, kit=dict(choice, revisao="0" * 64), client_name="Teste criação com kit")
    assert b.post(preview_url, json=site).status_code == 404
    assert b.post("/api/v1/projects", json=payload, headers=headers).status_code == 404
    assert not b.get(KITS + "/projetos").json()
    before = a.get(KITS + "/projetos").json()
    response = a.post(preview_url, json=site)
    assert response.status_code == 200, response.text
    sizing = response.json()
    assert sizing["average_consumption_kwh"] == 710
    assert sizing["bom"]["config"]["kit_id"] == kit["id"]
    assert not sizing["bom"]["values"]["confirmed"]
    assert sizing["bom"]["values"]["roof"] != "Carport"
    info = a.get(KITS, params={"alvo_kwp": 6, "ligacao": "Bifásico"}).json()[0]
    assert info["distancia_kwp"] == 0.45 and info["projetos"] == 0
    assert info["resumo"]["fase"] == sizing["inverter_phase"]
    assert a.patch(path, json={"versao": 1, "favorito": True}).status_code == 200
    assert a.post(preview_url, json=site).status_code == 409
    assert a.post("/api/v1/projects", json=payload, headers=headers).status_code == 409
    assert a.get(KITS + "/projetos").json() == before
    choice["versao"] = 2
    payload["kit"].update(versao=2)
    assert a.post("/api/v1/projects", json=payload, headers=headers).status_code == 409
    assert a.get(KITS + "/projetos").json() == before
    payload["kit"]["revisao"] = a.post(preview_url, json=site).json()["revisao"]
    response = a.post("/api/v1/projects", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    created = response.json()
    bom = created["sizing_details"]["bom"]
    assert bom["config"]["kit_id"] == kit["id"]
    assert bom["items"] == sizing["bom"]["items"]
    assert bom["totals"] == sizing["bom"]["totals"]
    assert created["system_power_kwp"] == sizing["system_power_kwp"]
    assert a.get(KITS).json()[0]["projetos"] == 1
    assert a.patch("/api/v1/projects/" + created["id"], headers=url_version_headers(a, "/api/v1/projects/" + created["id"]), json={"bom": bom["config"]}).status_code == 200
    assert a.get(KITS).json()[0]["projetos"] == 1
    assert a.delete(path + "?versao=2").status_code == 204


def test_preferences_omit_site_generation_and_quantities(users):
    a, _, pid, _ = users
    config = preview(a, pid)["config"]
    config["values"].update(roof="Carport", latitude=-23, confirmed=True, units=2, modules=16)
    config.update(
        kit_id="old",
        lines={
            "module:id": {"preco_unitario": 1},
            "cable_dc:id": {"preco_unitario": 2, "quantidade": 15},
        },
    )
    result = a.put("/api/v1/bom/presets", json={"nome": "Garagem", "config": config})
    assert result.status_code == 200
    presets = a.get("/api/v1/bom").json()["presets"]
    prefs = next(p["preferencias"] for p in presets if p["nome"] == "Garagem")
    assert prefs["values"]["roof"] == "Carport"
    assert not prefs["values"].keys() & {"modules", "units", "latitude", "confirmed", "dc_distance", "ac_distance"}
    assert prefs["lines"] == {"cable_dc:id": {"preco_unitario": 2}}
    assert not prefs.keys() & {"kit_id", "module_doc_id", "inverter_doc_id"}


def test_diagram_preserves_applied_bom(users):
    client, _, _, create = users
    pid = create()
    path = "/api/v1/projects/" + pid
    saved = client.patch(path, headers=url_version_headers(client, path), json={"bom": preview(client, pid)["config"]}).json()["sizing_details"]["bom"]
    editor = f"/api/projetos/{pid}/diagrama/editor"
    manifest = client.get(editor).json()
    for key in ("string_box_cc", "chave_seccionadora_ca"):
        assert not any(s["zone_type"] == key for s in manifest["insert_slots"])
        assert not any(z["zone_id"] == key and z["removable"] for z in manifest["zones"])
    response = client.put(editor, headers=url_version_headers(client, editor), json={
        "variante": manifest["variante"], "revisao": 0,
        "overrides_ativos": {"carimbo": {"values": {"texto_1": "Revisão de teste"}}},
    })
    assert response.status_code == 200
    assert client.get(path).json()["sizing_details"]["bom"] == saved

def test_safety_limits_and_small_rooftop(users):
    a, _, _, create = users
    pid = create()
    config = preview(a, pid)["config"]
    config["values"].update(modules=11, mppt_count=1, max_dc_voltage_v=1000)
    result = preview(a, pid, config)
    assert any(x["code"] == "limit_max_dc_voltage_v" and x["level"] == "error" for x in result["alerts"])
    assert result["values"]["max_dc_voltage_v"] == 550
    assert a.patch(f"/api/v1/projects/{pid}", headers=url_version_headers(a, f"/api/v1/projects/{pid}"), json={"bom": config}).status_code == 422
    config = preview(a, pid)["config"]
    config["values"].update(modules=3)
    small = preview(a, pid, config)
    assert small["strings"] == [[3, 1]]
    assert not any(x["code"] == "mppt_voltage" for x in small["alerts"])


def test_partial_quote_and_zero_export(users):
    a, _, _, create = users
    pid = create()
    url = f"/api/v1/projects/{pid}"
    bom = preview(a, pid)
    config = bom["config"]
    config["lines"] = {bom["items"][0]["chave"]: {"preco_unitario": 10}}
    config["values"].update(zero=True, simultaneity=30)
    saved = a.patch(url, headers=url_version_headers(a, url), json={"bom": config})
    assert saved.status_code == 200, saved.text
    analysis = a.get(url + "/proposal").json()
    assert analysis["partial_budget"] and analysis["zero_export"]
    assert analysis["simple_payback_years"] is analysis["npv_brl"] is analysis["irr_annual_pct"] is None
    assert not analysis["cash_flow_25y"] and not analysis["financing_options"]
    assert analysis["avg_monthly_savings_brl"] == saved.json()["estimated_monthly_savings_brl"]
    assert analysis["avg_monthly_savings_brl"] == pytest.approx(analysis["avg_monthly_generation_kwh"] * .92, abs=.1)
    assert analysis["avg_monthly_savings_brl"] < 200
    assert analysis["fio_b_year1_transition_pct"] == 0
    response = a.post(url + "/proposal/pdf", json={"proposal_type": "simple"})
    assert response.status_code == 422
    assert "Orçamento parcial" in response.text
    config["values"]["zero"] = False
    assert a.patch(url, headers=url_version_headers(a, url), json={"bom": config}).status_code == 200
    assert a.get(url + "/proposal").json()["avg_monthly_savings_brl"] > 400


def test_solar_snapshot_tenant_and_address(users, monkeypatch):
    from app.services import irradiation
    a, b, _, create = users
    pid = create()
    url = f"/api/v1/projects/{pid}"
    api = "/api/v1/sizing/irradiation"
    monkeypatch.setattr(irradiation, "_power", lambda *args: dict(
        source="nasa", monthly=[4] * 12, temperatures=[22] * 12, hsp=4))
    assert b.post(api, json={"project_id": pid}).status_code in (403, 404)
    assert a.post(api, json={"cep": "19273-000"}).json()["city"] == "Rosana"
    assert a.post(api, json={"cep": "00000000"}).status_code == 404
    config = preview(a, pid)["config"]
    config["values"].update(tilt=20)
    assert a.patch(url, headers=url_version_headers(a, url), json={"bom": config}).status_code == 200
    data = a.post(api, json={"project_id": pid}).json()
    assert len(data["nasa"]["inclined"]) == 12
    choice = {"irradiation": {"source": "nasa", "revision": data["nasa"]["revision"]}}
    updated = a.patch(url, headers=url_version_headers(a, url), json=choice)
    assert updated.status_code == 200, updated.text
    original = updated.json()["sizing_details"]
    assert original["hsp_kwh_m2_day"] == 4
    assert original["irradiation_detail"] == "NASA POWER · climatologia mensal"
    saved = a.post(api, json={"project_id": pid}).json()
    assert saved["nasa_status"] == "saved" and saved["nasa"]["hsp"] == 4
    monkeypatch.setattr(irradiation, "nasa", lambda *args: None)
    analysis = a.get(url + "/proposal").json()
    assert analysis["hsp_annual_avg"] == 4
    assert analysis["irradiation_source"] == "NASA POWER"
    assert a.get(url + "/homologation").json()["calculations"]["irradiation_source"] == "NASA POWER"
    assert analysis["avg_monthly_generation_kwh"] == original["estimated_monthly_generation_kwh"]
    moved = a.patch(url, headers=url_version_headers(a, url), json={"installation_address": "Rua São Paulo, 10 - Belo Horizonte - MG"})
    assert moved.status_code == 200
    after = moved.json()["sizing_details"]
    assert after["hsp_kwh_m2_day"] == 5.34
    assert after["irradiation_detail"] == "AutoSolar · estimativa municipal de Belo Horizonte"
    assert after["bom"]["values"]["latitude"] != original["bom"]["values"]["latitude"]
    assert original["bom"]["items"] == after["bom"]["items"]
    assert a.patch(url, headers=url_version_headers(a, url), json=choice).status_code == 409


def test_legacy_quantities_and_power_match(users):
    a, _, _, create = users
    pid = create()
    url = f"/api/v1/projects/{pid}"
    for wp in (515, 575, 580, 605, 700):
        res = a.post("/api/v1/sizing/quick", json={"module_power_wp": wp})
        assert res.json()["module_power_wp"] == wp
        assert res.json()["selected_module_doc_id"] is None
        assert not res.json()["module_inmetro_registry"]
    original = a.patch(url, headers=url_version_headers(a, url), json={"module_count_override": 16, "inverter_quantity": 2}).json()
    updated = a.patch(url, headers=url_version_headers(a, url), json={"tariff_brl_kwh": .96}).json()
    assert updated["sizing_details"]["tariff_brl_kwh"] == .96
    assert updated["estimated_monthly_savings_brl"] > original["estimated_monthly_savings_brl"]
    assert original["module_count"] == updated["module_count"] == 16
    assert original["sizing_details"]["inverter_quantity"] == updated["sizing_details"]["inverter_quantity"] == 2


CAT = "/api/v1/bom/catalogo"


def create_item(client, **fields):
    payload = dict(categoria="Estrutura", subcategoria="extra", modelo="Perfil teste", unidade="un")
    result = client.post(CAT + "/itens", json={**payload, **fields})
    assert result.status_code == 201, result.text
    return result.json()


def test_catalog_crud_prices_and_isolation(users):
    a, b, _, _ = users
    for route in (CAT, KITS, "/api/v1/bom"):
        assert a.get(route).headers["Cache-Control"] == "private, no-store"
    item = create_item(a, preco_unitario="1.3456")
    path = CAT + "/itens/" + item["id"]
    data = a.get(path).json()
    assert data["preco_unitario"] == 1.3456
    payload = dict(categoria="Estrutura", subcategoria="extra", modelo="Perfil editado",
                   unidade="un", observacao="Interna", favorito=True)
    assert a.put(path, json=payload).status_code == 200
    assert a.get(path).json()["observacao"] == "Interna"
    assert b.get(path).status_code == b.put(path, json=payload).status_code == 404
    assert b.patch(path, json={"ativo": False}).status_code == b.delete(path).status_code == 404
    price = {"id": item["id"], "preco_unitario": 0}
    assert b.put(CAT + "/precos", json=[price]).status_code == 404
    other = create_item(a, preco_unitario=3)
    prices = [price, {"id": other["id"], "preco_unitario": None}]
    for invalid in (-1, 0.00001):
        assert a.put(CAT + "/precos", json=[dict(price, preco_unitario=invalid)]).status_code == 422
    assert a.put(CAT + "/precos", json=prices).json() == {"updated": 2}
    assert a.get(path).json()["preco_unitario"] == 0
    assert a.get(CAT + "/itens/" + other["id"]).json()["preco_unitario"] is None
    assert a.delete(path).status_code == 204
    assert a.get(path).status_code == 404


def test_catalog_members_read_only(users):
    from app.models.integrador import Usuario

    a, _, _, _ = users
    with next(app.dependency_overrides[database.get_db]()) as db:
        user = db.query(Usuario).filter_by(integrador_id=a.get("/api/v1/auth/me").json()["user"]["integrador_id"]).one()
        user.role = "member"
        db.commit()
        try:
            assert a.get(CAT).json()["can_edit"] is False
            assert a.post(KITS, json={"nome": "Teste", "project_id": "x"}).status_code == 403
            assert a.put(CAT + "/precos", json=[{"id": "x", "preco_unitario": 1}]).status_code == 403
            assert a.put(CAT, json=[dict(chave="x", categoria="Estrutura", subcategoria="extra",
                                        modelo="Teste", unidade="un")]).status_code == 403
        finally:
            user.role = "admin"
            db.commit()


def test_direct_kit_snapshot_and_tenants(users):
    from app.models.bom import BomKit, CatalogItem

    a, b, _, create = users
    inventory = a.get(CAT).json()["items"]
    components = []
    for name, qty, price in [("555W TOPCon", 10, 100), ("MIN 5000TL-X", 1, 1000)]:
        item = next(i for i in inventory if name in i["modelo"])
        assert not item["proprio"] and item["preco_unitario"] is None
        result = a.post(CAT + "/vinculos", json={"chave": item["chave"]})
        assert result.status_code == 201, result.text
        components.append(dict(id=result.json()["id"], quantidade=qty, preco_unitario=price))
    module = components[0]["id"]
    frame = create_item(a, subcategoria="frame", unidade="kit")
    cable = create_item(a, categoria="Cabos & Infra", subcategoria="cable_dc", unidade="m")
    components.extend([dict(id=frame["id"], quantidade=1, preco_unitario=None),
                       dict(id=cable["id"], quantidade=60, preco_unitario="1.1111")])
    prices = [{"id": x["id"], "preco_unitario": x["preco_unitario"]} for x in components]
    assert a.put(CAT + "/precos", json=prices).is_success
    data = {"nome": "Kit direto", "composicao": components}
    assert b.post(KITS, json=data).status_code == 404
    assert a.post(KITS, json=dict(data, latitude=1)).status_code == 422
    result = a.post(KITS, json=data)
    assert result.status_code == 201, result.text
    kit = result.json()
    path = KITS + "/" + kit["id"]
    assert kit["resumo"]["sem_preco"] == 1 and kit["resumo"]["custo"] == 2066.67
    assert b.get(path).status_code == 404
    copy = {"id": kit["id"], "versao": 1, "nome": "Cópia"}
    assert b.post(KITS, json=copy).status_code == 404
    assert a.post(KITS, json=copy).json()["resumo"] == kit["resumo"]
    other = dict(data, nome="Sobredimensionado", composicao=[dict(components[0], quantidade=50), components[1]])
    assert any("150%" in x for x in a.post(KITS, json=other).json()["resumo"]["alertas"])
    with next(app.dependency_overrides[database.get_db]()) as db:
        config = db.get(BomKit, kit["id"]).config
        assert config["values"] == {"modules": 10, "units": 1, "pricing": "Kit"}
        assert set(config) == {"values", "lines", "extras", "module_doc_id", "inverter_doc_id", "inverters"}
        row = db.get(CatalogItem, module)
        assert not row.especificacoes_json and not row.datasheet_url
        doc = db.get(EquipmentDocument, config["module_doc_id"])
        doc.brand = "Marca atualizada"
        db.commit()
    fresh = a.get(CAT + "/itens/" + module).json()
    assert fresh["fabricante"] == "Marca atualizada" and fresh["preco_unitario"] == 100
    assert next(i for i in b.get(CAT).json()["items"] if i["chave"] == fresh["chave"])["preco_unitario"] is None
    assert a.put(CAT + "/precos", json=[dict(id=module, preco_unitario=120)]).is_success
    assert next(k for k in a.get(KITS).json() if k["id"] == kit["id"])["precos_divergentes"]
    frame_url = CAT + "/itens/" + frame["id"]
    assert a.delete(frame_url).status_code == 409
    assert a.patch(frame_url, json={"ativo": False}).is_success
    assert a.post(KITS, json=dict(data, nome="Novo")).status_code == 409
    pid = create()
    url = "/api/v1/projects/" + pid
    original = preview(a, pid)["config"]
    original["values"].update(roof="Carport", dc_distance=26)
    assert a.patch(url, headers=url_version_headers(a, url), json={"bom": original}).is_success
    for policy, expected in [("kit", 2066.67), ("catalogo", 2266.67)]:
        before = a.get(url).json()
        result = a.post(path + "/simular", json=dict(versao=1, project_id=pid, precos=policy))
        assert result.status_code == 200, result.text
        assert a.get(url).json() == before
        bom = result.json()["bom"]
        assert bom["values"]["roof"] == "Carport" and bom["values"]["dc_distance"] == 26
        assert bom["totals"]["cost"] == expected
        assert sum(i["subcategoria"] == "cable_dc" for i in bom["items"]) == 1
        assert bom["items"][0]["fabricante"] == "Marca atualizada"
        result = a.patch(url, headers=url_version_headers(a, url), json={"bom": bom["config"]})
        assert result.is_success, result.text
        after = a.get(url).json()
        assert all(before.get(k) == after.get(k) for k in ("client_name", "uc_number", "installation_address"))
        assert after["project_price_brl"] == expected
    assert a.put(CAT + "/precos", json=[dict(id=module, preco_unitario=200)]).is_success
    assert a.get(url).json() == after
    assert a.post(url + "/proposal/preview", json={}).json()["final_price_brl"] == expected
    assert a.delete(frame_url).status_code == 409


def test_custom_document_pending(users):
    a, b, _, create = users
    item = create_item(a, categoria="Geração", subcategoria="module", modelo="Painel comercial",
                       especificacoes_json=dict(power_wp=555, width=1134, length=2278, voc=50, vmpp=42,
                                                isc=14, imp=13, beta_voc=-0.25))
    assert b.post(CAT + "/vinculos", json={"chave": item["chave"]}).status_code == 404
    assert a.delete("/api/v1/equipment-library/" + item["chave"].split(":")[1]).status_code == 409
    pid = create()
    url = "/api/v1/projects/" + pid
    config = preview(a, pid)["config"]
    config.update(module_doc_id=item["chave"].split(":")[1], values={"modules": 10, "units": 1})
    result = a.patch(url, headers=url_version_headers(a, url), json={"bom": config})
    assert result.is_success, result.text
    assert any(i["code"] == "documento_module" for i in result.json()["sizing_details"]["bom"]["alerts"])
    dossier = a.get(url + "/homologation").json()
    assert not dossier["apto_para_protocolo"]
    assert any(c["code"] == "INMETRO_DOCS" and c["status"] == "warning" for c in dossier["checklist"])
    assert any(c["code"] == "BOM_documento_module" for c in dossier["checklist"])


def test_catalog_audit_and_batch_rollback(users):
    from app.models.audit_log import AuditLog

    a, b, _, _ = users
    own = create_item(a, preco_unitario=12)
    foreign = create_item(b)
    rows = [dict(id=item["id"], preco_unitario=91) for item in (own, foreign)]
    assert a.put(CAT + "/precos", json=rows).status_code == 404
    assert a.get(CAT + "/itens/" + own["id"]).json()["preco_unitario"] == 12
    assert a.patch(CAT + "/itens/" + own["id"], json={"ativo": False}).is_success
    user = a.get("/api/v1/auth/me").json()["user"]
    with next(app.dependency_overrides[database.get_db]()) as db:
        events = db.query(AuditLog).filter_by(entidade_id=own["id"]).all()
        assert {e.acao for e in events} == {"CATALOGO_CRIAR", "CATALOGO_PRECO", "CATALOGO_ARQUIVAR"}
        assert all(not e.detalhes and e.integrador_id == user["integrador_id"]
                   and e.usuario_id == user["usuario_id"] for e in events)


def test_shared_writes_require_manager_and_audit_without_values(users):
    from app.models.audit_log import AuditLog
    from app.models.integrador import Usuario

    a, b, _, _ = users
    library = "/api/v1/equipment-library"
    from _manual_module import module, sheet
    payload = module(inmetro_registry="teste")
    preset = dict(nome="Compartilhado", config={"lines": {"item": {"preco_unitario": 75}}})
    path = "/api/v1/bom/presets"
    me = a.get("/api/v1/auth/me").json()["user"]
    result = a.post(library, data=payload, files=sheet())
    assert result.status_code == 201
    doc_id = result.json()["id"]
    url = f"{library}/{doc_id}"
    assert b.delete(url).status_code in (403, 404)
    assert a.put(path, json=preset).is_success
    with next(app.dependency_overrides[database.get_db]()) as db:
        user = db.get(Usuario, me["usuario_id"])
        user.role = "member"
        db.commit()
        try:
            assert a.put(path, json={**preset, "config": {}}).status_code == 403
            for field in ("inmetro_file", "datasheet_file"):
                assert a.post(library, data=payload, files={field: ("teste.pdf", b"invalid")}).status_code == 403
            assert a.post(library, data=payload).status_code == 403
            assert a.delete(url).status_code == 403
            shared = next(p for p in a.get("/api/v1/bom").json()["presets"] if p["nome"] == preset["nome"])
            assert shared["config"]["lines"]["item"]["preco_unitario"] == 75
        finally:
            user.role = "admin"
            db.commit()
        assert a.delete(url).status_code == 204
        events = db.query(AuditLog).filter_by(usuario_id=me["usuario_id"]).filter(
            (AuditLog.entidade_id == doc_id) | (AuditLog.acao == "BOM_PRESET_SALVAR")
        ).all()
        assert {e.acao for e in events} == {"CREATE_CUSTOM_EQUIPMENT", "DELETE_CUSTOM_EQUIPMENT", "BOM_PRESET_SALVAR"}
        assert all(e.entidade_id and e.integrador_id == me["integrador_id"] for e in events)
        for e in events:
            assert set(e.detalhes) == ({"datasheet_sha256"} if e.acao == "CREATE_CUSTOM_EQUIPMENT" else set())


def test_legacy_import_validates_role_specs_certificate_and_real_bom(users):
    a, _, _, create = users
    row = dict(chave="legacy-valid", categoria="Cabos & Infra", subcategoria="cable_dc",
               unidade="m", modelo="Cabo teste", especificacoes_json={"dc_section": 6})
    for change in (dict(subcategoria="inexistente"), dict(unidade="un"), dict(categoria="Estrutura"),
                   dict(especificacoes_json={"ac_section": 6}), dict(especificacoes_json={"dc_section": 5}),
                   dict(especificacoes_json={"inmetro_status": "ativo"}), dict(certificacao_ref="inventada")):
        bad = dict(row, **change, chave="legacy-invalid")
        assert a.put(CAT, json=[row, bad]).status_code == 422
    assert not any(r["chave"].startswith("legacy-") for r in a.get(CAT).json()["items"])
    assert a.put(CAT, json=[row]).is_success
    bom = preview(a, create())
    fields = ("chave", "categoria", "subcategoria", "modelo", "unidade", "fabricante")
    rows = [dict({k: item[k] for k in fields}, especificacoes_json={} if item["section"] <= 2
                 else item["especificacoes_json"]) for item in bom["items"]]
    result = a.put(CAT, json=rows)
    assert result.is_success, result.text
    panel = next(r for r in rows if r["subcategoria"] == "module")
    assert a.put(CAT, json=[dict(panel, subcategoria="inverter")]).status_code == 422


def test_certified_and_in_use_documents_reject_replacement(users):
    from pypdf import PdfWriter

    a, _, _, create = users
    pdf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf)
    file = ("teste.pdf", pdf.getvalue(), "application/pdf")
    from _manual_module import module
    doc = a.post("/api/v1/equipment-library", data=module(model_name="Certificado-550", inmetro_registry="teste"),
                 files={"inmetro_file": file, "datasheet_file": file}).json()
    key = "module:" + doc["id"]
    linked = a.post(CAT + "/vinculos", json={"chave": key}).json()
    assert a.post(f"{CAT}/{key}/pdf", files={"file": file}).status_code == 409
    assert a.get(CAT + "/itens/" + linked["id"]).json()["datasheet_url"] == doc["datasheet_url"]
    fields = dict(categoria="Geração", subcategoria="module", modelo="Painel protegido", unidade="un",
                  especificacoes_json=dict(power_wp=555, width=1134, length=2278, voc=50, vmpp=42,
                                           isc=14, imp=13, beta_voc=-0.25))
    item = create_item(a, **fields)
    pid = create()
    config = preview(a, pid)["config"]
    config.update(module_doc_id=item["chave"].split(":")[1], values={"modules": 10, "units": 1})
    assert a.patch("/api/v1/projects/" + pid, headers=url_version_headers(a, "/api/v1/projects/" + pid), json={"bom": config}).is_success
    url = CAT + "/itens/" + item["id"]
    assert a.put(url, json=dict(fields, modelo="Outro modelo")).status_code == 409
    assert a.post(CAT + "/" + item["chave"] + "/pdf", files={"file": file}).status_code == 409
    assert a.put(CAT + "/precos", json=[dict(id=item["id"], preco_unitario=0)]).is_success
    assert a.get(url).json()["modelo"] == fields["modelo"]


def test_direct_kit_maps_storage_services_and_guards_duplicates(users):
    from app.models.bom import BomKit

    a, _, _, create = users
    parts = []
    inventory = a.get(CAT).json()["items"]
    for name, qty in [("555W TOPCon", 10), ("MIN 5000TL-X", 1)]:
        row = next(i for i in inventory if name in i["modelo"])
        item_id = row["id"] or a.post(CAT + "/vinculos", json={"chave": row["chave"]}).json()["id"]
        parts.append(dict(id=item_id, quantidade=qty, preco_unitario=0))

    def component(category, role, unit, qty=1, **params):
        item = create_item(a, categoria=category, subcategoria=role, unidade=unit,
                           modelo=role, especificacoes_json=params)
        return dict(id=item["id"], quantidade=qty, preco_unitario=10)

    storage = "Armazenamento/Padrão"
    services = "Logística & Serviços"
    battery = component(storage, "battery", "un", 2, kwh=5, chemistry="Íon-lítio", battery_v="HV")
    parts.extend([battery, component(services, "freight", "vb"), component(services, "labor", "vb")])
    data = dict(nome="Com armazenamento", composicao=parts)
    result = a.post(KITS, json=data)
    assert result.status_code == 201, result.text
    kit = result.json()
    with next(app.dependency_overrides[database.get_db]()) as db:
        config = db.get(BomKit, kit["id"]).config
        assert config["values"]["battery"] == "Sim" and config["values"]["freight"] is True
    simulation = a.post(f"{KITS}/{kit['id']}/simular", json=dict(project_id=create(), versao=1, precos="kit"))
    assert simulation.is_success, simulation.text
    bom = simulation.json()["bom"]
    assert bom["values"]["energy"] == 10 and bom["values"]["chemistry"] == "Íon-lítio"
    assert bom["values"]["battery_v"] == "HV" and bom["values"]["labor"] == "Fechada"
    assert bom["totals"]["cost"] == 40
    assert any(alert["code"] == "battery" for alert in bom["alerts"])
    for role in ("battery", "freight", "labor"):
        assert sum(i["subcategoria"] == role for i in bom["items"]) == 1
    # O kit já referencia a bateria, mesmo sem nenhum projeto aplicado.
    url = CAT + "/itens/" + battery["id"]
    row = a.get(url).json()
    edit = {k: row[k] for k in ("chave", "categoria", "subcategoria", "modelo", "unidade")}
    edit["especificacoes_json"] = {"kwh": 99}
    assert a.put(url, json=edit).status_code == 409
    assert a.put(CAT, json=[edit]).status_code == 409
    for role in ("spd_dc", "spd_ac", "gpv"):
        protections = [component("Proteção CC/CA", role, "un") for _ in range(2)]
        response = a.post(KITS, json=dict(nome="Duplicado " + role, composicao=parts + protections))
        assert response.status_code == 422 and "duplicad" in response.text
    entrance = component(storage, "entrance", "vb")
    blocked = a.post(KITS, json=dict(nome="Entrada", composicao=parts + [entrance]))
    assert blocked.status_code == 422 and "entrada" in blocked.text


def test_captured_kit_excludes_origin_entrance_and_preserves_destination(users):
    from app.models.bom import BomKit

    a, _, _, create = users
    source, destination = create(), create()
    config = preview(a, source)["config"]
    config["values"].update(entrance="Transformador elevador", kva=25, ratio="220/380")
    row = next(i for i in preview(a, source, config)["items"] if i["subcategoria"] == "entrance")
    config["lines"] = {row["chave"]: {"preco_unitario": 999}}
    response = a.post(KITS, json=dict(nome="Sem padrão", project_id=source, config=config))
    assert response.status_code == 201, response.text
    kit = response.json()
    assert kit["resumo"]["custo"] == 0
    with next(app.dependency_overrides[database.get_db]()) as db:
        stored = db.get(BomKit, kit["id"]).config
        assert not {"entrance", "kva", "ratio"} & stored["values"].keys()
        assert row["chave"] not in stored["lines"]
    target = preview(a, destination)["config"]
    target["values"].update(entrance="Transformador isolador", kva=15, ratio="destino")
    assert a.patch("/api/v1/projects/" + destination, headers=url_version_headers(a, "/api/v1/projects/" + destination), json={"bom": target}).is_success
    result = a.post(f"{KITS}/{kit['id']}/simular", json=dict(versao=1, project_id=destination, precos="kit"))
    values = result.json()["bom"]["values"]
    assert (values["entrance"], values["kva"], values["ratio"]) == ("Transformador isolador", 15, "destino")


def test_manual_module_required_and_consistent(users):
    from _manual_module import module, sheet, specs
    a, b, _, _ = users
    path = "/api/v1/equipment-library"
    for data, files, reason in [
        (module(), {}, "datasheet"),
        (module(model_name=" "), sheet(), "código"),
        (module(model_name="Painel solar 550 Wp"), sheet(), "código"),
        (module(brand=" "), sheet(), "fabricante"),
        (module(specs_json="{}"), sheet(), "potência"),
        (module(specs_json=specs(imp=10)), sheet(), "2%"),
        (module(specs_json=specs(voc=40)), sheet(), "voc"),
        (module(specs_json=specs(isc=12)), sheet(), "isc"),
        (module(specs_json=specs(length_mm=0)), sheet(), "comprimento"),
        (module(specs_json=specs(beta_voc=None)), sheet(), "voc"),
        (module(specs_json=specs(alpha_isc=-1)), sheet(), "isc"),
        (module(specs_json=specs(gamma_pmax=0)), sheet(), "pmax"),
    ]:
        result = a.post(path, data=data, files=files)
        assert result.status_code == 422 and reason in result.text.lower(), result.text
    bad = a.post(path, data=module(), files={"datasheet_file": ("fake.pdf", b"fake", "application/pdf")})
    assert bad.status_code in (400, 422)
    doc = a.post(path, data=module(specs_json=specs(inmetro_status="Ativo")), files=sheet()).json()
    assert "inmetro_status" not in doc["specs_json"]
    assert "INMETRO" in doc["specs_json"]["inmetro_warning"]
    assert b.get(doc["datasheet_url"]).status_code in (403, 404)
    assert all(x["id"] != doc["id"] for x in b.get(path).json())
    foreign = b.post("/api/v1/projects", headers={"X-Declaracao": "dados-cliente-v1"}, json={
        "client_name": "Teste", "installation_address": "Campinas - SP", "utility_company": "CPFL Paulista",
        "consumption_history": [{"month": "JAN/26", "kwh": 650}], "module_doc_id": doc["id"],
    })
    assert foreign.status_code == 422 and "módulo" in foreign.text
    key = "module:" + doc["id"]
    assert a.post(CAT + "/vinculos", json={"chave": key}).is_success
    assert a.post(f"{CAT}/{key}/pdf", files={"file": sheet()["datasheet_file"]}).status_code == 409
