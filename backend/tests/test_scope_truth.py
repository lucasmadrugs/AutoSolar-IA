"""Regressões de identidade, proveniência e escopo de exportação."""
from types import SimpleNamespace as NS

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.services import equipment_library as library
from app.services.concessionarias_rules import get_concessionaria_rule, resolve_utility_key
from app.services.engineering_validations import active_certificate
from app.services.solar_engine import _find_matching_library_doc
from app.services.utility_modules import MODULES, module_for
from app.services.utility_modules.protocol import require_utility


@pytest.fixture
def docs():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for category, name in (("module", "M-550X"), ("inverter", "INV-5")):
            session.add(EquipmentDocument(
                id=category, category=category, model_name=name, brand="Solar", power_label="550 Wp",
                inmetro_registry="REF-LEGADA", inmetro_url="/equipment-assets/inmetro_lote.pdf",
                specs_json={"inmetro_status": "Ativo"}, datasheet_url="/equipment-assets/guia.pdf",
            ))
        session.flush()
        yield session
    engine.dispose()


@pytest.mark.parametrize("model,inv", [("", ""), ("M-550", "Solar X"), ("M-550X2", "INV-50"), ("M550X", "INV5")])
@pytest.mark.parametrize("selection", ["automatic", "explicit", "bom"])
def test_no_approximate_or_conflicting_binding(docs, model, inv, selection):
    sizing = {"module_model": model}
    if selection == "bom":
        sizing.update(bom={"values": {}}, selected_module_doc_id="module", selected_inverter_doc_id="inverter")
    cfg = {"module_doc_id": "module", "inverter_doc_id": "inverter"} if selection == "explicit" else {}
    project = Project(sizing_details=sizing, module_power_wp=550, inverter_model=inv, homologation_config=cfg)
    assert library.match_project_equipment_docs(docs, project) == (None, None)


def test_power_alone_is_not_identity(docs):
    assert _find_matching_library_doc(docs, "module", model_hint="M-550", power_hint="550") is None


def test_global_guide_cannot_verify_or_auto_link_even_with_active_flag(docs):
    project = Project(sizing_details={"module_model": "M-550X"}, inverter_model="INV-5", module_power_wp=550)
    assert not active_certificate(docs.get(EquipmentDocument, "module"), "M-550X")
    assert library.match_project_equipment_docs(docs, project) == (None, None)


def test_free_text_cannot_self_certify_manual_document(docs):
    doc = docs.get(EquipmentDocument, "inverter")
    doc.integrador_id = "tenant"
    doc.inmetro_url = "/private/registration.pdf"
    assert not active_certificate(doc, doc.model_name)


@pytest.mark.parametrize("alias", ["CPFL", "Neoenergia", "Equatorial", " cpfl ", "NEOENERGIA", "equatorial"])
def test_group_requires_explicit_distributor(alias):
    assert not resolve_utility_key(alias)
    assert not module_for(alias)
    assert not get_concessionaria_rule(alias).states
    with pytest.raises(HTTPException, match="Selecione a distribuidora") as exc:
        require_utility(NS(utility_company=alias))
    assert exc.value.status_code == 422


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.ID)
def test_default_protocol_is_study_for_every_module(module):
    assert getattr(module, "FORCE_STUDY_ONLY", False) is True


@pytest.mark.parametrize("kind", ["anexo_e", "anexo_f", "anexo_g1", "anexo_g2"])
def test_cpfl_rejects_tampered_template_before_parsing(kind, tmp_path, monkeypatch):
    from app.services.utility_modules.cpfl_gd import forms
    from app.schemas.homologation import HomologationConfigInput
    path = forms.FILES[kind]
    (tmp_path / path).write_bytes((forms.ASSETS_DIR / path).read_bytes() + b"tamper")
    monkeypatch.setattr(forms, "ASSETS_DIR", tmp_path)
    cfg = HomologationConfigInput(credit_allocations=[{"holder_name": "Teste", "uc_number": "999", "percentage": 10}])
    args = (Project(), cfg, None) if kind in ("anexo_e", "anexo_f") else (Project(), cfg)
    with pytest.raises(HTTPException, match="CPFL_MODELO_INVALIDO") as exc:
        getattr(forms, "fill_" + kind)(*args)
    assert exc.value.status_code == 422


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.ID)
def test_manifest_cannot_promote_other_distributors(module):
    from app.services.dossier_manifest import export_manifest
    for utility, code in module.CODES.items():
        if code == "NEO-ELEKTRO":
            continue
        result = export_manifest(dict(utility_company=utility, templates={"code": code},
                                      export_mode="pronto", apto_para_protocolo=True))
        assert result["export_mode"] == "estudo"
        assert not result["apto_para_protocolo"] and result["readiness_reasons"]


def test_no_utility_default_when_sizing():
    from app.schemas.sizing import QuickSizingRequest
    assert not QuickSizingRequest().utility_company


def test_manual_equipment_needs_recorded_verification(docs):
    doc = docs.get(EquipmentDocument, "module")
    doc.integrador_id = "tenant"
    doc.datasheet_source_type = "custom_upload"
    doc.datasheet_url = "/private/ficha.pdf"
    doc.inmetro_url = "/private/registro.pdf"
    project = Project(integrador_id="tenant", sizing_details={"module_model": doc.model_name})
    assert not library.equipment_documents_linked(project, doc, None)[0]


def test_stale_document_selection_never_switches_to_another_model(docs):
    from app.services.solar_engine import _select_module_spec
    with pytest.raises(HTTPException, match="Modelo não verificado"):
        _select_module_spec(550, db=docs, module_doc_id="obsolete")


def test_legacy_global_id_does_not_supply_a_registration(docs):
    from app.services.solar_engine import _module_spec_from_doc
    legacy = docs.get(EquipmentDocument, "module")
    spec = _module_spec_from_doc(legacy, 550)
    assert not spec["inmetro_registry"] and not spec["inmetro_url"]


@pytest.mark.parametrize("change", ["utility_company", "uc_number", "module_model", "inverter_model", "registration_number"])
def test_changed_base_blocks_old_documents_diagrams_and_dossier(change):
    from app.services.dossier_manifest import readiness_reasons
    from app.services.guided_flow_service import record_artifact_generation
    from test_energisa_golden_matrix import _base_project, _profile

    project, *_ = _base_project()
    profile = _profile()
    keys = ("documento_memorial", "diagramas", "dossie")
    for key in keys:
        record_artifact_generation(project, profile, key)
    if change == "module_model":
        project.sizing_details = {**project.sizing_details, change: "Modelo B"}
    elif change == "registration_number":
        profile.registration_number = "RT-B"
    else:
        setattr(project, change, {"utility_company": "CPFL Paulista", "uc_number": "99887", "inverter_model": "INV-B"}[change])
    from app.services.engineering_engine import compute_engineering_result

    reasons = readiness_reasons(project, profile, NS(), compute_engineering_result(project),
                                NS(passed=True, checked_fields_count=1, divergences=[]))
    assert {r.split()[0] for r in reasons if r.startswith("STALE_")} == {"STALE_" + k.upper() for k in keys}


def test_legacy_guide_not_linked_by_id(docs):
    project = Project(sizing_details={"module_model": "M-550X", "selected_module_doc_id": "module"})
    assert library.match_project_equipment_docs(docs, project)[0] is None


@pytest.mark.parametrize("group", ["cpfl", "neoenergia", "equatorial", "energisa", "enel", "edp"])
def test_invoice_group_alone_does_not_identify_utility(group):
    from app.services.invoice_extractor import _detect_utility

    assert _detect_utility(f"grupo {group} - conta de energia") == (None, False)
    assert _detect_utility("cpfl paulista - conta de energia") == ("CPFL Paulista", True)


@pytest.mark.parametrize("kind", ["module", "inverter"])
def test_unlinked_snapshot_preserves_inactive_warning_but_never_certifies(kind):
    from app.services.engineering_engine import compute_engineering_result
    from test_energisa_golden_matrix import _base_project

    project, *_ = _base_project()
    project.sizing_details.update({kind + "_inmetro_status": "suspenso", kind + "_inmetro_registry": "LEGADO"})
    result = compute_engineering_result(project)
    if kind == "inverter":
        assert "INMETRO_NAO_ATIVO" in {b.code for b in result.blockers}
    else:
        assert "INMETRO_NAO_ATIVO" not in {b.code for b in result.blockers}
        assert any(a.code == "MODULO_INMETRO_AVISO" and "suspenso" in a.detail for a in result.alerts)
    assert not getattr(result.equipment, kind + "_inmetro_registry")
    assert not getattr(result.equipment, kind + "_has_inmetro")
