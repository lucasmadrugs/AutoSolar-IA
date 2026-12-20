from __future__ import annotations

from app.models.project import Project
from app.schemas.sizing import MonthlyConsumptionItem, QuickSizingRequest
from app.services.cad_service import _compute_strings
from app.services.solar_engine import calculate_quick_sizing


def test_residential_bifasico_cpfl_sizing():
    history = [
        MonthlyConsumptionItem(month=f"M{i:02d}/26", kwh=625.0)
        for i in range(1, 13)
    ]
    res = calculate_quick_sizing(
        QuickSizingRequest(
            utility_company="CPFL",
            connection_type="Bifásico",
            tariff_brl_kwh=0.92,
            consumption_history=history,
            module_power_wp=555,
        )
    )
    assert res.availability_cost_kwh == 50
    assert res.average_consumption_kwh == 625.0
    assert res.system_power_kwp >= 5.0
    assert res.module_count >= 9
    assert res.inverter_power_kw >= 4.0
    assert res.fdi_percent <= 130.0
    assert res.breaker_rating_a >= 25
    assert res.ac_cable_section_mm2 >= 4.0
    assert res.dc_cable_section_mm2 in (4.0, 6.0)
    assert res.voltage_drop_percent <= 2.0
    assert res.estimated_monthly_savings_brl > 400.0
    assert res.estimated_payback_years > 1.5


def test_commercial_trifasico_cemig_sizing():
    res = calculate_quick_sizing(
        QuickSizingRequest(
            utility_company="Cemig",
            connection_type="Trifásico",
            tariff_brl_kwh=0.98,
            average_consumption_kwh=1450.0,
            module_power_wp=585,
        )
    )
    assert res.availability_cost_kwh == 100
    assert "Trifásico" in res.inverter_phase
    assert res.breaker_poles == "Tripolar (3P)"
    assert res.voltage_drop_percent <= 2.0
    assert res.system_power_kwp >= 10.5
    assert res.estimated_annual_savings_brl > 10000.0


def test_small_monofasico_copel_sizing():
    res = calculate_quick_sizing(
        QuickSizingRequest(
            utility_company="Copel",
            connection_type="Monofásico",
            tariff_brl_kwh=0.87,
            average_consumption_kwh=260.0,
            module_power_wp=550,
        )
    )
    assert res.availability_cost_kwh == 30
    assert res.module_count >= 4
    assert res.inverter_power_kw >= 2.5
    assert res.breaker_rating_a >= 16


def test_zero_degree_string_plan_matches_cad():
    # Com 18 módulos em série, a Voc fica abaixo de 1.000 V a 5 °C, mas excede a 0 °C.
    for temperature, expected_strings, largest in [(5, 6, 18), (0, 7, 16)]:
        sizing = calculate_quick_sizing(QuickSizingRequest(
            utility_company="Celesc-DIS",
            connection_type="Trifásico",
            module_power_wp=610,
            module_count_override=108,
            min_ambient_temp_c=temperature,
        ))
        strings = _compute_strings(Project(module_count=108, sizing_details=sizing.model_dump()))
        assert all(f"{sizing.dc_cable_section_mm2:g}mm²" in s.dc_cable_spec for s in strings)
        assert len(strings) == expected_strings
        assert max(s.modules_in_series for s in strings) == largest
        assert sum(s.modules_in_series for s in strings) == 108
        expected_voc = largest * 52.84 * (1 - 0.0023 * (temperature - 25))
        assert sizing.voc_max_corrected_v == round(expected_voc, 1)
        assert sizing.voc_within_limit and sizing.voc_max_corrected_v <= sizing.dc_voltage_limit_v == 1000


def test_lower_inverter_voltage_takes_precedence_over_string_box():
    sizing = calculate_quick_sizing(QuickSizingRequest(
        utility_company="CPFL Paulista",
        connection_type="Bifásico",
        module_count_override=10,
        module_power_wp=555,
    ))
    assert sizing.dc_voltage_limit_v == sizing.inverter_max_dc_v < 1000
    assert sizing.voc_max_corrected_v <= sizing.dc_voltage_limit_v


def test_parallel_current_is_checked_on_the_most_loaded_mppt():
    sizing = calculate_quick_sizing(QuickSizingRequest(
        utility_company="CPFL Paulista",
        connection_type="Trifásico",
        module_count_override=53,
        module_power_wp=610,
        min_ambient_temp_c=0,
    ))
    strings = _compute_strings(Project(module_count=53, sizing_details=sizing.model_dump()))
    assert len(strings) == 4 and sizing.inverter_mppt_count == 3
    assert sizing.module_imp_a < sizing.inverter_max_input_current_a < 2 * sizing.module_imp_a
    assert sizing.mppt_current_compatible is False
    assert any("27.50 A" in note for note in sizing.engineering_notes)
