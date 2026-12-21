"""Patch de células do pacote verificado pelo hash local, sem serializar a planilha."""

import io
import math
import re
from xml.sax.saxutils import escape
from zipfile import ZipFile

from fastapi import HTTPException

from . import template
from .printing import PRINTED

ALLOWED = {
    6: {
        "C7",
        "I7",
        "C8",
        "C9",
        "C10",
        "E10",
        "I10",
        "K10",
        "C11",
        "I11",
        "C12",
        "I12",
        "C13",
        "D15",
        "J15",
        "D16",
        "D17",
        "D20",
        "H20",
        "D26",
        "C27",
        "G27",
    },
    7: {f"{c}{n}" for n in range(16, 36) for c in "BCFH"},
    8: {f"K{n}" for n in (*range(6, 16), *range(17, 28), *range(29, 33))},
    10: {
        "B15",
        "D15",
        "G15",
        "G17",
        "B17",
        "E17",
        "I16",
        "J16",
        "K16",
        "L16",
        "F19",
        "H19",
        "J19",
        "B22",
        "C22",
        "E22",
        "F22",
        "G22",
        "H22",
        "I22",
        "J22",
        "K22",
        "C31",
        "D31",
        "G31",
        "J31",
        "K31",
        "C46",
        "D46",
        "G46",
        "J46",
        "L46",
        "J58",
        "J61",
    },
    11: {f"{c}{n}" for n in range(15, 25) for c in "BCFHK"},
}
CELL = re.compile(rb'<c r="([A-Z]+[0-9]+)"([^>]*?)(?:/>|>(.*?)</c>)', re.DOTALL)


def _patch(xml, number, values):
    pending = dict(values)
    if pending.keys() - ALLOWED[number]:
        raise ValueError("Entrada fora do mapa Energisa")

    def replace(m):
        address = m[1].decode()
        if address not in pending:
            return m[0]
        if re.search(rb"<f\b", m[3] or b""):
            raise ValueError("Fórmula protegida")
        value = pending.pop(address)
        start = b'<c r="' + m[1] + b'"' + re.sub(rb' t="[^"]+"', b"", m[2])
        if isinstance(value, (int, float)) and math.isfinite(value):
            return start + b"><v>" + str(value).encode() + b"</v></c>"
        if (
            not isinstance(value, str)
            or not value.strip()
            or re.search(r"[\x00-\x1f]|_x[0-9a-fA-F]{4}_", value)
        ):
            raise HTTPException(422, f"Energisa · reveja o conteúdo da aba {number}, célula {address}.")
        return (
            start + b' t="inlineStr"><is><t xml:space="preserve">' + escape(value).encode() + b"</t></is></c>"
        )

    result = CELL.sub(replace, xml)
    if pending:
        raise ValueError("Célula ausente do modelo")
    return result


def pages_for(cells):
    return tuple(sorted((*PRINTED, 11))) if cells.get(11) else PRINTED


def fill(cells):
    if cells.keys() - ALLOWED.keys():
        raise ValueError("Aba não mapeada")
    pages = pages_for(cells)
    buf = io.BytesIO()
    with ZipFile(io.BytesIO(template("xlsm"))) as source, ZipFile(buf, "w") as out:
        for part in source.infolist():
            name = part.filename
            data = source.read(part)
            sheet = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", name)
            if sheet and (n := int(sheet[1])) in cells:
                data = _patch(data, n, cells[n])
            elif name in ("xl/connections.xml", "xl/queryTables/queryTable1.xml"):
                flag = b'disableRefresh="1"' if "queryTables" in name else b'background="0"'
                data = data.replace(b'refreshOnLoad="1"', b'refreshOnLoad="0" ' + flag)
                data = data.replace(b'keepAlive="1"', b'keepAlive="0"')
            elif name == "xl/workbook.xml":
                data = data.replace(b"<workbookPr ", b'<workbookPr updateLinks="never" ')
                data = data.replace(
                    b"<calcPr ", b'<calcPr fullCalcOnLoad="1" forceFullCalc="1" calcMode="auto" '
                )
                # A navegação original depende de VBA. Mostrar as folhas úteis sem habilitá-lo.
                data = data.replace(b'showSheetTabs="0"', b'showSheetTabs="1" activeTab="5"')
                for page in pages:
                    data = re.sub(
                        rb'<sheet [^>]*r:id="rId%d"/>' % page,
                        lambda m: m[0].replace(b' state="hidden"', b""),
                        data,
                    )
            out.writestr(part, data)
    return buf.getvalue()
