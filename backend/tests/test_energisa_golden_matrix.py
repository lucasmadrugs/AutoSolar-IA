"""Matriz de 12 golden files semânticos — recorte Energisa Sul-Sudeste (NDU 013 v9.0)."""
from __future__ import annotations

import io
import json
import os
import zipfile
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import ezdxf
import pytest
from pypdf import PdfReader

from app.models.project import Project
from app.schemas.cad import UnifilarRequest
from app.schemas.homologation import HomologationConfigInput
from app.services.art_service import build_art_draft
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle
from app.services.dossier_crosscheck import run_dossier_crosscheck
from app.services.dossier_manifest import build_dossier_manifest
from app.services.engineering_engine import compute_engineering_result
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.utility_modules import energisa
from app.services.utility_modules.coordinates import sirgas_utm
from app.services.utility_modules.energisa_anexos import MANIFEST as XLSM_MANIFEST
from app.services.utility_modules.energisa_anexos import compensation, mapping, workbook

GOLDEN_DIR = Path(__file__).parent / "golden" / "energisa"
UPDATE_GOLDENS = os.getenv("AUTOSOLAR_UPDATE_GOLDENS") == "1"


def _profile() -> SimpleNamespace:
    return SimpleNamespace(
        integrador_id="golden-tenant",
        company_name="AutoSolar Golden Ltda",
        cnpj="12.345.678/0001-90",
        phone="(18) 99123-4567",
        address="Presidente Prudente - SP",
        engineer_name="Eng. Golden",
        professional_title="Engenheiro Eletricista",
        registration_number="CREA-SP 5069123456",
        rnp="2614123456",
        logo_url=None,
        signature_url=None,
    )


def _base_project(
    *,
    conn: str = "Bifásico",
    modules: int = 8,
    wp: int = 555,
    inv_model: str = "SG4K-D",
    inv_kw: float = 4.0,
    inv_phase: str = "Monofásico/Bifásico 220V",
    inv_type: str = "string",
    inv_qty: int = 1,
    breaker_a: int = 25,
    ac_mm2: float = 6.0,
    dc_mm2: float = 6.0,
    uc: str = "124539",
    grid: str = "127/220",
    entrance_breaker_a: int | None = 50,
    allocs: list[dict] | None = None,
    official_forms: dict | None = None,
    site_survey: dict | None = None,
    confirmed_loc: bool = True,
    bess: bool = False,
    sizing_extra: dict | None = None,
    hom_extra: dict | None = None,
    mod_doc: SimpleNamespace | None = None,
    inv_doc: SimpleNamespace | None = None,
) -> tuple[Project, HomologationConfigInput, SimpleNamespace | None, SimpleNamespace | None]:
    address = "Rua dos Testes, 46 - Centro, Presidente Prudente - SP"
    hom_cfg: dict = {
        "uc_number": uc,
        "consumer_class": "B1 — Residencial",
        "subgroup": "B1",
        "grid_voltage": grid,
        "inverter_phases": "L1-L2-L3" if conn == "Trifásico" else ("L1-L2" if conn == "Bifásico" else "L1"),
        "entrance_breaker_a": entrance_breaker_a,
        "generation_installed": False,
        "entrance_environment": "urbano_sem_pda",
        "remote_self_consumption": bool(allocs),
        "credit_allocations": allocs or [],
        "bess": bess,
        "dc_cable_distance_m": 12.0,
        "ac_cable_distance_m": 15.0,
        "min_ambient_temp_c": 5.0,
    }
    if confirmed_loc:
        hom_cfg["localizacao_v1"] = {
            "version": 1,
            "address": address,
            "uc": uc,
            "points": {
                "centroide": {
                    "lat": -22.12,
                    "lon": -51.39,
                    "source": "ajuste",
                    "confirm": True,
                    "utm": sirgas_utm(-22.12, -51.39),
                    "warnings": [],
                },
                "entrada": {
                    "lat": -22.120108,
                    "lon": -51.389942,
                    "source": "ajuste",
                    "confirm": True,
                    "utm": sirgas_utm(-22.120108, -51.389942),
                    "warnings": [],
                },
            },
        }
    if official_forms is not None:
        hom_cfg["official_forms"] = official_forms
    if site_survey is not None:
        hom_cfg["site_survey"] = site_survey
    if hom_extra:
        hom_cfg.update(hom_extra)

    sizing: dict = {
        "module_model": "CS6W-555MS",
        "module_voc_v": 50.1,
        "module_vmpp_v": 42.1,
        "module_isc_a": 13.98,
        "module_imp_a": 13.19,
        "module_beta_voc": -0.25,
        "module_beta_vmp": -0.35,
        "inverter_quantity": inv_qty,
        "inverter_type": inv_type,
        "inverter_phase": inv_phase,
        "inverter_mppt_count": 2,
        "inverter_max_dc_v": 1000 if conn == "Trifásico" else 600,
        "inverter_mppt_range_v": "100-950" if conn == "Trifásico" else "80-550",
        "inverter_max_input_current_a": 16.0,
        "inverter_max_isc_a": 20.0,
        "nominal_voltage_v": 220,
        "nominal_ac_current_a": round((inv_kw * 1000.0) / (220.0 * (1.732 if conn == "Trifásico" else 1.0)), 1),
        "breaker_poles": "3P" if conn == "Trifásico" else ("2P" if conn == "Bifásico" else "1P"),
        "breaker_specification": f"Disjuntor DIN {breaker_a}A Curva C",
        "dps_specification": "DPS Classe II 275V CA / 1000V CC",
        "dc_cable_specification": f"Cabo Solar {dc_mm2:g} mm² 1,8 kV",
        "ac_cable_specification": f"Cabo EPR/HEPR {ac_mm2:g} mm²",
        "estimated_annual_generation_kwh": round(modules * wp * 1.45, 1),
        "estimated_capex_brl": round(modules * wp * 3.5, 2),
        "bom": {
            "strings": [[modules // 2, 1], [modules - (modules // 2), 2]],
            "items": [],
            "totals": {
                "final": round(modules * wp * 3.5, 2),
                "cost": round(modules * wp * 2.5, 2),
                "unpriced": 0,
            },
            "values": {
                "pr": 78,
                "simultaneity": 35,
                "margin": 40,
                "battery": "Não",
                "roof": "Cerâmico",
                "material": "Alumínio",
                "architecture": "String",
                "afci": "Integrado",
                "fire": "N/A",
                "rsd": "Integrado",
                "location": "Padrão",
                "dr_type": "A",
                "dr_a": breaker_a,
                "dr_ma": 30,
                "rods": 3 if inv_kw > 10 else 2,
                "rod": "2,40 m × 17,30 mm",
                "earth": "Cobre",
                "pe": 16,
                "bep": True,
                "bond": "equipotencializado",
                "topology": "Proteção integrada",
                "dr": "Sem DR",
                "disconnect": "Não",
                "relay": False,
                "meter": False,
                "smart": False,
                "zero": False,
                "entrance": "Padrão aéreo",
                "dc_poles": 2,
                "switch_a": 32,
                "dc_v": 1000,
                "fuse": "Sem fusível",
                "fuse_a": 0,
                "dc_breaker": 25,
                "dc_breaker_v": 1000,
                "ac_in_ka": 20,
                "ac_max": 40,
                "uc": 275,
                "dc_in_ka": 20,
                "dc_max": 40,
                "ucpv": 1000,
                "icu": 10,
                "fault": 6,
                "max_fuse": 25,
                "beta_voc": -0.25,
                "dc_design": 17.48,
                "dc_corrected": 45.1,
                "dc_drop_v": 1.5,
                "dc_distance": 12,
                "slack": 10,
                "ac_base": 41.0,
                "ac_corrected": 32.8,
                "correction": 0.8,
                "drop_ac": 0.6,
                "drop_feed": 0.3,
                "curve": "C",
                "inputs": 2,
                "outputs": 2,
                "ac_in": "Não",
                "ac_insulation": "PVC 750V",
                "poles": 3 if conn == "Trifásico" else 2,
                "mppt_min_v": 100,
                "mppt_max_v": 950 if conn == "Trifásico" else 550,
            },
        },
    }
    if sizing_extra:
        sizing.update(sizing_extra)
        if sizing.get("bom") is None:
            sizing.pop("bom", None)

    project = Project(
        id="golden-proj-id",
        integrador_id="golden-tenant",
        code="AS-GOLDEN",
        status="dimensionado",
        anonimizado_lgpd=False,
        client_name="Solar Teste Golden",
        client_document="52998224725",
        installation_address=address,
        utility_company="Energisa Sul-Sudeste",
        connection_type=conn,
        uc_number=uc,
        consumer_class="B1 — Residencial",
        subgroup="B1",
        grid_voltage=grid,
        tariff_brl_kwh=0.94,
        consumption_history=[{"month": "JAN/26", "kwh": 500}],
        average_consumption_kwh=500.0,
        module_power_wp=wp,
        module_count=modules,
        system_power_kwp=round((modules * wp) / 1000.0, 2),
        inverter_model=inv_model,
        inverter_power_kw=inv_kw,
        breaker_rating_a=breaker_a,
        ac_cable_section_mm2=ac_mm2,
        dc_cable_section_mm2=dc_mm2,
        estimated_monthly_generation_kwh=round(modules * wp * 0.12, 1),
        estimated_monthly_savings_brl=420.0,
        estimated_annual_savings_brl=5040.0,
        sizing_details=sizing,
        canonical_data={"grounding": {"rods": 3 if inv_kw > 10 else 2, "earth_mm2": 16, "resistance_ohm": 12.5}},
        engineering_result={},
        proposal_config={},
        art_config={},
        homologation_config=hom_cfg,
        technical_profile=None,
        cliente=None,
        proposta=None,
    )
    cfg = HomologationConfigInput(**hom_cfg)
    if mod_doc is None:
        mod_doc = SimpleNamespace(
            id="mod-golden",
            integrador_id="golden-tenant",
            model_name="CS6W-555MS",
            datasheet_url="/private/mod.pdf",
            inmetro_url="/private/mod-inm.pdf",
            inmetro_registry="001/2026",
            specs_json={"inmetro_status": "ativo"},
        )
    if inv_doc is None:
        inv_doc = SimpleNamespace(
            id="inv-golden",
            integrador_id="golden-tenant",
            model_name=inv_model,
            datasheet_url="/private/inv.pdf",
            inmetro_url="/private/inv-inm.pdf",
            inmetro_registry="002/2026",
            specs_json={"inmetro_status": "ativo"},
        )
    return project, cfg, mod_doc, inv_doc


def _official_forms(large: bool = False, alloc_count: int = 0) -> dict:
    return {
        "street": "Rua dos Testes",
        "number": "46",
        "district": "Centro",
        "state": "SP",
        "postal_code": "19000000",
        "city": "Presidente Prudente",
        "email": "teste@example.org",
        "phone": "1899999999",
        "mobile": "18999999999",
        "service": "AÉREO",
        "applicant": "Solar Teste Golden",
        "applicant_email": "rt@example.org",
        "applicant_phone": "1899999999",
        "loads": [
            {"name": "Iluminação", "quantity": 10, "watts": 40, "factor": 0.8},
            {"name": "Chuveiro", "quantity": 1, "watts": 5000, "factor": 1},
        ],
        "power_factor": 0.95,
        "conductors": 1,
        "phase_mm2": 16,
        "neutral_mm2": 16,
        "earth_mm2": 16,
        "entry_latitude": -22.120108,
        "entry_longitude": -51.389942,
        "planned_month": 5,
        "planned_year": 2027,
        "array_area": 62.4 if large else 20.8,
        "spd_rating": "In",
        "existing_gd": False,
        "exclusive_transformer": False,
        "inspection": False,
        "declarations": [6, 8, 9, 10, 17, 19, 20, 21, 32] + ([22] if alloc_count else []),
        "modality": "remoto" if alloc_count else "local",
        "request": "Cadastro",
        "same_area": True,
        "signing_city": "Presidente Prudente",
        "signing_date": "2026-05-08",
    }


def _valid_survey() -> dict:
    return {
        "uc": "124539",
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


def _read_xlsm_cells(xlsm_bytes: bytes) -> dict[str, dict[str, str | None]]:
    out: dict[str, dict[str, str | None]] = {}
    with zipfile.ZipFile(io.BytesIO(xlsm_bytes)) as zf:
        for n in (6, 7, 8, 10):
            key = f"xl/worksheets/sheet{n}.xml"
            if key not in zf.namelist():
                continue
            root = ET.fromstring(zf.read(key))
            vals = {}
            for ref in ("C7", "C8", "D16", "J15", "K29", "B15", "B17", "E17", "G46"):
                node = root.find(f".//{{*}}c[@r='{ref}']")
                if node is not None:
                    txt = node.findtext("{*}v") or node.findtext("{*}is/{*}t")
                    if txt is not None:
                        vals[ref] = txt
            if vals:
                out[f"sheet{n}"] = vals
        out["vba_sha256_match"] = {"ok": str(sha256(zf.read("xl/vbaProject.bin")).hexdigest() == XLSM_MANIFEST["xlsm"]["vba"])}
    return out


def _dxf_semantic_summary(project: Project) -> dict:
    dxf_bytes, preview = generate_unifilar_bundle(project, _profile(), UnifilarRequest(sheet_format="A1"))
    # Cenário 01 mantém a prova da base universal por dimensionamento incompleto.
    assert preview.usa_base_universal and "dimensionamento sem" in preview.motivo_base_universal
    doc = ezdxf.read(io.StringIO(dxf_bytes.decode("utf-8", errors="ignore")))
    auditor = doc.audit()
    texts = sorted(
        {
            str(e.dxf.text).strip()
            for e in doc.modelspace()
            if e.dxftype() == "TEXT" and str(e.dxf.text).strip()
        }
    )
    return {
        "layers": sorted(l.dxf.name for l in doc.layers if l.dxf.name != "0"),
        "audit_errors": len(auditor.errors),
        "contains_client": any(project.client_name in t for t in texts),
        "contains_inverter": any(project.inverter_model in t for t in texts),
        "text_count": len(texts),
    }


def _snapshot_case(
    project,
    cfg,
    mod_doc,
    inv_doc,
    *,
    include_xlsm: bool = False,
    include_comp: bool = False,
    include_dxf: bool = False,
    include_mirror: bool = False,
) -> dict:
    eng = compute_engineering_result(project, mod_doc=mod_doc, inv_doc=inv_doc)
    art = build_art_draft(project, _profile())
    proposal = build_commercial_proposal_analysis(project)
    has_confirmed = bool((project.homologation_config or {}).get("localizacao_v1"))
    dossier_stub = SimpleNamespace(
        uc_number=cfg.uc_number,
        grid_voltage=cfg.grid_voltage,
        latitude="-22.120000" if has_confirmed else "",
        longitude="-51.390000" if has_confirmed else "",
        credit_allocation_sum_pct=round(sum(a.percentage for a in cfg.credit_allocations), 2),
        norm_code="NDU 013 v9.0",
        modulo_normativo="energisa/NDU013-v9",
        apto_para_protocolo=False,
        bloqueios_exportacao=[],
        calculations=SimpleNamespace(ac_breaker_rating_a=eng.ac_circuit.ac_breaker_rating_a),
    )
    crosscheck = run_dossier_crosscheck(project, dossier_stub, eng, art, proposal)
    assert art.contract_value_brl is None
    assert "contract_value_brl" in crosscheck.unverified_fields
    findings = energisa.evaluate_findings(project, "ESS", project.homologation_config, art.client_site, {}, None, [])
    manifest = build_dossier_manifest(project, _profile(), dossier_stub, eng, crosscheck)
    manifest["approval"]["generated_at_utc"] = "<MASKED>"

    eng_dump = eng.model_dump()
    eng_dump["computed_at"] = "<MASKED>"

    snap: dict = {
        "frozen_inputs": eng_dump["frozen_inputs"],
        "coordinates_status": {
            "confirmed": has_confirmed,
            "datum": art.structured_json["obra_servico"]["datum"],
            "coordinates_source": art.client_site.coordinates_source,
        },
        "engineering_result": {
            "rules_version": eng_dump["rules_version"],
            "system_power_kwp": eng_dump["system_power_kwp"],
            "inverter_power_kw": eng_dump["inverter_power_kw"],
            "dc_circuit": eng_dump["dc_circuit"],
            "ac_circuit": eng_dump["ac_circuit"],
            "commercial": eng_dump["commercial"],
            "hard_blocker_codes": sorted(f["code"] for f in eng_dump["blockers"]),
            "pronto_blocker_codes": sorted(f["code"] for f in eng_dump["pronto_blockers"]),
        },
        "finding_codes": sorted({f["codigo"] for f in findings}),
        "scope_errors_count": len(energisa.scope_errors(project, "ESS", project.homologation_config)),
        "manifest_semantic": {
            "manifest_version": manifest["manifest_version"],
            "engineering_rules_version": manifest["engineering_rules_version"],
            "templates_xlsm_sha256": (manifest["templates"].get("xlsm") or {}).get("sha256"),
            "crosscheck_passed": manifest["crosscheck"]["passed"],
            "checked_fields_count": manifest["crosscheck"]["checked_fields_count"],
        },
    }
    if include_xlsm:
        cells, errs = mapping.map_inputs(project, cfg, "ESS")
        snap["xlsm_mapping_errors"] = errs
        if not errs:
            snap["xlsm_cells"] = _read_xlsm_cells(workbook.fill(cells))
    if include_comp:
        pdf_bytes = compensation.generate(project, cfg)
        if pdf_bytes:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            text = " ".join((p.extract_text() or "") for p in reader.pages)
            snap["anexo_iii_pdf"] = {
                "pages": len(reader.pages),
                "has_uc_geradora": cfg.uc_number in text,
                "beneficiaries_found": sum(1 for a in cfg.credit_allocations if a.uc_number in text),
            }
    if include_dxf:
        snap["dxf_semantic"] = _dxf_semantic_summary(project)
    if include_mirror:
        snap["mirror_semantic"] = {
            "has_client_name": project.client_name == art.client_site.client_name,
            "has_inverter_model": project.inverter_model == art.quantification.inverter_model,
            "has_utility": "Energisa" in art.client_site.utility_company,
            "attachment": art.review["state"],
        }
    return snap


def _single_string_project(modules: int):
    p, c, m, i = _base_project(modules=modules, sizing_extra={"inverter_max_dc_v": 600, "inverter_mppt_count": 1})
    p.sizing_details["bom"]["strings"] = [[modules, 1]]
    return p, c, m, i


@lru_cache(maxsize=1)
def _build_scenarios() -> dict[str, dict]:
    alloc_residuo = [
        {"uc_number": "12371", "holder_name": "Benef 1", "document": "52998224725", "address": "Rua A, 1", "percentage": 40.0},
        {"uc_number": "12372", "holder_name": "Benef 2", "document": "52998224725", "address": "Rua B, 2", "percentage": 30.0},
    ]
    alloc_8 = [
        {"uc_number": f"1238{i}", "holder_name": f"Benef {i}", "document": "52998224725", "address": f"Rua {i}, 1", "percentage": 10.0}
        for i in range(1, 9)
    ]

    p1, c1, m1, i1 = _base_project(official_forms=_official_forms(False, 0))
    p2, c2, m2, i2 = _base_project(conn="Trifásico", modules=16, inv_model="SG8K3-D", inv_kw=8.0, inv_phase="Trifásico 220V", breaker_a=32, official_forms=_official_forms(False, 0))
    p3, c3, m3, i3 = _base_project(conn="Trifásico", modules=24, inv_model="SG12KTL-M", inv_kw=12.0, inv_phase="Trifásico 220V", breaker_a=40, entrance_breaker_a=63, official_forms=_official_forms(True, 0), site_survey=_valid_survey())
    p4, c4, m4, i4 = _base_project(conn="Trifásico", modules=16, inv_model="SG8K3-D", inv_kw=8.0, inv_phase="Trifásico 220V", breaker_a=32, allocs=alloc_residuo, official_forms=_official_forms(False, 2))
    p5, c5, m5, i5 = _base_project(conn="Bifásico", modules=8, allocs=alloc_8, official_forms=_official_forms(False, 8))

    p6_ok, c6_ok, m6_ok, i6_ok = _base_project(inv_kw=11.0, breaker_a=63, entrance_breaker_a=50)
    p6_ov, c6_ov, m6_ov, i6_ov = _base_project(inv_kw=11.01, breaker_a=63, entrance_breaker_a=50)

    p7_ok, c7_ok, m7_ok, i7_ok = _single_string_project(11)
    p7_hi, c7_hi, m7_hi, i7_hi = _single_string_project(12)

    p8_bad, c8_bad, m8_bad, i8_bad = _base_project(
        modules=4,
        sizing_extra={"inverter_mppt_range_v": "150-550", "inverter_max_input_current_a": 12.0, "bom": None},
    )

    p9_ok, c9_ok, m9_ok, i9_ok = _base_project(sizing_extra={"bom": None, "dc_cable_distance_m": 12.0, "ac_cable_distance_m": 15.0})
    p9_hi, c9_hi, m9_hi, i9_hi = _base_project(
        sizing_extra={"bom": None},
        hom_extra={"dc_cable_distance_m": 90.0, "ac_cable_distance_m": 90.0},
    )

    p10_ds, c10_ds, m10_ds, i10_ds = _base_project(
        mod_doc=SimpleNamespace(id="mod-nods", integrador_id="golden-tenant", model_name="CS6W-555MS", datasheet_url=None, inmetro_url="/private/m.pdf", inmetro_registry="001/2026", specs_json={"inmetro_status": "ativo"}),
    )
    # A ausência e a inatividade que impedem conexão são as do inversor.
    p10_inm, c10_inm, m10_inm, i10_inm = _base_project(
        inv_doc=SimpleNamespace(id="inv-noinm", integrador_id="golden-tenant", model_name="SG4K-D", datasheet_url="/private/i.pdf", inmetro_url=None, inmetro_registry="", specs_json={}),
    )
    p10_ina, c10_ina, m10_ina, i10_ina = _base_project(
        inv_doc=SimpleNamespace(id="inv-ina", integrador_id="golden-tenant", model_name="SG4K-D", datasheet_url="/private/i.pdf", inmetro_url="/private/inm.pdf", inmetro_registry="002/2026", specs_json={"inmetro_status": "inativo"}),
    )
    p10_div, c10_div, m10_div, i10_div = _base_project(
        mod_doc=SimpleNamespace(id="mod-div", integrador_id="golden-tenant", model_name="MODELO DIVERGENTE", datasheet_url="/private/m.pdf", inmetro_url="/private/inm.pdf", inmetro_registry="001/2026", specs_json={"inmetro_status": "ativo"}),
    )

    p11_no, c11_no, m11_no, i11_no = _base_project(confirmed_loc=False)
    p11_yes, c11_yes, m11_yes, i11_yes = _base_project(confirmed_loc=True)

    oos_cases = {
        "mono_ess": _base_project(conn="Monofásico", grid="127/220", inv_phase="Monofásico/Bifásico 220V"),
        "ess_254v": _base_project(conn="Bifásico", grid="127/254"),
        "bess": _base_project(bess=True),
        "multi_inversor": _base_project(inv_qty=2),
        "microinversor": _base_project(inv_type="micro"),
    }

    return {
        "01_bi_ate_10kw_sem_beneficiarias": _snapshot_case(
            p1, c1, m1, i1, include_xlsm=True, include_dxf=True, include_mirror=True
        ),
        "02_tri_ate_10kw_sem_beneficiarias": _snapshot_case(p2, c2, m2, i2, include_xlsm=True),
        "03_tri_acima_10kw_planta_vista_utm": _snapshot_case(p3, c3, m3, i3, include_xlsm=True),
        "04_tri_com_beneficiarias_e_residuo": _snapshot_case(p4, c4, m4, i4, include_xlsm=True, include_comp=True),
        "05_mais_de_sete_beneficiarias": _snapshot_case(p5, c5, m5, i5, include_comp=True),
        "06_potencia_limite_e_excedido": {
            "exact_limit": _snapshot_case(p6_ok, c6_ok, m6_ok, i6_ok),
            "over_001_kw": _snapshot_case(p6_ov, c6_ov, m6_ov, i6_ov),
        },
        "07_voc_frio_limite_e_um_modulo_acima": {
            "within_limit": _snapshot_case(p7_ok, c7_ok, m7_ok, i7_ok),
            "above_limit": _snapshot_case(p7_hi, c7_hi, m7_hi, i7_hi),
        },
        "08_vmp_quente_abaixo_mppt_e_corrente_acima": _snapshot_case(p8_bad, c8_bad, m8_bad, i8_bad),
        "09_queda_cc_ca_limite_e_acima": {
            "within_limit": _snapshot_case(p9_ok, c9_ok, m9_ok, i9_ok),
            "above_limit": _snapshot_case(p9_hi, c9_hi, m9_hi, i9_hi),
        },
        "10_equipamento_prova_documental": {
            "sem_datasheet": _snapshot_case(p10_ds, c10_ds, m10_ds, i10_ds),
            "sem_inmetro": _snapshot_case(p10_inm, c10_inm, m10_inm, i10_inm),
            "inmetro_inativo": _snapshot_case(p10_ina, c10_ina, m10_ina, i10_ina),
            "modelo_divergente": _snapshot_case(p10_div, c10_div, m10_div, i10_div),
        },
        "11_coordenada_nao_confirmada_e_confirmada": {
            "unconfirmed": _snapshot_case(p11_no, c11_no, m11_no, i11_no),
            "confirmed": _snapshot_case(p11_yes, c11_yes, m11_yes, i11_yes),
        },
        "12_fora_de_escopo": {
            name: {
                "scope_errors": energisa.scope_errors(px, "ESS", px.homologation_config),
                "blocked": len(energisa.scope_errors(px, "ESS", px.homologation_config)) > 0,
            }
            for name, (px, _, _, _) in oos_cases.items()
        },
    }


SCENARIO_NAMES = [
    "01_bi_ate_10kw_sem_beneficiarias",
    "02_tri_ate_10kw_sem_beneficiarias",
    "03_tri_acima_10kw_planta_vista_utm",
    "04_tri_com_beneficiarias_e_residuo",
    "05_mais_de_sete_beneficiarias",
    "06_potencia_limite_e_excedido",
    "07_voc_frio_limite_e_um_modulo_acima",
    "08_vmp_quente_abaixo_mppt_e_corrente_acima",
    "09_queda_cc_ca_limite_e_acima",
    "10_equipamento_prova_documental",
    "11_coordenada_nao_confirmada_e_confirmada",
    "12_fora_de_escopo",
]


def _assert_invariants(scenario: str, actual: dict) -> None:
    if scenario in (
        "01_bi_ate_10kw_sem_beneficiarias",
        "02_tri_ate_10kw_sem_beneficiarias",
        "03_tri_acima_10kw_planta_vista_utm",
        "04_tri_com_beneficiarias_e_residuo",
    ):
        assert actual["xlsm_mapping_errors"] == []
        assert actual["xlsm_cells"]["vba_sha256_match"]["ok"] == "True"
    if scenario == "01_bi_ate_10kw_sem_beneficiarias":
        assert actual["dxf_semantic"]["audit_errors"] == 0
        assert actual["mirror_semantic"]["has_client_name"] is True
        assert actual["mirror_semantic"]["has_inverter_model"] is True
    elif scenario == "03_tri_acima_10kw_planta_vista_utm":
        assert "ENERGISA_GT10_PRANCHAS" not in actual["finding_codes"]
    elif scenario == "04_tri_com_beneficiarias_e_residuo":
        assert actual["anexo_iii_pdf"]["beneficiaries_found"] == 2
    elif scenario == "05_mais_de_sete_beneficiarias":
        assert actual["anexo_iii_pdf"]["beneficiaries_found"] == 8
        assert actual["anexo_iii_pdf"]["pages"] >= 3
        assert "ENERGISA_ANEXO_III_CONTINUACAO" in actual["finding_codes"]
    elif scenario == "06_potencia_limite_e_excedido":
        assert "POTENCIA_DISPONIVEL_EXCEDIDA" not in actual["exact_limit"]["engineering_result"]["hard_blocker_codes"]
        assert "POTENCIA_DISPONIVEL_EXCEDIDA" in actual["over_001_kw"]["engineering_result"]["hard_blocker_codes"]
    elif scenario == "07_voc_frio_limite_e_um_modulo_acima":
        assert "VOC_EXCEDE_LIMITE" not in actual["within_limit"]["engineering_result"]["hard_blocker_codes"]
        assert "VOC_EXCEDE_LIMITE" in actual["above_limit"]["engineering_result"]["hard_blocker_codes"]
    elif scenario == "08_vmp_quente_abaixo_mppt_e_corrente_acima":
        assert {"VMP_QUENTE_ABAIXO_MPPT", "MPPT_IMP_EXCEDIDO"} <= set(actual["engineering_result"]["hard_blocker_codes"])
    elif scenario == "09_queda_cc_ca_limite_e_acima":
        assert not ({"QUEDA_TENSAO_CC_EXCEDIDA", "QUEDA_TENSAO_CA_EXCEDIDA"} & set(actual["within_limit"]["engineering_result"]["hard_blocker_codes"]))
        assert {"QUEDA_TENSAO_CC_EXCEDIDA", "QUEDA_TENSAO_CA_EXCEDIDA"} <= set(actual["above_limit"]["engineering_result"]["hard_blocker_codes"])
    elif scenario == "10_equipamento_prova_documental":
        assert "EQUIPAMENTO_SEM_DATASHEET" in actual["sem_datasheet"]["engineering_result"]["pronto_blocker_codes"]
        assert "EQUIPAMENTO_SEM_INMETRO" in actual["sem_inmetro"]["engineering_result"]["pronto_blocker_codes"]
        assert "INMETRO_NAO_ATIVO" in actual["inmetro_inativo"]["engineering_result"]["hard_blocker_codes"]
        assert "EQUIPAMENTO_MODELO_DIVERGENTE" in actual["modelo_divergente"]["engineering_result"]["hard_blocker_codes"]
    elif scenario == "11_coordenada_nao_confirmada_e_confirmada":
        assert actual["unconfirmed"]["coordinates_status"]["confirmed"] is False
        assert actual["confirmed"]["coordinates_status"]["confirmed"] is True
    elif scenario == "12_fora_de_escopo":
        for key in ("mono_ess", "ess_254v", "bess", "multi_inversor", "microinversor"):
            assert actual[key]["blocked"] is True


@pytest.mark.parametrize("scenario", SCENARIO_NAMES)
def test_energisa_golden_matrix(scenario: str):
    actual = _build_scenarios()[scenario]
    _assert_invariants(scenario, actual)
    target = GOLDEN_DIR / f"{scenario}.json"
    if UPDATE_GOLDENS:
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(actual, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert target.is_file(), f"Golden file ausente: {target}. Gere com AUTOSOLAR_UPDATE_GOLDENS=1."
    expected = json.loads(target.read_text(encoding="utf-8"))
    assert actual == expected



def test_matrix_independent_electrical_reference():
    """Conferência aritmética das entradas fixas da matriz, sem chamar helpers do motor."""
    from math import sqrt

    for name, case in _build_scenarios().items():
        if name.startswith("12_"):
            continue
        for point in ([case] if "engineering_result" in case else case.values()):
            inputs = point["frozen_inputs"]
            result = point["engineering_result"]
            ac, dc = result["ac_circuit"], result["dc_circuit"]
            assert result["system_power_kwp"] == inputs["module_count"] * 555 / 1000
            assert ac["ac_cable_section_mm2"] == dc["dc_cable_section_mm2"] == 6
            tri = inputs["connection_type"] == "Trifásico"
            amps = 1000 * inputs["inverter_power_kw"] / (220 * 0.99 * (sqrt(3) if tri else 1))
            assert ac["nominal_ac_current_a"] == round(amps, 2)
            assert ac["design_ac_current_a"] == round(amps * 1.25, 1)
            assert ac["ac_ampacity_base_a"] == 36
            assert ac["ac_correction_factor"] == 0.82
            assert ac["ac_ampacity_corrected_a"] == round(36 * 0.82, 1)
            drop_v = round(0.01724 / 6 * inputs["ac_cable_distance_m"] * amps * (sqrt(3) if tri else 2), 2)
            assert ac["ac_voltage_drop_v"] == drop_v
            assert ac["ac_voltage_drop_percent"] == round(100 * drop_v / 220, 2)
            vmp = dc["min_series_modules"] * 42.1
            resistance = 0.01724 * (1 + 0.00393 * 70) * 2 * inputs["dc_cable_distance_m"] / 6
            drop_pct = round(100 * resistance * 13.19 / vmp, 2)
            assert dc["dc_voltage_drop_percent"] == drop_pct
            assert dc["dc_voltage_drop_v"] == round(vmp * drop_pct / 100, 2)


def test_energisa_native_sheet():
    project = reference_project("Energisa Sul-Sudeste", "Bifásico", 8, 555, 500)
    project.status = "dimensionado"
    data, preview = generate_unifilar_bundle(project, None, UnifilarRequest(sheet_format="A3"))
    assert not preview.usa_base_universal, preview.motivo_base_universal
    assert preview.sheet_format == "A1"
    assert preview.motivo_base_universal is None
    assert preview.tipo_evidencia == "conforme_texto_norma"

    doc = ezdxf.read(io.StringIO(data.decode("utf-8")))
    assert not doc.audit().errors
    meta = doc.ezdxf_metadata()
    assert meta["concessionaria_slug"] == preview.concessionaria_slug == "energisa-sul-sudeste"
    assert meta["tipo_evidencia"] == preview.tipo_evidencia
    assert meta["formato_prancha"] == preview.sheet_format
    texts = [entity.dxf.text.strip() for entity in doc.modelspace().query("TEXT")]
    assert not any("BASE UNIVERSAL" in line for line in texts)
    assert "MEDIÇÃO BIDIRECIONAL" in texts
    assert any("NDU 013.01" in line for line in texts)
    assert any("NDU 013.09" in line for line in texts)
    assert any(project.inverter_model in line for line in texts)

    # Não gravar carimbo, dados pessoais, datas, handles ou bytes voláteis do DXF.
    actual = {
        "concessionaria": meta["concessionaria_slug"],
        "modelo": preview.diagram_model_id,
        "folha": meta["formato_prancha"],
        "fonte_sha256": meta["sha256_fonte"],
        "entidades": dict(Counter(e.dxftype() for e in doc.modelspace())),
        "camadas": sorted(layer.dxf.name for layer in doc.layers),
    }
    target = GOLDEN_DIR / "ess_bi_nativa_a1.json"
    if UPDATE_GOLDENS:
        target.write_text(json.dumps(actual, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert actual == json.loads(target.read_text(encoding="utf-8"))
