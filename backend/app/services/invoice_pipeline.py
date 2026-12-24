"""Leitura local com orçamento único por documento e exclusão entre workers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field

import anyio
from fastapi import HTTPException
from app.core.resource_guards import guarded_operation

WORKER = Path(__file__).with_name("invoice_worker.py")
PAGE_SECONDS = 15
TOTAL_SECONDS = 15


@dataclass
class Reading:
    native: list[str] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    attempted: bool = False
    scores: list[tuple[str, float]] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)
    peak: int = 0
    pages: int = 0
    engines: list[str] = field(default_factory=list)


def execute(data, mode, page, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return {"error": "ocr_timeout"}
    try:
        with subprocess.Popen(
            [sys.executable, "-I", str(WORKER), mode, str(page)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env={"PATH": os.defpath},
        ) as process:
            try:
                out, _ = process.communicate(data, timeout=remaining)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
                return {"error": "ocr_timeout"}
            if process.returncode:
                return {"error": "ocr_unavailable"}
            return json.loads(out)
    except (OSError, ValueError):
        return {"error": "ocr_unavailable"}


def layout(boxes):
    """Agrupa por linha de base e aproxima cabeçalhos dos valores na mesma coluna."""
    rows = []
    for box in sorted(boxes, key=lambda b: b[3]):
        if not rows or abs(rows[-1][0][3] - box[3]) > max(2, (box[3] - box[1]) * 0.58):
            rows.append([])
        rows[-1].append(box)
    lines = []
    pending = []
    uc_header = None
    for row in rows:
        cells = []
        for x, y, r, b, s, _ in sorted(row):
            if cells and x - cells[-1][1] < max(3, (b - y) * 1.6):
                cells[-1][1] = r
                cells[-1][2] += " " + s
            else:
                cells.append([x, r, s])
        # Na Elektro o cabeçalho da UC quebra ao lado do nome e do CPF.
        # Vincule só uma célula numérica na coluna e nas próximas duas linhas.
        if uc_header:
            left, right, remaining = uc_header
            uc_header = None
            for cell in cells:
                if cell[0] > right or cell[1] < left:
                    continue
                if remaining == 2 and re.fullmatch(r"CONSUMIDORA:?", cell[2], re.I):
                    uc_header = (left, right, 1)
                    cells.remove(cell)
                elif remaining == 1 and re.fullmatch(r"[0-9./-]{5,20}", cell[2]):
                    cell[2] = "UC: " + cell[2]
                break
        for cell in cells:
            if re.fullmatch(r"(?:N[UÚ]MERO DA )?UNIDADE(?: CONSUMIDORA)?:?", cell[2], re.I):
                uc_header = (*cell[:2], 1 if "CONSUMIDORA" in cell[2].upper() else 2)
                cells.remove(cell)
                break
        if not cells:
            continue
        if pending:
            for x, r, label in pending:
                for cell in cells:
                    if x <= cell[1] and cell[0] <= r:
                        cell[2] = label.rstrip(":") + " : " + cell[2]
                        break
                else:
                    lines.append(label)
            pending = []
        if len(cells) > 1 and all(
            re.search(
                r"CLASSIFICA|FORNECIMENTO|VENCIMENTO|TOTAL A PAGAR|M[EÊ]S|CLIENTE:|CONSUMIDORA$", s, re.I
            )
            for _, _, s in cells
        ):
            pending = cells
        else:
            lines.append("  ".join(c[2] for c in cells))
    return "\n".join(lines + [s for _, _, s in pending])


def useful(text):
    anchors = sum(
        bool(re.search(pattern, text, re.I))
        for pattern in (
            r"ELEKTRO|ENERGISA|CPFL|CEMIG|ENEL",
            r"\bUC\b|UNIDADE CONSUMIDORA",
            r"CLIENTE|TITULAR",
            r"CLASSE|CLASSIFICA",
            r"CONSUMO|KWH",
            r"TARIFA",
            r"CPF",
        )
    )
    return (
        len(text) >= 48
        and anchors >= 2
        and "\ufffd" not in text
        and bool(
            re.search(
                r"(?:\bUC\b|UNIDADE\s+CONSUMIDORA|INSTALA[CÇ][AÃ]O)\s*:?\s*\d[\d./-]{4,}|\d+\s*kWh|(?:CLIENTE|TITULAR|CLASSE)\s*:\s*\w{3}",
                text,
                re.I,
            )
        )
    )


async def read(data, ext, tenant, reserve):
    result = Reading()
    signatures = {
        "pdf": b"%PDF-",
        "png": b"\x89PNG\r\n\x1a\n",
        "jpg": b"\xff\xd8\xff",
        "jpeg": b"\xff\xd8\xff",
    }
    if ext not in signatures or not data.startswith(signatures[ext]) or len(data) > 15 * 1024**2:
        result.codes.append("invalid_file")
        return result
    end = time.monotonic() + TOTAL_SECONDS
    scans = 0
    primary = []
    second = []
    with guarded_operation("ocr", tenant=tenant, timeout=0), WORKER.open("rb") as lock:
        try:
            if sys.platform != "win32":
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise HTTPException(503, "ocr_busy: leitura em andamento, tente novamente.") from None

        async def stage(mode):
            response = await anyio.to_thread.run_sync(execute, data, mode, page, deadline)
            result.peak = max(result.peak, response.get("peak", 0))
            if error := response.get("error"):
                result.codes.append(error)
                return ""
            result.pages = response["count"]
            boxes = response["boxes"]
            if boxes:
                result.engines.append(mode)
                result.scores.extend((b[4], b[-1]) for b in boxes if mode in ("pp", "tess"))
            return layout(boxes)[:50000]

        for page in range(15):
            deadline = min(end, time.monotonic() + PAGE_SECONDS)
            native = await stage("native") if ext == "pdf" else ""
            if ext == "pdf" and not result.pages:
                break
            if any(
                e in result.codes for e in ("image_too_large", "pdf_pages", "invalid_file", "ocr_timeout")
            ):
                break
            if useful(native):
                result.native.append(native)
                primary.append(native)
                second.append(native)
            else:
                if ext == "pdf":
                    result.codes.append("pdf_weak_text" if native else "pdf_no_text")
                if scans >= 3:
                    result.codes.append("ocr_pages")
                    primary.append(native)
                    second.append("")
                    if page + 1 >= result.pages:
                        break
                    continue
                scans += 1
                if not result.attempted:
                    if reserve:
                        reserve()
                    result.attempted = True
                first = await stage("pp")
                alt = "" if "image_too_large" in result.codes else await stage("tess")
                if not first and not alt and "ocr_timeout" not in result.codes:
                    result.codes.append("ocr_empty")
                primary.append(first or native)
                second.append(alt)
            if page + 1 >= result.pages or "ocr_timeout" in result.codes:
                break
    result.texts = [
        "\n".join(primary).strip()[:120000],
        "\n".join(second).strip()[:120000] if result.attempted else "",
    ]
    return result
