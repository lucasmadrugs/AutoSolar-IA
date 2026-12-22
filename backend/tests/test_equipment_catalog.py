import re
import unicodedata

import pytest
from pypdf import PdfReader
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base
from app.models.equipment_document import EquipmentDocument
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
    guide = PdfReader(tmp_path / doc.inmetro_filename).pages[0].extract_text()
    assert "Não constitui certificado nem comprova registro" in guide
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
