"""Recortes de BT por rede estudada, modelos gerais de GD e referências de MT."""
from caderno_norma import gerar_cadernos

FONTES = {
    "gd": ("NT.00020.EQTL rev. 07", "0603693227007d4677dc810d3cdd4a6500acddc278ecbcb27dfb2fc3d3f8c26b"),
    "bt": ("NT.00001.EQTL rev. 09", "30106bcc10b5317d56f89a92c1ba8c36e9a67e5040ae1b33d09a8e8e7ac7a0b8"),
    "mem": ("Anexo III rev. 07", "7ddc73bc871889700300ae95ddeb6d63e1148d75fc0927623bdb16b0567cf68d"),
    "mt": ("NT.00002.EQTL rev. 10", "6b00802f85fe12943d6d194ae517c656f72d85431406776843c25bafa2d87f32"),
}
GRUPOS = [
    {"Equatorial GO": ("equatorial-go", 1), "Equatorial PA": ("equatorial-pa", 2),
     "Equatorial MA": ("equatorial-ma", 1), "Equatorial PI": ("equatorial-pi", 1)},
    {"Equatorial AL": ("equatorial-al", 1), "CEEE Equatorial": ("ceee-equatorial", 2),
     "Equatorial AP": ("equatorial-ap", 2)},
]


def selecao(slug, tabela):
    entrada = [29, 30] if tabela == 1 else [31, 32]
    if slug == "ceee-equatorial":
        entrada.extend([39, 40, 54])
    return [
        ("gd", "Figura 5   /   BT com inversor, legenda e detalhe 1", [58], (64, 156, 535, 765)),
        ("gd", "Desenho 2   /   Diagrama de blocos", [87], (66, 155, 536, 305)),
        ("gd", "Planta, blocos e variantes de controle ou armazenamento", [86, 87, 88], None),
        ("gd", "Sinalização, DSV e alternativas de conexão em BT", [52, 53, 57, 58, 59, 60], None),
        ("gd", "Documentação, potência disponível, rede e proteções", [
            28, 29, 30, 31, 44, 45, 46, 47, 48, 49, 81, 82, 83, 84, 85,
        ], None),
        ("bt", f"Tabela {tabela}   /   Rede estudada, proteção e padrão de entrada",
         [19, 20, *entrada, 24, 25, 26, 27, 48, 59, 60, 73, 74], None),
        ("mem", "Memorial   /   Dados, dimensionamento e anexos", list(range(5, 12)), None),
        ("gd", "Formulários   /   Referências gráficas dos anexos", [*range(69, 77), 79, 80], None),
        ("gd", "Média tensão   /   Figuras 8 a 13, com e sem inversores", [62, 63, 64, 66, 67, 68], None),
        ("mt", "Média tensão   /   Relés e subestações compartilhadas", [212, 213, 214, 215, 221], None),
    ]


if __name__ == "__main__":
    gerar_cadernos("lote_4", FONTES, GRUPOS, selecao)
