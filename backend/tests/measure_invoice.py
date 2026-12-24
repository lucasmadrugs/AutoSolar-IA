"""Medição opcional em Linux, após build do frontend. Somente arquivos sintéticos e SQLite temporário."""

import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from test_invoice_hybrid import fixture, EXPECTED
from test_invoice_merge_provenance import env, EXTRACT_HEADERS
from app.services import invoice_pipeline as pipeline


def combined_rss():
    children = {}
    for status in Path("/proc").glob("[0-9]*/stat"):
        try:
            parent = int(status.read_text().rsplit(")", 1)[-1].split()[1])
            children.setdefault(parent, []).append(int(status.parent.name))
        except (OSError, ValueError, IndexError):
            continue

    def rss(pid):
        try:
            pages = int(Path(f"/proc/{pid}/statm").read_text().split()[1])
        except (OSError, IndexError):
            pages = 0
        return pages + sum(map(rss, children.get(pid, [])))

    return rss(os.getpid()) * os.sysconf("SC_PAGE_SIZE") / 1024**2


def measure(client, kind):
    data, ext = fixture(kind) if kind != "invalid" else (b"invalid", "jpg")
    stop = threading.Event()
    samples = [combined_rss()]

    def sample():
        while not stop.wait(0.02):
            samples.append(combined_rss())

    thread = threading.Thread(target=sample)
    thread.start()
    start = time.monotonic()
    try:
        response = client.post(
            "/api/v1/extraction/invoice",
            headers=EXTRACT_HEADERS,
            files={
                "file": (
                    "teste." + ext,
                    data,
                    {"jpg": "image/jpeg", "png": "image/png", "pdf": "application/pdf"}[ext],
                )
            },
        )
    finally:
        elapsed = time.monotonic() - start
        stop.set()
        thread.join()
    if response.status_code != 200:
        print(kind, response.status_code, round(elapsed, 3), round(max(samples)), flush=True)
        return
    result = response.json()["extracted"]
    expected = EXPECTED.copy()
    if kind == "energisa":
        expected.update(utility_company="Energisa Sul-Sudeste", consumer_class="B1 — Residencial")
    result["consumption_history"] = {
        m["month"]: m["kwh"] for m in result["consumption_history"] if m["origin"] == "lido"
    }
    wrong = {k for k, v in expected.items() if result.get(k) != v}
    states = {k: result["fields"][k]["state"] for k in expected}
    print(
        kind,
        len(expected) - len(wrong),
        sum(v == "revisar" for v in states.values()),
        sum(states[k] == "lido" for k in wrong),
        round(elapsed, 3),
        round(max(samples)),
        result["codes"],
        flush=True,
    )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        db = env.__wrapped__(Path(tmp))
        client, _ = next(db)
        server = subprocess.Popen(
            ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3888"],
            cwd=ROOT / "frontend",
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                if server.poll() is not None:
                    raise RuntimeError("Falha ao iniciar Next")
                try:
                    with urllib.request.urlopen("http://127.0.0.1:3888/login", timeout=4) as r:
                        r.read()
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Frontend indisponível")
            print("cgroup", pipeline.capacity(), "RSS inicial MiB", round(combined_rss()), flush=True)
            for active in (False, True):
                with patch.object(pipeline.settings, "invoice_ocr_enabled", active):
                    print("OCR", pipeline.enabled(), flush=True)
                    for kind in (
                        [
                            "digital",
                            "energisa",
                            "scan",
                            "weak",
                            "jpg",
                            "png",
                            "exif",
                            "dark",
                            "wrong",
                            "invalid",
                        ]
                        if active
                        else ["digital", "jpg", "scan"]
                    ):
                        measure(client, kind)
        finally:
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGTERM)
            server.wait(timeout=10)
            db.close()


if __name__ == "__main__":
    main()
