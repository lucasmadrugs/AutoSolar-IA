# Lote 5 · Estaduais e regionais

Conferência de 19/12/2026 UTC, em três grupos de seis. Dos 18 cadastros, 14 ficaram sem fonte aplicável. Há três cadernos com figuras de conexão e um de requisitos escritos. Os oito desenhos são simulações do AutoSolar em A3 com um inversor string e medição direta. Nenhum reproduz integralmente um modelo oficial ou foi liberado para protocolo. As quatro adaptações ficam restritas às simulações da Biblioteca. Projetos reais mantêm a base Universal com aviso.

| Lote e auditoria | Modelo Norma | 4,44 kWp | 11,70 kWp | Erros / reparos DXF |
|---|---|---|---|---|
| 5A · [ELFSM](lotes/elfsm_audit.md) | [15 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_elfsm.pdf) | [DXF](previews/elfsm/individual-bi.dxf) · [PDF](previews/elfsm/individual-bi.pdf) · [PNG](previews/elfsm/individual-bi.png) | [DXF](previews/elfsm/individual-tri.dxf) · [PDF](previews/elfsm/individual-tri.pdf) · [PNG](previews/elfsm/individual-tri.png) | [0 / 0](previews/elfsm/audit.json) |
| 5B · [Hidropan](lotes/hidropan_audit.md) | [18 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_hidropan.pdf) | [DXF](previews/hidropan/individual-mono.dxf) · [PDF](previews/hidropan/individual-mono.pdf) · [PNG](previews/hidropan/individual-mono.png) | [DXF](previews/hidropan/individual-tri.dxf) · [PDF](previews/hidropan/individual-tri.pdf) · [PNG](previews/hidropan/individual-tri.png) | [0 / 0](previews/hidropan/audit.json) |
| 5C · [Nova Palma (UHENPAL)](lotes/nova-palma-uhenpal_audit.md) | [14 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_nova_palma_uhenpal.pdf) | [DXF](previews/nova-palma-uhenpal/individual-mono.dxf) · [PDF](previews/nova-palma-uhenpal/individual-mono.pdf) · [PNG](previews/nova-palma-uhenpal/individual-mono.png) | [DXF](previews/nova-palma-uhenpal/individual-tri.dxf) · [PDF](previews/nova-palma-uhenpal/individual-tri.pdf) · [PNG](previews/nova-palma-uhenpal/individual-tri.png) | [0 / 0](previews/nova-palma-uhenpal/audit.json) |
| 5C · [DCELT](lotes/dcelt_audit.md) | [23 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_dcelt.pdf) | [DXF](previews/dcelt/individual-mono.dxf) · [PDF](previews/dcelt/individual-mono.pdf) · [PNG](previews/dcelt/individual-mono.png) | [DXF](previews/dcelt/individual-tri.dxf) · [PDF](previews/dcelt/individual-tri.pdf) · [PNG](previews/dcelt/individual-tri.png) | [0 / 0](previews/dcelt/audit.json) |

## Documentos

Consulta ao Supabase somente para leitura. O bucket privado tinha 118 objetos. Das 673 referências de normas, 338 tinham anexo. As 18 distribuidoras somavam 144 registros, 13 vínculos e nove PDFs distintos (445 páginas). A triagem por SHA-256 e a leitura visual dos desenhos incluíram páginas a 300 DPI. Foram recusadas 41 consultas públicas, 39 pelo proxy HTTPS e duas por HTTP 403. Não foi possível verificar edições mais recentes na web.

| Cadastro e URL de origem | Revisão ou data inscrita | Páginas | Escopo |
|---|---|---|---|
| [elfsm](https://portal.elfsm.com.br/wp-content/uploads/2024/02/NT-ENG-003-NORMA_GERACAODISTRIBUIDA_VS_2022_V4.pdf) | 02 · dezembro/2022 | 22 | ELFSM. Figuras 03 e 04, um e dois inversores em BT. |
| [eletrocar](https://www.eletrocar.com.br/upload/biblioteca/biblioteca_242_20240809152742_1723228062.pdf) | Sem revisão identificada · 23/07/2024 | 4 | REH ANEEL 3.354. Formulário de orçamento e termo de aceite, sem unifilar. |
| [hidropan](https://www.hidropan.com.br/wp-content/uploads/2020/03/NormaMicroMiniGeracaoHid2013.pdf) | 00 · janeiro/2013 | 32 | Hidropan, 1ª edição. Conexão BT e MT. |
| [hidropan](https://www.hidropan.com.br/wp-content/uploads/2016/06/RIC-2014.pdf) | 5ª edição · agosto/2014 | 145 | RIC de BT da Hidropan, tabela 11, p. 80. |
| [nova-palma-uhenpal](http://www.novapalmaenergia.com.br/GD3.pdf) | 03 · 01/08/2019 | 20 | Nova Palma. Requisitos em texto e formulários, sem unifilar gráfico. |
| [efljc](https://ceprag.com.br/files/geracao/feco-g-03.pdf) | 01/26 · início de vigência em 12/02/2026 | 80 | CEPRAG, conforme capa e p. 2. Não comprova aplicação à EFLJC. |
| [efljc](https://joaocesa.com.br/uploads/Formul%C3%A1rio_Microgera%C3%A7%C3%A3o_Distribu%C3%ADda_com_Pot%C3%AAncia_Igual_ou_Inferior_a_10_kW.pdf) | Sem revisão identificada · sem data confirmada | 1 | Formulário da João Cesa para microgeração até 10 kW, sem unifilar. |
| [efljc](https://joaocesa.com.br/uploads/FECO_D_04_-_Entrada_Consumidora_de_Baixa_Tens%C3%A3o_-_JO%C3%83O_CESA.pdf) | 02/09 · início de vigência em 01/10/2010 | 107 | FECO-D-04. Entrada BT, não estabelece o modelo de GD da EFLJC. |
| [dcelt](https://www.dcelt.com.br/assets/files/Normas-Tecnicas-de-Mini-e-Microgeracao-Distribuida-Versao-2.pdf) | 2.0 · outubro/2019 | 34 | DCELT, anexos 06 e 07. O desenho 1 identifica Iguaçu Energia. |

## Pendências para a próxima revisão

[Amazonas Energia](lotes/amazonas-energia_audit.md) · [Roraima Energia](lotes/roraima-energia_audit.md) · [DMED](lotes/dmed_audit.md) · [Sulgipe](lotes/sulgipe_audit.md) · [CHESP](lotes/chesp_audit.md) · [Cocel](lotes/cocel_audit.md) · [Forcel](lotes/forcel_audit.md) · [Eletrocar](lotes/eletrocar_audit.md) · [Demei](lotes/demei_audit.md) · [Mux Energia](lotes/mux-energia_audit.md) · [CFLO (Energisa)](lotes/cflo-energisa_audit.md) · [EFLJC](lotes/efljc_audit.md) · [EFLUL](lotes/eflul_audit.md) · [Ienergia](lotes/ienergia_audit.md)

Na ELFSM, a revisão 02 da capa prevalece sobre o V4 do nome do arquivo. A posição do geral na figura 03 diverge do §9.6. Na Hidropan, verificar as edições de 2013 e 2014 e o seccionamento. Na Nova Palma, confirmar o RIC e o tratamento da chave e da caixa. Na DCELT, confirmar a referência a Iguaçu Energia no diagrama e a exigência de DSV diante do §11.2.

[Lista de envio por empresa](fila_download_manual.md) · [URLs, erros e hashes](download_lote_5.json) · [Triagem](candidatas/lote_5/manifesto.json) · [Mapa dos recortes](modelo_norma_lote_5.json)

## Validação local

Os oito DXFs passaram sem erros ou reparos, interseções estimadas de textos, estouros de coluna ou marcadores proibidos. Três placas de 250 × 180 mm. Não foi atribuída dimensão de placa à Nova Palma. Na suíte ampliada, 115 testes passaram e dois falharam fora deste lote. O teste da Cemig busca ND 5.30 e recebe ND-5.30. O cenário Celesc-DIS calcula Voc corrigida de 1.050,1 V ante 1.000 V esperados no teste. Ambas as divergências ficam para revisão. Nenhuma alteração no dimensionamento, no banco ou no armazenamento remoto.
