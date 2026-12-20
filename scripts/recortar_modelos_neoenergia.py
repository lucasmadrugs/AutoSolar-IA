"""Recortes vetoriais conferidos. Execute na raiz com os hashes do acervo local."""
import argparse
import hashlib
import json
from pathlib import Path

import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "storage/normas_brutas"
OUT = ROOT / "backend/assets/modelos_norma"
DOCS = ROOT / "docs/auditoria_unifilar"
# Códigos curtos locais, revisão conforme capa, aprovação, hash e número de páginas.
SOURCES = {
    "033": ("DIS-NOR-033", "05", "16/05/2025", "b69b16f6517875c2d105de04d984297c6b2cdae5847a2d3009c7457ba2036ab6", 57),
    "067": ("DIS-NOR-067", "03", "23/12/2025", "db73f9d907623e41966e368fe1203fcf9211d9995b2e368f521a4004b3597def", 69),
    "077": ("DIS-PTC-077", "05", "13/07/2026", "a56b1f14dee1d547e507927ecbb7a27afdf093d7123c861d43aa64c653a729ae", 6),
    "082": ("DIS-NOR-082", "00", "30/10/2026", "08842727d559f735623abecbb67250a8aa44bb9cc642c93bc84d1c2be0e0d42e", 15),
    "031": ("DIS-NOR-031", "02", "16/05/2025", "2c6a55ee6737ec1ef2b43d45a28beafa75719e7614402584e430a55b35ab218c", 41),
    "030": ("DIS-NOR-030", "07", "17/04/2026", "45eaeea05addc18024c53088fc41c7a6b1f3580f96af9ae7f671d753c5e0cc3e", 142),
}
# PDF de apoio, sem revisão ou aprovação formal identificada. Não é a DIS-NOR-036.
MANUAL = ("Manual técnico MT", None, None, "72770cbea53ecc787c270741adeb9a53c096909b64a58749a8f927f0463cdcd7", 28)
REGIONS_B = {
    "Neoenergia Elektro": ("neoenergia-elektro", "Neoenergia Elektro", "SP e MS", 63),
    "Neoenergia Cosern": ("neoenergia-cosern", "Neoenergia Cosern", "RN", 62),
    "Neoenergia Brasília": ("neoenergia-brasilia", "Neoenergia Brasília", "DF", 62),
}
REGIONS = {
    "Neoenergia Coelba": ("neoenergia-coelba", "Neoenergia Coelba", "BA", 61),
    "Neoenergia Celpe": ("neoenergia-celpe", "Neoenergia Pernambuco", "PE", 62),
}


def chapters(table):
    # Número da página física e limites do recorte em pontos PDF, a partir do topo.
    return [
        ("033", "Média tensão", "Paralelismo, proteção e controle de exportação", [
            (49, 98, 735, "Anexo IV   /   Unifilar tipo I"),
            (50, 98, 753, "Anexo IV   /   Unifilar tipo II"),
            (51, 98, 743, "Anexo IV   /   Tipo III com anti-ilhamento"),
            (52, 98, 732, "Anexo V   /   Exemplo trifilar de proteção"),
            (31, 98, 780, "Exportação   /   Medição em MT"),
            (32, 98, 769, "Exportação   /   Medição em BT e um transformador"),
            (33, 98, 760, "Exportação   /   Controles independentes em BT"),
            (34, 98, 775, "SCRPI com BESS   /   Esquema e resposta dinâmica"),
        ]),
        ("031", "Microgeração", "Controle de injeção e sinalização de segurança", [
            (32, 97, 730, "Figura 3   /   Controle de exportação com medição em MT"),
            (33, 97, 730, "Figura 4   /   Medição em BT e um transformador"),
            (34, 97, 730, "Figura 5   /   Controles independentes em BT"),
            (35, 97, 740, "Figuras 6 e 7   /   SCRPI com BESS e resposta dinâmica"),
            (27, 255, 764, "Figuras 1 e 2   /   Placas de advertência"),
        ]),
        ("030", "Entrada em baixa tensão", "Notas, tabela regional e ligações de medidores", [
            (59, 125, 782, "Anexo I   /   Critérios de dimensionamento  ·  1 de 2"),
            (60, 125, 528, "Anexo I   /   Critérios de dimensionamento  ·  2 de 2"),
            (table, 125, 570 if table == 61 else 466, f"Tabela {table - 60}   /   Ramais e categorias de atendimento"),
            (99, 125, 796, "Figura 14   /   Ligação do medidor monofásico"),
            (100, 125, 796, "Figura 15   /   Ligação do medidor bifásico"),
            (101, 125, 796, "Figura 16a   /   Medidor polifásico  ·  1 de 3"),
            (102, 125, 770, "Figura 16b   /   Medidor polifásico  ·  2 de 3"),
            (103, 125, 770, "Figura 16c   /   Medidor polifásico  ·  3 de 3"),
        ]),
        ("082", "Armazenamento", "Formulário do SAE e checklist de comissionamento", [
            (15, 90, 755, "Anexos I e II   /   Solicitação e vistoria do SAE"),
        ]),
        ("067", "Alta tensão", "Centrais geradoras em 69 e 138 kV na BA e em PE", [
            (39, 181, 558, "Figura 01   /   Subestação existente"),
            (40, 181, 611, "Figura 02   /   Subestação seccionadora de integração"),
            (44, 181, 541, "Figura 03   /   Proteções e equipamentos da central"),
        ]),
        ("077", "Arquivo histórico", "Parecer temporário com prazos divergentes", [
            (5, 129, 616, "Figura 1   /   Fotovoltaica acima de 75 e até 300 kW"),
        ]),
    ]


def regional_chapters(uf, table):
    sections = chapters(table)
    for k, _, _, pages in sections:
        if k == "031":
            pages.append((19, 100, 249, "Proteção geral   /   Item 7.8.3"))
        if k == "030":
            if table == 63:
                pages[2:3] = [
                    (63, 125, 558, "Tabela 3   /   Ramais e categorias da Elektro"),
                    (64, 125, 376, "Tabela 4   /   Clientes rurais da Elektro"),
                    (51, 125, 674, "Exemplo 2   /   Conferir as notas sobre categorias rurais"),
                ]
            else:
                # Tabela 2 sem categoria bifásica.
                pages[:] = [row for row in pages if row[0] != 100]
            pages.extend([
                (33, 125, 740, "Caixa de medição   /   Item 6.11"),
                (34, 521, 792, "Posição da proteção geral   /   Item 6.12"),
                (35, 705, 763, "Instalação do DPS   /   Item 6.12.16"),
            ])
        if k == "067" and table == 63:
            pages.append((64, 212, 744, "Anexo II   /   Subestação em seccionamento"))
    tensions = {"SP e MS": "69, 88 e 138 kV", "RN": "69 kV", "DF": "69 e 138 kV"}
    sections[4] = ("067", "Alta tensão", "Centrais geradoras em " + tensions[uf], sections[4][3])
    if uf != "RN":
        sections.pop()  # O parecer 077 exclui Brasília e Elektro no item 5.2.
    diagrams = [(16, 0, 1080, "Subestação plena   /   Medição e proteção")]
    if uf == "DF":
        diagrams.insert(0, (15, 0, 1080, "Plano Piloto   /   Subestações consumidoras"))
    if table == 63:
        diagrams.append((18, 0, 1080, "Conjunto blindado   /   Diagrama unifilar e vista superior"))
    sections.insert(5, ("manual", "Subestações em MT", "Referência de apoio para entrada em média tensão", diagrams))
    return sections


def source_info(k):
    return MANUAL if k == "manual" else SOURCES[k]


NAVY = (15/255, 23/255, 42/255)
GRAY = (0.26, 0.33, 0.42)
AMBER = (245/255, 158/255, 11/255)
WARM = (0.56, 0.26, 0.04)
WHITE = (1, 1, 1)
PALE = (0.94, 0.96, 0.98)


def band(p, box, color):
    p.draw_rect(pdf.Rect(box), color=None, fill=color)


def label(p, x, y, s, size=10, color=NAVY, bold=False):
    font = "hebo" if bold else "helv"
    if x + pdf.get_text_length(s, font, size) > p.rect.width - 12:
        raise ValueError(s)
    p.insert_text((x, y), s, fontname=font, fontsize=size, color=color)


def paragraph(p, y, msg, bottom, size=11):
    if p.insert_textbox((35, y, 560, bottom), msg, fontsize=size, lineheight=1.35, color=GRAY) < 0:
        raise ValueError(msg)


def cover(doc, name, uf, table, sections):
    p = doc.new_page(width=595, height=842)
    band(p, p.rect, NAVY)
    band(p, (35, 38, 63, 42), AMBER)
    label(p, 35, 69, "AUTOSOLAR IA    /    BIBLIOTECA TÉCNICA", 10, WHITE, True)
    label(p, 35, 132, "Modelo Norma", 37, WHITE, True)
    label(p, 35, 169, f"{name}   /   {uf}", 22, AMBER, True)
    label(p, 35, 206, f"Recortes de {len(sections)} documentos da Neoenergia   ·   Tabela regional {table - 60} da DIS-NOR-030", 11, WHITE)
    label(p, 35, 266, "CONTEÚDO    /    SELECIONE UMA SEÇÃO", 9, AMBER, True)
    rows = [("Notas de leitura", "Aplicação regional, revisões e restrições de uso", 2)]
    dest = 3
    for k, title, desc, pages in sections:
        rows.append((title, f"{source_info(k)[0]}   /   {desc}", dest))
        dest += len(pages)
    links = []
    for j, (title, desc, dest) in enumerate(rows):
        y = 288 + (56 if len(rows) > 7 else 63) * j
        p.draw_line((35, y), (560, y), color=GRAY, width=0.55)
        label(p, 35, y+24, title, 14, WHITE, True)
        label(p, 35, y+42, desc, 10, (0.81, 0.86, 0.93))
        label(p, 532, y+29, f"{dest:02d}", 16, AMBER, True)
        links.append(((34, y, 560, y+(54 if len(rows) > 7 else 60)), dest))
    label(p, 35, 772, "Compilação do AutoSolar IA para consulta. Confirme a vigência com a distribuidora.", 10, WHITE)
    label(p, 35, 793, "Os recortes mantêm as marcas da fonte. Não usar como projeto executivo.", 10, WHITE)
    return links


def reading(doc, name, table, uf):
    p = doc.new_page(width=595, height=842)
    label(p, 35, 44, f"MODELO NORMA    /    {name.upper()}", 10, GRAY, True)
    label(p, 35, 87, "Como consultar os desenhos", 25, NAVY, True)
    band(p, (35, 100, 560, 103), AMBER)
    regional = (
        "Na Bahia, consulte a Tabela 1 (p. 61). A nota 14 (p. 60) condiciona a ligação B0 ao pagamento da diferença de medição."
        if table == 61 else
        "Em Pernambuco, consulte a Tabela 2 (p. 62), compartilhada com Cosern e Brasília. A tabela não traz categoria bifásica."
    )
    if uf == "SP e MS":
        regional = "Elektro. Tabelas 3 e 4, pp. 63 e 64. Conferir as categorias rurais e a tensão em São João da Boa Vista. A nota da p. 51 sobre B0 e B2 diverge das categorias B3 e B4 da tabela rural."
    elif uf in ("RN", "DF"):
        regional = "Tabela 2, p. 62. Rede 380/220 V sem categoria bifásica. A ligação monofásica exige cabo concêntrico (nota 15, p. 60)."
        if uf == "DF":
            regional += " Conferir também o NDB-PTC-001 enquanto vigente e disponível."
    notes = [
        ("01    Entrada individual em BT", regional + " A DIS-NOR-030, item 6.2.11.2 (p. 14), exige caixa polifásica para consumidor monofásico com microgeração."),
        ("02    Posição da proteção geral ainda em aberto",
         "A DIS-NOR-030 indica proteção após a medição (p. 34, item 6.12.1.1 e p. 60, nota 12). A DIS-NOR-031 menciona disjuntor antes da medição (p. 19, item 7.8.3). Solicite à distribuidora a sequência aplicável à microgeração em BT antes de protocolar."),
        ("03    Paralelismo em MT",
         "A DIS-NOR-033, item 6.7.17 (p. 15), associa os tipos I e II ao disjuntor de acoplamento e o tipo III ao inversor com anti-ilhamento. A capa e o histórico (p. 4) registram revisão 05. Os cabeçalhos internos indicam 04. A numeração segue cada figura, pois o índice diverge."),
        ("04    Armazenamento e controle de exportação",
         "A DIS-NOR-082, item 6.12.3 (p. 10), remete ao item 7.13 da DIS-NOR-031 para controle com baterias. Use os anexos da 082 como complemento. Os desenhos de controle de exportação não definem o padrão de entrada da unidade."),
        ("05    Centrais em alta tensão",
         "A DIS-NOR-067 (p. 37) lista 69 e 138 kV para as duas distribuidoras. O item 5.7.4.3 (p. 40) restringe à Elektro a configuração do Anexo II (p. 64), excluída deste caderno."),
        ("06    Parecer temporário sem vigência comprovada",
         "O DIS-PTC-077 cita a revisão 03 da DIS-NOR-033. O objeto (p. 2) aponta 31/08/2026, o item 5.1 indica 31/12/2025 e o item 5.5 indica 30/09/2025 (p. 4). A figura foi arquivada para comparação. Não aplicar dispensas com base nesse recorte."),
    ]
    if uf in ("RN", "DF", "SP e MS"):
        notes[4] = ("05    Alta tensão e manual de média tensão", {
            "SP e MS": "O Anexo II da DIS-NOR-067 é exclusivo da Elektro (§5.7.4.3). Para a exceção em 34,5 kV, ler a DIS-NOR-033 §6.7.18.3, p. 16. O manual de MT é material de apoio, sem revisão identificada.",
            "RN": "A DIS-NOR-067 lista 69 kV para a Cosern (p. 37). O Anexo II é exclusivo da Elektro. Para entrada em MT, o manual de apoio remete à edição vigente da DIS-NOR-036.",
            "DF": "A DIS-NOR-067 lista 69 e 138 kV para Brasília (p. 37). O manual de MT, p. 15, mostra as subestações do Plano Piloto. Consultar a DIS-NOR-036 vigente antes de projetar.",
        }[uf])
        if uf != "RN":
            notes[5] = ("06    Limites de aplicação", "O item 5.2 do DIS-PTC-077 não inclui esta distribuidora. Os desenhos de MT e AT e de controle de injeção não substituem um projeto de microgeração em baixa tensão.")
    for i, (title, msg) in enumerate(notes):
        y = 138 + 110*i
        label(p, 35, y, title, 13, WARM if i in (1, 5) else NAVY, True)
        paragraph(p, y+10, msg, y+87)
    label(p, 35, 805, "AUTOSOLAR IA    /    NOTAS EDITORIAIS", 9, GRAY, True)


def sheet(doc, src, name, k, chapter, page, top, bottom, title, total):
    code, rev, date, sha, _ = source_info(k)
    source = src[page-1]
    rotated = (k, page) == ("067", 64)
    wide = source.rect.width > 600 or rotated
    w, h = (842, 595) if wide else (595, 842)
    p = doc.new_page(width=w, height=h)
    band(p, (0, 0, w, 73), NAVY)
    band(p, (0, 73, w, 76), AMBER)
    label(p, 24, 24, f"MODELO NORMA     /     {name.upper()}     /     {chapter.upper()}", 9, WHITE, True)
    label(p, 24, 54, title, 16, WHITE, True)
    edition = f"rev. {rev}    /    aprovação em {date}" if rev else "Revisão e aprovação não identificadas"
    label(p, 24, 97, f"{code}    /    p. {page}    /    {edition}", 10, NAVY, True)
    label(p, w-91, 97, f"{len(doc):02d}   /   {total}", 10, GRAY, True)
    note = {
        "033": "Capa e histórico indicam rev. 05. Cabeçalho original desta folha indica rev. 04.",
        "031": "Consultar as condições da DIS-NOR-031. Os esquemas de controle têm aplicação específica.",
        "030": "Padrão de entrada geral. Confirmar com a distribuidora a sequência de proteção em microgeração.",
        "067": "Aplicação em alta tensão. Confirmar o ponto de conexão e os requisitos de proteção.",
        "082": "Documentos complementares do SAE. Para o esquema com BESS, consulte a DIS-NOR-031, p. 35.",
        "manual": "Material de apoio. O manual remete à versão vigente da DIS-NOR-036 na página 2.",
        "077": "HISTÓRICO   /   Prazos divergentes no parecer. Não aplicar dispensas de proteção.",
    }[k]
    band(p, (20, h-60, w-20, h-35), (1, 0.94, 0.83) if k == "077" else PALE)
    label(p, 26, h-44, note, 9.5, WARM if k == "077" else NAVY, True)
    label(p, 24, h-17, f"Fonte SHA-256   {sha}", 8, GRAY)
    label(p, w-79, h-17, "SUMÁRIO", 9, NAVY, True)
    x1, x2 = (2, source.rect.width-2) if wide else (10, 585)
    if k == "067":
        x1, x2 = {39: (60, 528), 40: (60, 530), 44: (97, 500), 64: (125, 496)}[page]
    if k == "077":
        x1, x2 = 34, 565
    clip = pdf.Rect(x1, top, x2, bottom)
    if k == "manual":
        clip = source.rect
    p.show_pdf_page(pdf.Rect(16, 108, w-16, h-68), src, page-1, clip=clip, rotate=-90 if rotated else 0)
    return {"pagina": len(doc), "fonte": code, "original": page, "recorte_pt": list(clip), "titulo": title}


def build(sources, key):
    slug, name, uf, table = (REGIONS_B if key in REGIONS_B else REGIONS)[key]
    sections = regional_chapters(uf, table) if key in REGIONS_B else chapters(table)
    doc = pdf.open()
    links = cover(doc, name, uf, table, sections)
    reading(doc, name, table, uf)
    total = 2 + sum(len(rows) for *_, rows in sections)
    toc = [[1, "Sumário", 1], [1, "Notas de leitura", 2]]
    entries = []
    for k, chapter, _, rows in sections:
        toc.append([1, chapter + "  /  " + source_info(k)[0], len(doc)+1])
        for row in rows:
            toc.append([2, row[-1], len(doc)+1])
            entries.append(sheet(doc, sources[k], name, k, chapter, *row, total))
    doc.set_toc(toc)
    doc.set_metadata({"title": f"Modelo Norma | {name}", "author": "AutoSolar IA",
                      "subject": "Recortes de documentos técnicos da Neoenergia para consulta"})
    for rect, dest in links:
        doc[0].insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(rect), "page": dest-1})
    for i in range(1, len(doc)):
        p = doc[i]
        w, h = p.rect.width, p.rect.height
        if i == 1:
            label(p, w-79, h-35, "SUMÁRIO", 9, NAVY, True)
        p.insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(w-95, h-49, w-12, h-6), "page": 0})
    filename = slug.replace("-", "_") if key in REGIONS_B else name.lower().replace(" ", "_")
    path = OUT / f"modelo_diagrama_norma_{filename}.pdf"
    doc.save(path, garbage=4, deflate=True, no_new_id=True)
    doc.close()
    with pdf.open(path) as check:
        assert len(check) == total and not check.is_repaired
        assert len(check.get_toc()) == len(toc)
        assert [l["page"]+1 for l in check[0].get_links()] == [d for _, d in links]
    return {"slug": slug, "arquivo": path.name, "paginas": total,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "recortes": entries}


def evidence(docs):
    """Memória de conferência independente. Não cadastrar o Anexo II da 067 em BA/PE."""
    doc = pdf.open()
    toc = []

    def start(title, msg):
        p = doc.new_page(width=595, height=842)
        toc.append([1, title, len(doc)])
        band(p, (0, 0, 595, 88), NAVY)
        label(p, 35, 30, "AUTOSOLAR IA     /     CONFERÊNCIA DOCUMENTAL     /     BA + PE", 10, AMBER, True)
        label(p, 35, 65, title, 21, WHITE, True)
        paragraph(p, 110, msg, 184)
        band(p, (35, 795, 560, 797), AMBER)
        label(p, 35, 818, "18/12/2026    /    Recortes das fontes consultadas    /    Vigência externa sem confirmação", 9, GRAY)
        label(p, 522, 818, f"0{len(doc)}  /  04", 9, NAVY, True)
        return p

    def excerpt(y, k, page, top, bottom, heading, height=None, rotate=0):
        label(p, 35, y, f"{source_info(k)[0]}    /    p. {page}    /    {heading}", 10, WARM, True)
        clip = pdf.Rect(68, top, 544, bottom) if rotate else pdf.Rect(10, top, 585, bottom)
        box = pdf.Rect(35, y+10, 560, y+10+(height or bottom-top))
        p.show_pdf_page(box, docs[k], page-1, clip=clip, rotate=rotate)

    p = start("Medição e disjuntor geral em baixa tensão",
              "Os quatro documentos distintos enviados não definem a sequência para microgeração convencional em BT. Os dois textos do acervo abaixo exigem conciliação. Solicite um desenho ou parecer para BA e PE que identifique a posição e a função de cada dispositivo.")
    excerpt(190, "031", 19, 100, 249, "Proteção contra curto-circuito")
    excerpt(383, "030", 34, 554, 655, "Proteção após a medição")
    excerpt(535, "030", 60, 128, 186, "Interligação na entrada")
    excerpt(640, "030", 14, 249, 381, "Remissão à norma de microgeração e caixa polifásica")

    p = start("Revisão e aplicação dos diagramas",
              "Na DIS-NOR-033, a capa e o controle de alterações indicam revisão 05. As páginas 2 a 57 trazem revisão 04. Os cadernos identificam as páginas originais. A DIS-NOR-082 remete à 031 para o esquema de controle com armazenamento.")
    excerpt(191, "033", 1, 14, 122, "Capa")
    excerpt(338, "033", 4, 14, 158, "Cabeçalho e registro de alteração")
    excerpt(535, "033", 15, 649, 721, "Tipos I, II e III do Anexo IV")
    excerpt(672, "082", 10, 94, 149, "Controle de injeção com baterias")

    p = start("Parecer temporário sobre minigeração",
              "O parecer aborda potência superior a 75 e até 300 kW. Cita Coelba, Cosern e Pernambuco e remete à revisão 03 da DIS-NOR-033. Os três prazos abaixo já passaram na data da análise. Confirme eventual prorrogação antes de considerar qualquer dispensa.")
    excerpt(197, "077", 2, 129, 321, "Objeto do parecer")
    excerpt(454, "077", 4, 129, 280, "Prazo geral e distribuidoras")
    excerpt(635, "077", 4, 435, 558, "Suspensão específica")

    p = start("Seccionamento exclusivo da Elektro",
              "O Anexo II é mostrado aqui para documentar a exclusão. O item 5.7.4.3 o restringe à Elektro. A Figura 02 da mesma página descreve uma seccionadora de integração em outra modalidade, tratada no item 5.7.4.2.")
    excerpt(191, "067", 40, 611, 722, "Restrição de aplicação")
    excerpt(358, "067", 64, 213, 745, "Anexo II  ·  recorte girado para leitura  ·  fora do escopo BA e PE", 410, -90)
    doc.set_toc(toc)
    doc.set_metadata({"title": "Conferência documental | Neoenergia BA e PE", "author": "AutoSolar IA"})
    doc.save(DOCS / "04_conferencia_neoenergia.pdf", garbage=4, deflate=True, no_new_id=True)
    doc.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lote", choices=["A", "B"], default="A")
    second = parser.parse_args().lote == "B"
    regions, suffix = (REGIONS_B, "_neoenergia_b") if second else (REGIONS, "")
    OUT.mkdir(exist_ok=True, parents=True)
    docs = {}
    manifest = {"fontes": {}, "cadernos": {}}
    sources = {**SOURCES, "manual": MANUAL} if second else SOURCES
    for k, (code, rev, date, sha, count) in sources.items():
        path = RAW / "neoenergia-coelba" / (sha + ".pdf")
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Alteração em {code}. Revisar as páginas e coordenadas.")
        src = docs[k] = pdf.open(path)
        if not src.is_pdf or len(src) != count or src.is_repaired:
            raise ValueError(code)
        manifest["fontes"][code] = dict(revisao_capa=rev, aprovacao=date, sha256=sha,
                                        paginas=count, origem="supabase" if k in {"030","031","manual"} else "upload")
    if not second:
        evidence(docs)
    for key in regions:
        manifest["cadernos"][key] = build(docs, key)
    (DOCS / f"modelo_norma{suffix}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n")
    catalog = {
        key: {"filename": book["arquivo"], "pages": book["paginas"],
              "sources": list(dict.fromkeys(r["fonte"] for r in book["recortes"])), "table": regions[key][3] - 60,
              "description": (
                  f"Recortes da Neoenergia com a tabela regional {regions[key][3] - 60} da DIS-NOR-030. "
                  "A posição da proteção geral em BT ainda requer confirmação."
              )}
        for key, book in manifest["cadernos"].items()
    }
    (OUT / f"catalog{suffix}.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2)+"\n")
    for doc in docs.values():
        doc.close()


if __name__ == "__main__":
    main()
