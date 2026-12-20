# RGE Sul Distribuidora de Energia S.A. (Grupo CPFL)

**ENER-15303-2025-RE-NOR** v13.0, publicada em 22/12/2025. [URL do cadastro](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf). SHA-256 `f73816e28d8e39b06b1b6d2d7fc306c5b7a676e17178d71754a47fd50703c21f`.

**DIST-13-2025-RE-NOR** v44.0, publicada em 04/08/2025. [URL do cadastro](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf). SHA-256 `f3f9516efa2a48a9081878dc351e9fab6bb84512c91c87d2101ff0033e98d17a`.

Origem `supabase` em 2026-12-18. A data e a versão são as dos PDFs. A vigência atual depende de confirmação nos portais. [Pendências](../fila_download_manual.md).

**Resultado** · `conforme_texto_norma`. O desenho funcional adapta as exigências de BT. O carimbo, quadros e folha A3 são escolhas do AutoSolar. A ficha de projeto é [específica para este ID](../../../specs/unifilar/rge-sul.json).

## Comparação com o gerador anterior

A coluna de status avalia o Universal antes das alterações. As seções sem outro código referem-se a ENER-15303-2025-RE-NOR.

| Requisito | Exigência da norma (código, seção, página) | Modelo atual | Status | Ajuste |
|---|---|---|---|---|
| Abrangência | §2.1 p. 2, distribuidoras do grupo. Anexo B.3, notas 1 e 2 p. 49, BT com padrão da norma 13 | Universal com identificação por regra | Divergente | Entrada própria do grupo, limitada à medição direta BT. |
| Esquema funcional | §§6.16–6.17 pp. 33–34 e B.1 p. 47. Rede, medição bidirecional, disjuntor, derivação de cargas, proteção FV, inversor e gerador | Topologia horizontal compartilhada | Divergente | Ordem vertical do B.1, com derivação de cargas e DPS. Retificador apenas para geração em CA, inaplicável ao gerador CC. |
| Informações de projeto | §6.8.3 pp. 10–11 e cartilha p. 16. Identificar geração, cabos, medição, proteção, inversor e carga | Valores do dimensionamento e identificação de equipamentos | OK | Quadro de módulos e inversor, ramais CC/CA, correntes, disjuntor FV e strings por MPPT. Proteção geral depende da UC. |
| Sinalização | Anexo C p. 50. Placa de 13 × 13 cm, rebites na tampa da caixa do medidor e pontos adicionais conforme a conexão | Texto geral de advertência | Ausente | Detalhe indicativo com proporções e inscrição da placa, verificação de fixação. |
| Entrada e limites | Anexo H pp. 56–57. DIST-13-2025-RE-NOR §§6.3–6.4 pp. 12–13. Conferir categoria, local e tensões | Tensão da engine sem nota de campo | Ausente | Consultar a RGE para confirmar a tensão disponível no local. |
| MT e redução de injeção | Anexo B.2 p. 48 e Anexo I pp. 58–63, outras modalidades | Fora da prova | N/A | Não aplicar o arranjo BT a essas modalidades. |

## Inspeção e provas

A página 47 mostra o arranjo funcional, e a 50, a placa quadrada. A cartilha do acervo tem 26 páginas, portanto não sustenta a referência histórica às páginas 29–31.

O script classificou os PDFs por SHA-256, com PNGs de triagem a 150 DPI e páginas selecionadas a 300 DPI. O desenho usa grandezas da engine existente e dados de entrada simulados. A conferência dos campos do DXF considera dados de referência em memória, sem CPF, RT, ART ou endereço fictícios. O cadastro do padrão real, a coordenação das proteções e a documentação de responsabilidade técnica precisam de revisão antes de uso em obra.

| Potência | Ligação | Provas | [Erros / reparos](../previews/rge-sul/audit.json) |
|---|---|---|---|
| 4.44 kWp | Bifásico | [DXF](../previews/rge-sul/individual-bi.dxf) · [PDF](../previews/rge-sul/individual-bi.pdf) · [PNG](../previews/rge-sul/individual-bi.png) | 0 / 0 |
| 11.70 kWp | Trifásico | [DXF](../previews/rge-sul/individual-tri.dxf) · [PDF](../previews/rge-sul/individual-tri.pdf) · [PNG](../previews/rge-sul/individual-tri.png) | 0 / 0 |

Nenhum marcador proibido, texto sobreposto ou estouro das colunas do carimbo foi detectado nas duas provas. O resultado de CAD não substitui a validação pelo responsável técnico.

## Correções verificadas em 18/12/2026

GED 13 v44.0 §§6.12.1–2 pp. 31–33, desenho 14 p. 70 e tabelas 1B/1C pp. 83–84. DPS de entrada tipo II, 275 V, em compartimento de proteção separado da medição, com ligação ao BEP/PE. A nota da p. 32 permite 275 V nas duas classes de rede. Conferir proteção interna, indicador, coordenação, condutores e distância no local. O DPS do inversor continua independente. GED 15303 v13.0 §6.14 p. 30 e Anexo C p. 50 exigem no mínimo duas placas de 130 × 130 mm, com gravação indelével. Uma na tampa com rebites e outra no ponto de entrega, observando locais adicionais. Verificar categoria e fases conforme Anexo H pp. 56–57.

RGE, GED 13 §6.3 p. 12. O caso bifásico só simula rede 127/220 V em área de exceção de Canoas, General Câmara, Nova Santa Rita ou São Leopoldo. Confirmar a tensão com a RGE. Não aplicar o caso bifásico de 220 V entre fases à rede 220/380 V.

[Placa para impressão em tamanho real](../previews/rge-sul/placa.pdf) · A4 paisagem, escala 100%.

| Ensaio | Categoria | Rede FN/FF | Fases | Comparação | DJ FV |
|---|---|---|---|---|---|
| Bifásico | B1 | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 63 A do DJ geral | Disjuntor DIN 25A — Curva C — Bipolar (2P) (6 kA) |
| Trifásico | C7 | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | Disjuntor DIN 32A — Curva C — Tripolar (3P) (6 kA) |

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_rge_sul.pdf) · [Mapa dos recortes](../modelo_norma_cpfl.json)
