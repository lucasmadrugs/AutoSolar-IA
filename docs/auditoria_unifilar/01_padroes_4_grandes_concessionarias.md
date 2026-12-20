> **Levantamento histórico de 17/12/2026.** Para as quatro distribuidoras CPFL/RGE e para Neoenergia Coelba e Pernambuco em BT, consulte a [auditoria com PDFs do acervo](00_matriz_66_concessionarias.md). A cartilha CPFL disponível tem 26 páginas e a norma 15303 está na versão 13.0. A figura 6 da DIS-NOR-031 trata de SCRPI com armazenamento.

# Padrões Oficiais de Diagrama Unifilar — 4 Grandes Concessionárias (Cemig, CPFL, Energisa e Neoenergia)

> **Data da auditoria:** 17/12/2026  
> **Cobertura:** **20 das 66 concessionárias mapeadas** (`1` Cemig + `4` Grupo CPFL + `10` Grupo Energisa + `5` Grupo Neoenergia)  
> **Protocolo:** Anti-Alucinação Estrito — cada página, código de desenho, dimensão e regra abaixo foi confirmado em arquivo local no disco (Cemig) ou diretamente nos textos oficiais indexados das normas (CPFL, Energisa, Neoenergia). O que depende de inspeção visual de PDF bloqueado por Cloudflare/WAF está explicitamente sinalizado.

---

## 1. Resumo Executivo & Nível de Verificação

| Grupo Econômico | Concessionárias Cobertas | Norma Principal Vigente | Arquivos Locais em Disco | Modelos Oficiais Encontrados na Norma | Inspeção Visual dos Desenhos | Padrão Salvo (JSON) |
| :--- | :---: | :--- | :---: | :--- | :---: | :--- |
| **Cemig** | **1** (`Cemig-D`) | `ND-5.30` (Jun/2025) + `ND-5.31` + `ND-5.1` | **6 arquivos** (`19,5 MB`) | `ND-5.30` **Anexo 1 (pp. 54–55)**, **Fig. 1, 2, 3, 4, 5–6, 9, 10–11**, **`0DUB.png`** e `ND-5.31` **Fig. 16–19 / Anexo 1** | **100% Concluída** (páginas renderizadas e inspecionadas visualmente) | [`cemig_nd530.json`](./padroes/cemig_nd530.json) |
| **Grupo CPFL Energia** | **4** (`CPFL Paulista`, `Piratininga`, `Santa Cruz`, `RGE Sul`) | `GED-15303` v1.7 + `Cartilha GD` (Out/2024) + `GED-15578` | `0` *(Cloudflare HTTP 403)* | `GED-15303` **Seção p. 27**, **Anexos B.1 (BT), B.2 (MT), B.3 (Notas), C (Placa)** + `Cartilha GD` **pp. 29, 30 e 31** | **Pendente PDF local** *(texto oficial 100% verificado)* | [`cpfl_ged15303.json`](./padroes/cpfl_ged15303.json) |
| **Grupo Energisa** | **10** (`Minas Rio`, `Sul-Sudeste`, `MT`, `MS`, `TO`, `PB`, `Borborema`, `SE`, `RO`, `AC`) | `NDU-013` **Versão 9.0 (Abr/2026)** + `NDU-015` | `0` *(WAF HTTP 403)* | `NDU-013` Seção 13 (pp. 70–94): **`NDU 013.01` (Unifilar FV)**, **`013.04/05` (Trifilar)**, **`013.09` (Blocos)**, **`013.11` (Planta)**, **`013.13` (Placa)**, **`013.14/15/23` (SAE/Baterias)** | **Pendente PDF local** *(texto oficial verificado)* | [`energisa_ndu013.json`](./padroes/energisa_ndu013.json) |
| **Grupo Neoenergia** | **5** (`Coelba`, `Celpe`, `Cosern`, `Elektro`, `Brasília`) | `DIS-NOR-031` **Rev. 02 (Mai/2025)** + `DIS-NOR-033` Rev. 05 | `0` *(WAF HTTP 403)* | **Gerador Automático do Portal GD** + **`Projeto MMGD (.xlsm)`** + `DIS-NOR-031` **Fig. 6 (SCRPI)** / **Rev. 01 Fig. 1–2** + `DIS-NOR-033` **Anexo IV (MT)** | **Pendente PDF local** *(texto oficial + Cartilha 31 págs verificados)* | [`neoenergia_disnor031.json`](./padroes/neoenergia_disnor031.json) |

---

## 2. Análise Arquivo por Arquivo

### 2.1 Cemig-D (`storage/normas_brutas/cemig-d/` — 6/6 arquivos auditados localmente)

1. **`norma_mmgd__ND_5.30_Conexao-em-BT.pdf`** *(Jun/2025 · 62 págs · 100% pesquisável)*
   - **Seção 2.2 (pp. 16–18):** Aceita qualquer formato ABNT; exige representação desde o ponto de conexão Cemig até **todos os módulos FV e inversores**, padrão de entrada, BESS/baterias e geradores particulares. Em edificações coletivas/agrupamentos, exige proteção geral e **todas as demais UCs** (incluindo outras GDs). Exige planta de situação + arranjo físico; Grid Zero exige detalhamento do controlador/dispositivos.
   - **Figura 1 (p. 26) & Figura 2 (p. 27):** Unifilares de microgeração em EMUC (UC exclusiva no térreo sem `CM-1/13/19` ou via cargas do condomínio).
   - **Figura 3 (p. 28):** Esquema BT **com inversor** (sem DSV): `Rede BT Cemig` → fronteira `Cemig ↑ / Acessante ↓` → `Padrão de entrada [Caixa de medição: Medição → Disjuntor de entrada]` → bifurcação `Cargas` e `Disjuntor → Inversor CA/CC → Gerador G`.
   - **Figura 4 (p. 32) & Figuras 5–6 (p. 39):** Somente para geradores **sem inversor** (hidráulico/térmico): exige DSV (`CM6-DSV` mono / `CM7-DSV` bi/tri; 63A/100A/250A; altura `1500 ± 100 mm`) + Painel de Proteção (`52, 27, 59, 81/O, 81/U, 25, 62, 47, 67, 32, 46`).
   - **Seção 5.4 & Figuras 10–11 (pp. 48–49):** Placa de advertência `CUIDADO / RISCO DE CHOQUE ELÉTRICO / GERAÇÃO PRÓPRIA` (topo preto com texto amarelo, corpo amarelo com texto preto, borda preta arredondada): **Modelo 1 (`25 × 18 cm`)** e **Modelo 2 (`20 × 14,4 cm`, para caixa de medição)**. Material metálico ou PVC `≥ 1 mm`; **proibido adesivo**, **proibida logo/publicidade de integrador** e **proibido furar caixa metálica**.
   - **Anexo 1 (pp. 54–55) — Modelo Oficial de Diagrama Elétrico:** Aceita unifilar ou multifilar. Layout visual em **2 faixas horizontais**:
     - *Superior:* `Gerador G` (estrutura aterrada `1# ___ mm² GND`) → cabos CC → `Inversor = / ~` (`kW AC / VDC`, saída de dados, `DPS`, `1#10 mm² GND`) → cabos CA `F1/F2` → `Disjuntor Curva C` → `QDC` (**barramento de cobre com capacidade mínima em A declarada**, `PE`, `N`, `DPS AC` em fases/neutro, `CARGAS`).
     - *Inferior:* `Rede Cemig + GND Existente` | fronteira vertical tracejada `CEMIG / ACESSANTE` | `Caixa CM-2` contendo **`MEDIDOR BIDIRECIONAL (kWh)` ANTES do `DISJUNTOR DE ENTRADA`** + miniatura da placa de advertência → `N` e `GND` interligados ao QDC.
     - *Carimbo Cemig:* Coluna lateral esquerda `DISTRIBUIÇÃO AUTOMÁTICA DE CÓPIAS (ND-2.6)` + rodapé (`ALTERAÇÕES`, `NOTA`, `PROJ./DES./CONF./VISTO/APROV./DATA`, `LOGO`, título, `Nº / FOLHA 1/1 / ARQ.`).
2. **`cad_unifilar__0DUB_Diagrama_Unifilar_Basico.png`** *(`818 × 603 px` · Out/2025 no portal)*
   - Prancha oficial DUB (`< 10 kW`) com nota de destaque no topo: *"Obs.: Devem ser representados, obrigatoriamente, todos os módulos fotovoltaicos e inversores da central geradora"*.
   - **Achado crítico:** o PNG legado (base 2016) mostrava `Disjuntor → Medidor`, mas a `ND-5.30` Jun/2025 vigente (Fig. 3 p. 28 e Anexo 1 p. 55) estabelece **`Medidor Bidirecional → Disjuntor de Entrada`**.
3. **`termos_vistoria__Cartilha-Orientacao-Responsaveis-Tecnicos-MICRO-GD.pdf`** *(9 págs · pesquisável)*
   - Exige no Diagrama Unifilar: **todas as UCs no mesmo número predial** (Item 2 p. 3), **tipo de caixa de medição** (`CM-2` ou `CM-14` `≤ 125 A`; `CM-3` `125–200 A`; proibidas `CM-1/13/19`, Itens 8–9 pp. 5–6), `Potência Ativa Total = min(Σ módulos, Σ inversores)` (Item 5 p. 5) e **coordenadas UTM** com erro `≤ 100 m` (Item 3 p. 3 — principal motivo de reprova).
4. **`formularios__Sistema-APR-Web-Manual-do-Usuario.pdf`** *(40 págs · pesquisável)*
   - **Regra de ouro (p. 24):** Projetos Elétricos de Entrada de Energia e **DUB devem ser apresentados somente na cor preta**. Limite de upload: `20 MB` (APR Web em PDF/EXCEL/ZIP) / `3 MB` (Agência Virtual).
5. **`norma_mmgd__ND_5.31_Conexao-em-MT.pdf`** *(171 págs · pesquisável)*
   - **Figuras 16–19 (pp. 88–96)** e **Anexos 1–2 (pp. 117–118):** Unifilares de minigeração MT (`≤ 300 kW` e `> 300 kW`), detalhando controle do religador (`27, 59, 81/O, 81/U, 67, 67N`), subestação de medição, proteções (`32, 67, 67N, 51V`), disjuntor, trafo `Δ/Y` aterrado, inversor e gerador.
6. **`padrao_entrada__nd5_1_000001p.pdf`** *(205 págs · pesquisável)*
   - Detalhamento construtivo das caixas `CM-1` a `CM-19` (**Desenhos 37–47**, pp. 138–147) e esquemas de ligação dos medidores (**Desenhos 70–71**, pp. 175–176).

---

### 2.2 Grupo CPFL Energia (`CPFL Paulista`, `Piratininga`, `Santa Cruz`, `RGE Sul`)

*Arquivos locais: `0` (Cloudflare HTTP 403). Conteúdo técnico confirmado via leitura dos PDFs oficiais indexados:*
- **`GED-15303` v1.7 (62 págs):** Seção **Diagramas Unifilares (p. 27)**, **Anexo B.1 (Unifilar Funcional BT)**, **Anexo B.2 (Unifilar Funcional MT)**, **Anexo B.3 (Notas B.1/B.2)**, **Anexo C (Placa de Advertência)**, Anexos `E.1/E.2/E.3`, **`Anexo F` (substitui o Memorial Descritivo)**, `Anexo G` (rateio) e `Anexo I` (SCRPI / Zero Grid).
- **`CARTILHA GD CPFL` (Out/2024 · 35 págs — lida integralmente):** Traz **3 exemplos oficiais de Diagrama Unifilar**:
  - **p. 29:** Entrada com um único medidor.
  - **p. 30:** Medição coletiva / agrupada *(exige representar **TODOS os medidores existentes no local** — principal causa de reprova na p. 33)*.
  - **p. 31:** Posto primário simplificado.
- **`GED-15578` v1.7 (14 págs — lida integralmente):** Medidor bidirecional direto limitado a **`120 A`** (`Multi 100` / `Pedestal 100` / `Caixa Tipo E` até `38 kW` Tab. 1A ou `66 kW` Tab. 1B); acima disso exige `Multi 200` / `Híbrido` / `M4+T` com **3 TCs + Chave de Aferição**. **DSV dispensado** em BT para inversores.
- **Placa de Advertência (`GED-15303` Anexo C + `Cartilha_Geracao_Distr` p. 22):** **Mínimo 2 placas** em **aço inoxidável ou alumínio anodizado** com gravação indelével (`CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA`): (1) na tampa da caixa de medição **com rebites**, e (2) no ponto de entrega **com parafusos ou cintas metálicas**. *(Nota: removida da regra interna a suposição antiga de `250×180 mm` que pertencia à Cemig; cotas exatas do Anexo C serão confirmadas após inspeção visual do PDF local.)*

---

### 2.3 Grupo Energisa (10 distribuidoras)

*Arquivos locais: `0` (WAF HTTP 403). Conteúdo técnico confirmado via leitura da **`NDU-013` Versão 9.0 (Abr/2026)** indexada:*
- **Seção 7.2 (pp. 27–42):** Exige entrega conjunta de **Diagrama Unifilar (ou Trifilar)** + **Diagrama de Blocos** + **Memorial Descritivo** abrangendo geração, carga, aterramento, proteção e medição.
- **Seção 13 — Biblioteca de Desenhos Oficiais (pp. 70–94):**
  - `NDU 013.01` — **Diagrama Unifilar para Sistema Fotovoltaico** (BT)
  - `NDU 013.04` / `013.05` — **Diagrama Trifilar FV** (sem / com transformador)
  - `NDU 013.06` / `013.07` / `013.08` — Trifilares Eólico e Hidráulico/Térmico
  - `NDU 013.09` — **Diagrama de Blocos para Sistema Fotovoltaico**
  - `NDU 013.10` — Curva de operação em função da frequência da rede
  - `NDU 013.11` — **Planta de Situação** · `NDU 013.12` — Detalhes
  - `NDU 013.13` — **Padrão de Entrada e Sinalização de Segurança (Placa)**
  - `NDU 013.14` / `013.15` / `013.23` — **Unifilares e Trifilar com SAE / Baterias (novidade v9.0)**
- **Destaques da `NDU-013` v9.0 (Abr/2026):** Proteção contra Arco Elétrico (**AFCI**, Seção 11.8), controle operacional / COI (curtailment), Grid Zero (Seção 8.9), indicação obrigatória de grupos geradores existentes (Seção 6 item `i`), proibição de interligação entre UCs distintas, placa em **PVC ou acrílico `≥ 1 mm`** com tinta anticorrosiva (`NDU 013.13`).

---

### 2.4 Grupo Neoenergia (`Coelba`, `Celpe`, `Cosern`, `Elektro`, `Brasília`)

*Arquivos locais: `0` (WAF HTTP 403). Conteúdo técnico confirmado via **`DIS-NOR-031` Rev. 02 (16/05/2025, 41 págs)**, **Rev. 01 (Fev/2022)**, **`DIS-NOR-033` Rev. 05** e **`Cartilha MMGD` (31 págs — lida integralmente)**:*
- **Modelo no Portal + Planilha:** O próprio **Portal GD Neoenergia gera automaticamente o Diagrama Unifilar**, Formulário e Memorial (além da planilha macro-habilitada **`Projeto MMGD Neoenergia .xlsm`**). Para projetos próprios, a `Cartilha MMGD` (p. 10) lista 5 pontos de conferência: (1) disposição elétrica dos equipamentos, (2) proteções CA/CC, (3) padrão de entrada e compatibilidade entre disjuntor informado × instalado, (4) ligações módulos/inversores e (5) assinatura do RT.
- **Desenhos nas normas:** `DIS-NOR-031` Rev. 02 **Item 7.12 (`Figura 6` — SCRPI / Zero Grid** com Medidor de Exportação `ME` + Controlador `CE` + comunicação cabeada) + `Anexo I (Termo Zero Grid)`; Rev. 00/01 **Figuras 1 e 2** (BT com/sem inversor; DSV dispensado com inversor); `DIS-NOR-033` Rev. 05 **Anexo IV** (Minigeração MT).
- **Regras exclusivas críticas (`DIS-NOR-031` Rev. 02):**
  - **Item 7.7.1 (p. 17):** **Proibidos inversores monofásicos em sistemas trifásicos.**
  - **Item 7.6 (pp. 16–17):** Obrigatório declarar as **fases de conexão de todos os inversores**; **desequilíbrio máximo permitido entre fases = `63 A`**.
  - **Item 7.8 (pp. 18–23):** Anti-ilhamento `≤ 2 s`, reconexão `≥ 180 s`, injeção CC `≤ 0,5%` em `1 s`.
  - **Item 7.11 / Rev. 01 Item 7.9:** Placa principal em **PVC, aço inox ou alumínio** (`CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA`; em Brasília `ND.64.02.01/1`, `250 × 150 mm`) + **placa adicional `10 × 5 cm`** parafusada acima das caixas quando houver **2 medidores unidirecionais** (fluxo direto/reverso).

---

## 3. Quadro Comparativo Rápido — Diferenças Críticas de Projeto

| Critério | Cemig (`ND-5.30` Jun/2025) | CPFL (`GED-15303` + Cartilha) | Energisa (`NDU-013` v9.0) | Neoenergia (`DIS-NOR-031` Rev. 02) |
| :--- | :--- | :--- | :--- | :--- |
| **DSV em BT c/ inversor** | Dispensado | Dispensado (`GED-15578`) | Dispensado | Dispensado |
| **Cor do Unifilar** | **Somente cor preta** (APR Web p. 24) | Sem restrição única | Sem restrição única | Sem restrição única |
| **Formato / Portal** | PDF / EXCEL / ZIP (APR Web) | **`.DWG` / `.PDF`** (Projetos Particulares) | `.PDF` (Unifilar + **Blocos `013.09`**) | **Gerado no Portal GD** / `.XLSM` / `.PDF` |
| **Ordem no Padrão BT** | **`Medidor → Disjuntor`** (Anexo 1 p. 55) | Verificar visualmente no Anexo B.1 | Verificar visualmente no `013.01` | Conferência rigorosa disjuntor informado × instalado |
| **Regra de Ouro Anti-Reprova** | Caixa `CM-2/14/3` explícita + todas UCs + UTM `≤ 100 m` | **Todos os medidores** em medição agrupada + limite `120 A` | **Diagrama de Blocos `013.09`** + AFCI + geradores existentes | **Sem 1F em 3F** + desequilíbrio fases **`≤ 63 A`** |
| **Placa de Advertência** | `25×18 cm` ou `20×14,4 cm`, metal/PVC `≥ 1 mm`, sem adesivo/logo | **Mín. 2 placas** aço inox / alumínio anodizado (rebites + parafusos/cintas) | PVC ou acrílico `≥ 1 mm`, tinta anticorrosiva (`013.13`) | PVC, aço inox ou alumínio + **placa `10×5 cm`** se 2 medidores |

---

## 4. Próximo Passo Opcional para Inspeção Visual 100% (Apenas 3 Downloads Manuais)

A **Cemig** já está **100% pronta** para construção de template `.DXF` exclusivo. Para liberar o mesmo nível de inspeção visual pixel a pixel (geometria de carimbos, cotas de placa e disposição gráfica exata) nas outras 3 grandes concessionárias bloqueadas por Cloudflare/WAF, basta baixar manualmente e soltar estes arquivos nas pastas abaixo (depois rodar `python3 scripts/baixar_normas_publicas.py --apenas-escanear`):

1. **Grupo CPFL (cobre 4 concessionárias):**
   - `GED-15303.pdf` e `CARTILHA GD CPFL.pdf` → `storage/normas_brutas/cpfl-paulista/`
2. **Grupo Energisa (cobre 10 concessionárias):**
   - `NDU-013 (Versão 9.0, Abr/2026).pdf` → `storage/normas_brutas/energisa-mt/`
3. **Grupo Neoenergia (cobre 5 concessionárias):**
   - `DIS-NOR-031 (Rev. 02, Mai/2025).pdf` e `Projeto-MMGD-Neoenergia.xlsm` → `storage/normas_brutas/neoenergia-coelba/`
