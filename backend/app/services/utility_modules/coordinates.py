"""Coordenadas manuais da ART (WGS 84) para SIRGAS 2000 / UTM Sul."""

from math import floor, isfinite

from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError


def validate_utm(easting: float, northing: float):
    if not (100000 <= easting <= 900000 and 0 <= northing <= 10000000):
        raise ValueError("Easting/Northing UTM fora da faixa.")


def sirgas_utm(latitude, longitude):
    try:
        lat, lon = (float(str(value).strip().replace(",", ".")) for value in (latitude, longitude))
    except (ValueError, TypeError) as exc:
        raise ValueError("Informe latitude e longitude decimais.") from exc
    if not (isfinite(lat) and isfinite(lon) and -34 <= lat < 0 and -74 <= lon <= -28):
        raise ValueError("Coordenadas fora da área brasileira no hemisfério Sul.")
    zone = floor((lon + 180) / 6) + 1
    try:
        # EPSG 31978 a 31985 são os fusos SIRGAS 2000 18S a 25S.
        crs = CRS.from_epsg(31960 + zone)
        transform = Transformer.from_crs(4326, crs, always_xy=True, allow_ballpark=False)
        east, north = transform.transform(lon, lat, errcheck=True)
    except ProjError as exc:
        raise ValueError("Conversão SIRGAS 2000 indisponível.") from exc
    validate_utm(east, north)
    return {
        "datum": "SIRGAS 2000",
        "hemisferio": "Sul",
        "fuso": zone,
        "easting": round(east, 6),
        "northing": round(north, 6),
    }


def parse_decimal_coord(value: object) -> float | None:
    if value is None:
        return None
    raw = str(value).strip().replace(",", ".")
    if not raw:
        return None
    try:
        parsed = float(raw)
    except ValueError:
        return None
    if not isfinite(parsed):
        return None
    return parsed


def decimal_to_gms(value: float, *, is_lat: bool) -> str:
    """Converte grau decimal para Graus, Minutos e Segundos (GMS) com hemisfério."""
    hemi = ("N" if value >= 0 else "S") if is_lat else ("E" if value >= 0 else "W")
    abs_val = abs(value)
    deg = int(abs_val)
    rem_min = (abs_val - deg) * 60.0
    minutes = int(rem_min)
    seconds = round((rem_min - minutes) * 60.0, 2)
    if seconds >= 60.0:
        seconds = 0.0
        minutes += 1
    if minutes >= 60:
        minutes = 0
        deg += 1
    return f"{deg:02d}° {minutes:02d}' {seconds:05.2f}\" {hemi}"


def format_sirgas_bundle(
    latitude: object,
    longitude: object,
    *,
    confirmada: bool = False,
    source: str = "manual",
) -> dict:
    """Retorna a representação única de coordenadas do projeto em Decimal, GMS e UTM SIRGAS 2000."""
    lat_num = parse_decimal_coord(latitude)
    lon_num = parse_decimal_coord(longitude)
    lat_str = f"{lat_num:.6f}" if lat_num is not None else ""
    lon_str = f"{lon_num:.6f}" if lon_num is not None else ""

    if lat_num is None or lon_num is None:
        return {
            "datum": "SIRGAS 2000",
            "confirmada": False,
            "source": source,
            "latitude_str": lat_str,
            "longitude_str": lon_str,
            "decimal": None,
            "gms": None,
            "utm": None,
            "erro": None,
        }

    utm_data = None
    erro = None
    try:
        utm_data = sirgas_utm(lat_num, lon_num)
    except ValueError as exc:
        erro = str(exc)

    return {
        "datum": "SIRGAS 2000",
        "confirmada": bool(confirmada and erro is None),
        "source": source,
        "latitude_str": lat_str,
        "longitude_str": lon_str,
        "decimal": {"latitude": round(lat_num, 6), "longitude": round(lon_num, 6)},
        "gms": {
            "latitude": decimal_to_gms(lat_num, is_lat=True),
            "longitude": decimal_to_gms(lon_num, is_lat=False),
        },
        "utm": utm_data,
        "erro": erro,
    }

