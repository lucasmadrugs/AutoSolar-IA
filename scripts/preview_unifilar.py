"""Renderiza um DXF ou gera duas provas de dimensionamento por distribuidora do lote."""
from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

import ezdxf
import pymupdf
from ezdxf import bbox
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
from ezdxf.addons.drawing.layout import Margins, Page, Units
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs/auditoria_unifilar"
sys.path.insert(0, str(ROOT / "backend"))

from app.schemas.cad import UnifilarRequest
from engine.unifilar import EQ_TABELA_1, NEO_TABELA_2, REGIONAIS_FN, select_layout
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle


def render(path: Path, dpi: int = 150):
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    if audit.errors or audit.fixes:
        raise ValueError(f"{path.name}: {len(audit.errors)} erros e {len(audit.fixes)} reparos")
    msp = doc.modelspace()
    boxes = [(e.dxf.text, bbox.extents([e])) for e in msp.query("TEXT") if e.dxf.text.strip()]
    overlaps = [(a, b) for (a, x), (b, y) in combinations(boxes, 2)
                if x.has_data and y.has_data and x.extmin.x < y.extmax.x and x.extmax.x > y.extmin.x
                and x.extmin.y < y.extmax.y and x.extmax.y > y.extmin.y]
    invalid = [v for v, _ in boxes if re.search(r"\b(TODO|TBD|EXEMPLO|XXX|000\.000\.000-00)\b", v, re.I)]
    meta = doc.ezdxf_metadata()
    individual = meta.get("tipo_evidencia") == "conforme_texto_norma"
    a1 = meta.get("formato_prancha") == "A1"
    scale = 2 if a1 else 1
    overflow = []
    if individual:
        for v, box in boxes:
            x, y, _ = box.center / scale
            borders = (8, 191, 326, 412) if y < 46 else (8, 238, 412)
            if not any(a <= box.extmin.x / scale and box.extmax.x / scale <= b for a, b in zip(borders, borders[1:])):
                overflow.append(v)
            if box.extmin.y < 8*scale or box.extmax.y > 289*scale or box.extmin.y < 46*scale < box.extmax.y:
                overflow.append(v)
        if overlaps or invalid or overflow:
            raise ValueError(f"{path.name}: revisar texto, margens ou carimbo ({len(overlaps)}, {len(invalid)}, {len(overflow)})")
    backend = PyMuPdfBackend()
    config = Configuration(background_policy=BackgroundPolicy.CUSTOM, custom_bg_color="#ffffff")
    Frontend(RenderContext(doc), backend, config=config).draw_layout(msp, finalize=True)
    size = (841, 594) if a1 else (420, 297)
    page = Page(*size, Units.mm, margins=Margins.all(8*scale)) if individual else Page(0, 0, Units.mm)
    data = backend.get_pdf_bytes(page)
    path.with_suffix(".pdf").write_bytes(data)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        pdf[0].get_pixmap(dpi=dpi, alpha=False).save(str(path.with_suffix(".png")))
    return dict(arquivo=path.name, tipo_evidencia=meta.get("tipo_evidencia"),
                concessionaria_slug=meta.get("concessionaria_slug"), erros=0, reparos=0,
                placeholders=len(invalid), estouros_colunas=len(overflow) if individual else None,
                entidades=len(msp), sobreposicoes_texto_estimadas=overlaps)


REGIONAL_BATCHES = ("5A", "5B", "5C", "6A", "6B", "6C")
INDIVIDUAL_BATCHES = ("CPFL-NEO", "ENERGISA-A", "ENERGISA-B", "NEOENERGIA-B", "LOTE-3",
                      "4A", "4B", *REGIONAL_BATCHES)


def generate(batch, dpi):
    data = json.loads((AUDIT / "status.json").read_text(encoding="utf-8"))
    for row in data["concessionarias"]:
        if row["id"] not in data["lotes"][batch]:
            continue
        if batch in ("ENERGISA-B", *REGIONAL_BATCHES) and row["tipo_evidencia"] == "pendente_documento":
            print(row["id"], "sem confirmação documental, mantido o Universal")
            continue
        folder = AUDIT / "previews" / row["id"]
        folder.mkdir(parents=True, exist_ok=True)
        reports = []
        small = ("mono", "Monofásico") if row["id"] in (*REGIONAIS_FN, *EQ_TABELA_1, *NEO_TABELA_2, "energisa-to", "energisa-pb", "enel-ce", "edp-es") else ("bi", "Bifásico")
        for name, args in ((small[0], (small[1], 8, 555, 500)), ("tri", ("Trifásico", 20, 585, 1300))):
            project = reference_project(row["utility_key"], *args)
            project.code = f"TESTE-{name.upper()}"
            project.homologation_config["uc_number"] = project.code
            dxf, preview = generate_unifilar_bundle(project, None, UnifilarRequest())
            prefix = "universal" if preview.usa_base_universal else "individual"
            if batch in INDIVIDUAL_BATCHES and prefix != "individual":
                raise ValueError(f"Modelo do lote indisponível para {row['id']}")
            path = folder / f"{prefix}-{name}.dxf"
            path.write_bytes(dxf)
            report = render(path, dpi)
            if report["concessionaria_slug"] != row["id"] or report["tipo_evidencia"] != preview.tipo_evidencia:
                raise ValueError("Metadados divergentes após leitura do DXF")
            if batch in INDIVIDUAL_BATCHES:
                from app.services.homologation_service import generate_warning_plaque_pdf
                from app.services.bt_entry import review_entry

                cfg = project.homologation_config
                entry = review_entry(project, row["id"], cfg)
                if entry.errors or "PENDENTE" in entry.phases or "pendentes" in entry.breaker_spec:
                    raise ValueError("Revisar os dados de ensaio da entrada")
                report.update(entrada_simulada=cfg["reference_category"], rede=entry.grid,
                              fases=entry.phases, geral=entry.general, corrente=entry.comparison,
                              disjuntor_fv=entry.breaker_spec, pendencias=entry.warnings)
                if name == "tri":
                    layout = select_layout(row["id"], "complete", preview.sheet_format, args[0])
                    if layout.spec["topologia"]["placa_gd"]:
                        (folder / "placa.pdf").write_bytes(generate_warning_plaque_pdf(project, None))
            report.update(kwp=project.system_power_kwp, ligacao=project.connection_type, dpi=dpi)
            reports.append(report)
            print(row["id"], name, len(report["sobreposicoes_texto_estimadas"]), "interseções estimadas")
        (folder / "audit.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--dxf", type=Path)
    choice.add_argument("--lote", choices=["1A", "1B", *INDIVIDUAL_BATCHES])
    parser.add_argument("--dpi", type=int, choices=[150, 250, 300], default=150)
    args = parser.parse_args()
    if args.dxf:
        print(json.dumps(render(args.dxf, args.dpi), ensure_ascii=False, indent=2))
    else:
        generate(args.lote, args.dpi)
