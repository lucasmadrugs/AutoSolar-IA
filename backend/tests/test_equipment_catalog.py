import hashlib
import io
import json
import shutil
import subprocess
from functools import cache
import re
import unicodedata
from copy import deepcopy
from pathlib import Path

import pytest
from pypdf import PdfReader
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.services import equipment_library as library
from app.services.equipment_catalog import ALL_SYNCED_EQUIPMENT


def _normalized(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value.casefold()))


def _identity(item):
    # Nos módulos com código entre parênteses, o nome comercial pode mudar.
    name = item["model_name"]
    code = re.search(r"\(([^()]+)\)$", name)
    if item["category"] == "module" and code:
        name = code[1]
    elif item["category"] == "inverter":
        name = name.split(" (")[0]
    brand = _normalized(item["brand"])
    specs = item["specs"]
    return (
        brand, _normalized(name).removeprefix(brand),
        specs.get("power_wp"), specs.get("power_kw"), specs.get("voltage_v"),
        _normalized(specs.get("phase", "")),
    )


def test_unique_brand_and_model():
    seen = {}
    # A chave usada na sincronização também precisa distinguir as variantes.
    sync_keys = {(i["category"], i["model_name"].strip().lower()) for i in ALL_SYNCED_EQUIPMENT}
    assert len(sync_keys) == len(ALL_SYNCED_EQUIPMENT)
    for item in ALL_SYNCED_EQUIPMENT:
        key = _identity(item)
        assert key not in seen, (seen.get(key), item["model_name"])
        seen[key] = item["model_name"]


@pytest.mark.parametrize("item", ALL_SYNCED_EQUIPMENT, ids=lambda item: item["model_name"])
def test_catalog_specs_and_units(item):
    assert library._has_catalog_data(item)
    specs = item["specs"]
    assert 0 < specs["efficiency_pct"] <= 100
    power, unit, *_ = item["power_label"].split()
    value = float(power.replace(",", "."))
    if item["category"] == "module":
        assert unit == "Wp" and value == specs["power_wp"] > 0
        assert 0 < specs["vmpp"] < specs["voc"] < specs["max_system_voltage_v"]
        assert 0 < specs["imp"] < specs["isc"]
        assert specs["area_m2"] > 0 and specs["weight_kg"] > 0
        assert isinstance(specs["bifacial"], bool)
    else:
        assert unit == "kW" and value == specs["power_kw"] > 0
        assert 0 < specs["mppt_min_v"] < specs["mppt_max_v"] <= specs["max_dc_voltage_v"]
        for field in ("voltage_v", "mppt_count", "strings_per_mppt", "max_dc_kwp", "max_input_current_a"):
            assert specs[field] > 0


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "equipment_assets_dir", str(tmp_path))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_new_item_appears_once_without_fabricating_documents(db, monkeypatch, tmp_path):
    # Sem arquivo local, a fonte remota só pode ser citada como referência.
    item = dict(ALL_SYNCED_EQUIPMENT[0])
    item.pop("inmetro_registry")
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [item])
    library.ensure_default_equipment_library(db)
    doc = db.scalars(select(EquipmentDocument)).one()
    original_id = doc.id
    assert doc.model_name == item["model_name"]
    assert doc.specs_json == item["specs"]
    assert doc.inmetro_registry == ""
    assert doc.datasheet_source_type == "reference"
    assert doc.official_source_url == item["official_source_url"]
    assert not doc.inmetro_filename and not doc.inmetro_url
    assert not list(tmp_path.glob("inmetro_*.pdf"))
    assert library.sync_suppliers_equipment_library(db)["newly_added"] == 0
    assert db.scalars(select(EquipmentDocument)).one().id == original_id


@pytest.mark.parametrize("category,field", [("module", "voc"), ("inverter", "mppt_count")])
def test_incomplete_item_not_synced(db, monkeypatch, tmp_path, category, field):
    item = next(i for i in ALL_SYNCED_EQUIPMENT if i["category"] == category)
    incomplete = dict(item, specs={**item["specs"], field: None})
    unsourced = dict(item, official_source_url="")
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [incomplete, unsourced])
    assert library.sync_suppliers_equipment_library(db)["total_synced"] == 0
    assert not db.scalars(select(EquipmentDocument)).all()
    assert not list(tmp_path.glob("*.pdf"))


def test_incomplete_revision_preserves_previous_specs(db, monkeypatch):
    item = ALL_SYNCED_EQUIPMENT[0]
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [item])
    library.ensure_default_equipment_library(db)
    revision = dict(item, specs={**item["specs"], "power_wp": 0})
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [revision])
    assert library.sync_suppliers_equipment_library(db)["updated"] == 0
    assert db.scalars(select(EquipmentDocument)).one().specs_json == item["specs"]


ASSETS = Path(__file__).resolve().parents[1] / "assets/equipamentos"
ALDO = [item for item in ALL_SYNCED_EQUIPMENT if "provenance" in item]
ALDO_INVERTERS = [item for item in ALDO if item["category"] == "inverter"]


# Cabeçalhos da página 2 em coordenadas relativas à altura de 1240 px.
# Growatt grava os caracteres como curvas e a GoodWe divide códigos entre linhas.
# O hash do arquivo é conferido antes da leitura. Cada célula deve conter o código inteiro.
_HEADER_CELLS = {
    "official_growatt_min_7300_10500tl_x2.pdf": [(356, 73, 117, 35), (481, 73, 117, 35), (731, 73, 118, 35)],
    "official_growatt_min_5000_6000tl_x2.pdf": [(311, 74, 128, 29), (632, 73, 124, 30)],
    "official_growatt_mic_3000tl_x2.pdf": [(478, 62, 110, 32)],
    "official_goodwe_sdt_g3.pdf": [(507, 134, 74, 36), (681, 134, 74, 36)],
}


@cache
def _read_model_cells(path):
    models = set()
    for x, y, width, height in _HEADER_CELLS[path.name]:
        pixels = subprocess.check_output([
            "pdftoppm", "-f", "2", "-singlefile", "-scale-to", "4960", "-gray",
            "-x", str(4*x), "-y", str(4*y), "-W", str(4*width), "-H", str(4*height), str(path),
        ], timeout=15)
        label = subprocess.check_output([
            "tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6",
            "-c", "tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-",
        ], input=pixels, timeout=15)
        models.add("".join(label.decode().split()))
    return models


def test_aldo_manifest_and_pdfs():
    rows = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))["equipamentos"]
    assert len(rows) == len({row["sku"] for row in rows}) == 98
    assert len(ALL_SYNCED_EQUIPMENT) - len(ALDO) == 55
    hashes = {}
    for row in rows:
        documents = [("inmetro", query) for query in row.get("outras_consultas", [])]
        documents.extend((field, row.get(field)) for field in ("datasheet", "inmetro"))
        for field, meta in documents:
            if not meta:
                continue
            path = ASSETS / meta["arquivo"]
            assert hashes.setdefault(meta["sha256"], path) == path
            data = path.read_bytes()
            assert data.startswith(b"%PDF-") and hashlib.sha256(data).hexdigest() == meta["sha256"]
            pdf = PdfReader(io.BytesIO(data))
            assert len(pdf.pages) == meta["paginas"] > 0
            if field == "inmetro":
                text = _normalized(" ".join(p.extract_text() for p in pdf.pages))
                for value in (meta["numero"], meta["status"], meta["modelo"], meta["fabricante"]):
                    assert _normalized(value) in text, (path, value)
        if row["resultado"] != "liberado":
            assert row["motivo"]
            continue
        if row["categoria"] != "Módulo":
            assert row["inmetro"]["status"] == "Ativo"
            assert row["modelo"] == row["inmetro"]["modelo"]
            assert row["modelo"] in row["inmetro"]["linha"]
        path = ASSETS / row["datasheet"]["arquivo"]
        if path.name in _HEADER_CELLS:
            assert "".join(row["modelo"].split()) in _read_model_cells(path), (path, row["modelo"])
        else:
            sheet = PdfReader(path)
            assert row["modelo"] in " ".join(page.extract_text() for page in sheet.pages)
        matches = [item for item in ALDO if item["provenance"]["modelo"] == row["modelo"]]
        assert len(matches) == 1
        assert matches[0]["specs"] == row["specs"]
        assert matches[0]["official_inmetro_file"] == (row.get("inmetro") or {}).get("arquivo")
        assert matches[0]["official_datasheet_file"] == row["datasheet"]["arquivo"]
    released = {row["modelo"] for row in rows if row["resultado"] == "liberado"}
    assert {i["provenance"]["modelo"] for i in ALDO} == released


def test_import_module_without_registry_and_clear_old_certificate(db, tmp_path, monkeypatch):
    from app.services import equipment_catalog as catalog

    item = next(i for i in ALL_SYNCED_EQUIPMENT if i["category"] == "module")
    name = "official_demo.pdf"
    raw = b"%PDF-fixture"
    (tmp_path / name).write_bytes(raw)
    row = {
        "categoria": "Módulo", "marca": "Demo", "modelo": "D-550", "sku": "123",
        "nome_aldo": "Demo D-550", "url_aldo": "https://www.aldo.com.br/demo",
        "resultado": "liberado", "specs": dict(item["specs"], power_wp=550),
        "datasheet": {"origem": "https://example.org/demo.pdf", "arquivo": name,
                      "sha256": hashlib.sha256(raw).hexdigest()},
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"equipamentos": [row, dict(row, categoria="Inversor", specs={"power_kw": 6})]}))
    items = catalog._aldo_equipment(manifest)
    assert [i["category"] for i in items] == ["module"]
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", items)
    library.ensure_default_equipment_library(db)
    doc = db.scalars(select(EquipmentDocument)).one()
    assert "INMETRO do módulo" in doc.specs_json["inmetro_warning"]
    doc.inmetro_filename = "inmetro_consulta_legado.pdf"
    doc.inmetro_registry = "LEGADO"
    doc.inmetro_url = "/equipment-assets/" + doc.inmetro_filename
    doc.specs_json = dict(doc.specs_json, inmetro_status="Ativo")
    db.commit()
    library.ensure_default_equipment_library(db)
    db.refresh(doc)
    assert not doc.inmetro_registry and not doc.inmetro_url
    assert "inmetro_status" not in doc.specs_json
    assert library.verified_catalog_document(doc)


@pytest.fixture
def approved(tmp_path, monkeypatch):
    item = deepcopy(ALDO_INVERTERS[0])
    for field in ("official_datasheet_file", "official_inmetro_file"):
        shutil.copyfile(ASSETS / item[field], tmp_path / item[field])
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [item])
    return item


@pytest.mark.parametrize("problem", ["missing_sheet", "missing_query", "inactive", "other_model", "other_suffix", "no_aldo", "pending", "corrupt"])
def test_block_unverified_aldo(db, approved, problem, tmp_path):
    row = approved["provenance"]
    if problem == "missing_sheet":
        (tmp_path / approved["official_datasheet_file"]).unlink()
    elif problem == "missing_query":
        (tmp_path / approved["official_inmetro_file"]).unlink()
    elif problem == "inactive":
        row["inmetro"]["status"] = "Suspenso"
    elif problem == "other_model":
        row["inmetro"]["modelo"] += "-X"
    elif problem == "other_suffix":
        row["inmetro"]["linha"] = row["inmetro"]["linha"].replace(row["modelo"], row["modelo"] + "-PLUS")
    elif problem == "no_aldo":
        row["url_aldo"] = ""
    elif problem == "pending":
        row["resultado"] = "pendente"
    else:
        (tmp_path / approved["official_inmetro_file"]).write_bytes(b"%PDF-")
    assert library.sync_suppliers_equipment_library(db)["total_synced"] == 0
    assert not db.scalars(select(EquipmentDocument)).all()


def test_sync_keeps_approved_documents_and_existing_id(db, approved, monkeypatch):
    library.ensure_default_equipment_library(db)
    doc = db.scalars(select(EquipmentDocument)).one()
    original_id = doc.id
    doc.inmetro_url = "/equipment-assets/inmetro_referencia.pdf"
    db.commit()
    library.ensure_default_equipment_library(db)
    assert library.sync_suppliers_equipment_library(db)["newly_added"] == 0
    assert "Aldo Solar" in doc.suppliers_json
    assert doc.inmetro_url == "/equipment-assets/" + approved["official_inmetro_file"]
    assert doc.specs_json["inmetro_status"] == "Ativo"
    assert doc.datasheet_url == "/equipment-assets/" + approved["official_datasheet_file"]
    # Uma revisão legada sem consulta não pode rebaixar a versão já conferida.
    legacy = {k: v for k, v in approved.items() if k not in ("provenance", "official_inmetro_file")}
    legacy["specs"] = dict(legacy["specs"], warranty_years=10)
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [legacy])
    library.sync_suppliers_equipment_library(db)
    doc = db.scalars(select(EquipmentDocument)).one()
    assert doc.id == original_id and doc.inmetro_filename == approved["official_inmetro_file"]
    assert doc.datasheet_filename == approved["official_datasheet_file"]


@pytest.mark.parametrize("item", ALDO_INVERTERS, ids=lambda item: item["model_name"])
def test_bom_selects_exact_global_files(db, tmp_path, monkeypatch, item):
    module = next(i for i in ALL_SYNCED_EQUIPMENT if i["category"] == "module" and "JKM585N" in i["model_name"])
    for name in (module["official_datasheet_file"], item["official_datasheet_file"], item["official_inmetro_file"]):
        shutil.copyfile(ASSETS / name, tmp_path / name)
    monkeypatch.setattr(library, "ALL_SYNCED_EQUIPMENT", [module, item])
    library.ensure_default_equipment_library(db)
    docs = {doc.category: doc for doc in db.scalars(select(EquipmentDocument))}
    project = Project(
        code="QA", client_name="Teste", utility_company="Enel SP",
        system_power_kwp=16.38, inverter_power_kw=item["specs"]["power_kw"],
        inverter_model=item["model_name"],
        sizing_details={
            "module_model": module["model_name"],
            "selected_module_doc_id": docs["module"].id,
            "selected_inverter_doc_id": docs["inverter"].id,
            "bom": {"values": {"inmetro": "Conferir documentação"}},
        },
    )
    selected = library.match_project_equipment_docs(db, project)
    assert selected == (None, docs["inverter"])  # ficha legada sem identidade de catálogo conferida
    pdf = PdfReader(io.BytesIO(library.build_datasheets_and_inmetro_bundle_pdf(project, *selected)))
    expected = [page.get_contents().get_data()
                for name in (item["official_datasheet_file"], item["official_inmetro_file"])
                for page in PdfReader(tmp_path / name).pages]
    assert [page.get_contents().get_data() for page in pdf.pages[1:]] == expected
    assert "Consulta oficial" in pdf.pages[0].extract_text()
    assert library.equipment_documents_linked(project, *selected) == (False, True)



def test_existing_exact_model_without_display_label(db, approved):
    existing = EquipmentDocument(
        category="inverter", brand=approved["brand"], model_name=approved["provenance"]["modelo"],
        suppliers_json=["Distribuidor anterior"], specs_json={"warranty_years": 8},
    )
    db.add(existing)
    db.commit()
    original_id = existing.id
    library.ensure_default_equipment_library(db)
    assert library.sync_suppliers_equipment_library(db)["newly_added"] == 0
    doc = db.scalars(select(EquipmentDocument)).one()
    assert doc.id == original_id and doc.inmetro_filename == approved["official_inmetro_file"]
    assert doc.suppliers_json == ["Distribuidor anterior", "Aldo Solar"]
    assert doc.specs_json["warranty_years"] == 8
    assert library._catalog_key("inverter", "Growatt", "MIN 5000TL-X") != library._catalog_key(
        "inverter", "Growatt", "MIN 5000TL-X2"
    )
