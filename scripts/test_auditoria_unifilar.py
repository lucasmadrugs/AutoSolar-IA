"""Testes locais do acervo. Nunca usam pastas reais de normas ou credenciais."""
import json

import httpx
import pymupdf
import pytest

import baixar_normas_publicas as download
from triar_paginas_unifilar import triage


def test_recusa_html_e_proxy():
    for payload in (b"<html>captcha</html>", b"<!doctype html>", b"%PDF-1.4", b"AC10xx"):
        assert not download.validate_binary_payload(payload + b" " * 120, filename_hint="a.pdf")["valid"]

    def blocked(request):
        raise httpx.ProxyError("403 Forbidden")

    with httpx.Client(transport=httpx.MockTransport(blocked)) as client:
        result = download.download_url_with_retry(client, "https://www.cpfl.com.br/normas-tecnicas", filename_hint="")
    assert result["motivo"] == "proxy_403" and result["http_status"] == 403


def test_scan_tria_por_hash(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    audit = tmp_path / "docs"
    for attr, value in [("STORAGE_ROOT", raw), ("AUDIT_DIR", audit),
                        ("MANIFEST_PATH", audit / "manifest.json"), ("MANUAL_QUEUE_PATH", audit / "fila.md")]:
        monkeypatch.setattr(download, attr, value)
    with pymupdf.open() as doc:
        for _ in range(8):
            page = doc.new_page(width=210, height=145)
            page.insert_text((10, 35), "Diagrama MPPT 5kWp medição 6mm²")
        page = doc.new_page(width=145, height=210)
        page.insert_text((10, 35), "UNIFILAR")
        page.draw_line((20, 20), (30, 30))
        scan = page.get_pixmap().tobytes("png")
        page = doc.new_page(width=145, height=210)
        page.insert_image(page.rect, stream=scan)
        pdf = doc.tobytes()
    for slug in ["cpfl-paulista", "rge-sul"]:
        folder = raw / slug
        folder.mkdir(parents=True)
        (folder / "local.pdf").write_bytes(pdf)
    result = download.run(apenas_escanear=True)
    assert result["pdfs_unicos_sha256"] == 1 and result["duplicatas_sha256"] == 1
    records = json.loads(download.MANIFEST_PATH.read_text())["arquivos_validos"]
    assert records[1]["duplicado_de"] == records[0]["arquivo_relativo"]
    assert records[0]["origem_documento"] == "disco_local" and records[0]["qtd_paginas"] == 10
    dest = audit / "candidatas"
    report = triage(records, {records[0]["sha256"]: {9}}, raw=raw, output=dest)
    assert report["pdfs_unicos"] == 1
    group = report["documentos"][0]
    assert group["concessionarias"] == ["cpfl-paulista", "rge-sul"]
    pages = group["paginas"]
    assert "medicao" in pages[0]["palavras"] and {"kwp", "mm2"} <= set(pages[0]["unidades"])
    assert pages[8]["unifilar_grafico"] and pages[8]["dpi"] == 300
    assert pages[9]["digitalizada"]
    assert (dest / pages[8]["png"]).read_bytes().startswith(b"\x89PNG")
    (raw / "cpfl-paulista/local.pdf").write_bytes(b"alterado")
    with pytest.raises(ValueError, match="alterado"):
        triage(records, {}, raw=raw, output=dest)


def test_provas_placa_dimensoes_reais():
    from pathlib import Path

    proofs = Path(__file__).resolve().parents[1] / "docs/auditoria_unifilar/previews"
    for slug in ("cpfl-paulista", "cpfl-santa-cruz", "cpfl-piratininga", "rge-sul",
                 "neoenergia-coelba", "neoenergia-celpe", "enel-sp", "enel-rj", "enel-ce",
                 "light", "edp-sp", "edp-es", "equatorial-go", "equatorial-pa", "equatorial-ma",
                 "equatorial-pi", "equatorial-al", "ceee-equatorial", "equatorial-ap", "elfsm", "hidropan", "dcelt",
                 "cerim", "cerbranorte", "certel", "coprel", "cerfox", "cermissoes", "creral"):
        with pymupdf.open(proofs / slug / "placa.pdf") as pdf:
            assert len(pdf) == 1
            outline = pdf[0].get_drawings()[0]
            size = tuple((v + outline["width"]) * 25.4 / 72 for v in
                         (outline["rect"].width, outline["rect"].height))
            expected = (130, 130) if slug.startswith(("cpfl-", "rge-")) else (250, 180)
            if slug in ("certel", "coprel", "cerfox", "cermissoes", "creral"):
                expected = (130, 130)
            elif slug.startswith("edp-"):
                expected = (250, 150)
            elif slug == "light":
                expected = (250, 200)
            assert size == pytest.approx(expected, abs=0.1)
