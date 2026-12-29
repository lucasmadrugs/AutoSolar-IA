"""Dados de ensaio. Nenhuma ficha ou medida de campo representa instalação real."""

import io
from zipfile import ZipFile

import ezdxf
import pytest
from app.models.equipment_document import EquipmentDocument
from app.services.utility_modules.energisa_anexos import board
from pypdf import PdfReader
from test_energisa_v9 import CONFIG, EXPORT, Project, Session, create
from test_energisa_v9 import account as account  # noqa: PLC0414
from _project_version import url_version_headers

SURVEY = {
    "uc": CONFIG["uc_number"],
    "latitude": "-22.120000",
    "longitude": "-51.390000",
    "boundaries": "-16 -12 Rua do Sol\n16 -12 Lote lateral\n16 18 Avenida Norte\n-16 18 Lote vizinho",
    "derivation": "6 -21",
    "delivery": "6 -12",
    "pole": "Poste de teste",
    "overhead": True,
    "height": 5500,
    "attachment": 5000,
    "diameter": 100,
    "meter_top": 1700,
    "meter_width": 400,
    "meter_height": 500,
    "sign_base": 1900,
    "conduit": "Aço galvanizado • 1 pol",
    "rods": 3,
    "earth_mm2": 16,
    "resistance": 12.5,
}
LARGE = {
    **CONFIG,
    "ac_spd_side": "rede",
    "include_trifilar": True,
    "inverter_phases": "L1-L2-L3",
    "site_survey": SURVEY,
}


def _measure(client, url, survey=SURVEY):
    current = client.get(url).json()["location"]
    pin = dict(lat=float(survey["latitude"]), lon=float(survey["longitude"]), source="ajuste", confirm=True)
    points = {"centroide": pin, "entrada": dict(pin, lat=-22.120108, lon=-51.389942)}
    r = client.patch(url, headers=url_version_headers(client, url), json={"location": dict(version=current["version"], uc=survey["uc"], points=points)})
    assert r.status_code == 200, r.text[:200]
    assert r.json()["location"]["points"]["centroide"]["lat"] == pin["lat"]


def _study(account):
    client, _ = account
    url = create(account, connection_type="Trifásico", module_count_override=24)
    _measure(client, url)
    r = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json=LARGE)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert d["calculations"]["inverter_power_kw"] > 10
    assert not d["bloqueios_exportacao"], d["bloqueios_exportacao"]
    assert not d["apto_para_protocolo"]
    return client, url


def _read(content):
    doc = ezdxf.read(io.StringIO(content.decode()))
    assert not doc.audit().errors
    return doc, "  ".join(t.dxf.text for t in doc.modelspace().query("TEXT"))


def test_project_above_10(account):
    client, url = _study(account)
    base = url + "/homologation"
    d = client.get(base).json()
    assert d["site_survey"]["boundaries"] == SURVEY["boundaries"]
    assert float(d["generation_centroid"]["latitude"]) == float(SURVEY["latitude"])
    assert float(d["latitude"]) != float(d["generation_centroid"]["latitude"])
    for changes, alert in [
        ({"uc": "outra"}, "Vincule"),
        ({"attachment": None}, "medidas"),
        ({"overhead": False}, "poste auxiliar"),
        ({"meter_top": 1721}, "topo"),
        ({"resistance": 21}, "resistência"),
        ({"rods": 2}, "haste"),
        ({"derivation": "nan 0"}, "deslocamentos"),
        ({"delivery": "6 -11"}, "divisa"),
        ({"boundaries": "-16 -12 A\n16 18 B\n16 -12 C\n-16 18 D"}, "cruzadas"),
    ]:
        payload = dict(LARGE, site_survey=dict(SURVEY, **changes))
        r = client.post(base + "/document/site_dxf", json=payload, headers=EXPORT)
        assert r.status_code == 422 and "CONFIG_NAO_SALVA" in r.text
        preview = client.post(base + "/preview", json=payload)
        assert preview.status_code == 200
        assert alert in str(preview.json()["bloqueios_exportacao"]), preview.text[:250]
    r = client.post(base + "/dossier/zip", headers=EXPORT)
    assert r.status_code == 200, r.text[:200]
    with ZipFile(io.BytesIO(r.content)) as z:
        for name in ("03_Diagrama_Unifilar", board.STEM):
            _, texts = _read(z.read(name + ".dxf"))
            page = PdfReader(io.BytesIO(z.read(name + ".pdf"))).pages[0]
            assert float(page.mediabox.width) * 25.4 / 72 == pytest.approx(841, abs=1)
        tri, marks = _read(z.read("03C_Trifilar.dxf"))
        assert tri.ezdxf_metadata()["referencia_trifilar"].startswith("NDU 013.04")
        assert all(
            k in marks for k in ("DIAGRAMA TRIFILAR", "L1", "L2", "L3", "BEP", "PE", "MPPT", "DPS", "kWh")
        )
        assert len(tri.modelspace().query('INSERT[name=="ENERGISA_MODULO_FV"]')) == 24
        assert all(
            k in texts
            for k in ("Rua do Sol", "12.5 Ω", f"{d['utm']['easting']:.6f}", "250 × 180", "NDU 013.11")
        )
    assert client.post(base + "/document/site_pdf", headers=EXPORT).content.startswith(b"%PDF")
    pdf = client.post(base + "/dossier/unified-pdf", headers=EXPORT)
    assert pdf.status_code == 200
    pages = PdfReader(io.BytesIO(pdf.content)).pages
    assert "03B" in pages[0].extract_text()
    assert len([p for p in pages if p.mediabox.width > 2300]) == 3
    r = client.patch(url, headers=url_version_headers(client, url), json={"installation_address": "Teste novo lugar - SP"})
    assert r.status_code == 200
    changed = client.get(base).json()
    assert changed["site_survey"]["boundaries"] and not changed["site_survey"]["uc"]
    assert changed["bloqueios_exportacao"]
    _measure(client, url, dict(SURVEY, latitude="-22.111111"))
    assert client.post(base + "/dossier/zip", headers=EXPORT).status_code == 422


def _mono(account):
    client, engine = account
    url = create(account, connection_type="Monofásico")
    with Session(engine) as db:
        project = db.get(Project, url.split("/")[-1])
        doc = EquipmentDocument(
            integrador_id=project.integrador_id,
            category="inverter",
            brand="Ensaio",
            model_name="Estudo FN",
            power_label="4 kW",
            inmetro_registry="",
            specs_json={
                "phase": "Monofásico 127V",
                "power_kw": 4,
                "mppt_count": 2,
                "max_input_current_a": 22,
                "mppt_min_v": 80,
                "max_dc_voltage_v": 600,
            },
        )
        db.add(doc)
        db.commit()
        key = doc.id
    r = client.patch(url, headers=url_version_headers(client, url), json={"inverter_doc_id": key})
    assert r.status_code == 200, r.text[:200]
    cfg = dict(CONFIG, inverter_phases="L1", mono_fv_single_pole=True)
    d = client.put(url + "/homologation/config", headers=url_version_headers(client, url + "/homologation/config"), json=cfg).json()
    assert not d["bloqueios_exportacao"], d["bloqueios_exportacao"]
    assert d["calculations"]["nominal_voltage_v"] == 127
    assert d["calculations"]["ac_nominal_current_a"] == pytest.approx(4000 / (127 * 0.99), abs=0.1)
    return client, url, cfg


def test_mono_ess_127(account):
    client, url, cfg = _mono(account)
    result = client.post(url + "/cad/unifilar/dxf", headers=EXPORT)
    assert result.status_code == 200, result.text[:200]
    _, texts = _read(result.content)
    assert "L1-N" in texts and "Unipolar (1P)" in texts and "ESS" in texts
    for changes in (
        {"mono_fv_single_pole": False},
        {"grid_voltage": "127/254"},
        {"entrance_breaker_a": 25},
    ):
        d = client.post(url + "/homologation/preview", json=dict(cfg, **changes)).json()
        assert d["bloqueios_exportacao"]


def test_specials(account):
    client, _ = account
    url = create(account)
    for key, title in (
        ("coupling_transformer", "013.05"),
        ("indirect_metering", "TC/TP"),
        ("off_grid", "intertravamento"),
        ("existing_generation", "013.20"),
    ):
        d = client.post(url + "/homologation/preview", json={**CONFIG, key: True}).json()
        assert title in str(d["bloqueios_exportacao"])


def test_trifilar_requires_real_topology(account):
    client, url = _study(account)
    base = url + "/cad/unifilar/"
    preview = client.post(base + "preview", json={"mode": "multifilar"}).json()
    assert not preview["usa_base_universal"] and preview["sheet_format"] == "A1"
    assert "013.04" in preview["mode_label"]
    r = client.post(
        base + "dxf", json={"mode": "multifilar", "force_visible_ac_disconnect": True}, headers=EXPORT
    )
    assert r.status_code == 422 and "013.04" in r.text
    r = client.post(url + "/homologation/document/tri_dxf", headers=EXPORT)
    assert r.status_code == 200
    _, texts = _read(r.content)
    assert "TRIFILAR" in texts
    url = create(account)
    r = client.post(url + "/homologation/preview", json=dict(CONFIG, include_trifilar=True))
    assert "013.04" in str(r.json()["bloqueios_exportacao"])


def test_matching_spd_position_in_both_diagrams(account):
    client, url = _study(account)
    base = url + "/homologation"
    r = client.post(base + "/document/tri_dxf", json={"ac_spd_side": None}, headers=EXPORT)
    assert r.status_code == 422 and "CONFIG_NAO_SALVA" in r.text
    preview = client.post(base + "/preview", json={"ac_spd_side": None})
    assert preview.status_code == 200
    assert "lado do DPS CA" in str(preview.json()["bloqueios_exportacao"])
    for side in ("rede", "inversor"):
        saved = client.put(base + "/config", headers=url_version_headers(client, base + "/config"), json=dict(LARGE, ac_spd_side=side))
        assert saved.status_code == 200 and not saved.json()["bloqueios_exportacao"]
        for key in ("cad_dxf", "tri_dxf"):
            rejected = client.post(base + "/document/" + key, json={"ac_spd_side": side}, headers=EXPORT)
            assert rejected.status_code == 422 and "CONFIG_NAO_SALVA" in rejected.text
            response = client.post(base + "/document/" + key, headers=EXPORT)
            assert response.status_code == 200
            doc, text = _read(response.content)
            assert doc.ezdxf_metadata()["lado_dps_ca"] == side and f"lado {side}" in text
            # Os nós do DPS no barramento devem estar no lado selecionado do contato.
            bus = 484 if key == "cad_dxf" else 458
            taps = [
                c.dxf.center.x
                for c in doc.modelspace().query('CIRCLE[layer=="3-CABOS-CA"]')
                if c.dxf.center.y == bus and c.dxf.center.x > 265
            ]
            switch = next(
                e.dxf.insert.x
                for e in doc.modelspace().query("TEXT")
                if e.dxf.text.startswith("DJ FV") and e.dxf.insert.x < 460
            )
            assert len(taps) == 1
            assert (taps[0] < switch) == (side == "rede")
