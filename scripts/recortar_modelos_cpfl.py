"""Complemento das quatro auditorias CPFL existentes, sem refazer o CAD."""
from caderno_norma import gerar_cadernos

FONTES = {
    "gd": ("GED 15303 v. 13.0", "f73816e28d8e39b06b1b6d2d7fc306c5b7a676e17178d71754a47fd50703c21f"),
    "bt": ("GED 13 v. 44.0", "f3f9516efa2a48a9081878dc351e9fab6bb84512c91c87d2101ff0033e98d17a"),
}
GRUPOS = [{"CPFL Paulista": ("cpfl-paulista", None), "CPFL Piratininga": ("cpfl-piratininga", None),
           "CPFL Santa Cruz": ("cpfl-santa-cruz", None), "RGE Sul": ("rge-sul", None)}]


def selecao(slug, tabela):
    return [
        ("gd", "Anexo B.1   /   Unifilar funcional da rede secundária", [47], (62, 140, 542, 738)),
        ("gd", "Anexo C   /   Placa e condições de fixação", [50], (62, 140, 542, 738)),
        ("gd", "Anexo B   /   BT, MT e notas de aplicação", [47, 48, 49], None),
        ("gd", "Aplicação, documentos, sinalização e conexão", [2, 10, 11, 30, 33, 34], None),
        ("gd", "Anexo H   /   Limitação por categoria de ligação", [56, 57], None),
        ("bt", "Fornecimento   /   Tensão, DPS de entrada e categorias", [12, 13, 31, 32, 33, 70, 83, 84], None),
    ]


if __name__ == "__main__":
    gerar_cadernos("cpfl", FONTES, GRUPOS, selecao)
