import shutil
from io import BytesIO, StringIO
from zipfile import ZipFile

import ezdxf
import pytest
from app.models.equipment_document import EquipmentDocument
from app.services.utility_modules.energisa_anexos import COMPENSATION, PRINT, SHEET
from pypdf import PdfReader
from sqlalchemy import text
from test_energisa_forms import fixture
from test_energisa_v9 import CONFIG, EXPORT, Project, Session, create
from test_energisa_v9 import account as account  # noqa: PLC0414 - fixture do mesmo aplicativo isolado
from _project_version import url_version_headers


def _prepared(account, large=False):
    client, engine = account
    p, cfg = fixture(large=large)
    url = create(
        account,
        client_name=p.client_name,
        client_document=p.client_document,
        connection_type=p.connection_type,
        module_count_override=p.module_count,
    )
    pid = url.split("/")[-1]
    preview = client.post("/api/v1/bom/" + pid + "/preview")
    assert preview.status_code == 200, preview.text[:110]
    conf = preview.json()["bom"]["config"]
    conf["values"].update(
        dc_breaker=20, polarized=True, dc_in_ka=20, dc_max=40, up=2, topology="String Box CC externa"
    )
    if large:
        from app.services.utility_modules.coordinates import sirgas_utm
        from app.services.utility_modules.energisa_anexos.survey import Survey
        from test_energisa_boards import SURVEY, _measure

        conf["values"].update(rods=3, rod="2,40 m × 17,30 mm")
        _measure(client, url, dict(SURVEY, uc=cfg.uc_number))
        cfg.inverter_phases = "L1-L2-L3"
        cfg.entrance_breaker_a = 50
        cfg.include_trifilar = True
        cfg.ac_spd_side = "inversor"
        a = sirgas_utm(SURVEY["latitude"], SURVEY["longitude"])
        # Entrada 6 m a leste e 12 m ao sul do centroide no ensaio.
        from pyproj import Transformer

        lon, lat = Transformer.from_crs(31960 + a["fuso"], 4326, always_xy=True).transform(
            a["easting"] + 6, a["northing"] - 12
        )
        cfg.official_forms.entry_latitude = lat
        cfg.official_forms.entry_longitude = lon
        cfg.site_survey = Survey(**dict(SURVEY, uc=cfg.uc_number))
    # Dados sintéticos de bancada, sem atribuir uma ficha real aos nomes de catálogo.
    with Session(engine) as db:
        project = db.get(Project, pid)
        for category, brand, model in [
            ("module", "Canadian Solar Brasil", "CS6W-555MS"),
            ("inverter", "Sungrow", p.inverter_model),
        ]:
            key = category + "_doc_id"
            reference = "Jinko Tiger Neo N-Type 555W TOPCon" if category == "module" else project.inverter_model
            orig = db.query(EquipmentDocument).filter_by(category=category, model_name=reference).one()
            doc = EquipmentDocument(
                integrador_id=project.integrador_id,
                category=category,
                brand=brand,
                model_name=model,
                power_label=orig.power_label,
                specs_json=orig.specs_json,
                inmetro_registry="",
            )
            db.add(doc)
            db.flush()
            conf[key] = doc.id
        db.commit()
    resp = client.patch(url, headers=url_version_headers(client, url), json={"bom": conf})
    assert resp.status_code == 200, resp.text[:150]
    payload = {**CONFIG, **cfg.model_dump(mode="json", exclude_unset=True)}
    resp = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json=payload)
    assert resp.status_code == 200, resp.text[:150]
    state = resp.json()
    assert not state["bloqueios_exportacao"], str(state["bloqueios_exportacao"])
    assert not state["apto_para_protocolo"]
    assert state["form_options"]["filenames"]["official_sheet"] == SHEET
    assert client.get(url + "/homologation").json()["official_forms"] == state["official_forms"]
    with Session(engine) as db:
        raw = db.execute(
            text("select homologation_config from projects where id=:id"), {"id": pid}
        ).scalar_one()
        assert p.client_document not in str(raw) and "teste@example.org" not in str(raw)
    return client, url


def test_individual_and_validation(account):
    client, url = _prepared(account)
    for k, signature in (
        ("official_sheet", b"PK"),
        ("official_compensation", b"%PDF"),
        ("cad_pdf", b"%PDF"),
        ("cad_dxf", b""),
    ):
        resp = client.post(url + "/homologation/document/" + k)
        assert resp.status_code == 200 and resp.content and resp.content.startswith(signature)
        assert "no-store" in resp.headers["Cache-Control"]
    bad = client.post(
        url + "/homologation/document/official_sheet", json={"official_forms": {"city": "Teste"}}
    )
    assert bad.status_code == 422 and "CONFIG_NAO_SALVA" in bad.text and "52998224725" not in bad.text
    preview = client.post(url + "/homologation/preview", json={"official_forms": {"city": "Teste"}})
    assert preview.status_code == 200
    assert "C9" in str(preview.json()["bloqueios_exportacao"])


@pytest.mark.skipif(not shutil.which("soffice"), reason="Requer Calc instalado como no Dockerfile")
def test_official_zip(account):
    client, url = _prepared(account)
    resp = client.post(url + "/homologation/dossier/zip", headers=EXPORT)
    assert resp.status_code == 200, resp.text[:340]
    with ZipFile(BytesIO(resp.content)) as z:
        assert {PRINT, COMPENSATION, SHEET, "03_Diagrama_Unifilar.pdf", "03_Diagrama_Unifilar.dxf"} <= set(
            z.namelist()
        )
        assert not any(file.startswith(("01_", "02_", "08_")) for file in z.namelist())
        assert SHEET in z.read("00_Pendencias.txt").decode()
        assert "GENÉRICO" not in PdfReader(BytesIO(z.read(PRINT))).pages[0].extract_text()
        cad = ezdxf.read(StringIO(z.read("03_Diagrama_Unifilar.dxf").decode()))
        assert not cad.audit().errors
        assert len(cad.modelspace().query('INSERT[name=="ENERGISA_MODULO_FV"]')) == 8
        labels = " ".join(t.dxf.text for t in cad.modelspace().query("TEXT"))
        for label in ("MPPT", "Demanda 5.32", "SG4K-D", "DPS CA", "Imax", "PE", "QGBT", "BEP"):
            assert label in labels
    pdf = client.post(url + "/homologation/dossier/unified-pdf", headers=EXPORT)
    assert pdf.status_code == 200
    first = PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
    assert "GENÉRICO" not in first and "Anexo III" in first


def test_no_leak_other_utility(account):
    client, _ = account
    url = create(account, utility_company="CPFL Paulista")
    resp = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json={"official_forms": {"street": "Rua"}})
    assert resp.status_code == 200 and not resp.json()["official_forms"] and not resp.json()["form_options"]
    assert client.post(url + "/homologation/document/official_sheet").status_code == 422


@pytest.mark.parametrize(
    "name,phase,n",
    [
        ("Energisa TO", "Monofásico", 8),
        ("Energisa Sul-Sudeste", "Bifásico", 8),
        ("Energisa Sul-Sudeste", "Trifásico", 21),
    ],
)
def test_cad_study(name, phase, n):
    from app.services.cad_reference import reference_project
    from app.services.homologation_service import generate_unifilar_pdf
    from ezdxf import bbox

    project = reference_project(name, phase, n, 555, 500)
    raw, pdf = generate_unifilar_pdf(project, None)
    assert len(PdfReader(BytesIO(pdf)).pages) == 1
    doc = ezdxf.read(StringIO(raw.decode()))
    assert not doc.audit().errors
    modules = doc.modelspace().query('INSERT[name=="ENERGISA_MODULO_FV"]')
    assert len(modules) == n
    bounds = [bbox.extents([e]) for e in modules]
    # Na folha A1, a caixa de proteção CC vai de (178, 204) a (300, 322).
    # A legenda fica no espaço livre à esquerda do símbolo do DPS (x = 250).
    spd_labels = [
        bbox.extents([t]) for t in doc.modelspace().query("TEXT")
        if t.dxf.text.startswith("DPS CC") and not t.dxf.text.startswith("DPS CC /")
    ]
    assert len(spd_labels) == 1
    assert 178 < spd_labels[0].extmin.x < spd_labels[0].extmax.x < 250
    assert 204 < spd_labels[0].extmin.y < spd_labels[0].extmax.y < 322
    for label in doc.modelspace().query("TEXT"):
        box = bbox.extents([label])
        assert all(not box.has_overlap(other) for other in bounds)
    assert "ESTUDO" in " ".join(e.dxf.text for e in doc.modelspace().query("TEXT"))


@pytest.mark.skipif(not shutil.which("soffice"), reason="Requer Calc instalado como no Dockerfile")
def test_large_official(account):
    client, url = _prepared(account, large=True)
    r = client.post(url + "/homologation/dossier/zip", headers=EXPORT)
    assert r.status_code == 200, r.text[:350]
    with ZipFile(BytesIO(r.content)) as z:
        assert {SHEET, PRINT, COMPENSATION, "03B_Planta_e_Vista_Frontal.pdf", "03C_Trifilar.pdf"} <= set(
            z.namelist()
        )
        assert "SG12KTL-M" in z.read("03C_Trifilar.dxf").decode()
        for name in z.namelist():
            if name.endswith(".dxf"):
                assert not ezdxf.read(StringIO(z.read(name).decode())).audit().errors
