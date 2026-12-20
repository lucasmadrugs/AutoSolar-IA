"""Classifica e renderiza uma vez por conteúdo. A pontuação nunca aprova um modelo."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs/auditoria_unifilar"
RAW = ROOT / "storage/normas_brutas"
TERMS = set("unifilar diagrama esquema blocos prancha carimbo selo anexo figura desenho exemplo "
            "tipico arranjo medicao disjuntor seccionadora dps aterramento bep inversor microinversor gd mmgd".split())
UNITS = set("kw kwp mm2 v a mppt cc ca".split())


def score_page(page):
    text = page.get_text().strip()
    normalized = unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    tokens = set(re.findall(r"[a-z]+2?", normalized))
    words, units = tokens & TERMS, tokens & UNITS
    drawings = len(page.get_drawings())
    images = len(page.get_images())
    landscape = page.rect.width > page.rect.height
    scanned = len(text) < 80 and any(
        pymupdf.Rect(i["bbox"]).get_area() >= page.rect.get_area() * 0.4
        for i in page.get_image_info()
    )
    score = (len(words) * 2 + len(units) + 12 * ("unifilar" in words)
             + min(10, drawings // 12) + min(3, images) + 3 * landscape + 10 * scanned)
    return dict(pagina=page.number + 1, score=score, palavras=sorted(words), unidades=sorted(units),
                vetores=drawings, imagens=images, paisagem=landscape, digitalizada=scanned,
                dimensoes_pt=[page.rect.width, page.rect.height],
                unifilar_grafico="unifilar" in words and bool(drawings or images or scanned))


def triage(records, confirmed, *, raw=RAW, output=AUDIT / "candidatas"):
    groups = defaultdict(list)
    for record in records:
        if record["extensao"] == ".pdf":
            groups[record["sha256"]].append(record)
    if set(confirmed) - groups.keys():
        raise ValueError("SHA-256 não encontrado no acervo PDF")
    reports = []
    for digest, group in sorted(groups.items()):
        record = group[0]
        slug = record["concessionaria_slug"]
        if not re.fullmatch("[a-z0-9-]+", slug):
            raise ValueError("Slug inválido")
        path = raw / slug / record["nome_arquivo"]
        if path.resolve().parent != raw.resolve() / slug or path.is_symlink():
            raise ValueError("Arquivo fora da pasta da concessionária")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Arquivo alterado em {slug}. Reexecutar --apenas-escanear.")
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            pages = [score_page(page) for page in doc]
            selected = {p["pagina"] for p in sorted(pages, key=lambda p: -p["score"])[:8]}
            selected.update(p["pagina"] for p in pages if p["unifilar_grafico"])
            high = confirmed.get(digest, set())
            if any(n < 1 or n > len(doc) for n in high):
                raise ValueError("Página confirmada fora do documento")
            for n in sorted(selected | high):
                dpi = 300 if n in high else 150
                target = output / slug / f"{digest}-p{n:04d}-{dpi}.png"
                target.parent.mkdir(parents=True, exist_ok=True)
                doc[n - 1].get_pixmap(dpi=dpi, alpha=False).save(str(target))
                pages[n - 1].update(png=target.relative_to(output).as_posix(), dpi=dpi)
        reports.append(dict(sha256=digest, concessionarias=sorted({r["concessionaria_slug"] for r in group}),
                            revisao_visual_humana=True, paginas=pages))
    output.mkdir(parents=True, exist_ok=True)
    report = {"pdfs_unicos": len(reports), "documentos": reports}
    (output / "manifesto.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmar", action="append", default=[], metavar="SHA256:PAGINA",
                        help="Renderizar a página (numeração a partir de 1) em 300 DPI. Repetível.")
    args = parser.parse_args()
    confirmed = defaultdict(set)
    for arg in args.confirmar:
        digest, number = arg.split(":")
        confirmed[digest].add(int(number))
    records = json.loads((AUDIT / "download_manifest.json").read_text(encoding="utf-8"))["arquivos_validos"]
    print("PDFs únicos processados:", triage(records, confirmed)["pdfs_unicos"])
