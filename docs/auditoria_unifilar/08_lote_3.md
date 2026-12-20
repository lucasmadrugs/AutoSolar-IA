# Lote 3 · Enel, Light e EDP

**18/12/2026 · Simulações para revisão.** Seis distribuidoras, três geometrias de BT e seis cadernos Modelo Norma. Os 12 DXFs são adaptações `conforme_texto_norma`. A prancha A3, a simbologia de apoio e o carimbo são do AutoSolar. Nenhum DXF foi classificado como reprodução oficial. As páginas originais, com marcas e legendas, estão nos cadernos. O índice leva a cada recorte.

| Auditoria | Modelo Norma | 4,44 kWp | 11,70 kWp | Erros / reparos nos dois DXFs |
|---|---|---|---|---|
| [Enel SP](lotes/enel-sp_audit.md) | [14 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_enel_sp.pdf) | [DXF](previews/enel-sp/individual-bi.dxf) · [PDF](previews/enel-sp/individual-bi.pdf) · [PNG](previews/enel-sp/individual-bi.png) | [DXF](previews/enel-sp/individual-tri.dxf) · [PDF](previews/enel-sp/individual-tri.pdf) · [PNG](previews/enel-sp/individual-tri.png) | [0 / 0](previews/enel-sp/audit.json) |
| [Enel RJ](lotes/enel-rj_audit.md) | [14 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_enel_rj.pdf) | [DXF](previews/enel-rj/individual-bi.dxf) · [PDF](previews/enel-rj/individual-bi.pdf) · [PNG](previews/enel-rj/individual-bi.png) | [DXF](previews/enel-rj/individual-tri.dxf) · [PDF](previews/enel-rj/individual-tri.pdf) · [PNG](previews/enel-rj/individual-tri.png) | [0 / 0](previews/enel-rj/audit.json) |
| [Enel CE](lotes/enel-ce_audit.md) | [14 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_enel_ce.pdf) | [DXF](previews/enel-ce/individual-mono.dxf) · [PDF](previews/enel-ce/individual-mono.pdf) · [PNG](previews/enel-ce/individual-mono.png) | [DXF](previews/enel-ce/individual-tri.dxf) · [PDF](previews/enel-ce/individual-tri.pdf) · [PNG](previews/enel-ce/individual-tri.png) | [0 / 0](previews/enel-ce/audit.json) |
| [Light](lotes/light_audit.md) | [20 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_light.pdf) | [DXF](previews/light/individual-bi.dxf) · [PDF](previews/light/individual-bi.pdf) · [PNG](previews/light/individual-bi.png) | [DXF](previews/light/individual-tri.dxf) · [PDF](previews/light/individual-tri.pdf) · [PNG](previews/light/individual-tri.png) | [0 / 0](previews/light/audit.json) |
| [EDP SP](lotes/edp-sp_audit.md) | [12 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_edp_sp.pdf) | [DXF](previews/edp-sp/individual-bi.dxf) · [PDF](previews/edp-sp/individual-bi.pdf) · [PNG](previews/edp-sp/individual-bi.png) | [DXF](previews/edp-sp/individual-tri.dxf) · [PDF](previews/edp-sp/individual-tri.pdf) · [PNG](previews/edp-sp/individual-tri.png) | [0 / 0](previews/edp-sp/audit.json) |
| [EDP ES](lotes/edp-es_audit.md) | [12 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_edp_es.pdf) | [DXF](previews/edp-es/individual-mono.dxf) · [PDF](previews/edp-es/individual-mono.pdf) · [PNG](previews/edp-es/individual-mono.png) | [DXF](previews/edp-es/individual-tri.dxf) · [PDF](previews/edp-es/individual-tri.pdf) · [PNG](previews/edp-es/individual-tri.png) | [0 / 0](previews/edp-es/audit.json) |

## Documentos e decisões

O acesso de leitura retornou 66 distribuidoras, 673 registros (338 com anexo e 335 sem), 66 regras, 55 registros de equipamentos e 118 objetos no bucket privado. Nenhuma escrita remota. No lote, 81 registros geraram 55 vínculos com 35 arquivos distintos por SHA-256. São 33 PDFs com 1.108 páginas e dois XLSM da Light, verificados sem executar macros. Os 26 registros sem anexo incluem portais e referências a modelos incorporados aos PDFs.

[Arquivos, URLs e tentativas](download_lote_3.json) · [Triagem de páginas](candidatas/lote_3/manifesto.json) · [Recortes e hashes](modelo_norma_lote_3.json) · [Fila manual](fila_download_manual.md)

As 20 consultas públicas falharam no túnel do proxy com 403, inclusive na repetição. Nenhuma vigência foi revalidada na web. As URLs abaixo são as cadastradas. A identificação foi lida nos PDFs do acervo privado em 18/12/2026. Os recortes preservam os elementos gráficos dos originais. Foram selecionadas 246 páginas para referência, com as páginas dos cadernos renderizadas a 300 DPI.

| Documento | Origem | Revisão ou edição | Uso e ressalvas |
|---|---|---|---|
| [GRI-EDBR-CNC-GRI-0005](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) | Supabase | 05 · 30/07/2024 | Mesmo hash para SP, RJ e CE. A p. 2 confirma a abrangência. A URL termina em 3.0. O CNC do CE de 02/04/2024 e a versão de 24/11/2023 são anteriores. |
| [NT-GD-BT](https://www.light.com.br/SitePages/page-downloads.aspx) | Supabase, sem URL direta | Julho/2026 | Light p. 4 substitui as anteriores, incluindo a IT de 2024. Figura 3 p. 29. |
| NT-GD-MT | Supabase, sem URL direta | Outubro/2026 | Light pp. 33–35 apenas como referência de média tensão. |
| [RECON-BT](https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/RECON-BT%202026.pdf) | Supabase | Janeiro/2026 | Light tabela 7.3 pp. 158–159 e exemplos pp. 162–166. |
| [Entrada individual](https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/MODELO%20DE%20PROJETO%20LIGHT%20(INDIVIDUAL).pdf) e coletiva | Supabase | Sem revisão confirmada | Pranchas avulsas Light, uma página cada. A coletiva não tem URL direta. |
| [PT.DT.PDN.00059](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) | Supabase | 08 · início 14/04/2026 | Fim condicionado. SP e ES compartilham a norma. Tabela 001 p. 15 e desenho 002 p. 20. |
| [PT.DT.PDN.00058](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00058_V8.pdf) | Supabase | 08 · início 16/08/2024 | Média tensão. SP pp. 22–23, ES pp. 24–25. |

## Limites de aplicação

- Ensaios de 8 × 555 Wp e 20 × 585 Wp. A primeira ligação é fase e neutro em Enel CE e EDP ES, bifásica nas demais. A segunda é trifásica em todas. A referência de 40 A na entrada é uma hipótese de ensaio. Os valores do circuito FV vêm do dimensionamento em Python.
- A Enel apresenta DSV na forma sem inversor. A Light o dispensa no cenário simulado. Para EDP ES, a rede trifásica de referência passou para 380/220 V, sem alterar a fórmula de cálculo nem redimensionar projetos salvos. Para cada endereço confirmar tensão local e ligação da UC.
- Placas ilustrativas. Enel requer esclarecimento sobre material e dimensões, Light sobre a numeração da figura e fonte de fabricação. EDP pede três placas com endereço real. Nenhuma prova contém dados reais de cliente ou responsável técnico.
- O Modelo Universal continua disponível para cenários fora das fichas. A Biblioteca local soma 20 cadernos e o gerador tem 24 adaptações em BT. Os 201 itens são 67 padrões em três modos de geração, sem equivalência com o número de desenhos oficiais.

## Verificações

As 12 provas passaram por leitura do DXF, ezdxf.audit(), checagem de campos e margens, renderização e inspeção visual. Zero erros, reparos, marcadores proibidos, interseções estimadas entre textos ou estouros de coluna. As seis placas foram medidas nos PDFs. A detecção de caixas de texto não substitui a revisão de engenharia.

Na seleção ampliada de testes, 89 passaram e dois casos anteriores falharam. A Cemig espera “ND 5.30” e a referência cadastrada contém “ND-5.30”. Para a usina comercial da Celesc, a tensão de circuito aberto corrigida retornou 1.050,1 V frente ao teto de 1.000 V do teste. Revisar esse caso antes de usar o dimensionamento. Nenhum dos dois integra as provas deste lote.
