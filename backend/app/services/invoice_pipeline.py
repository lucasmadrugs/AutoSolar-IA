"""Leitura local com orçamento único por documento e exclusão entre workers."""

from __future__ import annotations

import asyncio
import threading
from contextlib import ExitStack
from contextvars import ContextVar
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
from app.core.config import settings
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


_cancel = ContextVar("invoice_cancel", default=None)


def capacity():
    root = Path("/sys/fs/cgroup")
    try:
        quota, period = (root / "cpu.max").read_text().split()
        mem = (root / "memory.max").read_text().strip()
        cpus = len(os.sched_getaffinity(0))
        physical = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        return (
            cpus if quota == "max" else min(cpus, int(quota) / int(period)),
            (physical if mem == "max" else min(physical, int(mem))) // (1024**2),
        )
    except (OSError, ValueError, AttributeError, ZeroDivisionError):
        return 0, 0


def enabled():
    if not settings.invoice_ocr_enabled:
        return False
    cpu, mib = capacity()
    return cpu >= 1 and mib >= 2048


def group_rss(pid):
    """RSS em KiB do leitor e seus descendentes, incluindo Tesseract."""
    try:
        root = Path("/proc") / str(pid)
        pages = int((root / "statm").read_text().split()[1])
        children = (root / "task" / str(pid) / "children").read_text().split()
        return pages * os.sysconf("SC_PAGE_SIZE") // 1024 + sum(group_rss(int(child)) for child in children)
    except (FileNotFoundError, ProcessLookupError, IndexError):
        return 0


async def supervised(data, mode, page, deadline):
    stop = threading.Event()
    token = _cancel.set(stop)
    try:
        job = asyncio.create_task(asyncio.to_thread(execute, data, mode, page, deadline))
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            stop.set()
            # A trava só sai após communicate/reap, inclusive sob cancelamento do ASGI.
            with anyio.CancelScope(shield=True):
                while not job.done():
                    try:
                        await asyncio.shield(job)
                    except asyncio.CancelledError:
                        continue
            raise
    finally:
        _cancel.reset(token)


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
            stop = _cancel.get()
            limit = (128 if mode in ("native", "art", "art_insert") else 384) * 1024
            finished = threading.Event()
            peak = 0
            error = None

            def watch():
                nonlocal peak, error
                while not finished.wait(0.02):
                    try:
                        peak = max(peak, group_rss(process.pid))
                    except (OSError, ValueError):
                        error = "memory_limit"
                    if peak > limit:
                        error = "memory_limit"
                    if time.monotonic() >= deadline or (stop and stop.is_set()):
                        error = "ocr_timeout"
                    if error:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        return

            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            try:
                out, _ = process.communicate(data)
            finally:
                finished.set()
                watcher.join()
            if error:
                return {"error": error, "peak": peak}
            if process.returncode:
                return {"error": "ocr_unavailable"}
            if mode == "art_insert" and out.startswith(b"%PDF-"):
                return {"pdf":out}
            response = json.loads(out)
            response["peak"] = max(response.get("peak", 0), peak)
            return response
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
    can_scan = enabled()
    with ExitStack() as resources:

        async def stage(mode):
            response = await supervised(data, mode, page, deadline)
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
            native = ""
            if ext == "pdf":
                with guarded_operation("invoice_native", tenant=tenant, timeout=0):
                    native = await stage("native")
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
                if not can_scan:
                    result.codes.append("ocr_disabled")
                    if native:
                        result.codes.append("pdf_weak_text")
                    primary.append(native)
                    if page + 1 >= result.pages:
                        break
                    continue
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
                    import fcntl

                    resources.enter_context(guarded_operation("ocr", tenant=tenant, timeout=0))
                    lock = resources.enter_context(WORKER.open("rb"))
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise HTTPException(
                            503, "Outra imagem está em leitura. Tente novamente em instantes."
                        ) from None
                    result.attempted = True
                # 1 unidade = 1 página, incluindo a conferência pelo segundo motor.
                if reserve:
                    reserve()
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
