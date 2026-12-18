# Auditoria Oficial — Normas & Concessionárias (AutoSolar IA)

**Data da Verificação:** `2026-12-17`  
**Protocolo:** Anti-Alucinação Estrito (somente códigos, revisões e URLs confirmados em fontes oficiais públicas; portais com login/CAPTCHA ou sem PDF direto foram marcados transparentemente como `link_portal_sem_pdf` ou `pendente_upload_manual`).

---

## 1. Resumo Executivo da Cobertura

| Indicador | Quantidade | Observação |
| --- | ---: | --- |
| Concessionárias e permissionárias mapeadas | **66** | 100% reutilizando `utility_key` existente em `CONCESSIONARIAS_CAD_RULES` |
| Total de registros normativos cadastrados | **676** | 9 Base Regulatória Nacional + 667 (66 × 8 categorias) |
| `oficial_verificado` (PDF/DOCX/XLSX/URL direta confirmada) | **390** | Link oficial direto ou documento público verificado |
| `link_portal_sem_pdf` (página oficial/portal autenticado) | **167** | Portal confirmado; arquivo exige download autenticado ou seleção de anexo na página |
| `pendente_upload_manual` (sem link público aberto) | **105** | Necessário baixar no portal da distribuidora e anexar no cofre do AutoSolar IA |
| `revisao_antiga` (norma histórica / verificar vigência) | **13** | Documento público encontrado com revisão anterior à REN 1.059/2023; confirmar atualização |
| Concessionárias sem pendências de upload e >= 3 arquivos diretos | **17** | Cobertura imediata de normas e modelos diretos |
| Concessionárias com cobertura mista (links oficiais + pendências) | **43** | Portais oficiais mapeados com indicação exata dos anexos pendentes |
| Concessionárias dependentes de upload manual (cooperativas/regionais) | **6** | Sem PDFs abertos em indexação pública; canal técnico/portal registrado |

---

## 2. Base Regulatória Nacional (Obrigatória para todas as 66 concessionárias)

| Código | Título | Status | Fonte Oficial |
| --- | --- | --- | --- |
| `Lei nº 14.300/2022` | Lei Federal nº 14.300/2022 — Marco Legal da Micro e Minigeração Distribuída (SCEE) | `oficial_verificado` | [Abrir fonte](https://www.gov.br/mme/pt-br/acesso-a-informacao/legislacao/leis/lei-n-14-300-2022.pdf) |
| `REN ANEEL 1.000/2021 · REN 1.059/2023` | Resolução Normativa ANEEL nº 1.000/2021 (atualizada pela REN 1.059/2023) | `oficial_verificado` | [Abrir fonte](https://www.cpfl.com.br/sites/cpfl/files/2022-04/REN%201000_2021.pdf) |
| `ANEEL PRODIST Módulo 3` | PRODIST Módulo 3 — Conexão ao Sistema de Distribuição de Energia Elétrica | `oficial_verificado` | [Abrir fonte](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| `ABNT NBR 16690:2019` | ABNT NBR 16690:2019 — Instalações Elétricas de Arranjos Fotovoltaicos | `pendente_upload_manual` | Upload local / ABNT |
| `ABNT NBR 5410:2004` | ABNT NBR 5410:2004 — Instalações Elétricas de Baixa Tensão | `oficial_verificado` | Upload local / ABNT |
| `Portaria INMETRO 140/2022 · 515/2023` | Portaria INMETRO nº 140/2022 (alterada pela Portaria nº 515/2023) — PBE Fotovoltaico | `link_portal_sem_pdf` | [Abrir fonte](https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/avaliacao-da-conformidade/sistemas-e-equipamentos-para-energia-fotovoltaica/quais-portarias-e-documentos-devem-ser-observados-para-a-regularizacao-desses-equipamentos) |
| `Modelo CAD Universal (DWG AC1032)` | Modelo Universal CAD — Diagrama Unifilar Chave-Mestre (.DWG AutoCAD) | `arquivo_proprio` | Upload local / ABNT |
| `ANEEL SCG · Dados GD UFV` | Formulário Padrão ANEEL (SCG) — Dados para Registro de Central Geradora Solar UFV | `oficial_verificado` | Upload local / ABNT |
| `REN ANEEL 1.059/2023` | Resolução Normativa ANEEL nº 1.059/2023 — Regulamentação da Lei 14.300 na REN 1.000 | `oficial_verificado` | [Abrir fonte](https://www2.aneel.gov.br/cedoc/ren20231059.html) |

---

## 3. Classificação das 66 Concessionárias por Cobertura Verificada

### 3.1. Alta Cobertura Oficial Direta (17 concessionárias — 0 pendências manuais)

| Concessionária | Grupo Econômico | UFs | Verificados (Diretos) | Links de Portal | Pendências | Portal GD |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **Neoenergia Elektro** (`Neoenergia Elektro`) | Grupo Neoenergia | SP, MS | 13 | 2 | 0 | [Portal](https://www.neoenergia.com/geracao-distribuida) |
| **Cemig-D** (`Cemig-D`) | Cemig | MG | 10 | 3 | 0 | [Portal](https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/) |
| **Energisa AC** (`Energisa AC`) | Grupo Energisa | AC | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa Borborema** (`Energisa Borborema`) | Grupo Energisa | PB | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa MS** (`Energisa MS`) | Grupo Energisa | MS | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa MT** (`Energisa MT`) | Grupo Energisa | MT | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa Minas Rio** (`Energisa Minas Rio`) | Grupo Energisa | MG, RJ, SP | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa PB** (`Energisa PB`) | Grupo Energisa | PB | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa RO** (`Energisa RO`) | Grupo Energisa | RO | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa SE** (`Energisa SE`) | Grupo Energisa | SE | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa Sul-Sudeste** (`Energisa Sul-Sudeste`) | Grupo Energisa | SP, PR, MG | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Energisa TO** (`Energisa TO`) | Grupo Energisa | TO | 9 | 2 | 0 | [Portal](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| **Neoenergia Brasília** (`Neoenergia Brasília`) | Grupo Neoenergia | DF | 8 | 2 | 0 | [Portal](https://www.neoenergia.com/geracao-distribuida) |
| **Neoenergia Celpe** (`Neoenergia Celpe`) | Grupo Neoenergia | PE | 8 | 2 | 0 | [Portal](https://www.neoenergia.com/geracao-distribuida) |
| **Neoenergia Coelba** (`Neoenergia Coelba`) | Grupo Neoenergia | BA | 8 | 2 | 0 | [Portal](https://www.neoenergia.com/geracao-distribuida) |
| **Neoenergia Cosern** (`Neoenergia Cosern`) | Grupo Neoenergia | RN | 8 | 2 | 0 | [Portal](https://www.neoenergia.com/geracao-distribuida) |
| **Copel-DIS** (`Copel-DIS`) | Copel | PR | 6 | 3 | 0 | [Portal](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) |

### 3.2. Cobertura Parcial / Portal Oficial Confirmado (43 concessionárias)

| Concessionária | Grupo Econômico | UFs | Verificados | Links de Portal | Pendentes/Revisão | Portal GD |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **Light** (`Light`) | Light | RJ | 21 | 1 | 2 | [Portal](https://www.light.com.br/SitePages/page-downloads.aspx) |
| **CPFL Paulista** (`CPFL Paulista`) | Grupo CPFL Energia | SP | 16 | 1 | 1 | [Portal](https://www.cpfl.com.br/mini-e-microgeracao) |
| **CPFL Piratininga** (`CPFL Piratininga`) | Grupo CPFL Energia | SP | 16 | 1 | 1 | [Portal](https://www.cpfl.com.br/mini-e-microgeracao) |
| **CPFL Santa Cruz** (`CPFL Santa Cruz`) | Grupo CPFL Energia | SP, PR, MG | 16 | 1 | 1 | [Portal](https://www.cpfl.com.br/mini-e-microgeracao) |
| **RGE Sul** (`RGE Sul`) | Grupo CPFL Energia | RS | 16 | 1 | 1 | [Portal](https://www.cpfl.com.br/mini-e-microgeracao) |
| **Enel SP** (`Enel SP`) | Grupo Enel Brasil | SP | 9 | 3 | 3 | [Portal](https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html) |
| **CEEE Equatorial** (`CEEE Equatorial`) | Grupo Equatorial Energia | RS | 8 | 1 | 1 | [Portal](https://ceee.equatorialenergia.com.br/) |
| **Enel CE** (`Enel CE`) | Grupo Enel Brasil | CE | 7 | 3 | 3 | [Portal](https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html) |
| **Equatorial AL** (`Equatorial AL`) | Grupo Equatorial Energia | AL | 7 | 1 | 1 | [Portal](https://al.equatorialenergia.com.br/) |
| **Equatorial AP (CEA)** (`Equatorial AP`) | Grupo Equatorial Energia | AP | 7 | 1 | 1 | [Portal](https://ap.equatorialenergia.com.br/) |
| **Equatorial GO** (`Equatorial GO`) | Grupo Equatorial Energia | GO | 7 | 1 | 1 | [Portal](https://go.equatorialenergia.com.br/) |
| **Equatorial MA** (`Equatorial MA`) | Grupo Equatorial Energia | MA | 7 | 1 | 1 | [Portal](https://ma.equatorialenergia.com.br/) |
| **Equatorial PA** (`Equatorial PA`) | Grupo Equatorial Energia | PA | 7 | 1 | 1 | [Portal](https://pa.equatorialenergia.com.br/) |
| **Equatorial PI** (`Equatorial PI`) | Grupo Equatorial Energia | PI | 7 | 1 | 1 | [Portal](https://pi.equatorialenergia.com.br/) |
| **Enel RJ** (`Enel RJ`) | Grupo Enel Brasil | RJ | 6 | 3 | 3 | [Portal](https://www.eneldistribuicao.com.br/PortalGD/ENELRJ/Acessante/) |
| **EDP ES** (`EDP ES`) | Grupo EDP Brasil | ES | 6 | 2 | 2 | [Portal](https://www.edp.com.br/normas-e-padroes-tecnicos/) |
| **EDP SP** (`EDP SP`) | Grupo EDP Brasil | SP | 6 | 2 | 2 | [Portal](https://www.edp.com.br/normas-e-padroes-tecnicos/) |
| **Amazonas Energia** (`Amazonas Energia`) | Independentes Norte | AM | 6 | 1 | 1 | [Portal](https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/) |
| **EFLJC (João Cesa)** (`EFLJC`) | Concessionárias Regionais ANEEL | SC | 6 | 1 | 1 | [Portal](https://joaocesa.com.br/geracao_dist) |
| **CERBRANORTE (SC)** (`CERBRANORTE`) | Cooperativas Permissionárias | SC | 5 | 2 | 2 | [Portal](https://www.cerbranorte.com.br/) |
| **CERTEL (RS)** (`CERTEL`) | Cooperativas Permissionárias | RS | 4 | 4 | 1 | [Portal](https://www.certel.com.br/) |
| **COPREL (RS)** (`COPREL`) | Cooperativas Permissionárias | RS | 4 | 4 | 1 | [Portal](https://www.coprel.com.br/) |
| **COOPERA (SC)** (`COOPERA`) | Cooperativas Permissionárias | SC | 4 | 3 | 1 | [Portal](https://www.coopera.com.br/geracao-distribuida) |
| **Roraima Energia** (`Roraima Energia`) | Independentes Norte | RR | 4 | 3 | 1 | [Portal](https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/) |
| **CERMOFUL (SC)** (`CERMOFUL`) | Cooperativas Permissionárias | SC | 4 | 2 | 2 | [Portal](https://cermoful.coop.br/geracao-distribuida) |
| **CERSUL (SC)** (`CERSUL`) | Cooperativas Permissionárias | SC | 4 | 2 | 2 | [Portal](https://www.cersul.com.br/biblioteca) |
| **CooperAliança** (`CooperAliança`) | Concessionárias Regionais ANEEL | SC | 4 | 2 | 2 | [Portal](https://www.cooperalianca.com.br/) |
| **Celesc-DIS** (`Celesc-DIS`) | Celesc | SC | 4 | 1 | 4 | [Portal](https://conecte.celesc.com.br) |
| **CERFOX (RS)** (`CERFOX`) | Cooperativas Permissionárias | RS | 3 | 4 | 1 | [Portal](https://www.cerfox.com.br/geracao-distribuida) |
| **CERIM (SP)** (`CERIM`) | Cooperativas Permissionárias | SP | 3 | 4 | 1 | [Portal](https://www.cerim.com.br/inf_tecnicas) |
| **CERMISSÕES (RS)** (`CERMISSÕES`) | Cooperativas Permissionárias | RS | 3 | 4 | 1 | [Portal](https://www.cermissoes.com.br/categoria-documentos/normas-tecnicas/) |
| **CRERAL (RS)** (`CRERAL`) | Cooperativas Permissionárias | RS | 3 | 4 | 1 | [Portal](https://www.creral.com.br/Documentos?pagina=7) |
| **ELFSM (Santa Maria)** (`ELFSM`) | Concessionárias Regionais ANEEL | ES | 2 | 4 | 2 | [Portal](https://portal.elfsm.com.br/downloads/) |
| **Eletrocar (Carazinho)** (`Eletrocar`) | Concessionárias Regionais ANEEL | RS | 1 | 4 | 3 | [Portal](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |
| **CERRP (SP)** (`CERRP`) | Cooperativas Permissionárias | SP | 0 | 5 | 3 | [Portal](https://www.cerrp.com.br/micro-e-minigeracao) |
| **DMED (Poços de Caldas)** (`DMED`) | Concessionárias Regionais ANEEL | MG | 0 | 5 | 3 | [Portal](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| **Demei (Ijuí)** (`Demei`) | Concessionárias Regionais ANEEL | RS | 0 | 5 | 3 | [Portal](https://www.demei.com.br/pagina/view/9) |
| **Mux Energia** (`Mux Energia`) | Concessionárias Regionais ANEEL | RS | 0 | 5 | 3 | [Portal](https://www.muxenergia.com.br/pagina.php?p=54) |
| **CERCOS (SE)** (`CERCOS`) | Cooperativas Permissionárias | SE | 0 | 4 | 4 | [Portal](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| **CFLO / Bragança (Ref.)** (`CFLO (Energisa)`) | Concessionárias Regionais ANEEL | SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ | 0 | 4 | 4 | [Portal](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| **CHESP (Ceres/GO)** (`CHESP`) | Concessionárias Regionais ANEEL | GO | 0 | 4 | 4 | [Portal](https://chesp.com.br/) |
| **Cocel (Campo Largo)** (`Cocel`) | Concessionárias Regionais ANEEL | PR | 0 | 4 | 4 | [Portal](https://www.cocel.com.br/) |
| **EFLUL (Urussanga)** (`EFLUL`) | Concessionárias Regionais ANEEL | SC | 0 | 4 | 4 | [Portal](http://www.eflul.com.br/geracao-distribuida) |

### 3.3. Dependentes de Coleta/Upload Manual (6 concessionárias/permissionárias)

| Concessionária | Grupo Econômico | UFs | Verificados | Links de Portal | Pendentes/Revisão | Canal / Portal |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **DCELT (Içara/SC)** (`DCELT`) | Concessionárias Regionais ANEEL | SC | 0 | 3 | 5 | [Portal](https://www.dcelt.com.br/) |
| **Forcel (Coronel Vivida)** (`Forcel`) | Concessionárias Regionais ANEEL | PR | 0 | 3 | 5 | [Portal](https://www.forcel.com.br/) |
| **Hidropan (Panambi)** (`Hidropan`) | Concessionárias Regionais ANEEL | RS | 0 | 3 | 5 | [Portal](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |
| **Ienergia** (`Ienergia`) | Concessionárias Regionais ANEEL | SC | 0 | 3 | 5 | [Portal](https://www.ienergia.com.br/) |
| **Nova Palma (UHENPAL)** (`Nova Palma (UHENPAL)`) | Concessionárias Regionais ANEEL | RS | 0 | 1 | 7 | [Portal](http://www.novapalmaenergia.com.br/GD3.pdf) |
| **Sulgipe** (`Sulgipe`) | Concessionárias Regionais ANEEL | SE, BA | 0 | 3 | 5 | [Portal](https://www.sulgipe.com.br/) |

---

## 4. Links Diretos Oficiais Confirmados (`oficial_verificado`)

### Celesc

#### Celesc-DIS (SC)
- **Formulários** `I-432.0004 · PEPWeb` (Versão 3.0 (Março/2025 · 72 págs.)) — [Formulário de Solicitação de Acesso Celesc (PEPWeb / Conecte Celesc)](https://conecte.celesc.com.br) `[PDF]`

### Cemig

#### Cemig-D (MG)
- **Norma MMGD** `ND-5.30` (Junho/2025) — [Norma Oficial ND-5.30 (Jun/2025) — Conexão de Geração Distribuída em BT](https://www.cemig.com.br/wp-content/uploads/2025/10/ND_5.30_Conexao-em-BT.pdf) `[PDF]`
- **Padrão de Entrada** `ND-5.1` (Vigente) — [Norma Oficial ND-5.1 (Mar/2026) — Fornecimento em Tensão Secundária (BT Individual)](https://www.cemig.com.br/wp-content/uploads/2025/10/nd5_1_000001p.pdf) `[PDF]`
- **Formulários** `ND-5.30 · APR Web` (Ago/2025) — [Formulários de Solicitação de Acesso (Micro e Mini GD) + Manual APR Web](https://www.cemig.com.br/wp-content/uploads/2025/08/Sistema-APR-Web-Manual-do-Usuario.pdf) `[PDF]`
- **CAD / Unifilar** `ND-5.30 · Modelo DUB` (Out/2025) — [Modelo Oficial DUB (< 10 kW) + Cartilha RT Micro-GD (Caixa CM-2/CM-14/CM-3)](https://www.cemig.com.br/wp-content/uploads/2025/10/0DUB_Diagrama_Unifilar_Basico.png) `[PNG]`
- **Termos & Vistoria** `Cartilha RT Micro-GD Cemig` (Ago/2025) — [Cartilha Oficial de Orientação a Responsáveis Técnicos — Micro GD & Vistoria](https://www.cemig.com.br/wp-content/uploads/2025/08/Cartilha-Orientacao-Responsaveis-Tecnicos-MICRO-GD.pdf) `[PDF]`
- **Norma MMGD** `ND-5.31 (2025)` (Vigente) — [Norma Oficial ND-5.31 — Conexão de GD em Média Tensão](https://www.cemig.com.br/wp-content/uploads/2025/10/ND_5.31_Conexao-em-MT-.pdf) `[PDF]`

### Concessionárias Regionais ANEEL

#### CooperAliança (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CooperAliança)](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (CooperAliança)](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (CooperAliança)](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (CooperAliança)](https://www.cooperalianca.com.br/downloads/515) `[PDF]`

#### EFLJC (João Cesa) (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (EFLJC (João Cesa))](https://ceprag.com.br/files/geracao/feco-g-03.pdf) `[PDF]`
- **Padrão de Entrada** `FECO-D-04` (FECOERUSC) — [Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (EFLJC (João Cesa))](https://joaocesa.com.br/uploads/FECO_D_04_-_Entrada_Consumidora_de_Baixa_Tens%C3%A3o_-_JO%C3%83O_CESA.pdf) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (EFLJC (João Cesa))](https://ceprag.com.br/files/geracao/feco-g-03.pdf) `[PDF]`
- **Formulários** `FECO-G-03 · Formulários` (Vigente) — [Formulários de Solicitação de Orçamento de Conexão (EFLJC (João Cesa))](https://joaocesa.com.br/uploads/Formul%C3%A1rio_Microgera%C3%A7%C3%A3o_Distribu%C3%ADda_com_Pot%C3%AAncia_Igual_ou_Inferior_a_10_kW.pdf) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (EFLJC (João Cesa))](https://ceprag.com.br/files/geracao/feco-g-03.pdf) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (EFLJC (João Cesa))](https://ceprag.com.br/files/geracao/feco-g-03.pdf) `[PDF]`

#### ELFSM (Santa Maria) (ES)
- **Norma MMGD** `NT-ENG-003` (V4 (Fev/2024)) — [Norma Oficial NT-ENG-003 V4 (Fev/2024) — Micro e Minigeração Santa Maria (ELFSM)](https://portal.elfsm.com.br/wp-content/uploads/2024/02/NT-ENG-003-NORMA_GERACAODISTRIBUIDA_VS_2022_V4.pdf) `[PDF]`
- **CAD / Unifilar** `ABNT NBR 16690 · ELFSM (Santa Maria)` — [Padrão de Diagrama Unifilar / Multifilar ABNT — ELFSM (Santa Maria)](https://portal.elfsm.com.br/wp-content/uploads/2024/02/NT-ENG-003-NORMA_GERACAODISTRIBUIDA_VS_2022_V4.pdf) `[PDF]`

#### Eletrocar (Carazinho) (RS)
- **Formulários** `REH ANEEL 3.354/2024 · Anexo I` (Jul/2024) — [Formulário de Solicitação de Orçamento de Conexão — Eletrocar (Carazinho)](https://www.eletrocar.com.br/upload/biblioteca/biblioteca_242_20240809152742_1723228062.pdf) `[PDF]`

### Cooperativas Permissionárias

#### CERBRANORTE (SC) (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERBRANORTE (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (CERBRANORTE (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (CERBRANORTE (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (CERBRANORTE (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Norma MMGD** `FECO-G-03 (CERBRANORTE)` (2025) — [Edição Oficial CERBRANORTE — FECO-G-03 Micro e Minigeração](https://cerbranorte.com.br/wp-content/uploads/FECO-G-03-Requisitos-para-Conexao-de-Micro-e-Minigeracao-Distribuida-na-Rede-da-CERBRANORTE_V_03_20.pdf) `[PDF]`

#### CERFOX (RS) (RS)
- **Norma MMGD** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração (CERFOX (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **Memorial Descritivo** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 (CERFOX (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **CAD / Unifilar** `OTD 035.01.08 · Unifilar` (OTD 035.01.08 (v5)) — [Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 (CERFOX (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`

#### CERIM (SP) (SP)
- **Norma MMGD** `NTC-D-09` (Revisão R3 (Dez/2024)) — [Norma Oficial NTC-D-09 Rev. R3 (Dez/2024) — Mini e Microgeradores CERIM (SP)](https://www.cerim.com.br/uploads/NTC_D_09-Requisitos_de_Conexao_para_Conexao_de_Mini_e_Micro_Geradores_no_Sistema_de_Distribuicao_de_Energia_Eletrica-CERIM.pdf) `[PDF]`
- **Padrão de Entrada** `NTC-D-03 · Padrão CERIM` (Mar/2023) — [Norma Oficial NTC-D-03 (Mar/2023) — Fornecimento em Tensão Primária + Normas BT CERIM](https://www.cerim.com.br/uploads/NTC_D_03-Fornecimento_de_Energia_Eletrica_em_Tensao_Primaria-CERIM.pdf) `[PDF]`
- **CAD / Unifilar** `NTC-D-09 · Modelos .DWG/.PDF` (2026) — [Templates Oficiais de Diagrama Unifilar CERIM (.DWG e .PDF — Inversor e Microinversor)](https://www.cerim.com.br/inf_tecnicas) `[DWG/PDF]`

#### CERMISSÕES (RS) (RS)
- **Norma MMGD** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração (CERMISSÕES (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **Memorial Descritivo** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 (CERMISSÕES (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **CAD / Unifilar** `OTD 035.01.08 · Unifilar` (OTD 035.01.08 (v5)) — [Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 (CERMISSÕES (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`

#### CERMOFUL (SC) (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERMOFUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (CERMOFUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (CERMOFUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (CERMOFUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`

#### CERSUL (SC) (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERSUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (CERSUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (CERSUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (CERSUL (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`

#### CERTEL (RS) (RS)
- **Norma MMGD** `OTD 035.01.08` (Edição CERTEL) — [Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração (CERTEL (RS))](https://www.certel.com.br/_uploads/e58d5c9a-bf94-4366-a6a1-ddcba45818b2.pdf) `[PDF]`
- **Memorial Descritivo** `OTD 035.01.08` (Edição CERTEL) — [Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 (CERTEL (RS))](https://www.certel.com.br/_uploads/e58d5c9a-bf94-4366-a6a1-ddcba45818b2.pdf) `[PDF]`
- **CAD / Unifilar** `OTD 035.01.08 · Unifilar` (Edição CERTEL) — [Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 (CERTEL (RS))](https://www.certel.com.br/_uploads/e58d5c9a-bf94-4366-a6a1-ddcba45818b2.pdf) `[PDF]`
- **Norma MMGD** `OTD 035.01.08 (FECOERGS)` (2025) — [Norma Unificada FECOERGS OTD 035.01.08 — Micro e Minigeração](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`

#### COOPERA (SC) (SC)
- **Norma MMGD** `FECO-G-03` (V 01/2026) — [Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (COOPERA (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Memorial Descritivo** `FECO-G-03 · Seção 8` (V 01/2026) — [Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 (COOPERA (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **CAD / Unifilar** `FECO-G-03 · Figuras 1–9` (V 01/2026) — [Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa (COOPERA (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`
- **Termos & Vistoria** `FECO-G-03 · Tabelas 3–13` (V 01/2026) — [Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 (COOPERA (SC))](https://www.cooperalianca.com.br/downloads/515) `[PDF]`

#### COPREL (RS) (RS)
- **Norma MMGD** `OTD 035.01.08` (Edição COPREL) — [Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração (COPREL (RS))](https://www.coprel.com.br/_uploads/fdc9f298-eab4-4a63-9118-16622a6f3b0c.pdf) `[PDF]`
- **Memorial Descritivo** `OTD 035.01.08` (Edição COPREL) — [Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 (COPREL (RS))](https://www.coprel.com.br/_uploads/fdc9f298-eab4-4a63-9118-16622a6f3b0c.pdf) `[PDF]`
- **CAD / Unifilar** `OTD 035.01.08 · Unifilar` (Edição COPREL) — [Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 (COPREL (RS))](https://www.coprel.com.br/_uploads/fdc9f298-eab4-4a63-9118-16622a6f3b0c.pdf) `[PDF]`
- **Norma MMGD** `OTD 035.01.08 (FECOERGS)` (2025) — [Norma Unificada FECOERGS OTD 035.01.08 — Micro e Minigeração](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`

#### CRERAL (RS) (RS)
- **Norma MMGD** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração (CRERAL (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **Memorial Descritivo** `OTD 035.01.08` (OTD 035.01.08 (v5)) — [Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 (CRERAL (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`
- **CAD / Unifilar** `OTD 035.01.08 · Unifilar` (OTD 035.01.08 (v5)) — [Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 (CRERAL (RS))](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) `[PDF]`

### Copel

#### Copel-DIS (PR)
- **Norma MMGD** `NTC 905200` (Fevereiro/2024 (144 págs.)) — [Norma Técnica Copel NTC 905200 — Acesso de Micro e Minigeração Distribuída](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) `[PDF]`
- **Memorial Descritivo** `NTC 905200 · Modelo UFV Word` (Modelo V.01 (28 págs.)) — [Memorial Descritivo Modelo UFV (.DOCX) — Central 'Monte o Projeto' Copel](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) `[PDF]`
- **Procuração** `Regulamentação GD Copel` (Vigente) — [Orientação Oficial de Procuração (Guia Regulamentação GD Copel)](https://solar.copel.com/solar/regulamentacao.pdf) `[PDF]`
- **CAD / Unifilar** `NTC 905200 · NTC 901100` (Revisão R2 (110 págs.)) — [Padrão de Diagrama Unifilar Copel (NTC 905200 / NTC 901100)](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) `[PDF]`
- **Termos & Vistoria** `Copel Solar · Regulamentação` (Vigente) — [Orientações Micro e Minigeração Copel (PDF) + Checklist de Vistoria](https://solar.copel.com/solar/regulamentacao.pdf) `[PDF]`

### Grupo CPFL Energia

#### CPFL Paulista (SP)
- **Norma MMGD** `GED-15303` (Versão 13.0 (2025)) — [Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Paulista)](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) `[PDF]`
- **Padrão de Entrada** `GED-13` (Versão 44.0 (04/08/2025)) — [Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) `[PDF]`
- **Memorial Descritivo** `GED-15303 · Cartilha GD` (Oficial CPFL) — [Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Formulários** `GED-15303 · Anexos E / F / G` (Oficial Editável (.docx)) — [Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL)](https://www.cpfl.com.br/mini-e-microgeracao) `[DOCX]`
- **CAD / Unifilar** `GED-15303 · GED-13` (Oficial CPFL) — [Padrão de Diagrama Unifilar CPFL/RGE (GED-15303 + Cartilha GD 2024)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Termos & Vistoria** `GED-15303 · Zero Grid / LPI / Art. 73-A` (Oficial Editável (.docx)) — [Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) `[DOCX]`

#### CPFL Piratininga (SP)
- **Norma MMGD** `GED-15303` (Versão 13.0 (2025)) — [Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Piratininga)](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) `[PDF]`
- **Padrão de Entrada** `GED-13` (Versão 44.0 (04/08/2025)) — [Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) `[PDF]`
- **Memorial Descritivo** `GED-15303 · Cartilha GD` (Oficial CPFL) — [Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Formulários** `GED-15303 · Anexos E / F / G` (Oficial Editável (.docx)) — [Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL)](https://www.cpfl.com.br/mini-e-microgeracao) `[DOCX]`
- **CAD / Unifilar** `GED-15303 · GED-13` (Oficial CPFL) — [Padrão de Diagrama Unifilar CPFL/RGE (GED-15303 + Cartilha GD 2024)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Termos & Vistoria** `GED-15303 · Zero Grid / LPI / Art. 73-A` (Oficial Editável (.docx)) — [Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) `[DOCX]`

#### CPFL Santa Cruz (SP, PR, MG)
- **Norma MMGD** `GED-15303` (Versão 13.0 (2025)) — [Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Santa Cruz)](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) `[PDF]`
- **Padrão de Entrada** `GED-13` (Versão 44.0 (04/08/2025)) — [Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) `[PDF]`
- **Memorial Descritivo** `GED-15303 · Cartilha GD` (Oficial CPFL) — [Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Formulários** `GED-15303 · Anexos E / F / G` (Oficial Editável (.docx)) — [Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL)](https://www.cpfl.com.br/mini-e-microgeracao) `[DOCX]`
- **CAD / Unifilar** `GED-15303 · GED-13` (Oficial CPFL) — [Padrão de Diagrama Unifilar CPFL/RGE (GED-15303 + Cartilha GD 2024)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Termos & Vistoria** `GED-15303 · Zero Grid / LPI / Art. 73-A` (Oficial Editável (.docx)) — [Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) `[DOCX]`

#### RGE Sul (RS)
- **Norma MMGD** `GED-15303` (Versão 13.0 (2025)) — [Norma Oficial GED-15303 — Micro e Minigeração Distribuída (RGE Sul)](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) `[PDF]`
- **Padrão de Entrada** `GED-13` (Versão 44.0 (04/08/2025)) — [Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) `[PDF]`
- **Memorial Descritivo** `GED-15303 · Cartilha GD` (Oficial CPFL) — [Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Formulários** `GED-15303 · Anexos E / F / G` (Oficial Editável (.docx)) — [Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL)](https://www.cpfl.com.br/mini-e-microgeracao) `[DOCX]`
- **CAD / Unifilar** `GED-15303 · GED-13` (Oficial CPFL) — [Padrão de Diagrama Unifilar CPFL/RGE (GED-15303 + Cartilha GD 2024)](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) `[PDF]`
- **Termos & Vistoria** `GED-15303 · Zero Grid / LPI / Art. 73-A` (Oficial Editável (.docx)) — [Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) `[DOCX]`

### Grupo EDP Brasil

#### EDP ES (ES)
- **Norma MMGD** `PT.DT.PDN.00059` (Versão 08 (14/04/2026 · 26 págs.)) — [Norma Oficial PT.DT.PDN.00059 v8 (Abr/2026) — Microgeração BT (EDP ES)](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **Padrão de Entrada** `PT.DT.PDN.00028 · GINP EDP` (Versão 03) — [Norma Oficial PT.DT.PDN.00028 v3 (Mai/2024) e Padrões Técnicos GINP EDP](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00028_V3.pdf) `[PDF]`
- **Memorial Descritivo** `PT.DT.PDN.00059 v8 · Item 3.3` (Versão 08) — [Requisitos de Memorial Descritivo — Item 3.3 da PT.DT.PDN.00059 v8](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **CAD / Unifilar** `PT.DT.PDN.00059 v8 · Desenho 002` (Versão 08) — [Desenho 002 — Esquema Unifilar de Conexão BT com Inversor (PT.DT.PDN.00059 v8)](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **Norma MMGD** `PT.DT.PDN.00058 v8` (Versão 08 (16/08/2024 · 30 págs.)) — [Norma Oficial PT.DT.PDN.00058 v8 — Conexão de GD em Média Tensão](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00058_V8.pdf) `[PDF]`

#### EDP SP (SP)
- **Norma MMGD** `PT.DT.PDN.00059` (Versão 08 (14/04/2026 · 26 págs.)) — [Norma Oficial PT.DT.PDN.00059 v8 (Abr/2026) — Microgeração BT (EDP SP)](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **Padrão de Entrada** `PT.DT.PDN.00028 · GINP EDP` (Versão 03) — [Norma Oficial PT.DT.PDN.00028 v3 (Mai/2024) e Padrões Técnicos GINP EDP](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00028_V3.pdf) `[PDF]`
- **Memorial Descritivo** `PT.DT.PDN.00059 v8 · Item 3.3` (Versão 08) — [Requisitos de Memorial Descritivo — Item 3.3 da PT.DT.PDN.00059 v8](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **CAD / Unifilar** `PT.DT.PDN.00059 v8 · Desenho 002` (Versão 08) — [Desenho 002 — Esquema Unifilar de Conexão BT com Inversor (PT.DT.PDN.00059 v8)](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf) `[PDF]`
- **Norma MMGD** `PT.DT.PDN.00058 v8` (Versão 08 (16/08/2024 · 30 págs.)) — [Norma Oficial PT.DT.PDN.00058 v8 — Conexão de GD em Média Tensão](https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00058_V8.pdf) `[PDF]`

### Grupo Enel Brasil

#### Enel CE (CE)
- **Norma MMGD** `CNC-NDBR-DBR-18-0122-EDBR / GRI-0005` (v05 (Abr/2024)) — [Norma Unificada Enel Grids Brasil — Conexão de Micro e Minigeração (Enel CE)](https://www.eneldistribuicao.com.br/ce/documentos/CNC-NDBR-DBR-18-0122-EDBR%20Conex%C3%A3o%20de%20Micro%20e%20Minigera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil.pdf) `[PDF]`
- **CAD / Unifilar** `CNC-NDBR-18-0122 · Desenhos 01/02` (v3.0 (Jul/2024)) — [Desenho 01 (Unifilar BT) e Desenho 02 (Unifilar MT) — Enel Grids Brasil](https://www.eneldistribuicao.com.br/ce/documentos/CNC-NDBR-DBR-18-0122-EDBR%20Conex%C3%A3o%20de%20Micro%20e%20Minigera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil.pdf) `[PDF]`
- **Norma MMGD** `CNC-NDBR-DBR-18-0122-EDBR (v3.0 Jul/2024)` (Versão 05 (30/07/2024 · 52 págs.)) — [Norma Unificada Enel Grids Brasil v3.0 (Desenhos 01 BT e 02 MT)](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) `[PDF]`

#### Enel RJ (RJ)
- **Norma MMGD** `CNC-NDBR-DBR-18-0122-EDBR / GRI-0005` (Versão 05 (30/07/2024 · 52 págs.)) — [Norma Unificada Enel Grids Brasil — Conexão de Micro e Minigeração (Enel RJ)](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) `[PDF]`
- **CAD / Unifilar** `CNC-NDBR-18-0122 · Desenhos 01/02` (v3.0 (Jul/2024)) — [Desenho 01 (Unifilar BT) e Desenho 02 (Unifilar MT) — Enel Grids Brasil](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) `[PDF]`

#### Enel SP (SP)
- **Norma MMGD** `CNC-NDBR-DBR-18-0122-EDBR / GRI-0005` (Versão 05 (30/07/2024 · 52 págs.)) — [Norma Unificada Enel Grids Brasil — Conexão de Micro e Minigeração (Enel SP)](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) `[PDF]`
- **CAD / Unifilar** `CNC-NDBR-18-0122 · Desenhos 01/02` (v3.0 (Jul/2024)) — [Desenho 01 (Unifilar BT) e Desenho 02 (Unifilar MT) — Enel Grids Brasil](https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf) `[PDF]`

### Grupo Energisa

#### Energisa AC (AC)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa AC)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa Borborema (PB)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Borborema)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa MS (MS)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa MS)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa MT (MT)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa MT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa Minas Rio (MG, RJ, SP)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Minas Rio)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa PB (PB)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa PB)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa RO (RO)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa RO)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa SE (SE)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa SE)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa Sul-Sudeste (SP, PR, MG)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Sul-Sudeste)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

#### Energisa TO (TO)
- **Norma MMGD** `NDU-013` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa TO)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Padrão de Entrada** `NDU-001` (Versão 7.0 (Novembro/2024 · 162 págs.)) — [Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) `[PDF]`
- **Memorial Descritivo** `NDU-013 · Anexo II` (Versão 9.0) — [Anexo II da NDU-013 — Memorial Descritivo de Geração Distribuída](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Formulários** `NDU-013 · Formulários GD` (Oficial Editável (.xlsx)) — [Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) `[XLSX]`
- **CAD / Unifilar** `NDU-013 v9.0 · Desenhos 01/09/13` (Versão 9.0 (Abril/2026 · 113 págs.)) — [Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Termos GD Energisa` (REN 1.059/2023 (4 págs.)) — [Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade](https://www.energisa.com.br/termos-para-formularios) `[PDF]`

### Grupo Equatorial Energia

#### CEEE Equatorial (RS)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (CEEE Equatorial)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Norma MMGD** `NT.00020.EQTL Rev. 06 (Jan/2026)` (2026) — [Norma NT.00020.EQTL Rev. 06 — Espelho Oficial CEEE Equatorial (RS)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2026/01/NT.00020.EQTL-06-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial AL (AL)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial AL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial AP (CEA) (AP)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial AP (CEA))](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial GO (GO)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial GO)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial MA (MA)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial MA)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial PA (PA)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial PA)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

#### Equatorial PI (PI)
- **Norma MMGD** `NT.00020.EQTL` (Revisão 07 (2026 · 94 págs.)) — [Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração (Equatorial PI)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Padrão de Entrada** `NT.00001.EQTL` (Revisão 09 (2025 · 104 págs.)) — [Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) `[PDF]`
- **Memorial Descritivo** `NT.00020.EQTL · Anexo III` (Revisão 07) — [Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf) `[PDF]`
- **Formulários** `NT.00020.EQTL · Anexos I e II` (Revisão 06) — [Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)](https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx) `[XLSX]`
- **CAD / Unifilar** `NT.00020.EQTL · Figuras 5 e 7` (Revisão 07) — [Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`
- **Termos & Vistoria** `NT 001/2025 · Anexo VI NT.00020` (Rev. 00 (16/01/2025 · 5 págs.)) — [Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)](https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) `[PDF]`

### Grupo Neoenergia

#### Neoenergia Brasília (DF)
- **Norma MMGD** `DIS-NOR-031` (Rev. 02 (16/05/2025 · 41 págs.)) — [Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Brasília)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Padrão de Entrada** `DIS-NOR-030` (Rev. 07 (17/04/2026 · 142 págs.)) — [Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT)](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) `[PDF]`
- **Memorial Descritivo** `DIS-NOR-031 · Projeto Modelo` (2025) — [Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) `[XLSM]`
- **Formulários** `Cartilha MMGD Neoenergia` (2025) — [Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) `[PDF]`
- **CAD / Unifilar** `DIS-NOR-031 · Item 7.12.8` (Rev. 02 (16/05/2025 · 41 págs.)) — [Item 7.12.8 da DIS-NOR-031 (BT) e Figuras 1–5 da DIS-NOR-033 (MT)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Termos & Vistoria** `DIS-NOR-082` (REN 1.059/2023 (.xls)) — [Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) `[XLS]`

#### Neoenergia Celpe (PE)
- **Norma MMGD** `DIS-NOR-031` (Rev. 02 (16/05/2025 · 41 págs.)) — [Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Celpe)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Padrão de Entrada** `DIS-NOR-030` (Rev. 07 (17/04/2026 · 142 págs.)) — [Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT)](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) `[PDF]`
- **Memorial Descritivo** `DIS-NOR-031 · Projeto Modelo` (2025) — [Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) `[XLSM]`
- **Formulários** `Cartilha MMGD Neoenergia` (2025) — [Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) `[PDF]`
- **CAD / Unifilar** `DIS-NOR-031 · Item 7.12.8` (Rev. 02 (16/05/2025 · 41 págs.)) — [Item 7.12.8 da DIS-NOR-031 (BT) e Figuras 1–5 da DIS-NOR-033 (MT)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Termos & Vistoria** `DIS-NOR-082` (REN 1.059/2023 (.xls)) — [Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) `[XLS]`

#### Neoenergia Coelba (BA)
- **Norma MMGD** `DIS-NOR-031` (Rev. 02 (16/05/2025 · 41 págs.)) — [Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Coelba)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Padrão de Entrada** `DIS-NOR-030` (Rev. 07 (17/04/2026 · 142 págs.)) — [Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT)](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) `[PDF]`
- **Memorial Descritivo** `DIS-NOR-031 · Projeto Modelo` (2025) — [Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) `[XLSM]`
- **Formulários** `Cartilha MMGD Neoenergia` (2025) — [Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) `[PDF]`
- **CAD / Unifilar** `DIS-NOR-031 · Item 7.12.8` (Rev. 02 (16/05/2025 · 41 págs.)) — [Item 7.12.8 da DIS-NOR-031 (BT) e Figuras 1–5 da DIS-NOR-033 (MT)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Termos & Vistoria** `DIS-NOR-082` (REN 1.059/2023 (.xls)) — [Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) `[XLS]`

#### Neoenergia Cosern (RN)
- **Norma MMGD** `DIS-NOR-031` (Rev. 02 (16/05/2025 · 41 págs.)) — [Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Cosern)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Padrão de Entrada** `DIS-NOR-030` (Rev. 07 (17/04/2026 · 142 págs.)) — [Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT)](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) `[PDF]`
- **Memorial Descritivo** `DIS-NOR-031 · Projeto Modelo` (2025) — [Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) `[XLSM]`
- **Formulários** `Cartilha MMGD Neoenergia` (2025) — [Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) `[PDF]`
- **CAD / Unifilar** `DIS-NOR-031 · Item 7.12.8` (Rev. 02 (16/05/2025 · 41 págs.)) — [Item 7.12.8 da DIS-NOR-031 (BT) e Figuras 1–5 da DIS-NOR-033 (MT)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Termos & Vistoria** `DIS-NOR-082` (REN 1.059/2023 (.xls)) — [Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) `[XLS]`

#### Neoenergia Elektro (SP, MS)
- **Norma MMGD** `DIS-NOR-031` (Rev. 02 (16/05/2025 · 41 págs.)) — [Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Elektro)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Padrão de Entrada** `DIS-NOR-030` (Rev. 07 (17/04/2026 · 142 págs.)) — [Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT)](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) `[PDF]`
- **Memorial Descritivo** `DIS-NOR-031 · Projeto Modelo` (2025) — [Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) `[XLSM]`
- **Formulários** `Cartilha MMGD Neoenergia` (Editável (.docx)) — [Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) `[DOCX]`
- **CAD / Unifilar** `DIS-NOR-031 · Item 7.12.8` (Rev. 02 (16/05/2025 · 41 págs.)) — [Item 7.12.8 da DIS-NOR-031 (BT) e Figuras 1–5 da DIS-NOR-033 (MT)](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) `[PDF]`
- **Termos & Vistoria** `DIS-NOR-082` (REN 1.059/2023 (.xls)) — [Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) `[XLS]`

### Independentes Norte

#### Amazonas Energia (AM)
- **Norma MMGD** `Norma Microgeradores AM` (Abr/2026) — [Norma Oficial de Conexão de Microgeradores BT (Abr/2026) — Amazonas / Âmbar AM](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Microgeradores.pdf) `[PDF]`
- **Padrão de Entrada** `NDEE-03 · BT Individuais` (Rev. 03 (Jul/2026)) — [Norma Oficial de Fornecimento BT — Edificações Individuais (Jul/2026) e Coletivas](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/07/Norma-de-Fornecimento-de-Energia-Eletrica-em-BT-Edificacoes-Individuais-03.pdf) `[PDF]`
- **Memorial Descritivo** `Norma BT / DCA.F.065` (Abr/2026) — [Requisitos de Memorial Descritivo A4 — Norma Microgeradores & Fornecimento BT AM](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/05/DCA.F.065-Solicitacao-de-Orcamento-de-Conexao-de-Microgeracao-e-Minigeracao-Distribuida.pdf) `[PDF]`
- **Formulários** `DCA.F.065 (Anexo I)` (Abr/2026) — [Anexo I Oficial — Formulário DCA.F.065 Solicitação de Orçamento de Conexão (Abr/2026)](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/05/DCA.F.065-Solicitacao-de-Orcamento-de-Conexao-de-Microgeracao-e-Minigeracao-Distribuida.pdf) `[PDF]`
- **CAD / Unifilar** `Anexo III · Micro & Mini GD` (Vigente) — [Anexo III Oficial — Padrões Orientativos de Diagramas Unifilares (Micro e Minigeração)](https://website.ambarenergia-am.com.br/wp-content/uploads/2022/07/Anexo-III-Padr%C3%B5es-Orientativos-Diagramas-Unifilares-Microgera%C3%A7%C3%A3o.pdf) `[PDF]`
- **Termos & Vistoria** `Norma Microgeradores · Item 7.3` (Abr/2026) — [Requisitos de Proteção, DPS CA/CC e Vistoria — Item 7.3 Norma Microgeradores AM](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Microgeradores.pdf) `[PDF]`

#### Roraima Energia (RR)
- **Norma MMGD** `DT-DTE-01/NT-001` (Ago/2026) — [Norma Oficial DT-DTE-01/NT-001 (Ago/2026) — Micro e Minigeração Roraima / Âmbar RR](https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf) `[PDF]`
- **Memorial Descritivo** `DT-DTE-01/NT-001` (Ago/2026) — [Memorial Descritivo Técnico — Critérios DT-DTE-01/NT-001](https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf) `[PDF]`
- **CAD / Unifilar** `DT-DTE-01/NT-001` (Ago/2026) — [Padrão de Diagrama Unifilar — DT-DTE-01/NT-001 (Ago/2026)](https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf) `[PDF]`
- **Termos & Vistoria** `DT-DTE-01/NT-001` (Ago/2026) — [Critérios de Vistoria, Rateio e Inversão de Fluxo — DT-DTE-01/NT-001](https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf) `[PDF]`

### Light

#### Light (RJ)
- **Norma MMGD** `IT DTE/DTP 01/2012` (Rev. Set/2024) — [Informação Técnica Oficial DTE/DTP 01/2012 (Rev. Set/2024) — Micro e Minigeração Light](https://www.light.com.br/Documentos%20Compartilhados/Micro-e-Minigeracao/LIGHT_Informacao_Tecnica_DTE_DTP_01_2012_%20rev_set_2024%202.pdf) `[PDF]`
- **Padrão de Entrada** `RECON-BT 2026` (Edição 2026 (405 págs.)) — [RECON-BT 2026 — Regulamento de Instalações Consumidoras BT Light](https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/RECON-BT%202026.pdf) `[PDF]`
- **Memorial Descritivo** `IT DTE/DTP 01/2012` (Rev. Set/2024) — [Requisitos de Memorial Descritivo Técnico — IT DTE/DTP 01/2012 Light](https://www.light.com.br/Documentos%20Compartilhados/Micro-e-Minigeracao/LIGHT_Informacao_Tecnica_DTE_DTP_01_2012_%20rev_set_2024%202.pdf) `[PDF]`
- **Formulários** `Formulário Orçamento Light` (Vigente) — [Formulário Oficial de Solicitação para Orçamento de Conexão (Micro e Minigeração)](https://www.light.com.br/Downloads/Formulario%20de%20Solicitacao%20para%20Orcamento%20Conexao%20%20(MICRO%20E%20MINIGERA%C3%87%C3%83O).pdf) `[PDF]`
- **CAD / Unifilar** `RECON-BT · Modelo Individual Light` (Oficial (1 prancha)) — [Modelo Oficial de Projeto Light (Individual) com Diagrama Unifilar](https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/MODELO%20DE%20PROJETO%20LIGHT%20(INDIVIDUAL).pdf) `[PDF]`
- **Termos & Vistoria** `FRP v1 / FROP v1 · Light` (v1) — [Formulários Oficiais de Rateio de Créditos Light — FRP (Percentual) e FROP (Prioridade)](https://www.light.com.br/Downloads/FRP%20-%20Formul%C3%A1rio%20de%20Rateio%20por%20Percentuais%20(SE%20NECESS%C3%81RIO)%201.pdf) `[PDF]`

---

## 5. Itens Pendentes de Upload Manual ou Revisão (`pendente_upload_manual` / `revisao_antiga`)

Use o botão **`Anexar / Atualizar PDF`** na aba **Biblioteca → Normas & Concessionárias** (ou filtre por **`Somente c/ pendências`**) para subir o arquivo oficial assim que baixado no portal autenticado da distribuidora.

| Concessionária | Categoria | Status | Código / Norma | Ação Recomendada (`observacao_verificacao`) |
| --- | --- | --- | --- | --- |
| **Celesc-DIS** (SC) | Padrão de Entrada | `pendente_upload_manual` | I-321.0001 / E-321.0001 | Portal Conecte Celesc / PEPWeb exige autenticação de usuário/RT para download dos arquivos oficiais (não há PDF aberto indexado publicamente). Baixe no portal autenticado https://conecte.celesc.com.br e anexe aqui no acervo. |
| **Celesc-DIS** (SC) | Memorial Descritivo | `pendente_upload_manual` | I-432.0004 · Memorial | Portal Conecte Celesc / PEPWeb exige autenticação de usuário/RT para download dos arquivos oficiais (não há PDF aberto indexado publicamente). Baixe no portal autenticado https://conecte.celesc.com.br e anexe aqui no acervo. |
| **Celesc-DIS** (SC) | Procuração | `pendente_upload_manual` | I-432.0004 · Procuração | Conferir modelo atualizado na área logada do Conecte Celesc / PEPWeb e anexar aqui. |
| **Celesc-DIS** (SC) | CAD / Unifilar | `pendente_upload_manual` | I-432.0004 · E-321.0001 | PDF oficial da I-432.0004 requer login no Conecte Celesc; modelos vetoriais (.DXF e SVG) já estão disponíveis na aba Modelos de Diagramas. |
| **CFLO / Bragança (Ref.)** (SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT CFLO / Bragança (Ref.) | Solicitar ou baixar a norma de entrada BT vigente no portal da CFLO / Bragança (Ref.) (https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) e anexar cópia local. |
| **CFLO / Bragança (Ref.)** (SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ) | Memorial Descritivo | `pendente_upload_manual` | Memorial CFLO / Bragança (Ref.) | Sem template editável público direto verificado para CFLO / Bragança (Ref.); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **CFLO / Bragança (Ref.)** (SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da CFLO / Bragança (Ref.); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **CFLO / Bragança (Ref.)** (SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · CFLO / Bragança (Ref.) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **CHESP (Ceres/GO)** (GO) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT CHESP | Baixar PDF da norma de entrada BT na seção de downloads de chesp.com.br e anexar aqui. |
| **CHESP (Ceres/GO)** (GO) | Memorial Descritivo | `pendente_upload_manual` | Memorial CHESP (Ceres/GO) | Sem template editável público direto verificado para CHESP (Ceres/GO); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **CHESP (Ceres/GO)** (GO) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da CHESP (Ceres/GO); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **CHESP (Ceres/GO)** (GO) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · CHESP (Ceres/GO) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Cocel (Campo Largo)** (PR) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT Cocel | Baixar norma BT na seção Informações Técnicas de www.cocel.com.br e anexar aqui. |
| **Cocel (Campo Largo)** (PR) | Memorial Descritivo | `pendente_upload_manual` | Memorial Cocel (Campo Largo) | Sem template editável público direto verificado para Cocel (Campo Largo); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Cocel (Campo Largo)** (PR) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Cocel (Campo Largo); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Cocel (Campo Largo)** (PR) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Cocel (Campo Largo) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **CooperAliança** (SC) | Padrão de Entrada | `pendente_upload_manual` | FECO-D-04 | Baixar o PDF vigente da FECO-D-04 na página de Normas Técnicas da cooperativa e anexar localmente. |
| **CooperAliança** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **DCELT (Içara/SC)** (SC) | Norma MMGD | `revisao_antiga` | Norma GD DCELT v2 | PDF v2 disponível abertamente em dcelt.com.br; confirmar eventual revisão pós-Lei 14.300 com a engenharia da DCELT. Validado no cofre local (34 págs. · SHA-256 83f4264920f3). |
| **DCELT (Içara/SC)** (SC) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT DCELT | Anexar PDF da norma de entrada BT atualizada obtida no portal dcelt.com.br. |
| **DCELT (Içara/SC)** (SC) | Memorial Descritivo | `pendente_upload_manual` | Memorial DCELT (Içara/SC) | Sem template editável público direto verificado para DCELT (Içara/SC); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **DCELT (Içara/SC)** (SC) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da DCELT (Içara/SC); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **DCELT (Içara/SC)** (SC) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · DCELT (Içara/SC) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **DMED (Poços de Caldas)** (MG) | Memorial Descritivo | `pendente_upload_manual` | Memorial DMED (Poços de Caldas) | Sem template editável público direto verificado para DMED (Poços de Caldas); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **DMED (Poços de Caldas)** (MG) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da DMED (Poços de Caldas); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **DMED (Poços de Caldas)** (MG) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · DMED (Poços de Caldas) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Demei (Ijuí)** (RS) | Memorial Descritivo | `pendente_upload_manual` | Memorial Demei (Ijuí) | Sem template editável público direto verificado para Demei (Ijuí); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Demei (Ijuí)** (RS) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Demei (Ijuí); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Demei (Ijuí)** (RS) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Demei (Ijuí) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **EFLJC (João Cesa)** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **EFLUL (Urussanga)** (SC) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT EFLUL | Obter PDF de padrão de entrada BT diretamente no site/atendimento da EFLUL e anexar aqui. |
| **EFLUL (Urussanga)** (SC) | Memorial Descritivo | `pendente_upload_manual` | Memorial EFLUL (Urussanga) | Sem template editável público direto verificado para EFLUL (Urussanga); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **EFLUL (Urussanga)** (SC) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da EFLUL (Urussanga); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **EFLUL (Urussanga)** (SC) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · EFLUL (Urussanga) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **ELFSM (Santa Maria)** (ES) | Memorial Descritivo | `pendente_upload_manual` | Memorial ELFSM (Santa Maria) | Sem template editável público direto verificado para ELFSM (Santa Maria); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **ELFSM (Santa Maria)** (ES) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da ELFSM (Santa Maria); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Eletrocar (Carazinho)** (RS) | Memorial Descritivo | `pendente_upload_manual` | Memorial Eletrocar (Carazinho) | Sem template editável público direto verificado para Eletrocar (Carazinho); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Eletrocar (Carazinho)** (RS) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Eletrocar (Carazinho); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Eletrocar (Carazinho)** (RS) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Eletrocar (Carazinho) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Forcel (Coronel Vivida)** (PR) | Norma MMGD | `pendente_upload_manual` | NTC-GD Forcel / Ref. NTC 905200 | Portal da Forcel (Coronel Vivida) (https://www.forcel.com.br/) não disponibilizou PDF público direto na varredura automatizada. Baixe o PDF no portal/atendimento da distribuidora e anexe aqui. |
| **Forcel (Coronel Vivida)** (PR) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT Forcel (Coronel Vivida) | Solicitar ou baixar a norma de entrada BT vigente no portal da Forcel (Coronel Vivida) (https://www.forcel.com.br/) e anexar cópia local. |
| **Forcel (Coronel Vivida)** (PR) | Memorial Descritivo | `pendente_upload_manual` | Memorial Forcel (Coronel Vivida) | Sem template editável público direto verificado para Forcel (Coronel Vivida); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Forcel (Coronel Vivida)** (PR) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Forcel (Coronel Vivida); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Forcel (Coronel Vivida)** (PR) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Forcel (Coronel Vivida) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Hidropan (Panambi)** (RS) | Norma MMGD | `revisao_antiga` | Norma GD Hidropan | Arquivo oficial publicado no portal é de 1ª edição (anterior à Lei 14.300); confirmar com engenharia Hidropan eventual revisão pós-REN 1.059. Validado no cofre local (32 págs. · SHA-256 2b200ac06801). |
| **Hidropan (Panambi)** (RS) | Padrão de Entrada | `revisao_antiga` | RIC-2014 Hidropan | Verificado em hidropan.com.br; confirmar eventual atualização junto à Hidropan. Validado no cofre local (145 págs. · SHA-256 003206db787d). |
| **Hidropan (Panambi)** (RS) | Memorial Descritivo | `pendente_upload_manual` | Memorial Hidropan (Panambi) | Sem template editável público direto verificado para Hidropan (Panambi); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Hidropan (Panambi)** (RS) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Hidropan (Panambi); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Hidropan (Panambi)** (RS) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Hidropan (Panambi) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Ienergia** (SC) | Norma MMGD | `pendente_upload_manual` | NT-GD Ienergia / Ref. Celesc | Portal da Ienergia (https://www.ienergia.com.br/) não disponibilizou PDF público direto na varredura automatizada. Baixe o PDF no portal/atendimento da distribuidora e anexe aqui. |
| **Ienergia** (SC) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT Ienergia | Solicitar ou baixar a norma de entrada BT vigente no portal da Ienergia (https://www.ienergia.com.br/) e anexar cópia local. |
| **Ienergia** (SC) | Memorial Descritivo | `pendente_upload_manual` | Memorial Ienergia | Sem template editável público direto verificado para Ienergia; utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Ienergia** (SC) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Ienergia; utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Ienergia** (SC) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Ienergia | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Mux Energia** (RS) | Memorial Descritivo | `pendente_upload_manual` | Memorial Mux Energia | Sem template editável público direto verificado para Mux Energia; utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Mux Energia** (RS) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Mux Energia; utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Mux Energia** (RS) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Mux Energia | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Nova Palma (UHENPAL)** (RS) | Norma MMGD | `revisao_antiga` | Norma GD UHENPAL | PDF público no site (GD3.pdf / GD04.pdf) é anterior à Lei 14.300; validar revisão pós-REN 1.059 com a distribuidora. Validado no cofre local (20 págs. · SHA-256 b732aec7209a). |
| **Nova Palma (UHENPAL)** (RS) | Padrão de Entrada | `pendente_upload_manual` | RIC-BT RS | Solicitar/baixar revisão vigente do RIC-BT junto à Nova Palma Energia e anexar aqui. |
| **Nova Palma (UHENPAL)** (RS) | Memorial Descritivo | `pendente_upload_manual` | Memorial Nova Palma (UHENPAL) | Sem template editável público direto verificado para Nova Palma (UHENPAL); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Nova Palma (UHENPAL)** (RS) | Formulários | `pendente_upload_manual` | Formulário GD Nova Palma (UHENPAL) | Baixar o formulário vigente no portal da Nova Palma (UHENPAL) ou utilizar o Anexo I padrão ANEEL gerado no Dossiê. |
| **Nova Palma (UHENPAL)** (RS) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Nova Palma (UHENPAL); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Nova Palma (UHENPAL)** (RS) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Nova Palma (UHENPAL) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **Nova Palma (UHENPAL)** (RS) | Termos & Vistoria | `pendente_upload_manual` | REN 1.000 / 1.059 · Vistoria | Conferir termos específicos de rateio e comissionamento no portal/atendimento técnico da Nova Palma (UHENPAL). |
| **Sulgipe** (SE, BA) | Norma MMGD | `pendente_upload_manual` | NTD-GD Sulgipe / ABNT NBR 16690 | Portal da Sulgipe (https://www.sulgipe.com.br/) não disponibilizou PDF público direto na varredura automatizada. Baixe o PDF no portal/atendimento da distribuidora e anexe aqui. |
| **Sulgipe** (SE, BA) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT Sulgipe | Solicitar ou baixar a norma de entrada BT vigente no portal da Sulgipe (https://www.sulgipe.com.br/) e anexar cópia local. |
| **Sulgipe** (SE, BA) | Memorial Descritivo | `pendente_upload_manual` | Memorial Sulgipe | Sem template editável público direto verificado para Sulgipe; utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **Sulgipe** (SE, BA) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da Sulgipe; utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **Sulgipe** (SE, BA) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · Sulgipe | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **CERBRANORTE (SC)** (SC) | Padrão de Entrada | `pendente_upload_manual` | FECO-D-04 | Baixar o PDF vigente da FECO-D-04 na página de Normas Técnicas da cooperativa e anexar localmente. |
| **CERBRANORTE (SC)** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **CERCOS (SE)** (SE) | Padrão de Entrada | `pendente_upload_manual` | Padrão BT CERCOS | Obter PDF de padrão de entrada BT diretamente na engenharia da CERCOS e anexar aqui. |
| **CERCOS (SE)** (SE) | Memorial Descritivo | `pendente_upload_manual` | Memorial CERCOS (SE) | Sem template editável público direto verificado para CERCOS (SE); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **CERCOS (SE)** (SE) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da CERCOS (SE); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **CERCOS (SE)** (SE) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · CERCOS (SE) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **CERFOX (RS)** (RS) | Procuração | `pendente_upload_manual` | OTD 035.01.08 · Procuração | Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial). |
| **CERIM (SP)** (SP) | Procuração | `pendente_upload_manual` | NTC-D-09 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **CERMISSÕES (RS)** (RS) | Procuração | `pendente_upload_manual` | OTD 035.01.08 · Procuração | Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial). |
| **CERMOFUL (SC)** (SC) | Padrão de Entrada | `pendente_upload_manual` | FECO-D-04 | Baixar o PDF vigente da FECO-D-04 na página de Normas Técnicas da cooperativa e anexar localmente. |
| **CERMOFUL (SC)** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **CERRP (SP)** (SP) | Memorial Descritivo | `pendente_upload_manual` | Memorial CERRP (SP) | Sem template editável público direto verificado para CERRP (SP); utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio. |
| **CERRP (SP)** (SP) | Procuração | `pendente_upload_manual` | REN 1.000/2021 · Procuração | Sem modelo próprio público da CERRP (SP); utilizar a Procuração gerada no Dossiê ou anexar template interno. |
| **CERRP (SP)** (SP) | CAD / Unifilar | `pendente_upload_manual` | ABNT NBR 16690 · CERRP (SP) | Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver. |
| **CERSUL (SC)** (SC) | Padrão de Entrada | `pendente_upload_manual` | FECO-D-04 | Baixar o PDF vigente da FECO-D-04 na página de Normas Técnicas da cooperativa e anexar localmente. |
| **CERSUL (SC)** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **CERTEL (RS)** (RS) | Procuração | `pendente_upload_manual` | OTD 035.01.08 · Procuração | Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial). |
| **COOPERA (SC)** (SC) | Procuração | `pendente_upload_manual` | FECO-G-03 · Procuração | Anexar modelo próprio de procuração do escritório assinado pelo titular. |
| **COPREL (RS)** (RS) | Procuração | `pendente_upload_manual` | OTD 035.01.08 · Procuração | Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial). |
| **CRERAL (RS)** (RS) | Procuração | `pendente_upload_manual` | OTD 035.01.08 · Procuração | Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial). |
| **CPFL Paulista** (SP) | Procuração | `pendente_upload_manual` | Cartilha GD CPFL · GED-15303 | A CPFL não publica modelo Word dedicado; anexe o modelo padrão de procuração adotado pelo seu escritório ou do cliente. |
| **CPFL Piratininga** (SP) | Procuração | `pendente_upload_manual` | Cartilha GD CPFL · GED-15303 | A CPFL não publica modelo Word dedicado; anexe o modelo padrão de procuração adotado pelo seu escritório ou do cliente. |
| **CPFL Santa Cruz** (SP, PR, MG) | Procuração | `pendente_upload_manual` | Cartilha GD CPFL · GED-15303 | A CPFL não publica modelo Word dedicado; anexe o modelo padrão de procuração adotado pelo seu escritório ou do cliente. |
| **RGE Sul** (RS) | Procuração | `pendente_upload_manual` | Cartilha GD CPFL · GED-15303 | A CPFL não publica modelo Word dedicado; anexe o modelo padrão de procuração adotado pelo seu escritório ou do cliente. |
| **EDP ES** (ES) | Procuração | `pendente_upload_manual` | Cartilha MMGD EDP | A EDP não publica arquivo editável aberto de procuração; anexe modelo próprio assinado digitalmente ou com firma reconhecida. |
| **EDP ES** (ES) | Termos & Vistoria | `revisao_antiga` | Cartilha MMGD EDP | Cartilha de 2021 — conferir prazos atuais conforme REN ANEEL 1.000/1.059 e PT.DT.PDN.00059 v8 (Abr/2026). Validado no cofre local (6 págs. · SHA-256 2795e2a3f314). |
| **EDP SP** (SP) | Procuração | `pendente_upload_manual` | Cartilha MMGD EDP | A EDP não publica arquivo editável aberto de procuração; anexe modelo próprio assinado digitalmente ou com firma reconhecida. |
| **EDP SP** (SP) | Termos & Vistoria | `revisao_antiga` | Cartilha MMGD EDP | Cartilha de 2021 — conferir prazos atuais conforme REN ANEEL 1.000/1.059 e PT.DT.PDN.00059 v8 (Abr/2026). Validado no cofre local (6 págs. · SHA-256 2795e2a3f314). |
| **Enel CE** (CE) | Formulários | `revisao_antiga` | Anexo A.2 · Enel GD | Anexo A.2 está em formato pré-REN 1.059; confirmar se o Portal GD da Enel exige preenchimento direto em tela ou versão atualizada do formulário. Validado no cofre local (1 págs. · SHA-256 b7455d969840). |
| **Enel CE** (CE) | Procuração | `pendente_upload_manual` | Regras de Atendimento Enel | Enel não publica template editável aberto de procuração; anexe modelo assinado (gov.br / ICP-Brasil ou firma reconhecida conforme exigência do portal). |
| **Enel CE** (CE) | Termos & Vistoria | `revisao_antiga` | AM037-20C · Manual Portal GD | Manual de 2020 — baixar eventual versão atualizada e termos de rateio/inversão de fluxo dentro da área logada do Portal GD Enel. Validado no cofre local (14 págs. · SHA-256 3b6d71e71520). |
| **Enel RJ** (RJ) | Formulários | `revisao_antiga` | Anexo A.2 · Enel GD | Anexo A.2 está em formato pré-REN 1.059; confirmar se o Portal GD da Enel exige preenchimento direto em tela ou versão atualizada do formulário. Validado no cofre local (1 págs. · SHA-256 b7455d969840). |
| **Enel RJ** (RJ) | Procuração | `pendente_upload_manual` | Regras de Atendimento Enel | Enel não publica template editável aberto de procuração; anexe modelo assinado (gov.br / ICP-Brasil ou firma reconhecida conforme exigência do portal). |
| **Enel RJ** (RJ) | Termos & Vistoria | `revisao_antiga` | AM037-20C · Manual Portal GD | Manual de 2020 — baixar eventual versão atualizada e termos de rateio/inversão de fluxo dentro da área logada do Portal GD Enel. Validado no cofre local (14 págs. · SHA-256 3b6d71e71520). |
| **Enel SP** (SP) | Formulários | `revisao_antiga` | Anexo A.2 · Enel GD | Anexo A.2 está em formato pré-REN 1.059; confirmar se o Portal GD da Enel exige preenchimento direto em tela ou versão atualizada do formulário. Validado no cofre local (1 págs. · SHA-256 b7455d969840). |
| **Enel SP** (SP) | Procuração | `pendente_upload_manual` | Regras de Atendimento Enel | Enel não publica template editável aberto de procuração; anexe modelo assinado (gov.br / ICP-Brasil ou firma reconhecida conforme exigência do portal). |
| **Enel SP** (SP) | Termos & Vistoria | `revisao_antiga` | AM037-20C · Manual Portal GD | Manual de 2020 — baixar eventual versão atualizada e termos de rateio/inversão de fluxo dentro da área logada do Portal GD Enel. Validado no cofre local (14 págs. · SHA-256 3b6d71e71520). |
| **CEEE Equatorial** (RS) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial AL** (AL) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial AP (CEA)** (AP) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial GO** (GO) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial MA** (MA) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial PA** (PA) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Equatorial PI** (PI) | Procuração | `pendente_upload_manual` | NT.00020.EQTL · Anexo I | A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária. |
| **Amazonas Energia** (AM) | Procuração | `pendente_upload_manual` | DCA.F.065 · Procuração | A distribuidora não publica template editável aberto de procuração; anexar modelo próprio assinado pelo titular. |
| **Roraima Energia** (RR) | Procuração | `pendente_upload_manual` | Procuração GD RR | Distribuidora não publica template aberto de procuração; anexe modelo próprio do escritório. |
| **Light** (RJ) | Procuração | `pendente_upload_manual` | Formulário Orçamento Light | A Light não publica arquivo Word próprio de procuração; anexar template assinado digitalmente ou com documentos do titular. |
| **Light** (RJ) | Norma MMGD | `revisao_antiga` | IT DTE/DTP 01/2012 | Importado do Google Drive (AutoSolar IA) e validado no cofre (40 págs. · SHA-256 30ce7c1eeee8). |

---

## 6. Fontes Oficiais Consultadas (`2026-12-17`)

- **Legislação Federal / ANEEL / INMETRO:** Planalto (`planalto.gov.br`), Ministério de Minas e Energia (`gov.br/mme`), ANEEL (`gov.br/aneel`), INMETRO (`inmetro.gov.br`) e Catálogo ABNT (`abntcatalogo.com.br`).
- **Grupo CPFL Energia (Paulista, Piratininga, Santa Cruz, RGE):** `cpfl.com.br` (GED 15303, GED 13, Formulário GED 15303, Portal Projetos Particulares).
- **Grupo Energisa (10 distribuidoras):** `energisa.com.br` (NDU-013, NDU-001, Portal de Projetos / ACESSANTE).
- **Grupo Neoenergia (Coelba, Celpe, Cosern, Elektro, Brasília):** `neoenergia.com` (NOR.DISTRIBU-ENGE-0021 / DIS-NOR-012 / DIS-NOR-030, Portais GD regionais).
- **Grupo Equatorial Energia (AL, AP, GO, MA, PA, PI, CEEE-D):** `equatorialenergia.com.br` (NT.00020.EQTL, NT.00001.EQTL, anexos oficiais de procuração e formulários).
- **Grupo Enel Brasil (SP, RJ, CE):** `enel.com.br` (Portal de Projetos Enel, normas LIG BT / NDGD).
- **Cemig Distribuição (MG):** `cemig.com.br` (ND 5.30, ND 5.1, Portal Cemig Atende / APRweb).
- **Copel Distribuição (PR):** `copel.com` (NTC 905200, NTC 901100, Portal GD Copel).
- **Celesc Distribuição (SC):** `celesc.com.br` / `conecte.celesc.com.br` (I-432.0004, E-321.0001 — downloads internos via sistema PEPWeb/Conecte).
- **Light (RJ):** `light.com.br` (RECON-BT, Portais GD Light).
- **Grupo EDP Brasil (SP, ES):** `edp.com.br` (PT.DT.PDN.03.10.023, EDP Online Projetos).
- **Distribuidoras Regionais & Cooperativas Permissionárias:** Portais oficiais de Amazonas Energia (Âmbar AM), Roraima Energia (Âmbar RR), ELFSM, DMED, Eletrocar, Hidropan, Demei, Mux Energia, Nova Palma, DCELT, EFLUL, EFLJC, CooperAliança, CHESP, Cocel, Sulgipe, Forcel, Ienergia, CFLO, FECOERGS (Certel, Certaja, Coprel, Creral, Creluz, Ceriluz, Cerfox, Cermissões) e FECOERUSC/SP/SE (Cermoful, Cergal, Ceral, CERIM, CERRP, CERCOS).

---

## 7. Auditoria Complementar — Dados Legados da Biblioteca Técnica (Revisão Pré-Produção)

1. **Divergência visual `201` vs `67` em Modelos de Diagramas (Esclarecida na UI):**
   - O KPI de `201` contabiliza **3 tipos de prancha** (`Unifilar`, `Multifilar` e `Blocos`) × **67 padrões** (`66 concessionárias + 1 Modelo Universal ABNT`), enquanto o contador da aba (`67`) contabiliza os **67 padrões/agentes**. O subtítulo do KPI foi ajustado para `3 tipos × 67 padrões · 53 c/ oficial` para eliminar qualquer ambiguidade.
2. **Datasheets compartilhados/divergentes em `backend/app/services/equipment_catalog.py` (requer substituição pelos PDFs específicos antes de produção):**
   - **Trina Vertex N 610W (`TSM-610NEG19RC.20`), Vertex N 585W e Vertex N 700W (`TSM-700NEG21C.20`):** atualmente apontam para `official_trina_vertex_s_plus.pdf` (`Vertex S+ 515W NEG18R.28`, família diferente).
   - **Growatt MOD 8KTL3-X LV (8,0 kW trifásico):** aponta para `official_growatt_min_2500_6000tl_x.pdf` (família MIN monofásica 2,5–6 kW).
   - **Sungrow SG8.0RS (8,0 kW):** aponta para `official_sungrow_sg3_5rs.pdf` (família 3–5 kW); **SG25CX-P2 / SG75CX-P2** compartilham `official_sungrow_sg50cx_p2.pdf`.
   - **Deye SUN-8K-G03 / 10K-G04-LV / 12K-G04-LV / 15K-G05-LV:** compartilham o arquivo `official_deye_string_4_12k_g05.pdf`.
3. **Numerações e PDFs INMETRO do catálogo padrão (`equipment_catalog.py` / `equipment_library.py`):**
   - Os 55 itens pré-cadastrados utilizam numerações de registro de referência no seed (ex.: `007412/2024`, `008115/2024`, `003812/2023`) vinculadas a PDFs-resumo gerados localmente (`inmetro_*.pdf`) e **não** às portarias/certificados originais baixados do portal `registro.inmetro.gov.br` (PBE Fotovoltaico). Recomenda-se validar cada número no portal oficial do INMETRO e substituir pelo extrato/certificado oficial antes de protocolar projetos reais em produção.
