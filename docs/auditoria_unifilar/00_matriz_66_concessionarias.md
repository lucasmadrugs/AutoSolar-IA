# Auditoria de unifilares · 66 distribuidoras

> [Conferência das correções](03_reconferencia_documental.md) · As 12 provas de CPFL-NEO usam dados simulados. A ordem da proteção e da medição está pendente de confirmação em BA e PE. Para a RGE bifásica, confirmar disponibilidade local de 127/220 V. Nenhuma prova substitui um projeto assinado.

Verificação em 2026-12-20 (UTC). [Status por ID](status.json) · [Tentativas e arquivos](download_manifest.json) · [Fila manual](fila_download_manual.md)

## Inventário antes da modularização

- Os 66 IDs, chaves, siglas e nomes de `concessionarias` no SQLite local coincidem com `normas_seed.utility_key_to_slug` e `CONCESSIONARIAS_CAD_RULES`. As 267 combinações distintas de ID e URL das distribuidoras no seed coincidem com os registros globais. Há 534 documentos globais incluindo a base nacional, nenhum com arquivo vinculado. Consulta local somente leitura. Esses dados do SQLite local são históricos. A produção foi verificada separadamente no Passo 0.
- `docs/auditoria_unifilar/` já continha a matriz, status, quatro fichas de padrões, inventário de importação e manifesto. O manifesto anterior contabilizava 298 arquivos, 241 PDFs, 94 PDFs distintos. São dados de outra execução. A pasta ignorada `storage/normas_brutas/` estava ausente e não havia DXF versionado. A classificação anterior de modelo local da Cemig não se confirmou. As fichas anteriores são históricas. Prevalecem as verificações do lote abaixo.
- Existem `scripts/baixar_normas_publicas.py`, `scripts/conectar_supabase.py`, `docs/supabase_setup.md`, `backend/app/services/normas_service.py`, `normalize_database_url` em `core/database.py` e `ensure_supabase_storage_bucket` em `services/storage_service.py`. A triagem por página foi acrescentada nesta tarefa.
- INMETRO tem 55 registros globais distintos e 56 arquivos `inmetro_*.pdf` com identificação AutoSolar. O sincronizador `equipment_library.py` cria resumos locais por `_generate_reference_pdf` a partir do catálogo. A presença desses PDFs não comprova certificação ou vigência. Nenhum número foi conferido no portal do INMETRO.

## O que o painel mede

Em `frontend/src/app/biblioteca/page.tsx`, o KPI soma `total_models` e o tamanho de `universal_models`. Sem filtros, `list_diagram_library()` retorna 66 × 3 = 198 e mais 3 universais, total **201**. Os modos são simplificado, completo e multifilar. A aba calcula `total_utilities + 1`, ou **67** famílias. **53** é o número de distribuidoras com ao menos uma referência em `get_official_documents_for_rule`, incluindo portais e documentos compartilhados (47 IDs distintos). Nenhum desses indicadores mede fidelidade gráfica.

`cad_service.generate_unifilar_bundle` atende à Biblioteca, projetos e dossiê. Antes da refatoração, o modo selecionava uma das três rotinas compartilhadas. O carimbo ocupava sempre a mesma área. Os 11 valores de `stamp_layout` mudavam o texto. Nenhuma das 66 tinha geometria exclusiva. Só Enel SP, RJ e CE habilitavam por padrão a seccionadora CA visível. O Universal ABNT é o fallback explícito.

## Lote CPFL-NEO · verificação de produção

As consultas de leitura às visões do PostgreSQL via API autenticada e ao Storage privado confirmaram 66 distribuidoras, 673 documentos globais (338 com anexo, 335 sem), 66 regras, 55 documentos de equipamentos e 118 objetos (268.761.588 bytes). Nenhuma alteração no Supabase. Os 55 documentos de equipamentos ficaram fora da triagem.

Dos 92 registros do recorte, 76 apontam para objetos presentes. A seleção para unifilares gerou 32 vínculos de arquivos e 10 PDFs distintos por SHA-256. Foram classificadas 585 páginas. A norma principal e a de entrada estão disponíveis para todas as seis distribuidoras.

O lote CPFL-NEO usa duas geometrias de grupo e seis especificações. Cada grupo compartilha a mesma norma principal comprovada pelo hash. São seis adaptações por texto normativo e zero reproduções oficiais. Uso limitado ao unifilar completo A3, BT, inversor string único com carga local e medição direta. As outras variantes mantêm o Universal identificado. A conformidade da instalação e a vigência no portal seguem sujeitas a conferência.

## Provas do lote CPFL-NEO

O par de provas usa 4,44 e 11,70 kWp. A primeira ligação é bifásica, exceto em Pernambuco, onde a tabela 2 prevê monofásica ou trifásica. A segunda é trifásica. O relatório de cada par contém o resultado após reabrir os DXFs.

| Auditoria | 4,44 kWp | 11,70 kWp | Erros / reparos |
|---|---|---|---|
| [CPFL Paulista](lotes/cpfl-paulista_audit.md) | [DXF](previews/cpfl-paulista/individual-bi.dxf) · [PDF](previews/cpfl-paulista/individual-bi.pdf) · [PNG](previews/cpfl-paulista/individual-bi.png) | [DXF](previews/cpfl-paulista/individual-tri.dxf) · [PDF](previews/cpfl-paulista/individual-tri.pdf) · [PNG](previews/cpfl-paulista/individual-tri.png) | [0 / 0](previews/cpfl-paulista/audit.json) |
| [CPFL Piratininga](lotes/cpfl-piratininga_audit.md) | [DXF](previews/cpfl-piratininga/individual-bi.dxf) · [PDF](previews/cpfl-piratininga/individual-bi.pdf) · [PNG](previews/cpfl-piratininga/individual-bi.png) | [DXF](previews/cpfl-piratininga/individual-tri.dxf) · [PDF](previews/cpfl-piratininga/individual-tri.pdf) · [PNG](previews/cpfl-piratininga/individual-tri.png) | [0 / 0](previews/cpfl-piratininga/audit.json) |
| [CPFL Santa Cruz](lotes/cpfl-santa-cruz_audit.md) | [DXF](previews/cpfl-santa-cruz/individual-bi.dxf) · [PDF](previews/cpfl-santa-cruz/individual-bi.pdf) · [PNG](previews/cpfl-santa-cruz/individual-bi.png) | [DXF](previews/cpfl-santa-cruz/individual-tri.dxf) · [PDF](previews/cpfl-santa-cruz/individual-tri.pdf) · [PNG](previews/cpfl-santa-cruz/individual-tri.png) | [0 / 0](previews/cpfl-santa-cruz/audit.json) |
| [RGE Sul](lotes/rge-sul_audit.md) | [DXF](previews/rge-sul/individual-bi.dxf) · [PDF](previews/rge-sul/individual-bi.pdf) · [PNG](previews/rge-sul/individual-bi.png) | [DXF](previews/rge-sul/individual-tri.dxf) · [PDF](previews/rge-sul/individual-tri.pdf) · [PNG](previews/rge-sul/individual-tri.png) | [0 / 0](previews/rge-sul/audit.json) |
| [Neoenergia Coelba](lotes/neoenergia-coelba_audit.md) | [DXF](previews/neoenergia-coelba/individual-bi.dxf) · [PDF](previews/neoenergia-coelba/individual-bi.pdf) · [PNG](previews/neoenergia-coelba/individual-bi.png) | [DXF](previews/neoenergia-coelba/individual-tri.dxf) · [PDF](previews/neoenergia-coelba/individual-tri.pdf) · [PNG](previews/neoenergia-coelba/individual-tri.png) | [0 / 0](previews/neoenergia-coelba/audit.json) |
| [Neoenergia Celpe](lotes/neoenergia-celpe_audit.md) | [DXF](previews/neoenergia-celpe/individual-mono.dxf) · [PDF](previews/neoenergia-celpe/individual-mono.pdf) · [PNG](previews/neoenergia-celpe/individual-mono.png) | [DXF](previews/neoenergia-celpe/individual-tri.dxf) · [PDF](previews/neoenergia-celpe/individual-tri.pdf) · [PNG](previews/neoenergia-celpe/individual-tri.png) | [0 / 0](previews/neoenergia-celpe/audit.json) |

## Lote ENERGISA-A

[Seis fichas, doze provas e seis cadernos](05_energisa_a.md). Em 18/12/2026, o conjunto CPFL, Neoenergia e Energisa soma 12 distribuidoras com adaptação BT por norma em três geometrias de grupo. Oito têm Modelo Norma para consulta, duas da Neoenergia e seis da Energisa. Nenhum DXF foi classificado como reprodução oficial.

## Lote ENERGISA-B

[Quatro fichas, seis provas e três cadernos](06_energisa_b.md). Total de 15 distribuidoras com adaptação de BT em três geometrias de grupo, 11 cadernos Modelo Norma e nenhuma reprodução oficial em DXF. Acre e Rondônia aguardam confirmação da conexão de GD em 220/127 V. Borborema aguarda comprovação de abrangência.

## Lote NEOENERGIA-B

[Elektro, Cosern e Brasília](07_neoenergia_b.md) somam três cadernos e seis estudos de BT. As três aguardam esclarecimento sobre a posição do disjuntor geral. Total de 18 adaptações, 14 cadernos e 36 provas. A Biblioteca mantém 67 padrões com três modos cada, ou 201 combinações. Nenhum DXF foi promovido a reprodução oficial.

## Lote 3 · Enel, Light e EDP

[Relatório e 12 provas](08_lote_3.md). Total acumulado de 24 adaptações BT, 20 cadernos Modelo Norma, 48 provas individuais, quatro pendências documentais e 38 distribuidoras fora dos lotes processados. Nenhuma reprodução oficial de DXF.

## Lote 4 · Equatorial

[Sublotes 4A e 4B](09_lote_4_equatorial.md) · Sete especificações e uma geometria de grupo. A Biblioteca soma 27 cadernos. Acumulado de 31 adaptações BT, 62 provas individuais, quatro pendências documentais e 31 distribuidoras ainda fora dos lotes. Nenhum DXF classificado como reprodução oficial.

## Lote 5 · Estaduais e regionais

[Sublotes 5A, 5B e 5C](10_lote_5_regionais.md) · Quatro estudos de BT exclusivos da Biblioteca e 14 pendências documentais. Total de 31 cadernos, 35 adaptações BT, 70 provas, 18 pendências documentais e 13 cadastros ainda fora dos lotes. Nenhum DXF promovido a reprodução oficial. As 201 opções continuam sendo três modalidades por padrão, incluindo o Universal.

## Lote 6 · Cooperativas e permissionárias

[Resultados e fontes](11_lote_6_cooperativas.md) · Fechamento dos 66 cadastros em 20/12/2026. São 42 adaptações de estudo, 24 pendências documentais, 84 provas individuais e 38 cadernos. As 201 opções representam 67 padrões com três modos, incluindo o Universal. Não há reprodução oficial integral nem cadastro sem lote. As cinco empresas do RS compartilham o desenho da OTD. CERBRANORTE e CERIM compartilham a topologia dos dois desenhos publicados, com requisitos próprios.

## Fechamento dos seis lotes

[Revisão do inventário](12_fechamento_66.md). Depois dos 38 cadernos contabilizados ao fim do lote 6, foram incluídos os quatro cadernos do grupo CPFL. Saldo de 42 cadernos para 42 estudos em BT. As outras 24 empresas permanecem com o Universal por falta de documentação aplicável. Os apontamentos históricos de 1B registram essa ausência e não constituem validação normativa.

## Matriz

Os resultados de 1B são históricos. Esses três IDs não foram reprocessados neste lote.

| Lote | ID | Sigla | Nome | Grupo | UF | Geometria | Estado |
|---|---|---|---|---|---|---|---|
| CPFL-NEO | `cpfl-paulista` | CPFL Paulista | CPFL Paulista — Cia. Paulista de Força e Luz | Grupo CPFL Energia | SP | BT · B.1 | conforme_texto_norma |
| CPFL-NEO | `cpfl-piratininga` | CPFL Piratininga | CPFL Piratininga — Cia. Piratininga de Força e Luz | Grupo CPFL Energia | SP | BT · B.1 | conforme_texto_norma |
| CPFL-NEO | `cpfl-santa-cruz` | CPFL Santa Cruz | CPFL Santa Cruz — Cia. Luz e Força Santa Cruz | Grupo CPFL Energia | SP, PR, MG | BT · B.1 | conforme_texto_norma |
| CPFL-NEO | `rge-sul` | RGE Sul | RGE Sul Distribuidora de Energia S.A. (Grupo CPFL) | Grupo CPFL Energia | RS | BT · B.1 | conforme_texto_norma |
| LOTE-3 | `edp-sp` | EDP SP | EDP São Paulo Distribuição de Energia S.A. | Grupo EDP Brasil | SP | BT · PT.DT.PDN.00059 | conforme_texto_norma |
| LOTE-3 | `edp-es` | EDP ES | EDP Espírito Santo Distribuição de Energia S.A. | Grupo EDP Brasil | ES | BT · PT.DT.PDN.00059 | conforme_texto_norma |
| ENERGISA-A | `energisa-minas-rio` | Energisa Minas Rio | Energisa Minas Rio — Distribuidora de Energia S.A. (incl. Nova Friburgo) | Grupo Energisa | MG, RJ, SP | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-A | `energisa-sul-sudeste` | Energisa Sul-Sudeste | Energisa Sul-Sudeste — Distribuidora de Energia S.A. | Grupo Energisa | SP, PR, MG | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-A | `energisa-mt` | Energisa MT | Energisa Mato Grosso — Distribuidora de Energia S.A. | Grupo Energisa | MT | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-A | `energisa-ms` | Energisa MS | Energisa Mato Grosso do Sul — Distribuidora de Energia S.A. | Grupo Energisa | MS | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-A | `energisa-to` | Energisa TO | Energisa Tocantins — Distribuidora de Energia S.A. | Grupo Energisa | TO | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-A | `energisa-pb` | Energisa PB | Energisa Paraíba — Distribuidora de Energia S.A. | Grupo Energisa | PB | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-B | `energisa-borborema` | Energisa Borborema | Energisa Borborema — Distribuidora de Energia S.A. (Campina Grande/PB) | Grupo Energisa | PB | Universal | pendente_documento |
| ENERGISA-B | `energisa-se` | Energisa SE | Energisa Sergipe — Distribuidora de Energia S.A. | Grupo Energisa | SE | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-B | `energisa-ro` | Energisa RO | Energisa Rondônia — Distribuidora de Energia S.A. (antiga Ceron) | Grupo Energisa | RO | BT · NDU 013.01 | conforme_texto_norma |
| ENERGISA-B | `energisa-ac` | Energisa AC | Energisa Acre — Distribuidora de Energia S.A. (antiga Eletroacre) | Grupo Energisa | AC | BT · NDU 013.01 | conforme_texto_norma |
| CPFL-NEO | `neoenergia-coelba` | Neoenergia Coelba | Neoenergia Coelba — Cia. de Eletricidade do Estado da Bahia | Grupo Neoenergia | BA | BT · DIS-NOR-031 | conforme_texto_norma |
| CPFL-NEO | `neoenergia-celpe` | Neoenergia Celpe | Neoenergia Pernambuco (Celpe) | Grupo Neoenergia | PE | BT · DIS-NOR-031 | conforme_texto_norma |
| NEOENERGIA-B | `neoenergia-cosern` | Neoenergia Cosern | Neoenergia Cosern — Cia. Energética do Rio Grande do Norte | Grupo Neoenergia | RN | BT · DIS-NOR-031 | conforme_texto_norma |
| NEOENERGIA-B | `neoenergia-elektro` | Neoenergia Elektro | Neoenergia Elektro — Elektro Redes S.A. | Grupo Neoenergia | SP, MS | BT · DIS-NOR-031 | conforme_texto_norma |
| NEOENERGIA-B | `neoenergia-brasilia` | Neoenergia Brasília | Neoenergia Distribuição Brasília (antiga CEB-D) | Grupo Neoenergia | DF | BT · DIS-NOR-031 | conforme_texto_norma |
| 4A | `equatorial-pa` | Equatorial PA | Equatorial Pará Distribuidora de Energia S.A. (antiga Celpa) | Grupo Equatorial Energia | PA | BT · NT.00020.EQTL | conforme_texto_norma |
| 4A | `equatorial-ma` | Equatorial MA | Equatorial Maranhão Distribuidora de Energia S.A. (antiga Cemar) | Grupo Equatorial Energia | MA | BT · NT.00020.EQTL | conforme_texto_norma |
| 4A | `equatorial-pi` | Equatorial PI | Equatorial Piauí Distribuidora de Energia S.A. (antiga Cepisa) | Grupo Equatorial Energia | PI | BT · NT.00020.EQTL | conforme_texto_norma |
| 4B | `equatorial-al` | Equatorial AL | Equatorial Alagoas Distribuidora de Energia S.A. (antiga Ceal) | Grupo Equatorial Energia | AL | BT · NT.00020.EQTL | conforme_texto_norma |
| 4B | `equatorial-ap` | Equatorial AP (CEA) | CEA Equatorial — Cia. de Eletricidade do Amapá | Grupo Equatorial Energia | AP | BT · NT.00020.EQTL | conforme_texto_norma |
| 4A | `equatorial-go` | Equatorial GO | Equatorial Goiás Distribuidora de Energia S.A. (antiga Enel GO / Celg) | Grupo Equatorial Energia | GO | BT · NT.00020.EQTL | conforme_texto_norma |
| 4B | `ceee-equatorial` | CEEE Equatorial | CEEE Equatorial — Cia. Estadual de Distribuição de Energia Elétrica (RS) | Grupo Equatorial Energia | RS | BT · NT.00020.EQTL | conforme_texto_norma |
| LOTE-3 | `enel-sp` | Enel SP | Enel Distribuição São Paulo (antiga Eletropaulo) | Grupo Enel Brasil | SP | BT · GRI-EDBR-CNC-GRI-0005 | conforme_texto_norma |
| LOTE-3 | `enel-rj` | Enel RJ | Enel Distribuição Rio (antiga Ampla) | Grupo Enel Brasil | RJ | BT · GRI-EDBR-CNC-GRI-0005 | conforme_texto_norma |
| LOTE-3 | `enel-ce` | Enel CE | Enel Distribuição Ceará (antiga Coelce) | Grupo Enel Brasil | CE | BT · GRI-EDBR-CNC-GRI-0005 | conforme_texto_norma |
| 1B | `cemig-d` | Cemig-D | Cemig Distribuição S.A. | Cemig | MG | Universal | pendente_documento |
| LOTE-3 | `light` | Light | Light Serviços de Eletricidade S.A. (RJ) | Light | RJ | BT · NT-GD-BT | conforme_texto_norma |
| 1B | `copel-dis` | Copel-DIS | Copel Distribuição S.A. | Copel | PR | Universal | pendente_documento |
| 1B | `celesc-dis` | Celesc-DIS | Celesc Distribuição S.A. | Celesc | SC | Universal | pendente_documento |
| 5A | `amazonas-energia` | Amazonas Energia | Amazonas Energia S.A. (Âmbar Energia AM) | Independentes Norte | AM | Universal | pendente_documento |
| 5A | `roraima-energia` | Roraima Energia | Roraima Energia S.A. (Âmbar Energia RR) | Independentes Norte | RR | Universal | pendente_documento |
| 5A | `elfsm` | ELFSM (Santa Maria) | Empresa Luz e Força Santa Maria S.A. (ES) | Concessionárias Regionais ANEEL | ES | Estudo BT | conforme_texto_norma |
| 5A | `dmed` | DMED (Poços de Caldas) | DME Distribuição S.A. — Poços de Caldas (MG) | Concessionárias Regionais ANEEL | MG | Universal | pendente_documento |
| 5A | `sulgipe` | Sulgipe | Sulgipe — Cia. Sul Sergipana de Eletricidade | Concessionárias Regionais ANEEL | SE, BA | Universal | pendente_documento |
| 5A | `chesp` | CHESP (Ceres/GO) | CHESP — Cia. Hidroelétrica São Patrício (GO) | Concessionárias Regionais ANEEL | GO | Universal | pendente_documento |
| 5B | `cocel` | Cocel (Campo Largo) | Cocel — Cia. Campolarguense de Energia (PR) | Concessionárias Regionais ANEEL | PR | Universal | pendente_documento |
| 5B | `forcel` | Forcel (Coronel Vivida) | Forcel — Força e Luz Coronel Vivida Ltda. (PR) | Concessionárias Regionais ANEEL | PR | Universal | pendente_documento |
| 5B | `eletrocar` | Eletrocar (Carazinho) | Eletrocar — Centrais Elétricas de Carazinho S.A. (RS) | Concessionárias Regionais ANEEL | RS | Universal | pendente_documento |
| 5B | `hidropan` | Hidropan (Panambi) | Hidropan — Hidroelétrica Panambi S.A. (RS) | Concessionárias Regionais ANEEL | RS | Estudo BT | conforme_texto_norma |
| 5B | `demei` | Demei (Ijuí) | DEMEI — Depto. Municipal de Energia de Ijuí (RS) | Concessionárias Regionais ANEEL | RS | Universal | pendente_documento |
| 5B | `mux-energia` | Mux Energia | Muxfeldt Marin & Cia. Ltda. — Mux Energia (RS) | Concessionárias Regionais ANEEL | RS | Universal | pendente_documento |
| 5C | `nova-palma-uhenpal` | Nova Palma (UHENPAL) | Nova Palma Energia — Usina Hidroelétrica Nova Palma Ltda. (RS) | Concessionárias Regionais ANEEL | RS | Estudo BT | conforme_texto_norma |
| 5C | `cflo-energisa` | CFLO / Bragança (Ref.) | Concessionárias Municipais / Padrão Nacional ANEEL (Genérico) | Concessionárias Regionais ANEEL | SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ | Universal | pendente_documento |
| 6A | `cooperalianca` | CooperAliança | CooperAliança — Cooperativa Aliança (Içara/SC) | Concessionárias Regionais ANEEL | SC | Universal | pendente_documento |
| 5C | `efljc` | EFLJC (João Cesa) | EFLJC — Empresa Força e Luz João Cesa Ltda. (SC) | Concessionárias Regionais ANEEL | SC | Universal | pendente_documento |
| 6A | `coopera` | COOPERA (SC) | COOPERA — Cooperativa Pioneira de Eletrificação (Forquilhinha/SC) | Cooperativas Permissionárias | SC | Universal | pendente_documento |
| 6A | `cerbranorte` | CERBRANORTE (SC) | CERBRANORTE — Cooperativa de Eletrificação Braço do Norte (SC) | Cooperativas Permissionárias | SC | Estudo BT | conforme_texto_norma |
| 6A | `cermoful` | CERMOFUL (SC) | CERMOFUL Energia — Cooperativa Fumacense de Eletricidade (SC) | Cooperativas Permissionárias | SC | Universal | pendente_documento |
| 6A | `cersul` | CERSUL (SC) | CERSUL — Cooperativa de Distribuição de Energia Elétrica do Sul (SC) | Cooperativas Permissionárias | SC | Universal | pendente_documento |
| 6B | `certel` | CERTEL (RS) | CERTEL Energia — Cooperativa Regional de Desenvolvimento Teutônia (RS) | Cooperativas Permissionárias | RS | Estudo BT | conforme_texto_norma |
| 6B | `coprel` | COPREL (RS) | COPREL Cooperativa de Energia (Ibirubá/RS) | Cooperativas Permissionárias | RS | Estudo BT | conforme_texto_norma |
| 6B | `cerfox` | CERFOX (RS) | CERFOX — Cooperativa de Distribuição de Energia Fontoura Xavier (RS) | Cooperativas Permissionárias | RS | Estudo BT | conforme_texto_norma |
| 6B | `cermissoes` | CERMISSÕES (RS) | CERMISSÕES — Cooperativa de Distribuição de Energia das Missões (RS) | Cooperativas Permissionárias | RS | Estudo BT | conforme_texto_norma |
| 6B | `creral` | CRERAL (RS) | CRERAL — Cooperativa Regional de Eletrificação Rural do Alto Uruguai (RS) | Cooperativas Permissionárias | RS | Estudo BT | conforme_texto_norma |
| 5C | `eflul` | EFLUL (Urussanga) | EFLUL — Empresa Força e Luz de Urussanga Ltda. (SC) | Concessionárias Regionais ANEEL | SC | Universal | pendente_documento |
| 5C | `dcelt` | DCELT (SC) | DCELT Energia — Distribuidora Catarinense de Energia Elétrica (SC) | Concessionárias Regionais ANEEL | SC | Estudo BT | conforme_texto_norma |
| 5C | `ienergia` | Ienergia | Ienergia — Empresa Força e Luz de Igrejinha / Ienergia (SC) | Concessionárias Regionais ANEEL | SC | Universal | pendente_documento |
| 6C | `cerim` | CERIM (SP) | CERIM — Cooperativa de Eletrificação e Desenvolvimento da Região de Itu-Mairinque (SP) | Cooperativas Permissionárias | SP | Estudo BT | conforme_texto_norma |
| 6C | `cerrp` | CERRP (SP) | CERRP — Cooperativa de Eletrificação Rural da Região de Promissão (SP) | Cooperativas Permissionárias | SP | Universal | pendente_documento |
| 6C | `cercos` | CERCOS (SE) | CERCOS — Cooperativa de Eletrificação e Desenvolvimento Rural Centro Sul de Sergipe | Cooperativas Permissionárias | SE | Universal | pendente_documento |
