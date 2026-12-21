"""Projetos de referência da biblioteca e provas CAD, sem persistência nem dados pessoais."""
from app.models.project import Project
from engine.unifilar import EQ_TABELA_1, EQ_TABELA_2, NEO_TABELA_2, REGIONAIS_BT, REGIONAIS_FN
from app.schemas.sizing import ConnectionType, QuickSizingRequest
from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.normas_seed import utility_key_to_slug
from app.services.solar_engine import calculate_quick_sizing


def reference_project(utility: str, connection: ConnectionType, count: int, wp: int, kwh: int) -> Project:
    result = calculate_quick_sizing(QuickSizingRequest(
        utility_company=utility, connection_type=connection,
        tariff_brl_kwh=get_concessionaria_rule(utility).default_tariff_brl_kwh,
        average_consumption_kwh=kwh, module_count_override=count, module_power_wp=wp,
    ))
    return Project(
        id="biblioteca-modelo-ref", integrador_id="biblioteca-modelo-ref", code="MODELO-REF",
        status="modelo", client_name=f"Referência técnica · {connection}",
        client_document="", installation_address="", consumption_history=[],
        sizing_details=result.model_dump(),
        homologation_config=reference_entry(utility_key_to_slug(utility), connection),
        **result.model_dump(include={
            "utility_company", "connection_type", "tariff_brl_kwh", "average_consumption_kwh",
            "module_power_wp", "system_power_kwp", "module_count", "inverter_model", "inverter_power_kw",
            "breaker_rating_a", "ac_cable_section_mm2", "dc_cable_section_mm2",
            "estimated_monthly_generation_kwh", "estimated_monthly_savings_brl", "estimated_annual_savings_brl",
        }),
    )


def reference_entry(slug: str, connection: ConnectionType) -> dict:
    """Hipóteses de ensaio, nunca usadas como valores padrão de uma UC real."""
    tri = connection == "Trifásico"
    # NT.00001.EQTL, tabelas 1 e 2. Faixas de carga da UC, não potência do arranjo.
    if slug == "hidropan":
        # RIC 2014, tabela 11. Hipóteses de carga A ou demanda C2, não inferidas dos módulos.
        category, amps, grid = ("C2", 40, "220/380") if tri else ("A", 35, "220/380")
    elif slug in REGIONAIS_BT:
        category, amps = "BT simulada", 40 if slug in REGIONAIS_FN else 50
        grid = "220/380" if slug in REGIONAIS_FN else "127/220"
    elif slug in EQ_TABELA_1:
        category = "12,1 a 24 kW" if tri else "5,1 a 8 kW"
        amps, grid = 40, "220/380"
    elif slug in EQ_TABELA_2:
        category, amps = ("15,1 a 17 kW", 50) if tri else ("10,1 a 12 kW", 63)
        grid = "127/220"
    elif slug in ("enel-sp", "enel-rj", "enel-ce", "edp-sp", "edp-es", "light"):
        # RECON-BT 2026, tabela 7.3. Nas demais, entrada hipotética sem categoria atribuída.
        category = ("T1" if tri else "UB1") if slug == "light" else "BT simulada"
        amps = 40
        grid = "220/380" if slug in ("enel-ce", "edp-es") else "127/220"
    elif slug in NEO_TABELA_2:
        category, amps = ("T7", 40) if tri else ("M2", 40)
        grid = "220/380"
    elif slug == "neoenergia-elektro":
        # Carga B1 de 11,1 a 13 kW ou demanda T0 de até 19 kVA. Sem inferir pela potência FV.
        category, amps = ("T0", 50) if tri else ("B1", 63)
        grid = "127/220"
    elif slug == "neoenergia-coelba":
        category, amps = ("T0", 50) if tri else ("B0", 50)
        grid = "127/220"
    # DIST-13-2025-RE-NOR, tabelas 1B/1C, pp. 83–84. RGE bi simula
    # exclusivamente uma localidade excepcional com rede 127/220 V (§6.3).
    elif slug in ("energisa-to", "energisa-pb"):
        # NDU-001 tabela 18. Hipótese urbana em rede trifásica.
        category, amps, grid = ("T1" if tri else "M1"), (40 if tri else 32), "220/380"
    elif slug in ("energisa-minas-rio", "energisa-sul-sudeste", "energisa-mt", "energisa-ms",
                  "energisa-se", "energisa-ro", "energisa-ac"):
        # NDU-001 tabela 16. EMR e EMT requerem confirmação da localidade.
        category, amps, grid = ("T1" if tri else "B1"), (40 if tri else 50), "127/220"
        if slug == "energisa-sul-sudeste" and connection == "Monofásico":
            category = "M2"
    elif slug == "rge-sul" and tri:
        category, amps, grid = "C7", 40, "220/380"
    elif slug in ("rge-sul", "cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz"):
        category, amps, grid = ("C1" if tri else "B1"), 63, "127/220"
    else:
        return {}
    phases = {"Monofásico": "L1", "Bifásico": "L1-L2", "Trifásico": "L1-L2-L3"}
    data = dict(entrance_breaker_a=amps, inverter_phases=phases[connection], grid_voltage=grid,
                mono_fv_single_pole=connection == "Monofásico", reference_category=category)
    if slug.startswith("energisa-"):
        data["generation_installed"] = False  # hipótese de obra nova somente na demonstração
    return data
