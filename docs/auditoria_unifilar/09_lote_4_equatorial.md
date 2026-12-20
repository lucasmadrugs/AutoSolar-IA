# Grupo Equatorial · 19/12/2026

**Sete distribuidoras, uma topologia compartilhada, 14 estudos em DXF.** As sete cópias da NT.00020.EQTL rev. 07 têm o mesmo SHA-256. A norma fornece os desenhos de referência. Cada ficha aplica a rede selecionada, a tabela de entrada e os fusos UTM da área. Os cadernos Modelo Norma preservam os recortes originais. A prancha de estudo usa carimbo AutoSolar, classificada como `conforme_texto_norma` no escopo da figura 5 e do desenho 2, com pendências antes do protocolo.

| Sublote e auditoria | Modelo Norma | 4,44 kWp | 11,70 kWp | Erros / reparos DXF |
|---|---|---|---|---|
| 4A · [Equatorial GO](lotes/equatorial-go_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_go.pdf) | [DXF](previews/equatorial-go/individual-mono.dxf) · [PDF](previews/equatorial-go/individual-mono.pdf) · [PNG](previews/equatorial-go/individual-mono.png) | [DXF](previews/equatorial-go/individual-tri.dxf) · [PDF](previews/equatorial-go/individual-tri.pdf) · [PNG](previews/equatorial-go/individual-tri.png) | [0 / 0](previews/equatorial-go/audit.json) |
| 4A · [Equatorial PA](lotes/equatorial-pa_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_pa.pdf) | [DXF](previews/equatorial-pa/individual-bi.dxf) · [PDF](previews/equatorial-pa/individual-bi.pdf) · [PNG](previews/equatorial-pa/individual-bi.png) | [DXF](previews/equatorial-pa/individual-tri.dxf) · [PDF](previews/equatorial-pa/individual-tri.pdf) · [PNG](previews/equatorial-pa/individual-tri.png) | [0 / 0](previews/equatorial-pa/audit.json) |
| 4A · [Equatorial MA](lotes/equatorial-ma_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_ma.pdf) | [DXF](previews/equatorial-ma/individual-mono.dxf) · [PDF](previews/equatorial-ma/individual-mono.pdf) · [PNG](previews/equatorial-ma/individual-mono.png) | [DXF](previews/equatorial-ma/individual-tri.dxf) · [PDF](previews/equatorial-ma/individual-tri.pdf) · [PNG](previews/equatorial-ma/individual-tri.png) | [0 / 0](previews/equatorial-ma/audit.json) |
| 4A · [Equatorial PI](lotes/equatorial-pi_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_pi.pdf) | [DXF](previews/equatorial-pi/individual-mono.dxf) · [PDF](previews/equatorial-pi/individual-mono.pdf) · [PNG](previews/equatorial-pi/individual-mono.png) | [DXF](previews/equatorial-pi/individual-tri.dxf) · [PDF](previews/equatorial-pi/individual-tri.pdf) · [PNG](previews/equatorial-pi/individual-tri.png) | [0 / 0](previews/equatorial-pi/audit.json) |
| 4B · [Equatorial AL](lotes/equatorial-al_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_al.pdf) | [DXF](previews/equatorial-al/individual-mono.dxf) · [PDF](previews/equatorial-al/individual-mono.pdf) · [PNG](previews/equatorial-al/individual-mono.png) | [DXF](previews/equatorial-al/individual-tri.dxf) · [PDF](previews/equatorial-al/individual-tri.pdf) · [PNG](previews/equatorial-al/individual-tri.png) | [0 / 0](previews/equatorial-al/audit.json) |
| 4B · [CEEE Equatorial](lotes/ceee-equatorial_audit.md) | [71 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_ceee_equatorial.pdf) | [DXF](previews/ceee-equatorial/individual-bi.dxf) · [PDF](previews/ceee-equatorial/individual-bi.pdf) · [PNG](previews/ceee-equatorial/individual-bi.png) | [DXF](previews/ceee-equatorial/individual-tri.dxf) · [PDF](previews/ceee-equatorial/individual-tri.pdf) · [PNG](previews/ceee-equatorial/individual-tri.png) | [0 / 0](previews/ceee-equatorial/audit.json) |
| 4B · [Equatorial AP](lotes/equatorial-ap_audit.md) | [68 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_ap.pdf) | [DXF](previews/equatorial-ap/individual-bi.dxf) · [PDF](previews/equatorial-ap/individual-bi.pdf) · [PNG](previews/equatorial-ap/individual-bi.png) | [DXF](previews/equatorial-ap/individual-tri.dxf) · [PDF](previews/equatorial-ap/individual-tri.pdf) · [PNG](previews/equatorial-ap/individual-tri.png) | [0 / 0](previews/equatorial-ap/audit.json) |

## Passo 0 em leitura

| Indicador | Esperado | Encontrado |
|---|---|---|
| Concessionárias e regras | 66 e 66 | 66 e 66 |
| Documentos de normas | 673 | 673 |
| Com anexo e sem anexo | 338 e 335 | 338 e 335 |
| Documentos de equipamentos | 55 | 55, excluídos da triagem |
| Storage privado | 118 arquivos, cerca de 268,76 MB | Privado, 118 arquivos, 268.761.588 bytes |

Os dados vieram das visões de auditoria e do Storage em leitura. Nenhuma escrita remota. Os 64 registros da Equatorial incluem 43 anexos associados a sete arquivos únicos, seis PDFs com 537 páginas e um XLSX. Dos 21 registros sem anexo, sete apontam para o portal, sete para o desenho incorporado à norma e sete para procuração. Os originais permaneceram no cache ignorado pelo Git.

[Manifesto dos arquivos e tentativas públicas](download_lote_4.json) · [Triagem](candidatas/lote_4/manifesto.json) · [Relação dos recortes](modelo_norma_lote_4.json) · [Fila manual](fila_download_manual.md)

Foram renderizadas 106 páginas candidatas. As 70 páginas físicas utilizadas nos cadernos passaram pela renderização a 300 DPI. O SHA-256 evita repetir a triagem nas subsidiárias. As 12 URLs públicas cadastradas foram consultadas e o proxy respondeu com erro 403 nas duas tentativas. A vigência atual nos portais continua sem confirmação.

## Fontes do Supabase

| Documento e endereço cadastrado | Revisão lida | Aplicação |
|---|---|---|
| [NT.00020.EQTL](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) | 07 de 27/10/2026, homologada em 30/10/2026 | Páginas 29, 57–58, 81 e 87. O documento abrange os sete estados, identificados também nas pp. 30–31 e 77. |
| [Anexo III](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) | 07 de 27/10/2026 | Memorial de BT, pp. 5–11. O modelo de blocos está na p. 87 da norma principal. |
| [NT.00001.EQTL](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) | 09, homologada em 22/05/2025 | Link do portal cadastrado, sem URL direta. Tabelas 1 e 2, pp. 29–32. CEEE, tabela 8, pp. 39–40. |
| NT.00002.EQTL | 10, homologada em 29/05/2025 | Sem URL direta. Relés e compartilhamento de subestações em MT, páginas físicas 212–215 e 221. |
| [NT.00020.EQTL anterior da CEEE](https://ceee.equatorialenergia.com.br/wp-content/uploads/2026/01/NT.00020.EQTL-06-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) | 06, homologada em 26/12/2025 | Histórico. A URL de janeiro de 2026 não é a data de homologação. |
| [Nota Técnica 001/2025](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) | 00, publicada em 16/01/2025 | Na p. 5 informa que não alterou os desenhos. O Anexo VI da rev. 07 trata da atualização do rateio. |
| [Planilha do acervo](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) | 06 de 04/11/2025 | Inspeção do XML, sem execução. Indica Anexo I, Grupo B. Obter anexos editáveis I e II da revisão 07. |

## Escopo técnico

- Subgrupo 4A com GO, PA, MA e PI. Subgrupo 4B com AL, CEEE e AP. Rede urbana radial com medição direta, geração local e um inversor string. Sem transformador de acoplamento, baterias ou controle de exportação. Os demais cenários gráficos são referências de consulta.
- Os estudos de 4,44 e 11,70 kWp simulam 8 × 555 Wp e 20 × 585 Wp. Em GO, MA, PI e AL, a referência é 220/380 V fase-neutro/fase-fase. Em PA, AP e no cenário escolhido para RS, 127/220 V. A referência municipal indicada no texto da NT.00001 é a tabela 12, mas a lista está efetivamente na tabela 8. A tabela 12 da p. 54 trata da haste.
- A placa tem 25 × 18 cm, conforme a figura 3 e o Anexo III. O §6.1.9 cita mínimo de 1 mm. A página 53 e o memorial indicam 2 mm, valor adotado para a especificação. A p. 53 remete à figura 10, que mostra uma conexão em MT. Conferir a edição com a distribuidora. A prova utiliza Liberation Sans, a fabricação pede Arial Black.
- A potência disponível em kW requer o fator de potência da instalação. O dossiê sinaliza a estimativa para FP unitário. D1 representa uma entrada simulada e D4 vem da engine. Faltam dados para fechar D2, D3, D5, cargas, fusíveis, DPS do quadro, aterramento e funções do inversor. São estudos para conferência do RT, sem dados reais de clientes, registros ou assinaturas. Não protocolar como projetos finalizados.

## Testes e pendências

14 DXFs AC1021 (AutoCAD 2007) e PDFs A3. Nenhum erro ou reparo no ezdxf.audit(), marcador proibido, estouro de coluna ou sobreposição estimada entre textos. Os testes verificaram alternância de projetos, identificador, evidência, tensão, fases, dados da engine, dimensões das placas, download e acesso autenticado ao Modelo Norma.

Na seleção ampliada de testes, 110 passaram e dois casos dos lotes anteriores falharam. O teste da Cemig espera “ND 5.30” e o cadastro exibe “ND-5.30”. No cenário comercial da Celesc, a tensão de circuito aberto corrigida atingiu 1.050,1 V e o teste exige no máximo 1.000 V. Revisar esses casos na consolidação posterior. Nenhuma dessas falhas ocorreu nas provas da Equatorial.
