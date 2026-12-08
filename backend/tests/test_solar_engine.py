from __future__ import annotations

from app.schemas.sizing import MonthlyConsumptionItem, QuickSizingRequest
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
