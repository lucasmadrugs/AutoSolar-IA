"""Consulta local dos agregados de endereços. Nenhum endereço de UC sai do servidor."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2] / "assets" / "geo"
POSTCODES = ROOT / "ceps.zip"


@lru_cache(maxsize=2)
def _archive(path):
    return ZipFile(path)


@lru_cache(maxsize=64)
def boundaries(key):
    data = _archive(ROOT / "municipios.zip")
    return json.loads(data.read(key)) if key in data.NameToInfo else []


@lru_cache(maxsize=1)
def _prefixes():
    return json.loads(_archive(POSTCODES).read("index"))


def normalize(value):
    letters = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().upper()
    return re.sub("[^A-Z0-9]+", " ", letters).strip()


def street(value):
    name = normalize(re.split(r"[,;]|\s+-\s+|\s+\d+\s*(?:$|[-,])", value)[0])
    return re.sub(r"^(?:RUA|R|AVENIDA|AV|ESTRADA|EST|RODOVIA|ROD|TRAVESSA|TV|ALAMEDA|AL) ", "", name)


@lru_cache(maxsize=1)
def _cities():
    result = {}
    for code, (name, uf, *_rest) in boundaries("index").items():
        result.setdefault(normalize(name), []).append((code, uf))
    return result


def address_city(address):
    # Procura o município ao final do endereço, sem confundir nomes contidos na rua.
    tail = normalize(re.sub(r"\b(?:CEP\s*[:.]?\s*)?\d{5}-?\d{3}\b", "", address, flags=re.I))
    words = tail.removesuffix(" BRASIL").split()
    states = {r[1] for r in boundaries("index").values()}
    state = words.pop() if words and words[-1] in states else None
    for start in range(max(0, len(words) - 8), len(words)):
        found = _cities().get(" ".join(words[start:]))
        if found:
            return [k for k, uf in found if not state or uf == state], state
    return [], state


@lru_cache(maxsize=8)
def _records(prefix):
    data = _archive(POSTCODES)
    if prefix in data.NameToInfo:
        return json.loads(data.read(prefix))
    return {}


def _candidate(city, lat, lon, code="", road=""):
    name, uf = boundaries("index")[city][:2]
    place = f"{name} · {uf}"
    return dict(
        title=f"{road + ' · ' if road else ''}{code[:5]}-{code[5:]} · {place}" if code else place,
        city=city,
        lat=lat,
        lon=lon,
        source="cep" if code else "municipio",
    )


def search(address):
    cities, uf = address_city(address)
    match = re.search(r"\b(\d{5})-?(\d{3})\b", address)
    result, warnings = [], []
    if match:
        code = "".join(match.groups())
        record = _records(code[:3]).get(code)
        if record and record[0] in boundaries("index"):
            city, lat, lon, road = record
            result.append(_candidate(city, lat, lon, code, road))
            if (cities and city not in cities) or (uf and uf != boundaries("index")[city][1]):
                warnings.append("O CEP e a cidade ou UF informada divergem. Confira a unidade consumidora.")
            if (
                road
                and re.search(r"\b(?:rua|avenida|av|rodovia|travessa|alameda)\b", address, re.I)
                and street(road) != street(address)
            ):
                warnings.append("O logradouro de referência deste CEP difere do texto informado.")
            return result, warnings
        warnings.append("CEP ausente da base local. Verifique o número ou busque por rua e cidade.")
    if (
        len(cities) == 1
        and street(address) != normalize(boundaries("index")[cities[0]][0])
        and len(street(address)) >= 3
        and re.search(r"[,;]|\s+-\s+", address)
    ):
        city = cities[0]
        name = street(address)
        for prefix in _prefixes().get(city, []):
            for code, (key, lat, lon, road) in _records(prefix).items():
                if key == city and road and street(road) == name:
                    result.append(_candidate(city, lat, lon, code, road))
                    if len(result) >= 12:
                        return result, ["Exibindo os primeiros 12 resultados. Refine por CEP."]
        if result:
            return result, warnings
    for key in cities[:12]:
        result.append(_candidate(key, *boundaries("index")[key][2:4]))
    return result, warnings


def _inside(ring, x, y):
    odd = False
    a, b = ring[-1]
    for c, d in ring:
        if (b > y) != (d > y) and x < (a - c) * (y - d) / (b - d) + c:
            odd = not odd
        a, b = c, d
    return odd


def municipality(lat, lon):
    for key, (_, _, _, _, box) in boundaries("index").items():
        if box and box[0] <= lon <= box[2] and box[1] <= lat <= box[3]:
            for outer, *holes in boundaries(key):
                if _inside(outer, lon, lat) and not any(_inside(r, lon, lat) for r in holes):
                    return key
    return None


def context(key, lat, lon):
    """Pontos próximos da base aberta para orientação se os mosaicos online falharem."""
    if key not in boundaries("index"):
        return {"rings": [], "labels": []}
    nearby = []
    for prefix in _prefixes().get(key, []):
        for city, y, x, road in _records(prefix).values():
            if city == key and road and abs(y - lat) < 0.02 and abs(x - lon) < 0.02:
                nearby.append(((x - lon) ** 2 + (y - lat) ** 2, [y, x, road]))
    return {"rings": boundaries(key), "labels": [p for _, p in sorted(nearby)[:160]]}
