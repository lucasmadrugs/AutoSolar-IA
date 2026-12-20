"""Cadernos regionais a partir do acervo validado, sem baixar ou publicar originais."""
import hashlib
import json
from contextlib import ExitStack

import pymupdf as pdf

from recortar_modelos_neoenergia import AMBER, DOCS, GRAY, NAVY, OUT, RAW, WHITE, band, label, paragraph


def caderno(key, slug, tabela, acervo, fontes, selecao, rotacoes):
    ficha = json.loads((DOCS.parents[1] / f"specs/unifilar/{slug}.json").read_text(encoding="utf-8"))
    caminho = OUT / f"modelo_diagrama_norma_{slug.replace('-', '_')}.pdf"
    indice, recortes = [], []
    data = "/".join(reversed(ficha["data_verificacao"].split("-")))
    with pdf.open() as doc:
        doc.new_page(width=595, height=842)
        for tag, titulo, paginas, corte in selecao(slug, tabela):
            nome, digest = fontes[tag]
            indice.append([1, titulo, len(doc)+1])
            for n in paginas:
                src = acervo[tag]
                rect = pdf.Rect(corte) if corte else src[n-1].rect
                giro = rotacoes.get((tag, n), 0) if corte else 0
                paisagem = (rect.width > rect.height) != bool(giro % 180)
                w, h = (842, 595) if paisagem else (595, 842)
                p = doc.new_page(width=w, height=h)
                band(p, (0, 0, w, 45), NAVY)
                label(p, 24, 28, titulo, 12, WHITE, True)
                label(p, w-57, 28, f"{len(doc):02}", 12, AMBER, True)
                p.show_pdf_page(pdf.Rect(16, 56, w-16, h-61), src, n-1, clip=rect, rotate=giro)
                band(p, (24, h-52, w-24, h-51), AMBER)
                label(p, 24, h-35, f"{key}    /    {nome}    /    PDF p. {n}    /    SHA-256 {digest[:12]}", 9, NAVY, True)
                aviso = ("DOCUMENTO INVÁLIDO SE IMPRESSO OU GRAVADO" if tag == "enel" else
                         "Referência de estudo. Conferir a edição vigente antes de usar.")
                if slug in ("cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz", "rge-sul"):
                    aviso = "Cópia não controlada. " + aviso
                label(p, 24, h-18, aviso, 8, GRAY)
                recortes.append(dict(pagina=len(doc), fonte=nome, sha256_fonte=digest,
                                     pagina_fonte=n, recorte_pt=list(rect)))
                if giro:
                    recortes[-1]["rotacao_graus"] = giro
        p = doc[0]
        band(p, (0, 0, 595, 170), NAVY)
        label(p, 35, 49, "AUTOSOLAR IA     /     BIBLIOTECA TÉCNICA", 11, AMBER, True)
        label(p, 35, 104, "Modelo Norma", 34, WHITE, True)
        nome = ficha["nome_oficial"]
        tamanho = min(15, (p.rect.width - 70) / pdf.get_text_length(nome, "helv", 1))
        label(p, 35, 140, nome, tamanho, WHITE)
        label(p, 35, 207, "Conexão em baixa tensão", 16, NAVY, True)
        paragraph(p, 223, " ".join([ficha["alcance_anexo"], ficha["notas"][0], ficha["pendencia_normativa"]]), 320)
        label(p, 35, 341, "Índice dos recortes", 15, NAVY, True)
        for j, (_, titulo, destino) in enumerate(indice):
            y = 377 + 34*j
            label(p, 35, y, f"{destino:02}", 11, GRAY, True)
            label(p, 70, y, titulo, 10.8)
            band(p, (35, y+10, 560, y+10.6), (.81, .84, .89))
            p.insert_link(dict(kind=pdf.LINK_GOTO, page=destino-1, **{"from": pdf.Rect(35, y-17, 560, y+10)}))
        band(p, (35, 706, 83, 709), AMBER)
        paragraph(p, 723, f"Seleção de páginas do acervo em {data}. As referências complementares têm aplicação própria. "
                  "Este caderno não substitui a norma integral nem comprova vigência, aprovação do projeto ou homologação.", 812)
        doc.set_toc(indice)
        doc.set_metadata({"title": f"Modelo Norma | {key}", "author": "AutoSolar IA"})
        doc.save(caminho, garbage=4, deflate=True, no_new_id=True)
    dados = dict(filename=caminho.name, pages=len(recortes)+1, table=tabela,
                 sources=list(dict.fromkeys(r["fonte"] for r in recortes)),
                 description=ficha["alcance_anexo"] + " " + ficha["notas"][0])
    registro = dict(arquivo=caminho.name, paginas=dados["pages"], concessionaria_slug=slug,
                    sha256=hashlib.sha256(caminho.read_bytes()).hexdigest(), recortes=recortes)
    return dados, registro


def gerar_cadernos(lote, fontes, grupos, selecao, *, rotacoes=None):
    OUT.mkdir(parents=True, exist_ok=True)
    catalogo, auditoria = {}, {}
    with ExitStack() as stack:
        acervo = {}
        for tag, (_, digest) in fontes.items():
            path = next(RAW.rglob(f"{digest}.pdf"))
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Fonte alterada para {tag}")
            acervo[tag] = stack.enter_context(pdf.open(path))
        for grupo in grupos:
            for key, (slug, tabela) in grupo.items():
                catalogo[key], auditoria[key] = caderno(key, slug, tabela, acervo, fontes, selecao, rotacoes or {})
    for path, data in [(OUT / f"catalog_{lote}.json", catalogo),
                       (DOCS / f"modelo_norma_{lote}.json", {"cadernos": auditoria})]:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
