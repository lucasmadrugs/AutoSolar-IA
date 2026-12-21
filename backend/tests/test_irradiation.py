import calendar

import pytest
from app.models.project import Project
from app.schemas.sizing import QuickSizingRequest
from app.services.financial_engine import build_commercial_proposal_analysis
from app.services.irradiation import parse_power, reference
from app.services.solar_engine import (
    CABLE_AMPACITY_NBR5410,
    TEMPERATURE_GROUPING_FACTOR,
    calculate_quick_sizing,
)
from fastapi import HTTPException


def test_ac_protection_and_shortest_string():
    def quick(**kw):
        return calculate_quick_sizing(QuickSizingRequest(**kw))

    s = quick(connection_type="Trifásico", module_count_override=88)
    iz = (
        dict(CABLE_AMPACITY_NBR5410)[s.ac_cable_section_mm2]
        * TEMPERATURE_GROUPING_FACTOR
    )
    assert s.design_ac_current_a <= s.breaker_rating_a <= iz
    with pytest.raises(HTTPException, match="ampacidade"):
        quick(connection_type="Trifásico", module_count_override=200)
    s = quick(module_count_override=9, dc_cable_distance_m=72)
    assert s.dc_cable_section_mm2 == 10
    assert s.dc_voltage_drop_percent == pytest.approx(2.48, abs=0.01)


@pytest.mark.parametrize("n", [1, 11, 12])
def test_real_consumption(n):
    history = [{"month": f"M{i:02d}", "kwh": 180} for i in range(n)]
    if n == 12:
        history[0]["kwh"] = 0
    s = calculate_quick_sizing(
        QuickSizingRequest(consumption_history=history)
    ).model_dump()
    p = Project(
        id="demo",
        code="D",
        consumption_history=history,
        installation_address="Campinas - SP",
        sizing_details=s,
        **{k: v for k, v in s.items() if hasattr(Project, k)},
    )
    a = build_commercial_proposal_analysis(p)
    assert (
        a.avg_monthly_consumption_kwh
        == s["average_consumption_kwh"]
        == (165 if n == 12 else 180)
    )
    assert len(a.monthly_comparison) == 12


def test_cep_and_power_units():
    assert (
        reference("Rua São Paulo, 10 - Belo Horizonte - MG", "Cemig")["state"] == "MG"
    )
    assert reference("19273000", "ESS")["origin"] == "cep"
    key = "ALLSKY_SFC_SW_DWN"
    series = {calendar.month_abbr[i].upper(): 4.5 for i in range(1, 13)}
    payload = {
        "parameters": {key: {"units": "kW-hr/m^2/day"}},
        "properties": {"parameter": {key: series}},
    }
    assert parse_power(payload)["hsp"] == pytest.approx(4.5)
    series["JUL"] = -999
    with pytest.raises(ValueError):
        parse_power(payload)
    series["JUL"] = 5
    payload["parameters"][key]["units"] = "W/m2"
    with pytest.raises(ValueError):
        parse_power(payload)


def test_power_transport_uses_only_rounded_coordinates_and_caches(monkeypatch):
    import httpx
    from app.services import irradiation

    solar = "ALLSKY_SFC_SW_DWN"
    months = [
        "JAN",
        "FEB",
        "MAR",
        "APR",
        "MAY",
        "JUN",
        "JUL",
        "AUG",
        "SEP",
        "OCT",
        "NOV",
        "DEC",
    ]
    calls = []

    def provider(url, params, timeout):
        calls.append(params)
        assert url == irradiation.NASA_URL and 0 < timeout <= 5
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "parameters": {
                    solar: {"units": "kW-hr/m^2/day"},
                    "T2M": {"units": "C"},
                },
                "properties": {
                    "parameter": {
                        solar: dict.fromkeys(months, 5.1),
                        "T2M": dict.fromkeys(months, 23),
                    }
                },
            },
        )

    irradiation._point_cache.cache_clear()
    try:
        monkeypatch.setattr(httpx, "get", provider)
        base = reference("Rua Exemplo, 10, Rosana - SP, CEP 19273-000", "ESS")
        assert irradiation.nasa(base)["temperatures"] == [23] * 12
        assert irradiation.nasa(base)["hsp"] == pytest.approx(5.1)
        assert calls == [
            {
                "parameters": solar + ",T2M",
                "community": "RE",
                "longitude": -53.016,
                "latitude": -22.562,
                "format": "JSON",
            }
        ]

        def timeout(*args, **kwargs):
            raise httpx.ReadTimeout("sem rede")

        monkeypatch.setattr(httpx, "get", timeout)
        offline = reference("13015001", "CPFL")
        result = irradiation.history(offline, {}, offline)
        assert result["nasa"] is None and result["warnings"]
        assert result["regional"]["hsp"] == 5.04
    finally:
        irradiation._point_cache.cache_clear()


@pytest.fixture
def isolated_power():
    from app.services import irradiation

    irradiation._point_cache.cache_clear()
    yield irradiation
    irradiation._point_cache.cache_clear()


def _solar_payload(unit="kW-hr/m^2/day", value=5.0):
    key = "ALLSKY_SFC_SW_DWN"
    return {
        "header": {"start": "20010101", "end": "20201231"},
        "parameters": {key: {"units": unit}},
        "properties": {"parameter": {key: {f"{i:02d}": value for i in range(1, 13)}}},
    }


@pytest.mark.parametrize(
    "unit,value", [("kWh/m²/day", 5), ("MJ/m^2/day", 18), ("Wh/m2/day", 5000)]
)
def test_power_converts_only_daily_energy_units(unit, value):
    result = parse_power(_solar_payload(unit, value))
    assert result["monthly"] == pytest.approx([5] * 12)
    assert result["period"] == "2001–2020"
    assert result["temperatures"] is None


def test_power_source_scope_and_blocked_proxy(isolated_power, monkeypatch):
    import httpx

    def denied(*args, **kwargs):
        raise httpx.ProxyError("403 Forbidden")

    monkeypatch.setattr(httpx, "get", denied)
    for code, scope, area, hsp in [
        ("19273-000", "estadual", "São Paulo", 4.96),
        ("13015-001", "municipal", "Campinas", 5.04),
    ]:
        base = reference(code, "CPFL")
        result = isolated_power.history(base, {}, base)
        assert result["regional_scope"] == scope
        assert result["regional_area"] == area
        assert result["region"] == "Sudeste"
        assert result["regional"]["hsp"] == hsp
        assert result["cep"] == code
        assert result["nasa"] is None and result["nasa_status"] == "error"
        assert result["nasa_url"].startswith(isolated_power.NASA_URL + "?")
        assert code not in result["nasa_url"]
        assert "proxy" in result["warnings"][-1]
        assert "403" not in result["warnings"][-1]
        assert (
            isolated_power.source_detail(base)
            == f"AutoSolar · estimativa {scope} de {area}"
        )


def test_no_coordinates_no_query(isolated_power, monkeypatch):
    monkeypatch.setattr(
        isolated_power, "_power", lambda *args: pytest.fail("Sem ponto")
    )
    base = reference("", "CPFL")
    result = isolated_power.history(base, {}, base)
    assert result["nasa_status"] == "no_point"
    assert not result["nasa_url"]
    assert not result["nasa"]


def test_power_retries_without_optional_temperature_and_respects_saved_series(
    isolated_power, monkeypatch
):
    import httpx

    calls = []

    def provider(url, params, timeout):
        calls.append(params["parameters"])
        return httpx.Response(
            503 if len(calls) == 1 else 200,
            request=httpx.Request("GET", url),
            json=_solar_payload(),
        )

    monkeypatch.setattr(httpx, "get", provider)
    base = reference("19273000", "ESS")
    first = isolated_power.history(base, {}, base)
    assert first["nasa_status"] == "fetched" and first["nasa_queried_on"]
    assert first["nasa"]["hsp"] == 5
    assert first["nasa_period"] == "2001–2020" and "T2M" not in first["nasa_url"]
    assert isolated_power.history(base, {}, base)["nasa_status"] == "cached"
    assert calls == ["ALLSKY_SFC_SW_DWN,T2M", "ALLSKY_SFC_SW_DWN"]
    active = {**base, **isolated_power.nasa(base)}
    isolated_power._point_cache.cache_clear()
    monkeypatch.setattr(
        isolated_power, "_power", lambda *args: pytest.fail("Série já salva")
    )
    result = isolated_power.history(base, {}, active)
    assert result["nasa_status"] == "saved"
    assert result["nasa"] == first["nasa"] and result["warnings"] == []


@pytest.mark.parametrize("status", [429, 403, 503])
def test_power_rejection_not_retried_or_cached(isolated_power, monkeypatch, status):
    import httpx

    calls = []

    def provider(url, params, timeout):
        calls.append(params)
        return httpx.Response(
            status, headers={"Retry-After": "30"}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", provider)
    base = reference("19273000", "ESS")
    result = isolated_power.history(base, {}, base)
    assert len(calls) == 1
    assert result["nasa_status"] == "error"
    assert "NASA POWER" in result["warnings"][-1]
    assert (
        isolated_power._point_cache(*isolated_power.coordinates_key(base)).series
        is None
    )


def test_power_recovers_only_valid_recent_series_at_same_point(
    isolated_power, monkeypatch
):
    from datetime import timedelta

    base = reference("19273000", "ESS")
    monkeypatch.setattr(
        isolated_power, "_power", lambda *args: parse_power(_solar_payload())
    )
    fresh = isolated_power.history(base, {}, base)
    cache = isolated_power._point_cache(*isolated_power.coordinates_key(base))
    cache.date -= timedelta(days=1)
    monkeypatch.setattr(
        isolated_power, "_power", lambda *args: parse_power(_solar_payload(value=-999))
    )
    previous = isolated_power.history(base, {}, base)
    assert previous["nasa_status"] == "previous"
    assert previous["nasa"] == fresh["nasa"]
    assert previous["warnings"]
    assert isolated_power.nasa(reference("13015001", "CPFL")) is None
    cache.date -= timedelta(days=30)
    assert isolated_power.nasa(base) is None
