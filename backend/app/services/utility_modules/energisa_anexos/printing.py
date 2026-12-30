"""Para o Calc só sai uma projeção descartável XLSX, sem código ou vínculos."""

import io
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from pypdf import PdfReader

# Índices 1-based do template travado pelo manifesto.
PRINTED = (6, 7, 8, 10, 12)
DISCARD = (
    "customXml/",
    "[trash]",
    "xl/vba",
    "xl/connections",
    "xl/queryTables/",
    "xl/tables/",
    "xl/printerSettings/",
    "xl/calcChain",
    "xl/externalLinks/",
)


def _print_copy(data, pages):
    buf = io.BytesIO()
    with ZipFile(io.BytesIO(data)) as src, ZipFile(buf, "w", ZIP_DEFLATED) as out:
        for name in src.namelist():
            if name.startswith(DISCARD):
                continue
            body = src.read(name)
            if name.endswith(".rels") or name == "[Content_Types].xml":
                root = ET.fromstring(body)
                for el in list(root):
                    if (
                        el.get("TargetMode") == "External"
                        or el.get("Type", "").rsplit("/", 1)[-1]
                        in (
                            "connections",
                            "customXml",
                            "printerSettings",
                            "vbaProject",
                            "calcChain",
                            "table",
                            "queryTable",
                        )
                        or el.get("PartName", "").lstrip("/").startswith(DISCARD)
                        or el.get("Extension") == "bin"
                    ):
                        root.remove(el)
                    elif el.get("PartName") == "/xl/workbook.xml":
                        el.set(
                            "ContentType",
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
                        )
                body = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            elif name == "xl/workbook.xml":
                body = re.sub(
                    rb'<definedName name="_xlnm.Print_Area" localSheetId="(\d+)"[^>]*>[^<]+</definedName>',
                    lambda m: m[0] if int(m[1]) + 1 in pages else b"",
                    body,
                )

                def visibility(m):
                    tag = re.sub(rb' state="[^"]*"', b"", m[0])
                    number = int(re.search(rb'r:id="rId(\d+)"', tag)[1])
                    return tag if number in pages else tag.replace(b"<sheet ", b'<sheet state="hidden" ')

                body = re.sub(rb"<sheet [^>]*/>", visibility, body)
                body = re.sub(
                    rb"<workbookView [^>]*/>", b'<workbookView activeTab="%d"/>' % (min(pages) - 1), body
                )
                body = re.sub(rb"<calcPr [^>]*/>", b'<calcPr fullCalcOnLoad="1" calcMode="auto"/>', body)
            elif name.startswith("xl/worksheets/"):
                # O Calc pode usar o cache original mesmo com fullCalcOnLoad.
                body = re.sub(
                    rb"(<c [^>]*?)(><f(?: [^>]*)?(?:/>|>[^<]*</f>))<v(?:/>|>[^<]*</v>)",
                    lambda m: re.sub(rb' t="[^"]+"', b"", m[1]) + m[2],
                    body,
                )
                for elem in (b"tableParts", b"hyperlinks", b"controls"):
                    body = re.sub(b"<" + elem + b"[^>]*>.*?</" + elem + b">", b"", body, flags=re.DOTALL)
                body = re.sub(rb'(<pageSetup [^>]*?) r:id="[^"]+"', rb"\1", body)
                # A escala do template foi calibrada no Excel; no Calc, a métrica
                # da fonte substituta (Calibri→Carlito/Noto) faz a aba de carga
                # vazar uma página e o render é recusado por contagem. Teto de
                # escala só nesta projeção descartável, com margem para variação
                # de versão do LibreOffice; o XLSM oficial não é alterado.
                sheet_number = re.search(rb"sheet(\d+)\.xml$", name.encode())
                if sheet_number and int(sheet_number[1]) in pages:
                    body = re.sub(
                        rb'(<pageSetup [^>]*?) scale="(\d+)"',
                        lambda m: m[1] + b' scale="%d"' % min(60, int(m[2])),
                        body,
                    )
                body = re.sub(rb' tabSelected="1"', b"", body)
            elif name.startswith("xl/drawings/"):
                body = re.sub(rb' macro="[^"]*"', b"", body)
                body = re.sub(rb"<a:hlinkClick\b[^>]*/>", b"", body)
            out.writestr(name, body)
    return buf.getvalue()


def render(data, pages=PRINTED, cells=None):
    exe = shutil.which("soffice")
    if not exe:
        raise HTTPException(503, "Conversor de impressão da Energisa indisponível.")
    safe = _print_copy(data, pages)
    with TemporaryDirectory(prefix="energisa-") as tmp:
        root = Path(tmp)
        src = root / "impressao.xlsx"
        src.write_bytes(safe)
        cmd = [
            exe,
            "--headless",
            "--nologo",
            "--nodefault",
            "--norestore",
            "-env:UserInstallation=" + (root / "perfil").as_uri(),
            "--convert-to",
            "pdf:calc_pdf_Export",
            "--outdir",
            tmp,
            str(src),
        ]
        from app.core.config import settings
        from app.core.resource_guards import guarded_operation

        try:
            with guarded_operation("libreoffice", nested=True):
                subprocess.run(
                    cmd,
                    check=True,
                    timeout=max(15, int(settings.guard_libreoffice_timeout_seconds)),
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env={
                        "PATH": os.environ["PATH"],
                        "HOME": tmp,
                        "TMPDIR": tmp,
                        "LANG": "C.UTF-8",
                        "SAL_USE_VCLPLUGIN": "svp",
                    },
                )
            result = src.with_suffix(".pdf").read_bytes()
            pdf = PdfReader(io.BytesIO(result))
            if len(pdf.pages) != len(pages) + int(10 in pages):
                raise HTTPException(422, "Energisa · número de páginas diferente das áreas de impressão.")
            if cells:
                texts = [page.extract_text() for page in pdf.pages]

                def compact(value):
                    return "".join(str(value).upper().split())

                for idx, marker in (
                    (0, "ORÇAMENTO"),
                    (1, "CARGA"),
                    (2, "DECLARAÇÕES"),
                    (3, "MEMORIAL"),
                    (4, "PROTEÇÕES"),
                    (-1, "Unifilar"),
                ):
                    if compact(marker) not in compact(texts[idx]):
                        raise HTTPException(422, "Energisa · ordem ou conteúdo das páginas inesperado.")
                if re.search(r"###|#REF!|#VALUE!|#DIV/0!|#N/A|#NAME\?|Err:\d+", "".join(texts)):
                    raise HTTPException(
                        422, "Energisa · erro de fórmula ou largura insuficiente na impressão."
                    )
                for page, sheet, keys in [
                    (0, 6, "C7 C8 C9 E10 C11 I11 D26 G27"),
                    (3, 6, "C7 C8 C9 I11"),
                    (3, 10, "D31 G31 D46 G46"),
                    (-1, 10, "G31 G46"),
                    (1, 7, [k for k in cells[7] if k.startswith("C")]),
                    (-2, 11, [k for k in cells[11] if k[0] in "BCH"]),
                ]:
                    for cell in keys.split() if isinstance(keys, str) else keys:
                        if compact(cells[sheet][cell]) not in compact(texts[page]):
                            raise HTTPException(
                                422,
                                f"Energisa · confira a largura ou valor impresso na aba {sheet}, célula {cell}.",
                            )
                md = cells[10]
                power = round(md["C31"] * md["K31"], 3)
                if not all(
                    re.search(
                        r"(?<![0-9.])" + re.escape(f"{kw:g}") + r"\s*" + unit + r"\b",
                        texts[-1].replace(",", "."),
                    )
                    for kw, unit in ((power, "kWp"), (md["J46"], "kW"))
                ):
                    raise HTTPException(
                        422, "Energisa · potência impressa em DU-SOLAR diverge do dimensionamento."
                    )
            return result
        except (subprocess.SubprocessError, OSError):
            raise HTTPException(503, "Falha na impressão segura do formulário Energisa.") from None
