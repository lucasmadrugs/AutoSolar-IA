"""Pacote Energisa recebido no projeto. Não aceita templates externos."""

import gzip
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from fastapi import HTTPException

BASE = Path(__file__).resolve().parents[4] / "assets/modelos_oficiais/energisa/ndu013-v9_ndu015-v8"
MANIFEST = json.loads((BASE / "manifesto.json").read_text(encoding="utf8"))
SHEET = MANIFEST["xlsm"]["nome"]
PRINT = Path(SHEET).with_suffix(".pdf").name
COMPENSATION = MANIFEST["pdf"]["nome"]


def template(kind):
    entry = MANIFEST[kind]
    data = (BASE / entry["nome"]).read_bytes()
    if sha256(data).hexdigest() != entry["sha256"]:
        raise HTTPException(503, "Modelo Energisa divergente do manifesto.")
    return data


@lru_cache(maxsize=1)
def lists():
    source = (BASE / "listas.json.gz").read_bytes()
    if sha256(source).hexdigest() != MANIFEST["listas_sha256"]:
        raise HTTPException(503, "Catálogo Energisa divergente do manifesto.")
    return json.loads(gzip.decompress(source))
