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
