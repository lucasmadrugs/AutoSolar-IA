import pytest
from test_energisa_golden_matrix import _base_project
from app.services.engineering_engine import compute_engineering_result as compute
from app.services.cad_service import _compute_strings
from app.services.engineering_validations import _models_compatible


@pytest.mark.parametrize("key,value", [
    ("module_model", "novo"), ("module_voc_v", 58), ("inverter_mppt_count", 3),
    ("inverter_max_input_current_a", 12), ("inverter_strings_per_mppt", 1),
    ("module_power_wp", 600), ("min_ambient_temp_c", -8), ("fuse_a", 25),
    ("contract", 999), ("document", "inativo"), ("bom", [[8, 1]]),
])
def test_fingerprint_changes(key, value):
    p, _, m, i = _base_project()
    before = compute(p, mod_doc=m, inv_doc=i)
    if key == "document":
        m.specs_json["inmetro_status"] = value
    elif key == "contract":
        p.sizing_details["bom"]["totals"]["final"] = value
    elif key == "fuse_a":
        p.sizing_details["bom"]["values"][key] = value
    elif key == "bom":
        p.sizing_details["bom"]["strings"] = value
    elif key == "module_power_wp":
        p.module_power_wp = value
    elif key == "min_ambient_temp_c":
        p.homologation_config[key] = value
    else:
        p.sizing_details[key] = value
    after = compute(p, mod_doc=m, inv_doc=i)
    assert after.input_fingerprint != before.input_fingerprint


def test_stale_bom_and_cad():
    p, *_ = _base_project()
    p.engineering_result = compute(p).model_dump()
    p.sizing_details.update(module_voc_v=60, voc_max_corrected_v=1, voc_within_limit=True)
    eng = compute(p)
    assert eng.dc_circuit.voc_max_corrected_v > 1
    assert _compute_strings(p)[0].estimated_voc_v == eng.strings[0].modules_in_series * 60


@pytest.mark.parametrize("model,status,expected", [
    ("cs6w 555ms", "ativo", False), ("CS6W", "ativo", False),
    ("", "ativo", False), ("CS6W-555MS", "inativo", False),
])
def test_global_certificate(model, status, expected):
    p, _, m, i = _base_project()
    m.integrador_id = None
    m.model_name = model
    m.specs_json["inmetro_status"] = status
    assert _models_compatible("CS6W-555MS", model) == (expected or status == "inativo")
    assert compute(p, mod_doc=m, inv_doc=i).equipment.module_has_inmetro == expected


@pytest.mark.parametrize("key", [
    "module_voc_v", "inverter_mppt_count", "inverter_max_dc_v", "inverter_max_input_current_a",
    "inverter_mppt_range_v", "inverter_strings_per_mppt", "min_ambient_temp_c",
    "ac_cable_distance_m", "dc_cable_distance_m", "ac_cable_section_mm2", "dc_cable_section_mm2",
    "uc", "ucpv", "breaker_rating_a",
])
def test_missing_primary_input_blocks_ready(key):
    p, _, m, i = _base_project()
    if key == "module_voc_v":
        p.module_power_wp = 777
    p.sizing_details.pop(key, None)
    p.homologation_config.pop(key, None)
    p.sizing_details["bom"]["values"].pop(key, None)
    if hasattr(p, key):
        setattr(p, key, 0)
    eng = compute(p, mod_doc=m, inv_doc=i)
    assert any(f.source_rule == key for f in eng.pronto_blockers)


def test_quantity_power_and_strings():
    p, *_ = _base_project()
    p.sizing_details.update(inverter_quantity=2, inverter_strings_per_mppt=1)
    p.sizing_details["bom"]["strings"] = [[4, 1], [p.module_count-4, 1]]
    p.system_power_kwp = 99
    eng = compute(p)
    assert eng.system_power_kwp == p.module_count * p.module_power_wp / 1000
    assert {"INVERSORES_FORA_RECORTE", "POTENCIA_KWP_DIVERGENTE", "STRINGS_MPPT_EXCEDIDAS"} <= {f.code for f in eng.blockers}


def test_bom_suggested_spd_is_not_declared():
    p, *_ = _base_project()
    p.sizing_details["bom"]["config"] = {"values": {}}
    assert {"PREMISSA_UC", "PREMISSA_UCPV"} <= {f.code for f in compute(p).pronto_blockers}


def test_linked_document_and_snapshot_use_same_fingerprint(monkeypatch):
    from app.services.engineering_engine import build_frozen_inputs, compute_input_fingerprint
    from app.services import equipment_library

    p, _, m, i = _base_project()
    monkeypatch.setattr(equipment_library, "match_project_equipment_docs", lambda **kwargs: (m, i))
    db = object()
    snapshot = build_frozen_inputs(p, p.homologation_config, db=db)
    assert compute_input_fingerprint(snapshot) == compute(p, db=db).input_fingerprint
    m.specs_json["voc"] = 67
    assert compute(p, db=db).equipment.module_voc_v == 67
    assert compute(p, db=db).input_fingerprint != compute_input_fingerprint(snapshot)


def test_quick_sizing_does_not_prove_missing_linked_specs():
    p, _, m, i = _base_project()
    p.sizing_details.update(selected_inverter_doc_id=i.id, selected_module_doc_id=m.id)
    codes = {f.code for f in compute(p, mod_doc=m, inv_doc=i).pronto_blockers}
    assert {"PREMISSA_MODULE_VOC_V", "PREMISSA_INVERTER_MAX_DC_V",
            "PREMISSA_INVERTER_MPPT_COUNT", "PREMISSA_INVERTER_MPPT_RANGE_V"} <= codes


def test_bom_cannot_confirm_automatic_cables_and_breaker():
    p, *_ = _base_project()
    p.sizing_details["bom"]["config"] = {"values": {}}
    codes = {f.code for f in compute(p).pronto_blockers}
    assert {"PREMISSA_AC_CABLE_SECTION_MM2", "PREMISSA_DC_CABLE_SECTION_MM2",
            "PREMISSA_BREAKER_RATING_A", "PREMISSA_MIN_AMBIENT_TEMP_C"} <= codes


def test_no_active_certificate_without_document_id():
    p, _, m, i = _base_project()
    m.id = None
    assert not compute(p, mod_doc=m, inv_doc=i).equipment.module_has_inmetro
