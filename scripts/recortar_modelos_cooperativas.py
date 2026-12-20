"""Cadernos do lote 6. As edições locais antigas ficam só na trilha de auditoria."""
import argparse
import json

from caderno_norma import DOCS, gerar_cadernos

FONTES = {
    "sc": ("FECO-G-03 v. 03/20", "4fe01fa29b3e20f02c37a049281e52f0d79e79dc358c4aaa8f28ebd8f227064a"),
    "rs": ("OTD 035.01.08 de 10/09/2025", "2f584028fa5d121e98432cf8996070977ac7781ab1439b126803de210d8def16"),
    "sp": ("NTC-D-09 v. 03/2024", "48c82766215cab6c3f57b02f53e65e61a72ac2e10f19203e8a626af7fc44a075"),
    "mt": ("NTC-D-03 v. 02/2023", "0862763be46274dc82fe69547941b3dde5e8252f04f8ce2832593182ac934e33"),
}
GRUPOS = [
    {"CERBRANORTE": ("cerbranorte", 4)},
    {"CERTEL": ("certel", 3), "COPREL": ("coprel", 3), "CERFOX": ("cerfox", 3),
     "CERMISSÕES": ("cermissoes", 3), "CRERAL": ("creral", 3)},
    {"CERIM": ("cerim", 5)},
]


def selecao(slug, tabela):
    if slug == "cerbranorte":
        return [
            ("sc", "Figura 3   /   Inversor em BT, elemento de interrupção e proteções", [35], (98, 101, 545, 635)),
            ("sc", "Figura 13   /   Placa de advertência", [53], (100, 425, 548, 784)),
            ("sc", "Edição e requisitos de projeto", [2, 18, 23, 24, 25], None),
            ("sc", "Proteções, ajustes e variantes com inversor", [31, 34, 35, 36, 37, 38, 39, 40], None),
            ("sc", "Medição, EMUC, entrada e segurança", [49, 50, 51, 53], None),
            ("sc", "Sem inversor   /   Escopo distinto e aplicação do DSV", [41, 46], None),
            ("sc", "Solicitação de acesso, vistoria e responsabilidade", [54, 55, 56, 57, 65, 66, 67, 68], None),
        ]
    if slug == "cerim":
        return [
            ("sp", "Figura 1   /   Microgeração em BT com inversor", [50], (96, 103, 538, 637)),
            ("sp", "Figura 7   /   Sinalização e fixação", [64, 65], None),
            ("sp", "Edição, redes e projeto", [2, 29, 39, 40, 41], None),
            ("sp", "Proteções e ajustes   /   BT e MT com inversor", [46, 49, 50, 51, 52, 53], None),
            ("sp", "Medição, EMUC e DSV sem inversor", [54, 57, 60, 61, 62], None),
            ("sp", "Orçamento de conexão, vistoria e termos", [66, 67, 68, 69, 70, 71, 78, 79, 80], None),
            ("mt", "Referência de tensão primária   /   Fora do estudo de baixa tensão", [2, 91, 92, 93, 94, 95], None),
        ]
    if slug not in {record[0] for record in GRUPOS[1].values()}:
        raise ValueError("Cooperativa não vinculada à OTD")
    return [
        ("rs", "Anexo XVII   /   Prancha de projeto individual", [63], (134, 137, 666, 516)),
        ("rs", "Anexo XVII   /   Ampliação do circuito e das proteções", [63], (173, 197, 438, 424)),
        ("rs", "Anexo XVII   /   Situação, fotos de entrada e carimbo", [63], (455, 162, 655, 503)),
        ("rs", "Anexo V   /   Unifilar funcional, grupo B com medição direta", [34], (74, 112, 533, 765)),
        ("rs", "Anexo XII   /   Placa e critérios de fixação", [49], None),
        ("rs", "Edição, aplicação, entrada, proteção e exceções", [1, 5, 18, 19, 20, 21, 27, 28, 29, 47, 48], None),
        ("rs", "Projeto individual e caixa com múltiplas UCs   /   Originais", [63, 64], None),
        ("rs", "Dados fotovoltaicos e memorial técnico descritivo", [30, 56, 57, 58, 59, 60], None),
        ("rs", "Medição indireta em BT e MT e simbologia", [35, 36, 37, 38, 39], None),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--triar", action="store_true", help="Regerar PNGs dos seis PDFs antes dos cadernos.")
    if parser.parse_args().triar:
        from triar_paginas_unifilar import triage

        manifest = json.loads((DOCS / "download_lote_6.json").read_text(encoding="utf-8"))
        dest = DOCS / "candidatas/lote_6"
        review = json.loads((dest / "manifesto.json").read_text(encoding="utf-8"))
        confirmed = {d["sha256"]: {p["pagina"] for p in d["paginas"] if p.get("dpi") == 300}
                     for d in review["documentos"]}
        triage(manifest["arquivos_validos"], confirmed, output=dest)
    gerar_cadernos("lote_6", FONTES, GRUPOS, selecao)
