"""Recortes do lote 5. A UHENPAL fornece requisitos em texto e formulários."""
from caderno_norma import gerar_cadernos

FONTES = {
    "es": ("NT-ENG-003 rev. 02", "20bd017e5098327ce1dd3281991f127ead28e0a76dff4c9c4daa23f501e2451e"),
    "rs": ("Hidropan rev. 00", "2b200ac0680177581e543984ef85d84b9679db63bc3967eb94edf0f8795e17c7"),
    "ric": ("RIC 5ª edição", "003206db787d431264892767c51859546b91a655b3807fba909f61752577c61a"),
    "np": ("Nova Palma v. 03", "b732aec7209a63d2050ce78bf435104a6df921312bd04b304e925dddbf7f95eb"),
    "sc": ("DCELT v. 2.0", "83f4264920f3a6707a418b9cdf4b22be4684a6cac949f5850759d38cd1034877"),
}
GRUPOS = [
    {"ELFSM": ("elfsm", None)},
    {"Hidropan": ("hidropan", 11)},
    {"Nova Palma (UHENPAL)": ("nova-palma-uhenpal", None), "DCELT": ("dcelt", None)},
]
CAPITULOS = {
    "elfsm": [
        ("es", "Figura 03   /   Um inversor", [21], (115, 201, 479, 730)),
        ("es", "Figura 04   /   Dois inversores", [22], (108, 150, 478, 677)),
        ("es", "Proteção geral, seccionamento e placa de advertência", [16], None),
        ("es", "Edição, documentos do projeto e proteções", [1, 8, 9, 10, 14, 15], None),
        ("es", "Formulários e pranchas integrais", [18, 19, 20, 21, 22], None),
    ],
    "hidropan": [
        ("rs", "Anexo IV   /   Baixa tensão até 40 A", [24], (56, 89, 544, 662)),
        ("rs", "Anexo V   /   Baixa tensão acima de 40 A", [25], (56, 89, 544, 662)),
        ("rs", "Simbologia, caixa de entrada e placa", [26, 27, 28], None),
        ("rs", "Edição, ligação em BT e documentação", [2, 12, 13, 18, 20, 21], None),
        ("ric", "Regulamento de entrada   /   Edição e tabela 11", [2, 80], None),
        ("rs", "Conexão direta e média tensão   /   Fora do CAD", [29, 30, 31, 32], None),
    ],
    "nova-palma-uhenpal": [
        ("np", "Projeto e unifilar   /   Requisitos escritos, sem desenho padrão", [8, 9], None),
        ("np", "Entrada e proteções em BT   /   Itens 10 a 12", [10, 11], None),
        ("np", "Dados da instalação e formulários de solicitação", [15, 16, 17, 18, 19], None),
        ("np", "Versão, média tensão e data do documento", [1, 12, 13, 14], None),
    ],
    "dcelt": [
        ("sc", "Anexo 07   /   Diagrama 1 com inversor, rede identificada como Iguaçu", [29], (82, 250, 566, 642)),
        ("sc", "Anexo 06   /   Caixa, sinalização e padrão de entrada", [26, 27, 28], None),
        ("sc", "Edição, faixas de ligação, proteção e medição", [1, 12, 13, 14, 15, 18, 19], None),
        ("sc", "Fluxo, solicitação e vistoria", [21, 22, 23, 24, 25], None),
        ("sc", "Anexo 07   /   Diagramas integrais em BT e MT", [29, 30, 31, 32, 33, 34], None),
    ],
}


def selecao(slug, tabela):
    return CAPITULOS[slug]


if __name__ == "__main__":
    gerar_cadernos("lote_5", FONTES, GRUPOS, selecao, rotacoes={("es", 21): 90, ("es", 22): 90})
