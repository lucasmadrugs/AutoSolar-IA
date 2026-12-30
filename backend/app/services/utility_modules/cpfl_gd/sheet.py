"""Edite apenas células conhecidas dos modelos verificados, mantendo inclusive as extensões x14."""
from io import BytesIO
from xml.dom.minidom import parseString
from zipfile import ZipFile

from fastapi import HTTPException

from .native import xml_value


def write_sheet(template, values, *, total=None):
    sheet = "xl/worksheets/sheet1.xml"
    out = BytesIO()
    with ZipFile(template) as src, ZipFile(out, "w") as dst:
        with parseString(src.read(sheet)) as doc:
            cells = {c.getAttribute("r"): c for c in doc.getElementsByTagName("c")}
            for address, value in values.items():
                cell = cells.get(address)
                if cell is None or cell.getElementsByTagName("f"):
                    raise HTTPException(422, f"CPFL_MODELO_INVALIDO · Caixa {address} incompatível.")
                while cell.firstChild:
                    cell.removeChild(cell.firstChild)
                if cell.hasAttribute("t"):
                    cell.removeAttribute("t")
                if value is None or value == "":
                    continue
                if isinstance(value, (int, float)):
                    node = cell.appendChild(doc.createElement("v"))
                else:
                    # Texto literal mesmo com '=' inicial. Nunca gerar uma fórmula com dados do usuário.
                    cell.setAttribute("t", "inlineStr")
                    node = cell.appendChild(doc.createElement("is")).appendChild(doc.createElement("t"))
                    node.setAttribute("xml:space", "preserve")
                node.appendChild(doc.createTextNode(xml_value(value)))
            if total is not None:
                cells["D51"].getElementsByTagName("v")[0].firstChild.data = str(total)
            for item in src.infolist():
                dst.writestr(item, doc.toxml(encoding="UTF-8") if item.filename == sheet else src.read(item))
    return out.getvalue()
