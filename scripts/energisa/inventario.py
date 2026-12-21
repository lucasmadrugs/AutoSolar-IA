"""Inspeção estática dos anexos recebidos. Não carrega Excel, macros ou conexões."""

import gzip
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl.utils import get_column_letter, range_boundaries
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "backend/assets/modelos_oficiais/energisa/ndu013-v9_ndu015-v8"
DOC = ROOT / "docs/energisa"
XLSM = next(BASE.glob("*.xlsm"))
PDF = next(BASE.glob("*.pdf"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def references(sheets):
    """Dependências diretas A1 sobre entradas, inclusive em fórmulas compartilhadas."""
    from openpyxl.formula.tokenizer import Tokenizer
    from openpyxl.formula.translate import Translator

    coordinates = {
        name: [(address, *range_boundaries(address)[:2]) for address in sheet["desbloqueadas_sem_formula"]]
        for name, sheet in sheets.items()
    }
    result = {}
    for name, sheet in sheets.items():
        formulas = sheet["formulas"]
        masters = {
            item["si"]: (address, item["expr"])
            for address, item in formulas.items()
            if item.get("si") and item["expr"]
        }
        for address, item in formulas.items():
            expr = item["expr"]
            if not expr and "si" in item:
                first, source = masters[item["si"]]
                expr = Translator("=" + source, origin=first).translate_formula(address)[1:]
            if not expr:
                continue
            for token in Tokenizer("=" + expr).items:
                if token.subtype != "RANGE":
                    continue
                tab, _, ref = token.value.rpartition("!")
                target = tab.strip("'") or name
                if not coordinates.get(target):
                    continue
                try:
                    x1, y1, x2, y2 = range_boundaries(ref)
                except ValueError:  # nomes definidos estão no inventário em separado
                    continue
                for cell, x, y in coordinates[target]:
                    if (x1 or 1) <= x <= (x2 or 16384) and (y1 or 1) <= y <= (y2 or 1048576):
                        result.setdefault(f"{target}!{cell}", set()).add(f"{name}!{address}")
    return {k: sorted(v) for k, v in sorted(result.items())}


def inspect():
    with ZipFile(XLSM) as z:

        def xml(path):
            return ET.fromstring(z.read(f"xl/{path}.xml"))

        book = xml("workbook")
        names = [{**item.attrib, "valor": item.text} for item in book.find("{*}definedNames")]
        strings = ["".join(t.text or "" for t in el.findall(".//{*}t")) for el in xml("sharedStrings")]
        unlocked = {
            i
            for i, style in enumerate(xml("styles").find("{*}cellXfs"))
            if style.find('{*}protection[@locked="0"]') is not None
        }
        sheets, cells = {}, {}
        for i, sh in enumerate(book.find("{*}sheets"), 1):
            assert (
                sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id") == f"rId{i}"
            )
            tree = xml("worksheets/sheet" + str(i))
            name = sh.get("name")
            values = cells[name] = {}
            formulas = {}
            inputs = []
            for c in tree.findall(".//{*}c"):
                addr = c.get("r")
                val = c.findtext("{*}v")
                if val is not None:
                    values[addr] = strings[int(val)] if c.get("t") == "s" else val
                formula = c.find("{*}f")
                if formula is not None:
                    formulas[addr] = {**formula.attrib, "expr": formula.text}
                elif int(c.get("s", "0")) in unlocked:
                    inputs.append(addr)
            validations = []
            for dv in tree.findall(".//{*}dataValidation"):
                expressions = [
                    v.text
                    for v in dv.iter()
                    if v.tag.split("}")[-1] in ("formula1", "formula2", "f") and v.text
                ]
                validations.append(
                    {
                        **dv.attrib,
                        "sqref": dv.get("sqref") or dv.findtext("{*}sqref"),
                        "expressoes": expressions,
                    }
                )
            area = next(
                (
                    v["valor"]
                    for v in names
                    if v["name"] == "_xlnm.Print_Area" and v.get("localSheetId") == str(i - 1)
                ),
                None,
            )
            sheets[name] = {
                "parte": i,
                "estado": sh.get("state", "visible"),
                "impressao": area,
                "protegida": tree.find("{*}sheetProtection") is not None,
                "dimensao": tree.find("{*}dimension").get("ref"),
                "mesclas": [m.get("ref") for m in tree.findall(".//{*}mergeCell")],
                "desbloqueadas_sem_formula": inputs,
                "formulas": formulas,
                "validacoes": validations,
            }
        parts = {k: digest(z.read(k)) for k in z.namelist()}
    inventory = {"dependencias_diretas": references(sheets), "abas": sheets, "nomes": names, "partes": parts}
    (DOC / "inventario.json.gz").write_bytes(
        gzip.compress(json.dumps(inventory, ensure_ascii=False).encode(), mtime=0)
    )

    config = cells["CONFIG"]
    catalog = cells["INVERSOR-MODULO"]

    def resolve(ref):
        if not ref or not ref.startswith("CONFIG!$"):
            return []
        x, y, x2, y2 = range_boundaries(ref.split("!")[1])
        return [
            config[f"{get_column_letter(c)}{r}"]
            for c in range(x, x2 + 1)
            for r in range(y, y2 + 1)
            if f"{get_column_letter(c)}{r}" in config
        ]

    lists = {n["name"]: resolve(n["valor"]) for n in names if n["name"] and len(n["name"]) in (2, 3)}
    for tab in sheets.values():
        for dv in tab["validacoes"]:
            if dv.get("type") == "list":
                ref = dv["expressoes"][0]
                if ref.startswith('"'):
                    lists[ref] = ref[1:-1].split(",")
                if ref.startswith("CONFIG!"):
                    lists[ref] = resolve(ref)
    for source, brand_col, key, model_col, group in [
        ("A", "B", "C", "D", "modulos"),
        ("E", "F", "G", "H", "inversores"),
    ]:
        data = lists[group] = {}
        by_key = {}
        for r in range(22, 11406):
            if catalog.get(key + str(r)) and catalog.get(model_col + str(r)):
                by_key.setdefault(catalog[key + str(r)], catalog[model_col + str(r)])
        for r in range(22, 11406):
            value, brand = catalog.get(source + str(r), ""), catalog.get(brand_col + str(r))
            if not brand or "_" not in value:
                continue
            code = value.split("_")[0]
            models = [by_key[v] for n in range(1, 202) if (v := f"{code} {brand}{n}") in by_key]
            if models:
                data.setdefault(code, {})[brand] = models
    lists["uf_codigo"] = {config[f"J{i}"]: config[f"K{i}"] for i in range(5, 17)}
    for sheet in ("SOLICITACAO", "FORMULARIO", "MD-SOLAR"):
        lists[sheet] = {
            dv["sqref"].split(":")[0]: lists[dv["expressoes"][0]]
            for dv in sheets[sheet]["validacoes"]
            if dv.get("type") == "list" and dv["expressoes"][0] in lists
        }
    lists["declaracoes"] = {
        str(i): cells["FORMULARIO"][f"B{i}"] for i in [*range(6, 16), *range(17, 28), *range(29, 33)]
    }
    payload = gzip.compress(json.dumps(lists, ensure_ascii=False).encode(), mtime=0)
    (BASE / "listas.json.gz").write_bytes(payload)
    reader = PdfReader(PDF)
    assert not reader.get_fields() and len(reader.pages) == 2
    manifest = {
        "origem": "Arquivos anexados pelo integrador. Listagem informada no roteiro, sem revalidação online.",
        "xlsm": {
            "nome": XLSM.name,
            "sha256": digest(XLSM.read_bytes()),
            "normas": ["NDU 013 v9.0", "NDU 015 v8.0"],
            "data_listagem_informada": "2026-04-25",
            "referencia_interna": "MEMORIAL_GD_v4-22022022",
            "versao_informada": "4 de 22/02/2022",
            "modificado": "2023-10-24T17:12:19Z",
            "vba": parts["xl/vbaProject.bin"],
            "saida_ds2": cells["SAIDA"]["DS2"],
        },
        "pdf": {
            "nome": PDF.name,
            "sha256": digest(PDF.read_bytes()),
            "paginas": 2,
            "acroform": False,
            "linhas_uteis": 6,
            "rodape": "Página 1 de 2 nas duas folhas",
            "revisao": None,
        },
        "listas_sha256": digest(payload),
    }
    (BASE / "manifesto.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    lines = [
        "# Inventário estático da Energisa",
        "",
        "O [inventário completo](inventario.json.gz) contém a expressão de cada fórmula, dependências diretas A1 de entradas, referências de fórmulas compartilhadas, nomes definidos, validações, mesclas, endereços desbloqueados e hashes das partes. Desbloqueio não implica autorização para preencher. O índice de listas em `listas.json.gz` conserva acentos e espaços do original.",
        "",
        "| Aba | Estado | Protegida | Impressão | Desbloqueadas sem fórmula | Fórmulas | Validações |",
        "|---|---|---|---|---:|---:|---:|",
    ]
    for name, t in sheets.items():
        lines.append(
            f"| {name} | {t['estado']} | {t['protegida']} | {t['impressao'] or '—'} | {len(t['desbloqueadas_sem_formula'])} | {len(t['formulas'])} | {len(t['validacoes'])} |"
        )
    (DOC / "inventario.md").write_text("\n".join(lines) + "\n")
    print(len(names), len(parts), sum(len(t["formulas"]) for t in sheets.values()), lists["modulos"].keys())


if __name__ == "__main__":
    inspect()
