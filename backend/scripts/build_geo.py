"""Reproduz os índices geográficos offline. Fontes, versões e licenças em docs/mapa.md."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

OUT = Path(__file__).resolve().parents[1] / "assets" / "geo"


def write(z, name, data):
    z.writestr(
        ZipInfo(name),
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        compress_type=ZIP_DEFLATED,
        compresslevel=9,
    )


def municipalities(mesh, cities):
    def rows(name):
        with (cities / "csv" / f"{name}.csv").open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    states = {r["codigo_uf"]: r["uf"] for r in rows("estados")}
    index = {
        r["codigo_ibge"]: [
            r["nome"],
            states[r["codigo_uf"]],
            float(r["latitude"]),
            float(r["longitude"]),
            None,
        ]
        for r in rows("municipios")
    }
    with ZipFile(OUT / "municipios.zip", "w") as z:
        z.writestr(ZipInfo("LICENSE.txt"), (cities / "LICENSE").read_bytes())
        for feature in json.loads((mesh / "geojson" / "geojs-100-mun.json").read_text())["features"]:
            key = feature["properties"]["id"]
            geom = feature["geometry"]
            parts = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            if key not in index:
                continue
            data = [[[[round(x, 5), round(y, 5)] for x, y in ring] for ring in poly] for poly in parts]
            xs, ys = zip(*(p for poly in data for p in poly[0]))
            index[key][-1] = [min(xs), min(ys), max(xs), max(ys)]
            write(z, key, data)
        write(z, "index", index)
        print("Municípios", len(index))


def postcodes(source):
    # Índice redistribuível ODbL. Nunca adiciona dados privados ou consultas de clientes.
    lookup = defaultdict(set)
    count = 0
    with ZipFile(OUT / "ceps.zip", "w") as z:
        z.writestr(ZipInfo("NOTICE"), (source / "NOTICE").read_bytes())
        for path in sorted((source / "data" / "ceps").glob("*.json")):
            groups = defaultdict(dict)
            for code, r in json.loads(path.read_text()).items():
                if r["precisao"] != "cnefe_cep" or not r["codigo_ibge"]:
                    continue
                city = str(r["codigo_ibge"])
                lookup[city].add(code[:3])
                groups[code[:3]][code] = [city, r["lat"], r["lng"], r["logradouro"] or ""]
                count += 1
            for prefix, records in groups.items():
                write(z, prefix, records)
        write(z, "index", {k: sorted(v) for k, v in lookup.items()})
    print("CEPs", count)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mesh, cities, source = map(Path, sys.argv[1:])
    destination = OUT
    with TemporaryDirectory(dir=destination) as temp:
        OUT = Path(temp)
        municipalities(mesh, cities)
        postcodes(source)
        for path in OUT.glob("*.zip"):
            path.replace(destination / path.name)
