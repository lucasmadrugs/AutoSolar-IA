"""Localização versionada em projects.homologation_config (EncryptedJSON com RLS)."""

import math
from datetime import datetime, timezone
from functools import lru_cache
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from pyproj import Geod, Transformer

from app.services.geo_index import address_city, boundaries, municipality, search

GEOD = Geod(ellps="GRS80")
ROLES = Literal["entrada", "centroide"]
KEY = "localizacao_v1"


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    source: Literal["fatura", "busca", "ajuste", "manual", "gps"]
    accuracy_m: float | None = Field(default=None, ge=0)


class Confirmation(Point):
    confirm: Literal[True]
    justification: str = Field(default="", max_length=250)


class SiteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: str = Field(max_length=40)
    mailing: str | None = Field(default=None, min_length=5, max_length=500)
    uc: str = Field(default="", max_length=40)
    points: dict[ROLES, Confirmation | None] = Field(default_factory=dict)


class DraftSiteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: str = Field(max_length=40)
    mailing: str | None = Field(default=None, max_length=500)
    uc: str = Field(default="", max_length=40)
    points: dict[ROLES, Confirmation | None] = Field(default_factory=dict)


class Preview(BaseModel):
    address: str = Field(min_length=1, max_length=500)
    point: Point | None = None


@lru_cache(maxsize=24)
def _transform(src, dst):
    return Transformer.from_crs(src, dst, always_xy=True, allow_ballpark=False)


def dms(value, latitude):
    # Arredondar antes de decompor transporta 60,000 segundos para o minuto seguinte.
    degrees, rem = divmod(round(abs(value) * 3600000), 3600000)
    minutes, ms = divmod(rem, 60000)
    side = ("NS" if latitude else "EW")[int(value < 0)]
    return f"{degrees:02d}°{minutes:02d}′{ms / 1000:06.3f}″{side}"


def coordinates(point):
    lon, lat = point.lon, point.lat
    # Entrada digitada vem em SIRGAS 2000. Mapa e geolocalização fornecem WGS 84.
    if point.source != "manual":
        lon, lat = _transform(4326, 4674).transform(lon, lat, errcheck=True)
    if not (-34 <= lat <= 6 and -74 <= lon <= -28):
        raise HTTPException(422, "Ponto fora da região brasileira. Confira a latitude e a longitude.")
    zone = math.floor((lon + 180) / 6) + 1
    if lat >= 0 and zone > 22:
        raise HTTPException(422, "Fuso fora da área brasileira em SIRGAS 2000.")
    epsg = (31960 if lat < 0 else 31954) + zone
    e, n = _transform(4674, epsg).transform(lon, lat, errcheck=True)
    if not (100000 <= e <= 900000 and 0 <= n <= 10000000):
        raise HTTPException(422, "Easting ou Northing UTM fora da faixa.")
    return dict(
        lat=lat,
        lon=lon,
        source=point.source,
        accuracy_m=point.accuracy_m if point.source == "gps" else None,
        input_epsg=4674 if point.source == "manual" else 4326,
        epsg=4674,
        dms=f"{dms(lat, True)} · {dms(lon, False)}",
        utm=dict(
            datum="SIRGAS 2000",
            epsg=epsg,
            fuso=zone,
            hemisferio="Sul" if lat < 0 else "Norte",
            easting=round(e, 6),
            northing=round(n, 6),
        ),
    )


def inspect_point(address, point, matches, issues):
    data = coordinates(point)
    lat, lon = data["lat"], data["lon"]
    key = municipality(lat, lon)
    cities, state = address_city(address)
    warnings = list(issues)
    city = ""
    distance = None
    if not key:
        warnings.append("Ponto fora da malha do Brasil ou junto à divisa. Verifique em campo.")
    else:
        name, uf = boundaries("index")[key][:2]
        city = f"{name} · {uf}"
        if (cities and key not in cities) or (state and state != uf):
            warnings.append(f"O ponto está em {city}, fora do município ou UF informado.")
    if len(matches) == 1 and matches[0]["source"] == "cep":
        candidate = matches[0]
        distance = round(GEOD.inv(lon, lat, candidate["lon"], candidate["lat"])[2], 2)
        if key and candidate["city"] != key:
            warnings.append("O município do ponto difere do município do CEP.")
        if distance > 1000:
            warnings.append("A mais de 1 km do centro do CEP. Confira a posição, sobretudo em área rural.")
    city_reference = any(c["source"] == "municipio" and c["lat"] == lat and c["lon"] == lon for c in matches)
    if city_reference:
        warnings.append("O ponto coincide com uma referência municipal. Informe a posição real.")
    if point.source in ("fatura", "busca") and not any(
        c["source"] == "cep" and c["lat"] == lat and c["lon"] == lon for c in matches
    ):
        warnings.append("Referência aproximada ou busca diferente da instalação. Verifique o ponto real.")
    return dict(
        **data, warnings=warnings, city=city, city_code=key, distance=distance, city_reference=city_reference
    )


def preview(query):
    matches, warnings = search(query.address)
    return dict(
        matches=matches,
        warnings=warnings,
        point=inspect_point(query.address, query.point, matches, warnings) if query.point else None,
    )


def read_site(project):
    cfg = project.homologation_config or {}
    site = cfg.get(KEY) or {}
    canonical = getattr(project, "canonical_data", None)
    cleared = set(canonical.get("cleared_fields") or []) if isinstance(canonical, dict) else set()
    uc = (getattr(project, "uc_number", None) or cfg.get("uc_number") or "").strip()
    if not uc and "uc_number" not in cleared:
        # Legado: UC só gravada em localizacao_v1.uc (antes da fonte canônica).
        # Sem este fallback ela "some" no F5 e o ponto vinculado é descartado.
        uc = str(site.get("uc") or "").strip()
    valid = site.get("address") == project.installation_address and site.get("uc") == uc
    return dict(
        version=site.get("version", ""),
        mailing=site.get("mailing"),
        uc=uc,
        points=site.get("points", {}) if valid else {},
    )


def confirmed(project, role="entrada"):
    return read_site(project)["points"].get(role)


def invalidate(project):
    cfg = dict(project.homologation_config or {})
    cfg[KEY] = dict(cfg.get(KEY) or {}, version=str(uuid4()), points={})
    for form_key in ("official_forms", "official_forms_draft"):
        if isinstance(cfg.get(form_key), dict):
            form = dict(cfg[form_key])
            form["entry_latitude"] = None
            form["entry_longitude"] = None
            cfg[form_key] = form
    project.homologation_config = cfg
    if hasattr(project, "canonical_data"):
        canonical = dict(project.canonical_data or {})
        cleared = set(canonical.get("cleared_fields") or [])
        cleared.add("entry_coordinate")
        canonical["cleared_fields"] = sorted(cleared)
        project.canonical_data = canonical


def save_site(project, update, user_id, previous=None):
    if project.anonimizado_lgpd:
        raise HTTPException(422, "Projeto anonimizado.")
    current = read_site(project)
    if update.version != current["version"]:
        raise HTTPException(409, "Localização alterada em outra sessão. Reabra o projeto.")
    address = project.installation_address.strip()
    if len(address) < 5:
        raise HTTPException(422, "Complete o endereço da instalação.")
    # Save parcial (ex.: confirmar ponto manda só version+points): campo ausente
    # preserva o valor atual; campo presente e vazio limpa explicitamente.
    # Sem respeitar model_fields_set, o default "" apagava a UC canônica.
    fields_set = update.model_fields_set
    effective_uc = update.uc if "uc" in fields_set else current["uc"]
    effective_mailing = update.mailing if "mailing" in fields_set else current["mailing"]
    points = dict(current["points"]) if effective_uc == current["uc"] and previous in (None, address) else {}
    for role, choice in update.points.items():
        if choice is None:
            points.pop(role, None)
            continue
        info = inspect_point(address, choice, *search(address))
        if info["city_reference"]:
            raise HTTPException(422, "Ajuste o ponto. O centro municipal não pode ser confirmado.")
        if role == "centroide" and choice.source in ("fatura", "busca"):
            raise HTTPException(422, "Marque o centroide da área de geração com base no levantamento.")
        if info["warnings"] and len(choice.justification.strip()) < 5:
            raise HTTPException(422, "Justifique a divergência. " + " ".join(info["warnings"]))
        points[role] = dict(
            **info,
            justification=choice.justification.strip(),
            confirmed_by=str(user_id),
            confirmed_at=datetime.now(timezone.utc).isoformat(),
        )
    site = dict(version=str(uuid4()), address=address, mailing=effective_mailing, uc=effective_uc, points=points)
    from app.services.canonical_source import apply_canonical_update
    cfg = dict(project.homologation_config or {})
    cfg[KEY] = site
    if "entrada" not in points:
        for form_key in ("official_forms", "official_forms_draft"):
            if isinstance(cfg.get(form_key), dict):
                form = dict(cfg[form_key])
                form["entry_latitude"] = None
                form["entry_longitude"] = None
                cfg[form_key] = form
    project.homologation_config = cfg
    # effective_uc migra o legado location.uc para a fonte canônica; mailing
    # ausente preserva, presente como None limpa o endereço de correspondência.
    apply_canonical_update(
        project,
        {
            "uc_number": effective_uc,
            "mailing_address": effective_mailing if effective_mailing is not None else ("" if "mailing" in fields_set else None),
        },
    )
    if hasattr(project, "canonical_data"):
        canonical = dict(project.canonical_data or {})
        cleared = set(canonical.get("cleared_fields") or [])
        if "entrada" in points:
            cleared.discard("entry_coordinate")
        else:
            cleared.add("entry_coordinate")
        if cleared:
            canonical["cleared_fields"] = sorted(cleared)
        else:
            canonical.pop("cleared_fields", None)
        project.canonical_data = canonical


def location_svg(point):
    """Croqui municipal orientado para o norte real, projetado a partir do padrão."""
    from html import escape

    if not point or not point["city_code"]:
        return ""
    lat, lon = point["lat"], point["lon"]

    def project(x, y):
        bearing, _, meters = GEOD.inv(lon, lat, x, y)
        return meters * math.sin(math.radians(bearing)), -meters * math.cos(math.radians(bearing))

    rings = [[project(x, y) for x, y in ring] for poly in boundaries(point["city_code"]) for ring in poly]
    xs, ys = zip(*(p for ring in rings for p in ring))
    scale = min(250 / max(1, max(xs) - min(xs)), 145 / max(1, max(ys) - min(ys)))
    left = 168 - (max(xs) + min(xs)) * scale / 2
    top = 87 - (max(ys) + min(ys)) * scale / 2
    paths = "".join(
        "M" + " ".join(f"{left + x * scale:.2f},{top + y * scale:.2f}" for x, y in ring) + "Z"
        for ring in rings
    )
    bar = 10 ** math.floor(math.log10(105 / scale))
    if bar * scale < 20:
        bar *= 5
    elif bar * scale < 50:
        bar *= 2
    u = point["utm"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 206" width="640" height="206">
    <rect width="640" height="206" fill="#f8fafc"/>
    <path fill="#deebf4" stroke="#53708d" fill-rule="evenodd" d="{paths}"/>
    <circle cx="{left:.2f}" cy="{top:.2f}" r="5" stroke="#0f172a" fill="#f59e0b"/>
    <path d="M20 24 L15 45 L20 40 L25 45 Z M16 177 h{bar * scale:.1f}" stroke="#0f172a" stroke-width="2"/>
    <g font-family="DejaVu Sans" fill="#0f172a" font-size="11">
    <text x="16" y="17">N</text><text x="16" y="193">{bar / 1000:g} km</text>
    <text x="320" y="32" font-weight="bold">PADRÃO DE ENTRADA · SIRGAS 2000</text>
    <text x="320" y="56">{escape(point["city"])}</text>
    <text x="320" y="76">{lat:.8f}, {lon:.8f}</text>
    <text x="320" y="95">{point["dms"]}</text>
    <text x="320" y="114">UTM {u["fuso"]}{u["hemisferio"][0]} · EPSG {u["epsg"]}</text>
    <text x="320" y="133">E {u["easting"]:.6f} m · N {u["northing"]:.6f} m</text>
    <text x="320" y="168">Limite municipal simplificado · IBGE / geodata-br</text>
    <text x="320" y="186">Estudo de localização · planta detalhada pendente</text>
    </g></svg>"""


def location_dxf(project):
    """Estudo municipal georreferenciado em metros. Nunca desenhar vias ou limites de lote presumidos."""
    import io
    import ezdxf

    entry = confirmed(project)
    if not entry or not entry["city_code"]:
        return None
    u = entry["utm"]
    convert = _transform(4674, u["epsg"])
    doc = ezdxf.new("R2010", units=ezdxf.units.M)
    drawing = doc.modelspace()
    doc.layers.add("LIMITE_IBGE", color=8)
    doc.layers.add("PONTOS_UC", color=3)
    for polygon in boundaries(entry["city_code"]):
        for ring in polygon:
            drawing.add_lwpolyline(
                [convert.transform(lon, lat) for lon, lat in ring],
                close=True,
                dxfattribs={"layer": "LIMITE_IBGE"},
            )
    for role, label in (("entrada", "PADRAO DE ENTRADA"), ("centroide", "CENTROIDE DA GERACAO")):
        point = confirmed(project, role)
        if point and point["city_code"]:
            x, y = convert.transform(point["lon"], point["lat"])
            drawing.add_point((x, y), dxfattribs={"layer": "PONTOS_UC"})
            drawing.add_circle((x, y), 0.35, dxfattribs={"layer": "PONTOS_UC"})
            drawing.add_text(f"{label} | E {x:.6f} N {y:.6f}", height=0.35).set_placement(
                (x + 1, y + (0.4 if role == "entrada" else -0.4))
            )
    x, y = u["easting"], u["northing"]
    drawing.add_text(
        f"ESTUDO | SIRGAS 2000 / EPSG:{u['epsg']} | metros | IBGE / geodata-br", height=0.35
    ).set_placement((x - 1, y - 3))
    drawing.add_text("Limite municipal simplificado. Planta de situacao pendente.", height=0.3).set_placement(
        (x - 1, y - 4)
    )
    drawing.add_line((x - 3, y), (x - 3, y + 4))
    drawing.add_text("N (UTM)", height=0.35).set_placement((x - 3, y + 4.2))
    doc.set_modelspace_vport(25, center=(x, y))
    if doc.audit().errors:
        raise ValueError("Falha na auditoria do croqui municipal.")
    stream = io.StringIO()
    doc.write(stream)
    return stream.getvalue().encode("utf-8")
