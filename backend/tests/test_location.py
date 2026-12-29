from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pyproj import Transformer
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core import database
from app.main import app
from app.services.geo_index import search
from app.services.invoice_extractor import _detect_address, _labeled_addresses
from app.services.location import Point, coordinates, dms, location_svg
from app.services.equipment_library import ensure_default_equipment_library
from _project_version import url_version_headers

BASE = "/api/v1/projects"
ADDRESS = "Rua Barão de Jaguara, 845 - Campinas - SP, CEP 13015-001"
DATA = {
    "client_name": "Projeto de teste",
    "installation_address": ADDRESS,
    "utility_company": "CPFL Paulista",
    "consumption_history": [{"month": "JAN/26", "kwh": 650}],
}
PIN = dict(lat=-22.907886, lon=-47.057316, source="fatura", confirm=True)
SITE = {"version": "", "uc": "123", "points": {"entrada": PIN}}


@pytest.fixture(scope="module")
def users(tmp_path_factory):
    engine = create_engine(
        f"sqlite:///{tmp_path_factory.mktemp('mapa')}/test.db", connect_args={"check_same_thread": False}
    )
    database.Base.metadata.create_all(engine)

    def db():
        with Session(engine, autoflush=False) as session:
            yield session

    with Session(engine) as session:
        ensure_default_equipment_library(session)
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(app.dependency_overrides, database.get_db, db)
        clients = [TestClient(app) for _ in range(2)]
        for client in clients:
            res = client.post(
                "/api/v1/auth/register",
                headers={"X-Declaracao": "privacidade-v1"},
                json={
                    "nome_empresa": "Local",
                    "nome_usuario": "Teste",
                    "email": f"{uuid4()}@example.org",
                    "password": "TesteSolar123",
                },
            )
            assert res.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(engine, res.json()['user']['integrador_id'])
        yield (clients[0], clients[1], engine)
        for client in clients:
            client.close()
    engine.dispose()


def create(client, **extra):
    res = client.post(BASE, headers={"X-Declaracao": "dados-cliente-v1"}, json={**DATA, **extra})
    assert res.status_code == 201, res.text[:300]
    return BASE + "/" + res.json()["id"]


@pytest.mark.parametrize(
    "lat,lon,epsg,e,n",
    [
        (-22, -51, 31982, 500000, 7567173.042480),
        (-22, -48, 31983, 190234.949930, 7564133.208404),
        (2, -63, 31974, 500000, 221060.993583),
        (0, -51, 31976, 500000, 0),
    ],
)
def test_fusos(lat, lon, epsg, e, n):
    v = coordinates(Point(lat=lat, lon=lon, source="manual"))["utm"]
    assert v["epsg"] == epsg
    assert (v["easting"], v["northing"]) == pytest.approx((e, n), abs=1e-5)
    assert Transformer.from_crs(epsg, 4674, always_xy=True).transform(
        v["easting"], v["northing"]
    ) == pytest.approx((lon, lat), abs=1e-8)
    assert dms(-22.999999999, True) == "23°00′00.000″S"


def test_invoice_without_network():
    raw = f"ENDEREÇO DE ENTREGA: Caixa Postal Centro\nENDEREÇO DA INSTALAÇÃO: {ADDRESS}"
    assert _detect_address(raw) == ADDRESS
    assert _labeled_addresses(raw)[1] == "Caixa Postal Centro"
    assert search(ADDRESS)[0][0]["lat"] == PIN["lat"]
    assert len(search("Rua Barão de Jaguara, 845 - Campinas - SP")[0]) >= 2
    assert search("Zona rural sem número")[0] == []
    assert search("Boa Vista - RR")[0][0]["source"] == "municipio"


def test_isolation_documents_and_invalidation(users):
    client, other, engine = users
    path = create(client)
    url = BASE + "/location/preview"
    assert TestClient(app).post(url, json={"address": ADDRESS}).status_code in (401, 403)
    found = client.post(url, json={"address": ADDRESS})
    assert "no-store" in found.headers["cache-control"] and found.json()["matches"][0]["source"] == "cep"
    assert client.get(path).json()["location"]["points"] == {}
    assert not client.get(path + "/art").json()["structured_json"]["obra_servico"]["latitude"]
    assert not client.get(path + "/homologation").json()["latitude"]
    assert other.get(path).status_code in (403, 404)
    assert other.patch(path, headers={"X-Project-Version": "1"}, json={"location": SITE}).status_code in (403, 404)
    denied = client.patch(path, headers=url_version_headers(client, path), json={"location": dict(SITE, points={"entrada": dict(PIN, confirm=False)})})
    assert denied.status_code == 422
    site = dict(SITE, mailing="Endereço de correspondência")
    response = client.patch(path, headers=url_version_headers(client, path), json={"location": site})
    assert response.status_code == 200, response.text[:150]
    loc = response.json()["location"]
    point = loc["points"]["entrada"]
    assert point["confirmed_at"] and point["confirmed_by"] and point["epsg"] == 4674
    assert "SIRGAS 2000" in location_svg(point)
    assert client.patch(path, headers=url_version_headers(client, path), json={"location": site}).status_code == 409
    with engine.connect() as conn:
        raw = conn.scalar(
            text("SELECT homologation_config FROM projects WHERE id=:id"), {"id": path.split("/")[-1]}
        )
        assert "correspondência" not in str(raw) and str(PIN["lat"]) not in str(raw)
    art = client.post(path + "/art/preview", json={"latitude": "-10", "longitude": "-55"}).json()
    assert art["client_site"]["coordinates_source"] == "confirmada"
    dossier = client.get(path + "/homologation").json()
    assert float(dossier["latitude"]) == PIN["lat"]
    assert dossier["longitude"] == art["structured_json"]["obra_servico"]["longitude"]
    assert client.put(path + "/homologation/config", headers=url_version_headers(client, path + "/homologation/config"), json={"uc_number": "999"}).status_code == 200
    assert not client.get(path).json()["location"]["points"]
    assert not client.get(path + "/homologation").json()["latitude"]


def test_confirm_on_create_and_edit_address(users):
    client, _, _ = users
    path = create(client, location=SITE)
    assert client.get(path).json()["location"]["points"]["entrada"]
    res = client.patch(path, headers=url_version_headers(client, path), json={"installation_address": "São Paulo - SP"})
    assert res.status_code == 200
    assert not res.json()["location"]["points"] and res.json()["location"]["mailing"] is None
    assert not client.get(path + "/homologation").json()["apto_para_protocolo"]


def test_geographic_warnings(users):
    client, _, _ = users
    path = create(client)
    for lat, lon in [(-33.45, -70.65), (-23.56, -46.66)]:
        p = dict(PIN, lat=lat, lon=lon, source="manual")
        res = client.patch(path, headers=url_version_headers(client, path), json={"location": dict(SITE, points={"entrada": p})})
        assert res.status_code == 422 and "divergência" in res.json()["detail"]
    res = client.patch(
        path, headers=url_version_headers(client, path), json={"location": dict(SITE, points={"entrada": dict(p, justification="Conferência em campo")})}
    )
    assert res.status_code == 200 and res.json()["location"]["points"]["entrada"]["warnings"]
    assert not client.get(path + "/homologation").json()["apto_para_protocolo"]


def test_zip_with_confirmed_geodata(users):
    import io
    import zipfile
    import ezdxf
    from pypdf import PdfReader

    client, _, _ = users
    path = create(client, utility_company="Enel SP", location=SITE)
    result = client.post(path + "/homologation/dossier/zip", headers={"X-Declaracao": "revisao-tecnica-v1"})
    assert result.status_code == 200, result.text[:200]
    with zipfile.ZipFile(io.BytesIO(result.content)) as z:
        drawing = ezdxf.read(io.StringIO(z.read("Localizacao_SIRGAS2000_Estudo.dxf").decode()))
        assert not drawing.audit().errors
        assert b"AUTOSOLAR_SIRGAS2000_ENTRADA" in z.read("03_Diagrama_Unifilar.dxf")
        pdf = PdfReader(io.BytesIO(z.read("02_Memorial_Descritivo_Tecnico.pdf")))
        assert "-22.90788600" in "".join(p.extract_text() for p in pdf.pages)


def test_automatic_city_not_promoted_on_roundtrip(users):
    client, _, _ = users
    path = create(client, installation_address="Campinas - SP")
    draft = client.get(path + "/art").json()["client_site"]
    client.put(path + "/art/config", headers=url_version_headers(client, path + "/art/config"), json={k: draft[k] for k in ("latitude", "longitude")})
    assert client.get(path + "/art").json()["client_site"]["coordinates_source"] == "estimada_cidade"
    response = client.get(path + "/delivery-checklist").json()
    assert not next(item for item in response["items"] if item["auto_check_source"] == "coords_ready")[
        "completed"
    ]


def test_energisa_different_roles(users):
    client, _, engine = users
    from app.models.project import Project
    from sqlalchemy.orm import Session

    centroide = dict(PIN, lat=-22.907700, source="ajuste")
    path = create(
        client,
        utility_company="Energisa Sul-Sudeste",
        location=dict(SITE, points={"entrada": PIN, "centroide": centroide}),
    )
    with Session(engine) as db:
        db.get(Project, path.split("/")[-1]).inverter_power_kw = 11
        db.commit()
    dossier = client.get(path + "/homologation").json()
    location = client.get(path).json()["location"]["points"]
    assert dossier["utm"]["northing"] == location["centroide"]["utm"]["northing"]
    assert dossier["utm"]["northing"] != location["entrada"]["utm"]["northing"]
    assert not dossier["apto_para_protocolo"]


def test_extraction_always_local(users, monkeypatch, tmp_path):
    from app.services import invoice_extractor

    async def forbidden(*args, **kwargs):
        pytest.fail("A fatura não pode acionar a API de IA, mesmo se o cliente solicitar.")

    monkeypatch.setattr(invoice_extractor, "_try_optional_ai_enrichment", forbidden)
    monkeypatch.setattr(invoice_extractor.settings, "private_storage_dir", str(tmp_path))
    monkeypatch.setattr(invoice_extractor.settings, "storage_backend", "local_private")
    client, other, _ = users
    pdf = client.get("/api/v1/extraction/sample-invoice").content
    result = client.post(
        "/api/v1/extraction/invoice",
        headers={"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"},
        files={"file": ("conta.pdf", pdf, "application/pdf")},
        data={"local_only": "false"},
    )
    assert result.status_code == 200
    invoice = result.json()
    assert "13015-001" in invoice["extracted"]["installation_address"]
    assert other.patch(create(other), json={"invoice": invoice["attachment"]}).status_code == 403
    path = create(client)
    assert client.patch(path, headers=url_version_headers(client, path), json={"invoice": invoice["attachment"]}).status_code == 200
    assert len(client.get(path).json()["attachments"]) == 1
