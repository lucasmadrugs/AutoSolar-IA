"""Cadernos de referência da Energisa. As coordenadas só valem para estes três PDFs."""
import argparse
import hashlib
import json

import pymupdf as pdf
from recortar_modelos_neoenergia import AMBER, DOCS, GRAY, NAVY, OUT, RAW, WHITE, band, label, paragraph

SOURCES = {
    "013": ("9.0", "ed15ddaa396f4e469f37974ca8d689cee192d858ca9da927f1015daeb5363b38"),
    "001": ("7.0", "940b4aab66afc741e2f1f20d88ef2630672dcac2499928af31d807ac8d7442e2"),
    "015": ("8.0", "830d53af2e113587acd76d91724f7d095ca1517fae46310ea613d8e14c00007e"),
}
# Tabela para o cenário de referência, sem presumir tensão de todas as localidades.
REGIONS = {
    "energisa-minas-rio": ("EMR", 16, "Confirmar a tensão na localidade da EMR, inclusive nas áreas de Nova Friburgo. A nota II da Tabela 1 prevê redes distintas."),
    "energisa-sul-sudeste": ("ESS", 16, "A rede monofásica 254/127 V consta separadamente na Tabela 1. Não aplicar o cenário de 220/127 V a esse atendimento."),
    "energisa-mt": ("EMT", 16, "A Tabela 5 da NDU-013 inclui a EMT. Confirmar a rede local. Para 380/220 V no interior, obter aprovação prévia conforme nota I da Tabela 1."),
    "energisa-ms": ("EMS", 16, "Para a EMS, distinguir a rede trifásica 220/127 V da rede monofásica 254/127 V da Tabela 1."),
    "energisa-to": ("ETO", 18, "A Tabela 1 também lista 440/220 V para a ETO. Esse atendimento exige análise própria conforme a Tabela 8 da NDU-013."),
    "energisa-pb": ("EPB", 18, "A Tabela 1 também lista 230 V fase-neutro para a EPB. Confirmar o padrão local antes de utilizar equipamento de 220 V."),
}


REGIONS_B = {
    "energisa-se": ("ESE", 16, "Em Sergipe, o estudo considera 220/127 V. A rede de 380/220 V em áreas do interior depende de aprovação prévia da distribuidora (NDU-013, p. 21)."),
    "energisa-ro": ("ERO", 16, "Rondônia tem rede trifásica de 220/127 V na Tabela 3. A Tabela 5 indica somente 120 e 240 V para a ERO. Confirmar a potência e a ligação de GD com a distribuidora."),
    "energisa-ac": ("EAC", 16, "No Acre, a Tabela 5 indica 120 e 240 V para a EAC. A rede trifásica de 220/127 V aparece na Tabela 3. Consultar a distribuidora sobre potência e ligação de GD nessa rede."),
}


def sections(table, slug):
    n = 73 if table == 16 else 78
    regional = slug in REGIONS_B
    voltages = [21, 44] if regional else []
    extra = [78, 79, 80] if slug == "energisa-se" else [89, 90] if regional else []
    return [
        ("013", "Unifilar fotovoltaico", [72, 73, 75, 76, 80]),
        ("013", "Localização, entrada e memorial", [81, 82, 83, 98]),
        ("013", "Armazenamento, ampliação e sistemas híbridos", list(range(84, 95))),
        ("013", "Requisitos do projeto em baixa tensão", [*voltages, 39, 40, 45, 46, 57, 58, 66]),
        ("001", f"Entrada de serviço e Tabela {table}", [21, 50, 51, 52, n, n+1, n+2, *extra, 102]),
        ("015", "Média tensão e proteção", [102, 107, 108, *range(111, 121), 130]),
        ("015", "Armazenamento em média tensão", list(range(121, 127))),
    ]


def crop(k, i, page):
    # A nota II do desenho 013.01 termina no alto da p. 73, antes da figura eólica.
    if (k, i) == ("013", 73):
        return pdf.Rect(63, 84, 567, 130)
    if page.rect.width > 800:
        return pdf.Rect(15, 82, 827, 528)
    return pdf.Rect(18, 83, 577, 767)


def build(sources, key, slug):
    code, table, local = (REGIONS_B if slug in REGIONS_B else REGIONS)[slug]
    voltage = "220/127" if table == 16 else "380/220"
    doc = pdf.open()
    cover = doc.new_page(width=595, height=842)
    band(cover, cover.rect, NAVY)
    band(cover, (34, 38, 64, 42), AMBER)
    label(cover, 34, 68, "AUTOSOLAR IA   /   BIBLIOTECA TÉCNICA", 10, WHITE, True)
    label(cover, 34, 129, "Modelo Norma", 36, WHITE, True)
    label(cover, 34, 165, f"{key}   /   {code}", 22, AMBER, True)
    label(cover, 34, 205, f"Entrada de referência   /   {voltage} V   /   NDU-001, Tabela {table}", 12, WHITE)
    assert cover.insert_textbox((34, 224, 560, 298), local, fontsize=11, color=WHITE, lineheight=1.4) >= 0
    label(cover, 34, 311, "SELECIONE UMA SEÇÃO", 10, AMBER, True)
    links, records, toc = [], [], [[1, "Sumário", 1]]
    pos = 2
    for j, (k, title, pages) in enumerate(sections(table, slug)):
        y = 333+48*j
        cover.draw_line((34, y), (560, y), color=GRAY)
        label(cover, 34, y+27, "NDU-"+k, 10, AMBER, True)
        label(cover, 116, y+27, title, 12, WHITE, True)
        label(cover, 536, y+27, f"{pos:02d}", 13, WHITE, True)
        links.append((pdf.Rect(34, y, 560, y+47), pos-1))
        pos += len(pages)
    label(cover, 34, 710, "Consulta técnica   /   Cópia não controlada", 11, AMBER, True)
    info = ("As NDU-013 e 015 indicam abril de 2026 nas capas e 26/10/2026 nos históricos "
            "(pp. 69 e 104). A NDU-001 indica novembro de 2024 e registra a revisão em 01/07/2024 "
            "(p. 161). Confirme a edição vigente e os dados da unidade antes de protocolar.")
    assert cover.insert_textbox((34, 726, 558, 816), info, fontsize=10.5, lineheight=1.4, color=WHITE) >= 0
    for k, title, pages in sections(table, slug):
        toc.append([1, title, len(doc)+1])
        rev, sha = SOURCES[k]
        for i in pages:
            src = sources[k][i-1]
            clip = crop(k, i, src)
            w, h = (842, 595) if src.rect.width > 800 else (595, 842)
            p = doc.new_page(width=w, height=h)
            band(p, (0, 0, w, 66), NAVY)
            band(p, (0, 66, w, 69), AMBER)
            label(p, 24, 23, f"MODELO NORMA    /    {key.upper()}    /    {code}", 9, AMBER, True)
            label(p, 24, 49, title, 15, WHITE, True)
            label(p, 24, 90, f"NDU-{k}   /   versão {rev}   /   original p. {i}", 10, NAVY, True)
            if (k, i) == ("001", 90):
                label(p, 243, 90, "Rodapé original indica NDU-003 v8.0. Conferir.", 9, NAVY, True)
            label(p, w-85, 90, f"{len(doc):02d}   /   {pos-1}", 10, GRAY, True)
            if (k, i) == ("013", 73):
                label(p, 34, 146, "Conclusão da nota II do desenho NDU 013.01", 14, NAVY, True)
                dest = pdf.Rect(22, 167, w-22, 224)
                paragraph(p, 283, "Para o projeto acima de 10 kW, conferir também as pp. 39 e 40 da NDU-013. "
                          "A prancha deve considerar a localização georreferenciada e a vista frontal da entrada "
                          "da instalação real. O desenho 013.13 é ilustrativo.", 426)
                label(p, 34, 460, "Detalhe ampliado    /    NDU 013.01, p. 72", 13, NAVY, True)
                detail = pdf.Rect(76, 118, 547, 344)
                p.show_pdf_page(pdf.Rect(12, 475, 583, 763), sources[k], 71, clip=detail)
            else:
                dest = pdf.Rect(16, 101, w-16, h-42)
            p.show_pdf_page(dest, sources[k], i-1, clip=clip)
            label(p, 22, h-18, f"SHA-256   {sha}", 8, GRAY)
            label(p, w-78, h-18, "SUMÁRIO", 9, NAVY, True)
            records.append(dict(pagina=len(doc), fonte="NDU-"+k, original=i, recorte_pt=list(clip)))
            if (k, i) == ("013", 73):
                records[-1]["detalhe"] = dict(original=72, recorte_pt=list(detail))
            toc.append([2, f"NDU-{k}  /  p. {i}", len(doc)])
    doc.set_toc(toc)
    for rect, idx in links:
        doc[0].insert_link({"kind": pdf.LINK_GOTO, "from": rect, "page": idx})
    for p in list(doc)[1:]:
        w, h = p.rect.width, p.rect.height
        p.insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(w-90, h-33, w-8, h-5), "page": 0})
    doc.set_metadata(dict(title=f"Modelo Norma | {key}", author="AutoSolar IA"))
    path = OUT / ("modelo_diagrama_norma_" + slug.replace("-", "_") + ".pdf")
    doc.save(path, garbage=4, deflate=True, no_new_id=True)
    doc.close()
    with pdf.open(path) as test:
        assert len(test) == pos-1 and len(test[0].get_links()) == len(links)
        assert all(p.get_links()[0]["page"] == 0 and p.get_xobjects() for p in list(test)[1:])
    return dict(filename=path.name, pages=pos-1, sources=["NDU-"+k for k in SOURCES], table=table,
                description=f"Desenhos de BT e MT da Energisa. Rede de referência {voltage} V, Tabela {table} da NDU-001. {local}"), records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lote", choices=("A", "B"), default="A")
    batch = parser.parse_args().lote
    regions, suffix = (REGIONS_B, "_b") if batch == "B" else (REGIONS, "")
    sources, catalog, books = {}, {}, {}
    for k, (_, sha) in SOURCES.items():
        src = RAW / "energisa-minas-rio" / (sha + ".pdf")
        if hashlib.sha256(src.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Revisar a NDU-{k} antes de extrair")
        sources[k] = pdf.open(src)
    for row in json.loads((DOCS / "status.json").read_text())["concessionarias"]:
        slug, key = row["id"], row["utility_key"]
        if slug in regions:
            catalog[key], rows = build(sources, key, slug)
            books[slug] = dict(sha256=hashlib.sha256((OUT/catalog[key]["filename"]).read_bytes()).hexdigest(),
                               arquivo=catalog[key]["filename"], recortes=rows)
    assert len(books) == len(regions)
    (OUT/f"catalog_energisa{suffix}.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2)+"\n")
    (DOCS/f"modelo_norma_energisa{suffix}.json").write_text(json.dumps(dict(fontes=SOURCES, cadernos=books), ensure_ascii=False, indent=2)+"\n")


if __name__ == "__main__":
    main()
