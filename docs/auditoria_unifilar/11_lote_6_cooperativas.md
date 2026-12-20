# Lote 6 · Cooperativas e permissionárias

Acervo consultado em 19/12/2026 UTC. Provas concluídas em 20/12/2026 UTC. Dos 13 cadastros, seis permanecem sem documento aplicável. Sete receberam cadernos de recortes e duas simulações cada. São duas topologias documentadas, com campos por empresa. Os desenhos são estudos em A3 com medição direta e um inversor string. Nenhum é reprodução integral ou projeto para protocolo.

| Lote e auditoria | Modelo Norma | 4,44 kWp | 11,70 kWp | Erros / reparos DXF |
|---|---|---|---|---|
| 6A · [CERBRANORTE](lotes/cerbranorte_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_cerbranorte.pdf) | [DXF](previews/cerbranorte/individual-mono.dxf) · [PDF](previews/cerbranorte/individual-mono.pdf) · [PNG](previews/cerbranorte/individual-mono.png) | [DXF](previews/cerbranorte/individual-tri.dxf) · [PDF](previews/cerbranorte/individual-tri.pdf) · [PNG](previews/cerbranorte/individual-tri.png) | [0 / 0](previews/cerbranorte/audit.json) |
| 6B · [CERTEL](lotes/certel_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_certel.pdf) | [DXF](previews/certel/individual-mono.dxf) · [PDF](previews/certel/individual-mono.pdf) · [PNG](previews/certel/individual-mono.png) | [DXF](previews/certel/individual-tri.dxf) · [PDF](previews/certel/individual-tri.pdf) · [PNG](previews/certel/individual-tri.png) | [0 / 0](previews/certel/audit.json) |
| 6B · [COPREL](lotes/coprel_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_coprel.pdf) | [DXF](previews/coprel/individual-mono.dxf) · [PDF](previews/coprel/individual-mono.pdf) · [PNG](previews/coprel/individual-mono.png) | [DXF](previews/coprel/individual-tri.dxf) · [PDF](previews/coprel/individual-tri.pdf) · [PNG](previews/coprel/individual-tri.png) | [0 / 0](previews/coprel/audit.json) |
| 6B · [CERFOX](lotes/cerfox_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_cerfox.pdf) | [DXF](previews/cerfox/individual-mono.dxf) · [PDF](previews/cerfox/individual-mono.pdf) · [PNG](previews/cerfox/individual-mono.png) | [DXF](previews/cerfox/individual-tri.dxf) · [PDF](previews/cerfox/individual-tri.pdf) · [PNG](previews/cerfox/individual-tri.png) | [0 / 0](previews/cerfox/audit.json) |
| 6B · [CERMISSÕES](lotes/cermissoes_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_cermissoes.pdf) | [DXF](previews/cermissoes/individual-mono.dxf) · [PDF](previews/cermissoes/individual-mono.pdf) · [PNG](previews/cermissoes/individual-mono.png) | [DXF](previews/cermissoes/individual-tri.dxf) · [PDF](previews/cermissoes/individual-tri.pdf) · [PNG](previews/cermissoes/individual-tri.png) | [0 / 0](previews/cermissoes/audit.json) |
| 6B · [CRERAL](lotes/creral_audit.md) | [30 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_creral.pdf) | [DXF](previews/creral/individual-mono.dxf) · [PDF](previews/creral/individual-mono.pdf) · [PNG](previews/creral/individual-mono.png) | [DXF](previews/creral/individual-tri.dxf) · [PDF](previews/creral/individual-tri.pdf) · [PNG](previews/creral/individual-tri.png) | [0 / 0](previews/creral/audit.json) |
| 6C · [CERIM](lotes/cerim_audit.md) | [35 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_cerim.pdf) | [DXF](previews/cerim/individual-bi.dxf) · [PDF](previews/cerim/individual-bi.pdf) · [PNG](previews/cerim/individual-bi.png) | [DXF](previews/cerim/individual-tri.dxf) · [PDF](previews/cerim/individual-tri.pdf) · [PNG](previews/cerim/individual-tri.png) | [0 / 0](previews/cerim/audit.json) |

## Acervo e limitações

A conexão direta não resolveu o host do PostgreSQL. A leitura autenticada das visões de auditoria confirmou as 66 empresas, 673 registros de normas (338 com anexo), 66 regras e 55 documentos de equipamentos. Storage privado com 118 objetos e 268.761.588 bytes. Não houve escrita remota.

Os 107 registros dos três sublotes têm 20 vínculos com seis PDFs distintos do Supabase. Foram triadas 462 páginas por SHA-256. Os desenhos, placas e carimbos foram inspecionados em renderizações de 300 DPI. O proxy bloqueou as 32 URLs públicas distintas conferidas. A data da fonte não comprova vigência atual.

| Fonte e link cadastrado | Revisão | Páginas | Uso |
|---|---|---|---|
| [cerbranorte · FECO-G-03](https://cerbranorte.com.br/wp-content/uploads/FECO-G-03-Requisitos-para-Conexao-de-Micro-e-Minigeracao-Distribuida-na-Rede-da-CERBRANORTE_V_03_20.pdf) | 03/20 | 73 | Vigência indicada na p. 2. Específica da CERBRANORTE. |
| [FECOERGS · RS · OTD 035.01.08](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) | 10/09/2025 | 69 | Emissão e revisão na p. 1. Edição federativa mais recente do acervo, comum a cinco cooperativas do RS. |
| [certel · OTD 035.01.08](https://www.certel.com.br/_uploads/e58d5c9a-bf94-4366-a6a1-ddcba45818b2.pdf) | 30/11/2023 | 59 | CERTEL. Cópia anterior à edição federativa de 2025. |
| [coprel · OTD 035.01.08](https://www.coprel.com.br/_uploads/fdc9f298-eab4-4a63-9118-16622a6f3b0c.pdf) | 16/12/2019 | 47 | COPREL. Cópia anterior à edição federativa de 2025. |
| [cerim · NTC-D-09](https://www.cerim.com.br/uploads/NTC_D_09-Requisitos_de_Conexao_para_Conexao_de_Mini_e_Micro_Geradores_no_Sistema_de_Distribuicao_de_Energia_Eletrica-CERIM.pdf) | 03/2024 | 83 | CERIM. Início de vigência inscrito na p. 2. |
| [cerim · NTC-D-03](https://www.cerim.com.br/uploads/NTC_D_03-Fornecimento_de_Energia_Eletrica_em_Tensao_Primaria-CERIM.pdf) | 02/2023 | 131 | CERIM. Vigência na p. 2. Fornecimento primário, não valida o padrão de BT. |

## Pendências

[CooperAliança](lotes/cooperalianca_audit.md) · [COOPERA](lotes/coopera_audit.md) · [CERMOFUL](lotes/cermoful_audit.md) · [CERSUL](lotes/cersul_audit.md) · [CERRP](lotes/cerrp_audit.md) · [CERCOS](lotes/cercos_audit.md)

- **Santa Catarina** — O cadastro aponta para o mesmo endereço da CooperAliança nas cinco empresas. Apenas a CERBRANORTE tem PDF local que a identifica. Não foi transferido às demais.
- **Rio Grande do Sul** — A OTD federativa abrange cooperativas do estado. A cópia de 2025 é posterior às cópias da CERTEL e COPREL. Confirmar adoção. O modelo da p. 63 cita 78, mas o anexo XI, p. 48, veda salto de vetor no anti-ilhamento com conversores eletrônicos. A simulação respeita a restrição. Fotos, planta, ramais, DPS da entrada e DJ CC ainda dependem do projeto.
- **São Paulo** — A CERIM tem figura de BT na NTC-D-09. A NTC-D-03 cobre tensão primária. Faltam o padrão de BT e eventuais arquivos avulsos DWG/PDF. O acervo da CERIM não foi aplicado à CERRP.
- **Sergipe** — O portal da CERCOS retornou bloqueio do proxy. Não há arquivo de GD aplicável no acervo.

[Lista por empresa](fila_download_manual.md) · [URLs, erros e hashes](download_lote_6.json) · [Triagem](candidatas/lote_6/manifesto.json) · [Mapa dos recortes](modelo_norma_lote_6.json)

## Validação

14 DXFs sem erros, reparos, marcadores proibidos, interseções estimadas de texto ou estouros de coluna. Sete placas conferidas. Nos estudos, dados pessoais ausentes são identificados. Nenhum preenchimento fictício de RT ou ART. As correntes e potências são da engine. Os disjuntores gerais de ensaio simulam uma entrada existente, sem dimensionar uma UC real.

A suíte ampliada, com os quatro testes complementares da CPFL, teve 127 aprovações e duas falhas já registradas antes do lote. A Cemig tem diferença entre ND 5.30 e ND-5.30 no teste de texto. No caso Celesc-DIS, a Voc corrigida de 1.050,1 V ultrapassa o limite de 1.000 V esperado pelo teste. Não houve mudança nas regras de dimensionamento.
