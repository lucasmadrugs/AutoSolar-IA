"""Cadernos regionais a partir do acervo validado, sem baixar ou publicar originais."""
from caderno_norma import gerar_cadernos

# Revisões lidas no corpo dos documentos. As pranchas avulsas não declaram revisão.
FONTES = {
    "enel": ("GRI-EDBR-CNC-GRI-0005 v05", "aa2bbd9dba348e852d5bcfc403115358e38586bad0f5134099fc92e49cc742b9"),
    "light": ("NT-GD-BT jul/2026", "00af6a187e5f164ad760c38127268e8ee8fd43864b9b9fed5cff1a8f5618bede"),
    "mt": ("NT-GD-MT out/2026", "92e23c00821ed6bd6b967812597aed2988e70fa7a1bb1b037a698f28ba313fcd"),
    "recon": ("RECON-BT jan/2026", "2cd9ac9ad30b3d7da0b5b074203812764032b3e3afaf492431f3e1a507e6aec4"),
    "individual": ("Light individual", "d62edc42d65b7e2d5d1c8b58d119c13d07cc992e8b3721a69f79fd357e158c5c"),
    "coletivo": ("Light coletivo", "fbe9ee68d40ac696d886d10a681b28fe5a2fe768bab49f81e9a8e46ed4c5cb6d"),
    "edp": ("PT.DT.PDN.00059 v08", "9bd378103cb021763857e11e1ba58add15417c5fc4332732bbbfa0e1fc2c816e"),
    "media": ("PT.DT.PDN.00058 v08", "342e1547beac781c770d8e42031a2908d05d403b88d961829a531551fe6e9f07"),
}
REGIOES = {
    "Enel SP": ("enel-sp", 5), "Enel RJ": ("enel-rj", 3), "Enel CE": ("enel-ce", 4),
    "Light": ("light", 2), "EDP SP": ("edp-sp", 1), "EDP ES": ("edp-es", 1),
}


def selecao(slug, tabela):
    if slug.startswith("enel-"):
        return [
            ("enel", "Forma 1   /   Com inversor", [44], (54, 163, 545, 380)),
            ("enel", "Desenho 01   /   Formas 1 e 2, legenda e notas", [44], None),
            ("enel", f"Tabela {tabela}   /   Potência disponibilizada e tensão local", [18, 19], None),
            ("enel", "Seccionamento e proteções", [29, 33], None),
            ("enel", "Sinalização de segurança", [39, 40], None),
            ("enel", "Desenho 03   /   Padrão de medição em BT", [48, 49], None),
            ("enel", "Outras configurações   /   Baterias em BT, MT e baterias em MT", [45, 46, 47], None),
        ]
    if slug == "light":
        return [
            ("light", "Figura 3   /   Conexão por inversor e notas", [29], (35, 78, 562, 782)),
            ("light", "Edição, tabela 2 e figura 3 na íntegra", [4, 28, 29], None),
            ("light", "Sinalização   /   Figura 6 na legenda", [43], None),
            ("recon", "Tabela 7.3   /   Atendimento individual", [158, 159], None),
            ("recon", "Entrada individual aérea   /   Exemplos e vistas", list(range(162, 167)), None),
            ("individual", "Prancha avulsa   /   Entrada individual", [1], None),
            ("coletivo", "Prancha avulsa   /   Entrada coletiva", [1], None),
            ("light", "Outras configurações   /   Controle de exportação e geração sem inversor", [22, 30], None),
            ("mt", "Média tensão   /   Proteção e esquemas de conexão", [33, 34, 35], None),
        ]
    mt = [22, 23] if slug == "edp-sp" else [24, 25]
    return [
        ("edp", "Desenho 002   /   Conexão com inversor", [20], (85, 170, 510, 680)),
        ("edp", "Desenhos 001 e 002   /   Entrada e unifilar na íntegra", [19, 20], None),
        ("edp", "Tabelas 001 e 002   /   Tensões e requisitos de interface", [15], None),
        ("edp", "Proteção, anti-ilhamento e sinalização", [9, 12, 13], None),
        ("edp", "Desenho 004   /   Placa de advertência em BT", [22], None),
        ("media", f"Média tensão   /   15 kV em {slug[-2:].upper()}, configurações 1 e 2", mt, None),
        ("media", "Média tensão   /   Placa de advertência", [26], None),
    ]


if __name__ == "__main__":
    gerar_cadernos("lote_3", FONTES, [REGIOES], selecao)
