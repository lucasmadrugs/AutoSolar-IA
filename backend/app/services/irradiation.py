"""Irradiação horizontal em kWh/m²/dia. Só a consulta explícita acessa a NASA."""

import json
import math
import re
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from threading import Lock
from typing import Any

import httpx
from fastapi import HTTPException

from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.geo_index import address_city, boundaries, normalize, search
from app.services.location import confirmed

DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
KEY = "irradiacao_v1"
NASA_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
SOLAR_PARAMETER = "ALLSKY_SFC_SW_DWN"
REGIONS = {
    "SE": "Sudeste",
    "S": "Sul",
    "NE": "Nordeste",
    "N": "Norte",
    "CO": "Centro-Oeste",
}

# Referências internas preexistentes. Não representam uma consulta ao CRESESB.
STATE_SOLAR_DATA: dict[str, dict[str, Any]] = {
    "AC": {"name": "Acre", "hsp": 4.78, "region": "N"},
    "AL": {"name": "Alagoas", "hsp": 5.56, "region": "NE"},
    "AP": {"name": "Amapá", "hsp": 4.98, "region": "N"},
    "AM": {"name": "Amazonas", "hsp": 4.68, "region": "N"},
    "BA": {"name": "Bahia", "hsp": 5.72, "region": "NE"},
    "CE": {"name": "Ceará", "hsp": 5.76, "region": "NE"},
    "DF": {"name": "Distrito Federal", "hsp": 5.42, "region": "CO"},
    "ES": {"name": "Espírito Santo", "hsp": 5.18, "region": "SE"},
    "GO": {"name": "Goiás", "hsp": 5.46, "region": "CO"},
    "MA": {"name": "Maranhão", "hsp": 5.48, "region": "NE"},
    "MT": {"name": "Mato Grosso", "hsp": 5.38, "region": "CO"},
    "MS": {"name": "Mato Grosso do Sul", "hsp": 5.32, "region": "CO"},
    "MG": {"name": "Minas Gerais", "hsp": 5.36, "region": "SE"},
    "PA": {"name": "Pará", "hsp": 4.96, "region": "N"},
    "PB": {"name": "Paraíba", "hsp": 5.78, "region": "NE"},
    "PR": {"name": "Paraná", "hsp": 4.72, "region": "S"},
    "PE": {"name": "Pernambuco", "hsp": 5.68, "region": "NE"},
    "PI": {"name": "Piauí", "hsp": 5.82, "region": "NE"},
    "RJ": {"name": "Rio de Janeiro", "hsp": 4.92, "region": "SE"},
    "RN": {"name": "Rio Grande do Norte", "hsp": 5.84, "region": "NE"},
    "RS": {"name": "Rio Grande do Sul", "hsp": 4.62, "region": "S"},
    "RO": {"name": "Rondônia", "hsp": 4.92, "region": "N"},
    "RR": {"name": "Roraima", "hsp": 5.16, "region": "N"},
    "SC": {"name": "Santa Catarina", "hsp": 4.55, "region": "S"},
    "SP": {"name": "São Paulo", "hsp": 4.96, "region": "SE"},
    "SE": {"name": "Sergipe", "hsp": 5.58, "region": "NE"},
    "TO": {"name": "Tocantins", "hsp": 5.44, "region": "N"},
}

# Refinamento de HSP por cidades de destaque no mercado solar brasileiro
CITY_SOLAR_OVERRIDES: dict[str, tuple[str, str, float]] = {
    "campinas": ("Campinas", "SP", 5.04),
    "sao paulo": ("São Paulo", "SP", 4.62),
    "ribeirao preto": ("Ribeirão Preto", "SP", 5.32),
    "sorocaba": ("Sorocaba", "SP", 4.95),
    "sao jose dos campos": ("São José dos Campos", "SP", 4.86),
    "santos": ("Santos", "SP", 4.58),
    "bauru": ("Bauru", "SP", 5.18),
    "belo horizonte": ("Belo Horizonte", "MG", 5.34),
    "uberlandia": ("Uberlândia", "MG", 5.46),
    "montes claros": ("Montes Claros", "MG", 5.68),
    "juiz de fora": ("Juiz de Fora", "MG", 4.98),
    "rio de janeiro": ("Rio de Janeiro", "RJ", 4.94),
    "niteroi": ("Niterói", "RJ", 4.92),
    "curitiba": ("Curitiba", "PR", 4.46),
    "londrina": ("Londrina", "PR", 5.02),
    "maringa": ("Maringá", "PR", 5.08),
    "florianopolis": ("Florianópolis", "SC", 4.58),
    "joinville": ("Joinville", "SC", 4.38),
    "porto alegre": ("Porto Alegre", "RS", 4.66),
    "salvador": ("Salvador", "BA", 5.54),
    "recife": ("Recife", "PE", 5.56),
    "fortaleza": ("Fortaleza", "CE", 5.74),
    "natal": ("Natal", "RN", 5.82),
    "goiania": ("Goiânia", "GO", 5.48),
    "brasilia": ("Brasília", "DF", 5.44),
    "cuiaba": ("Cuiabá", "MT", 5.36),
    "campo grande": ("Campo Grande", "MS", 5.34),
    "vitoria": ("Vitória", "ES", 5.16),
    "belem": ("Belém", "PA", 4.92),
    "manaus": ("Manaus", "AM", 4.66),
}

UTILITY_FALLBACK_STATE: dict[str, str] = {
    "CPFL": "SP",
    "Enel": "SP",
    "Cemig": "MG",
    "Neoenergia": "BA",
    "Copel": "PR",
    "Celesc": "SC",
    "Equatorial": "GO",
}

# Fatores sazonais mensais (JAN..DEZ) normalizados com média 1.00 por região climática
REGIONAL_SEASONALITY: dict[str, list[float]] = {
    "S": [1.22, 1.16, 1.06, 0.90, 0.76, 0.69, 0.73, 0.87, 0.98, 1.12, 1.24, 1.27],
    "SE": [1.10, 1.12, 1.04, 0.96, 0.87, 0.82, 0.86, 0.96, 1.02, 1.07, 1.08, 1.10],
    "CO": [0.98, 1.00, 0.98, 0.98, 0.95, 0.94, 0.98, 1.08, 1.10, 1.06, 0.99, 0.96],
    "NE": [1.04, 1.02, 0.97, 0.91, 0.87, 0.85, 0.89, 1.01, 1.10, 1.13, 1.12, 1.09],
    "N": [0.92, 0.90, 0.91, 0.93, 0.97, 1.02, 1.07, 1.12, 1.11, 1.08, 1.02, 0.95],
}


def weighted_mean(values):
    return sum(x * d for x, d in zip(values, DAYS_IN_MONTH, strict=True)) / 365


def reference(address, utility, point=None):
    """O CEP localiza a UC. O ponto confirmado tem precedência sobre o CEP."""
    address = address or ""
    cities, uf = address_city(address)
    index = boundaries("index")
    code = cities[0] if len(cities) == 1 else None
    warnings = []
    lat = lon = cep = None
    origin = "municipio"
    if point:
        lat, lon = point["lat"], point["lon"]
        code = point.get("city_code") or code
        origin = "confirmado"
    elif match := re.search(r"\b\d{5}-?\d{3}\b", address):
        matches, warnings = search(match.group())
        if matches:
            entry = matches[0]
            lat, lon, origin = entry["lat"], entry["lon"], "cep"
            digits = match.group().replace("-", "")
            cep = f"{digits[:5]}-{digits[5:]}"
            if (cities and entry["city"] not in cities) or (
                uf and index[entry["city"]][1] != uf
            ):
                warnings.append(
                    "CEP e município divergem. Confirme o ponto da instalação."
                )
            code = entry["city"]
    if code:
        name, uf, y, x, _ = index[code]
        if lat is None:
            lat, lon = y, x
    else:
        rule = get_concessionaria_rule(utility)
        uf = (
            uf
            or UTILITY_FALLBACK_STATE.get(utility)
            or (rule.states[0] if rule.states else "SP")
        )
        if uf not in STATE_SOLAR_DATA:
            uf = "SP"
        name = STATE_SOLAR_DATA[uf]["name"]
        if lat is None:
            origin = "uf"
    state = STATE_SOLAR_DATA[uf]
    local = CITY_SOLAR_OVERRIDES.get(normalize(name).lower()) if code else None
    municipal = bool(local and local[1] == uf)
    hsp = local[2] if municipal else state["hsp"]
    factors = REGIONAL_SEASONALITY[state["region"]]
    monthly = [hsp * factor / weighted_mean(factors) for factor in factors]
    return {
        "city": name,
        "state": uf,
        "origin": origin,
        "cep": cep,
        "regional_scope": "municipal" if municipal else "estadual",
        "regional_area": name if municipal else state["name"],
        "region": REGIONS[state["region"]],
        "lat": lat,
        "lon": lon,
        "warnings": warnings,
        "source": "regional",
        "hsp": hsp,
        "monthly": monthly,
        "temperatures": None,
    }


def detect_solar_location(address, utility_company):
    r = reference(address, utility_company)
    return (
        f"{r['city']} - {r['state']}",
        r["state"],
        r["hsp"],
        STATE_SOLAR_DATA[r["state"]]["region"],
    )


def project_reference(project):
    point = confirmed(project, "centroide") or confirmed(project)
    return reference(project.installation_address, project.utility_company, point)


def project_profile(project):
    base = project_reference(project)
    saved = (project.homologation_config or {}).get(KEY)
    if saved and saved["point"] == coordinates_key(base):
        return {**base, **saved["data"]}
    return base


def coordinates_key(base):
    if base["lat"] is None:
        return None
    return [round(base["lat"], 3), round(base["lon"], 3)]


def source_detail(profile):
    if profile["source"] == "nasa":
        return "NASA POWER · climatologia mensal" + (
            f" ({profile['period']})" if profile.get("period") else ""
        )
    return f"AutoSolar · estimativa {profile['regional_scope']} de {profile['regional_area']}"


def parse_power(response):
    def series(name, low, high, divisor=1):
        data = response["properties"]["parameter"][name]
        if not isinstance(data, dict):
            raise TypeError("Parâmetro mensal inválido")
        fields = {str(key).upper(): value for key, value in data.items()}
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
        if not any(m in fields for m in months):
            months = [f"{i:02d}" if "01" in fields else str(i) for i in range(1, 13)]
        values = [
            float(fields[m]) / divisor
            for m in months
            if not isinstance(fields[m], bool)
        ]
        if len(values) != 12 or not all(low <= n <= high for n in values):
            raise ValueError("Série mensal inválida")
        return values

    unit = response["parameters"][SOLAR_PARAMETER]["units"]
    if not isinstance(unit, str):
        raise TypeError("Unidade de irradiação ausente")
    normalized = (
        unit.lower()
        .replace(" ", "")
        .replace("²", "2")
        .replace("^2", "2")
        .replace("-hr", "h")
    )
    divisor = {"kwh/m2/day": 1, "wh/m2/day": 1000, "mj/m2/day": 3.6}.get(normalized)
    if divisor is None:
        raise ValueError("Unidade de irradiação não reconhecida")
    monthly = series(SOLAR_PARAMETER, 0.01, 12, divisor)
    try:
        temp_unit = response["parameters"]["T2M"]["units"]
        temperatures = (
            series("T2M", -50, 60) if temp_unit in ("C", "°C", "degC") else None
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        temperatures = None
    header = response.get("header")
    period = None
    if isinstance(header, dict):
        dates = [str(header.get(k, "")) for k in ("start", "end")]
        if all(
            re.fullmatch(r"(?:19|20)\d{2}(?:\d{4}|-\d{2}-\d{2})?", d) for d in dates
        ):
            start, end = (d[:4] for d in dates)
            if start <= end:
                period = f"{start}–{end}"
    return {
        "source": "nasa",
        "monthly": monthly,
        "temperatures": temperatures,
        "hsp": weighted_mean(monthly),
        "period": period,
    }


def _params(lat, lon, with_temperature=True):
    # Só as coordenadas arredondadas, nunca nome, CEP, endereço ou identificador.
    return {
        "parameters": SOLAR_PARAMETER + (",T2M" if with_temperature else ""),
        "community": "RE",
        "longitude": lon,
        "latitude": lat,
        "format": "JSON",
    }


def _power(lat, lon):
    # Segunda tentativa só para falhas transitórias ou rejeição da consulta combinada.
    for with_temperature in (True, False):
        try:
            response = httpx.get(
                NASA_URL, params=_params(lat, lon, with_temperature), timeout=5
            )
        except httpx.TimeoutException:
            if with_temperature:
                continue
            raise
        if (
            with_temperature
            and response.status_code in (422, 502, 503, 504)
            and "retry-after" not in response.headers
        ):
            continue
        response.raise_for_status()
        return {
            **parse_power(response.json()),
            "queried_on": datetime.now(UTC).date().isoformat(),
            "requested_temperature": with_temperature,
        }


# Mesmo ponto em projetos distintos pode compartilhar apenas a climatologia pública.
class _PointCache:
    def __init__(self):
        self.lock = Lock()
        self.series = None
        self.date = None


@lru_cache(maxsize=512)
def _point_cache(lat, lon):
    return _PointCache()


def _failure(exc):
    if isinstance(exc, httpx.ProxyError):
        return (
            "O proxy do servidor bloqueou a consulta à NASA POWER."
            if "403" in str(exc)
            else "Falha no proxy ao consultar a NASA POWER."
        )
    if isinstance(exc, httpx.TimeoutException):
        return "A NASA POWER não respondeu a tempo."
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status == 429:
            return "Limite de consultas da NASA POWER atingido. Aguarde antes de tentar novamente."
        if status == 403:
            return "A consulta à NASA POWER foi recusada (HTTP 403)."
        return f"A consulta à NASA POWER falhou (HTTP {status})."
    if isinstance(exc, httpx.HTTPError):
        return "Falha de conexão entre o servidor e a NASA POWER."
    return (
        "A resposta da NASA POWER não contém 12 médias válidas em unidade reconhecida."
    )


def _lookup(base):
    coords = coordinates_key(base)
    if coords is None:
        return (
            None,
            "no_point",
            "Confirme a localização no mapa para consultar a NASA POWER.",
        )
    cache = _point_cache(*coords)
    with cache.lock:
        today = datetime.now(UTC).date()
        if cache.date == today:
            return cache.series, "cached", None
        try:
            series = _power(*coords)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OverflowError) as exc:
            reason = _failure(exc)
            if cache.date and 0 <= (today - cache.date).days <= 30:
                return cache.series, "previous", reason
            return None, "error", reason
        cache.series = series
        cache.date = today
        return series, "fetched", None


def nasa(base):
    return _lookup(base)[0]


@lru_cache(maxsize=1024)
def projection(latitude, tilt, azimuth):
    """Aproximação mensal por geometria de incidência direta. Não modela difusa e albedo."""
    if not tilt or latitude is None:
        return (1.0,) * 12
    lat, beta, azi = map(math.radians, (latitude, tilt, azimuth))
    sin, cos = math.sin, math.cos
    ratios = []
    start = 0
    for days in DAYS_IN_MONTH:
        day = start + days / 2
        start += days
        decl = math.radians(23.45 * sin(math.radians(360 * (284 + day) / 365)))
        horizontal = projected = 0
        for h in range(-172, 180, 15):
            hour = math.radians(h)
            up = sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(hour)
            if up <= 0:
                continue
            north = cos(lat) * sin(decl) - sin(lat) * cos(decl) * cos(hour)
            east = -cos(decl) * sin(hour)
            horizontal += up
            projected += max(
                0, up * cos(beta) + sin(beta) * (north * cos(azi) + east * sin(azi))
            )
        ratios.append(projected / horizontal if horizontal else 0)
    return tuple(ratios)


def monthly_plane(profile, values):
    lat = values.get("latitude")
    factors = projection(
        profile["lat"] if lat is None else lat,
        values.get("tilt", 0),
        values.get("azimuth", 0),
    )
    return [v * f for v, f in zip(profile["monthly"], factors, strict=True)]


def revision(base, source):
    data = [
        coordinates_key(base),
        base["city"],
        base["state"],
        source["source"],
        source["monthly"],
    ]
    if source["source"] == "nasa":
        data.extend((source.get("temperatures"), source.get("period")))
    return sha256(json.dumps(data).encode()).hexdigest()


def history(base, values, active):
    warnings = list(base["warnings"])
    if active["source"] == "nasa":
        # A série aplicada não muda com a rede ou com uma revisão da NASA.
        live, status, issue = active, "saved", None
    else:
        live, status, issue = _lookup(base)
    if issue:
        warnings.append(issue)
    coords = coordinates_key(base)
    params = (
        _params(*coords, (live or {}).get("requested_temperature", True))
        if coords
        else None
    )

    def view(series):
        plane = monthly_plane({**base, **series}, values)
        return {
            "monthly": series["monthly"],
            "hsp": series["hsp"],
            "temperatures": series["temperatures"],
            "inclined": plane,
            "inclined_hsp": weighted_mean(plane),
            "revision": revision(base, series),
        }

    return {
        "city": base["city"],
        "state": base["state"],
        "lat": base["lat"],
        "lon": base["lon"],
        "origin": base["origin"],
        "cep": base["cep"],
        "regional_scope": base["regional_scope"],
        "regional_area": base["regional_area"],
        "region": base["region"],
        "nasa_status": status,
        "nasa_issue": issue,
        "nasa_url": str(httpx.URL(NASA_URL, params=params)) if params else None,
        "nasa_period": (live or {}).get("period"),
        "nasa_queried_on": (live or {}).get("queried_on"),
        "active": active["source"],
        "warnings": warnings,
        "tilt": values.get("tilt", 0),
        "azimuth": values.get("azimuth", 0),
        "regional": view(base),
        "nasa": view(live) if live else None,
    }


def select_source(project, choice):
    base = project_reference(project)
    config = dict(project.homologation_config or {})
    data = nasa(base) if choice.source == "nasa" else base
    if not data or choice.revision != revision(base, data):
        raise HTTPException(
            409,
            "Ponto ou série solar indisponível ou alterada. Consulte o histórico novamente.",
        )
    if choice.source == "nasa":
        config[KEY] = {"point": coordinates_key(base), "data": data}
    else:
        config.pop(KEY, None)
    project.homologation_config = config
