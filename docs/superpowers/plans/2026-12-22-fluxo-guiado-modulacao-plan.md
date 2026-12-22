# Plano de Execução — Fluxo Guiado Universal + Modulação por Concessionária

**Data:** 2026-12-22  
**Referência arquitetural:** [ADR & Glossário](2026-12-22-fluxo-guiado-modulacao-adr.md)  
**Metodologia:** TDD (teste falhando primeiro para todo comportamento novo), fases sequenciais com testes verdes ao final de cada fase, revisão de diff e verificação antes da conclusão.

---

## Projetos Dourados (Fixtures de Aceite por Módulo)

| Grupo / Módulo | Casos Dourados | O que provam |
|---|---|---|
| **Energisa (`ESS`)** | (1) `≤ 10 kW` bifásico `127/220 V` sem beneficiárias; (2) `> 10 kW` trifásico com 2 beneficiárias (e variante >7 beneficiárias para continuação); (3) fora de escopo (ESS monofásico `127 V` / microinversor / `254 V` / `> 75 kW` / AFCI dispensado indevidamente) | Subetapas 4.1/4.2/4.3 (III some sem beneficiárias), unifilar A1 separado, UTM SIRGAS2000 >10 kW, bloqueio erro grave, `apto_para_protocolo=False` honesto |
| **CPFL (`CPFL Paulista`)** | (1) BT monofásico `127/220 V` ≤ 10 kW (Anexo E.1 + F substituindo memorial); (2) BT trifásico com inversor monofásico (Anexo H condicional + cálculo de desequilíbrio); (3) fora de escopo / erro grave (`DJ > 100 A` sem medição indireta GED 13 §6.12.3, potência > 66 kW direto, AFCI inválido) | Subetapas E/F/G/+H condicional, renderer + validação monofásica, placa 13×13 cm (mín. 2 placas), declaração de ausência de template oficial `.docx` |
| **Enel SP (`Enel SP`)** | (1) BT bifásico `127/220 V` ≤ 10 kW com inversor (sem DSV obrigatório); (2) erro grave (rede ≠ `127/220 V` ou secundário reticulado / Zero Grid); (3) alias `"Enel"` rejeitado com `revisao_distribuidora_pendente` | Subetapa Anexo A, diagrama de blocos, correção do bug de seed `exige_dsv_ca=False`, remoção do alias `"Enel"→"Enel SP"` |
| **EDP SP (`EDP SP`)** | (1) BT bifásico `127/220 V` com endereço completo (3 placas 25×15 cm); (2) erro grave (delta `120/240 V` ou corrente > disjuntor §5.5.3); (3) alias `"EDP"` rejeitado com `revisao_distribuidora_pendente` | Subetapa Anexo C-001 (com ausência de template declarada), diagrama de blocos, 3 placas com endereço, procuração, remoção do alias `"EDP"→"EDP SP"` |
| **Elektro / Neoenergia (`Neoenergia Elektro`)** | (1) BT bifásico `127/220 V` com campos Portal GD Passo 1 preenchidos e saída de transcrição; (2) **erro grave**: inversor monofásico em trifásico (DIS-NOR-031 §7.7.1) e desequilíbrio > 63 A (§7.6); (3) conflito não resolvido DJ geral × medidor (§7.8.3 vs DIS-NOR-030 §6.12.1.1) sempre listado como pendência declarada | Subetapa Portal GD sem prometer modelo oficial, regras do grupo enforçadas, conflito declarado honestamente |
| **Cemig (`Cemig-D`) e Equatorial (`Equatorial GO` / `CEEE Equatorial`)** | (1) Projeto BT padrão de cada grupo; (2) erro grave (Cemig caixa proibida `CM-1`, Equatorial rede fora da Tab. 1/2 ou `P_inv > P_disp`) | Manifesto honesto, promessas rebaixadas (zero `"Carimbo Oficial"`, zero `"Apto para protocolo"`, placa Cemig sem propaganda da integradora) |

---

## Fase 1 — Motor Transversal + Fluxo Guiado Universal

### Tarefa 1.1 — Contrato único do Manifesto e Registro de Módulos (Backend)
- **Arquivos:**
  - Criar `backend/app/services/utility_modules/manifest.py` (schemas Pydantic: `IdentidadeManifesto`, `EscopoDeclarado`, `SubetapaDocumento`, `CampoManifesto`, `DocumentoManifesto`, `ValidacaoManifesto`, `RequisitosDiagrama`, `InstrucoesProtocolo`, `ManifestoModulo`, `avaliar_aplicabilidade()`).
  - Criar `backend/app/services/utility_modules/base.py` (protocolo/interface pequena `UtilityModuleProtocol` + helpers comuns de validação de erro grave e fallback genérico honesto).
  - Atualizar `backend/app/services/utility_modules/__init__.py` (registro `MODULES`, `BY_NAME`, `BY_CODE`, `BY_SLUG`, `module_for`, `manifest_for`).
  - Atualizar `backend/app/services/utility_modules/protocol.py` (generalizar `bloqueios_exportacao` para erros graves em todos os grupos + manter compatibilidade com exportação de estudo rotulada vs modo pronto).
  - Atualizar `backend/app/services/concessionarias_rules.py` (remover `"Carimbo Oficial"` inflado quando não houver validação aprovada).
- **Testes (TDD primeiro):** `backend/tests/test_manifest_contract.py` (contract tests rodando em TODOS os módulos registrados + validação de que nenhum módulo importa outro + ausência de `"Carimbo Oficial"` inflado).

### Tarefa 1.2 — Motor Transversal de Fluxo Guiado, Coordenadas SIRGAS2000, Invalidação (`stale`) e API
- **Arquivos:**
  - Atualizar `backend/app/services/utility_modules/coordinates.py` (adicionar `decimal_to_gms()` e `format_sirgas_bundle()` retornando Decimal, GMS e UTM SIRGAS 2000 a partir da fonte única).
  - Criar `backend/app/schemas/guided_flow.py` (schemas de resposta/entrada do fluxo guiado, etapas 1..7, subetapas avaliadas, revisão final, invalidação e upload).
  - Criar `backend/app/services/guided_flow_service.py`:
    - Máquina de etapas `visao_geral`, `1..7` e trilha `proposta`;
    - Desbloqueio progressivo (não permite pular etapa nunca visitada; migra projetos antigos para a etapa equivalente sem perda de dados);
    - Cálculo de `base_fingerprint` (concessionária, UC, ligação, cliente, equipamentos, RT, coordenadas) e detecção de `desatualizado` (`stale`) por artefato;
    - Troca de concessionária preservando canônicos e arquivando delta do módulo anterior com aviso explícito;
    - Avaliação completa da `revisao_final` agrupada por etapa/documento com deep-link (`etapa_destino`, `subetapa_destino`, `campo_destino`) e severidade (`erro_grave` vs `pendencia`).
  - Criar `backend/app/api/v1/guided_flow.py` e registrar em `backend/app/api/v1/router.py`:
    - `GET /api/v1/projects/{id}/guided-flow`
    - `PUT /api/v1/projects/{id}/guided-flow/state`
    - `POST /api/v1/projects/{id}/guided-flow/coordinates/convert`
    - `POST /api/v1/projects/{id}/guided-flow/upload/{doc_kind}` (com categorias seguras em `storage_service.py` + limpeza em `security_lgpd.py:anonymize_cliente_lgpd` e `projects.py:delete_project`!)
    - `POST /api/v1/projects/{id}/guided-flow/module-summary/{doc_id}` (PDF de conferência rotulado como estudo/conferência, nunca documento oficial falso).
  - Atualizar `backend/app/api/v1/projects.py` (ao trocar `utility_company` em `PATCH /projects/{id}`, arquivar delta do módulo anterior e gravar `utility_switch_notice`).
  - Atualizar `backend/app/services/homologation_service.py` (registrar `generated_fingerprints` ao exportar dossiê, bloquear modo `"pronto"` com pendências/desatualizados, enriquecer capa do dossiê declarando norma/revisão, escopo, documentos não oficiais e não aplicáveis, remover propaganda na placa da Cemig).
  - Atualizar `backend/app/api/v1/concessionarias.py` (`GET /concessionarias/{utility_key}/manifesto` retornando o contrato unificado mantendo chaves legadas da Energisa).
- **Testes (TDD primeiro):** `backend/tests/test_guided_flow_engine.py` (navegação 1→7 sem pular, volta livre, retomada de rascunho, migração de projeto legado, invalidação stale ao alterar UC/equipamentos/RT/concessionária, troca de concessionária preservando canônicos e arquivando delta, isolamento multi-tenant 403 e anonimização LGPD dos novos uploads).

### Tarefa 1.3 — Interface do Fluxo Guiado Universal (Frontend)
- **Arquivos:**
  - Atualizar `frontend/src/lib/types.ts` e `frontend/src/lib/api.ts` (tipos espelhados do manifesto e fluxo guiado + chamadas HTTP).
  - Criar `frontend/src/components/guided-flow/`:
    - `GuidedFlowStepper.tsx` (stepper acessível 1..7 + Visão geral + atalho Proposta; teclado setas/Home/End, foco visível, alvos ≥ 44px, ícones + texto sem depender só de cor, responsivo mobile).
    - `ProjectOverviewHub.tsx` (Visão geral: progresso por etapa sem listar faltas, botão "Continuar de onde parei", KPIs, acesso Proposta, CRM e especificação).
    - `ClientUcStep.tsx` (Etapa 1: fatura/upload + leitura, titular, CPF/CNPJ com validação inline de formato, endereço, pino SIRGAS2000 com Decimal/GMS/UTM + confirmação obrigatória, concessionária/distribuidora, ligação/tensão/categoria/disjuntor geral sem estimativa silenciosa + foto do padrão e disjuntor).
    - `SirgasCoordinatePicker.tsx` (componente interativo fonte única de coordenadas SIRGAS2000 com pino arrastável/clicável, confirmação explícita e conversão Decimal/GMS/UTM via backend).
    - `UtilityDocumentsStep.tsx` (Etapa 4: renderiza dinamicamente `subetapas_avaliadas[]` do manifesto, campos pré-preenchidos com badge de origem e validação inline de formato, uploads exigidos, prévias e aviso honesto de ausência de template oficial — **zero `if (concessionaria === ...)`**).
    - `FinalReviewStep.tsx` (Etapa 6: **único lugar** da lista de pendências e erros graves agrupados por etapa/documento, badge honesto de prontidão, alertas de artefatos desatualizados e botão "Corrigir →" com navegação + foco no campo).
    - `DossierExportStep.tsx` (Etapa 7: exportação na ordem/nomes do manifesto, bloqueio redirecionando à Revisão final se houver bloqueio/não revisado/desatualizado, protocolo/canal externo).
  - Refatorar `frontend/src/app/projetos/[id]/page.tsx` para operar no fluxo guiado universal (preservando compatibilidade com `?tab=...`, aviso explícito na troca de concessionária, salvamento automático/Continuar, remoção da sidebar permanente de pendências nas etapas 1–5 e Visão geral).
  - Ajustar `ArtGeneratorTab.tsx`, `CompleteSizingTab.tsx`, `UnifilarCadTab.tsx` e `HomologationDossierTab.tsx` para suprimir banners/listas de falta quando embutidos nas etapas 1–5 e notificar atualização ao pai.
- **Verificação:** `npm --prefix frontend run lint` + `npm --prefix frontend run build`.

---

## Fase 2 — Energisa como Módulo de Referência

- **Arquivos:**
  - Enriquecer `backend/app/services/utility_modules/energisa.py` implementando o contrato completo `ManifestoModulo` com:
    - Subetapas separadas na Etapa 4: `4.1 Anexo I — Solicitação/Orçamento de Conexão`, `4.2 Anexo II — Memorial descritivo` (mesmo pacote `.xlsm`/planilha + PDF), `4.3 Anexo III — Sistema de Compensação` (aplicabilidade condicional: só aparece com beneficiárias ou alteração; sem beneficiárias some e dossiê registra `"não aplicável"`), `4.4 Documentos técnicos complementares` (ART/TRT, procuração condicional solicitante ≠ titular, certificados INMETRO).
    - Preservação de todas as travas atuais (`apto_para_protocolo=False`, ESS mono/254V, >10 kW UTM/planta/vista frontal, >75 kW NDU 015, micro, BESS, Grid Zero, EMUC, AFCI §11.8, continuação >7 beneficiárias declarada, ausências de templates oficiais declaradas).
  - Atualizar `backend/app/services/homologation_service.py` para registrar Anexo III como `"não aplicável"` quando sem beneficiárias (mantendo compatibilidade com testes existentes ou ajustando de forma consistente e explícita).
- **Testes (TDD):** `backend/tests/test_golden_energisa.py` (3 casos dourados: ≤10 kW sem beneficiárias, >10 kW com beneficiárias + >7 beneficiárias, fora de escopo/bloqueio).

---

## Fase 3 — CPFL (GED 15303 / GED 13)

- **Arquivos:**
  - Criar `backend/app/services/utility_modules/cpfl.py` e registrar em `MODULES` (`CPFL Paulista`, `CPFL Piratininga`, `CPFL Santa Cruz`, `RGE Sul`).
  - Manifesto com subetapas: `Anexo E` (E.1/E.2/E.3 por faixa), `Anexo F` (substitui memorial — não gerar memorial genérico separado quando substituído no manifesto, com declaração de ausência de template `.docx`), `Anexo G` (condicional para rateio/beneficiárias), `Anexo H` (condicional quando inversor monofásico em ligação trifásica, com categorias e cálculo de desequilíbrio), procuração (quando solicitante ≠ titular, com nota de registro/documento conforme evidência).
  - Validações: `DJ > 100 A` (GED 13 §6.12.3), limite medição direta 120 A / 38–66 kW (GED-15578), inversor mono em tri com cálculo de desequilíbrio (Anexo H), AFCI (Portaria 515/2023), placa 13×13 cm (mín. 2 placas).
  - Estender `backend/engine/unifilar/overrides/__init__.py` e `specs/unifilar/cpfl-*.json` (sem quebrar `test_unifilar_evidencia.py`!) para suportar variante **Monofásico** no renderer CPFL (`cpfl.render`), mantendo evidência honesta.
- **Testes (TDD):** `backend/tests/test_golden_cpfl.py` + contract tests passando automaticamente para CPFL.

---

## Fase 4 — Enel SP (GRI-EDBR-CNC-GRI-0005 v05)

- **Arquivos:**
  - Criar `backend/app/services/utility_modules/enel_sp.py` e registrar em `MODULES` (`Enel SP`, `Enel RJ`, `Enel CE` com delta explícito por UF, foco SP).
  - Corrigir `backend/app/services/normas_seed.py` (`"exige_dsv_ca": False` em microgeração com inversor, alinhado à §7.4.4.2 p. 29).
  - Remover alias `"Enel": "Enel SP"` de `LEGACY_UTILITY_ALIASES` em `backend/app/services/concessionarias_rules.py` (exigindo escolha explícita da distribuidora; atualizar `test_cad_unifilar.py:149` para `"Enel SP"`).
  - Manifesto: subetapa `Anexo A` (com declaração de revisão antiga/ausência de template editável atualizado), exigência de Diagrama de Blocos no escopo de diagramas, DSV apenas na forma sem inversor, placa/etiqueta interna §7.7.1 (25×18 cm alternativa, confirmar antes de fabricar), exclusão de secundário reticulado e Zero Grid.
- **Testes (TDD):** `backend/tests/test_golden_enel_sp.py`.

---

## Fase 5 — EDP SP (PT.DT.PDN.00059 v8)

- **Arquivos:**
  - Criar `backend/app/services/utility_modules/edp_sp.py` e registrar em `MODULES` (`EDP SP`, `EDP ES` com tensão própria).
  - Remover alias `"EDP": "EDP SP"` de `LEGACY_UTILITY_ALIASES` em `backend/app/services/concessionarias_rules.py`.
  - Manifesto: subetapa `Anexo C-001` (declarando que o código C-001 não está evidenciado como arquivo no repo e que os formulários oficiais da `PT.DT.PDN.00059 v8` ficam no EDP Online), Diagrama de Blocos (Item 3.3), 3 placas `25 × 15 cm` PVC sem adesivo/propaganda com rua e número obrigatórios (§5.8), procuração com firma reconhecida/assinatura digital quando solicitante ≠ titular, exclusão de rede delta `120/240 V`.
- **Testes (TDD):** `backend/tests/test_golden_edp_sp.py`.

---

## Fase 6 — Elektro / Neoenergia (DIS-NOR-031 Rev. 02)

- **Arquivos:**
  - Criar `backend/app/services/utility_modules/neoenergia.py` e registrar em `MODULES` (`Neoenergia Elektro`, `Neoenergia Coelba`, `Neoenergia Celpe`, `Neoenergia Cosern`, `Neoenergia Brasília`).
  - Manifesto: declara explicitamente que modelos oficiais ficam atrás do Portal GD (login); subetapa **Campos do Portal GD (Passo 1)** com CNAE, coordenadas GMS SIRGAS2000 (derivadas da fonte única!), carga instalada, fator de potência, tipo de ramal, corrente de interrupção, tecnologia de conexão, UCs de compensação e declarações — gerando folha de conferência/transcrição pronta para o portal (sem prometer anexo oficial gerado).
  - Validações bloqueantes citando a norma: **inversor monofásico em ligação trifásica PROIBIDO** (`DIS-NOR-031` Rev. 02 §7.7.1 p. 17), **desequilíbrio entre fases > 63 A** (§7.6 pp. 16–17), rede fora de `127/220 V` na Elektro (`DIS-NOR-030` Tab. 3 / Nota 18), requisitos de anti-ilhamento ≤ 2 s e reconexão ≥ 180 s (§7.8), e **pendência declarada do conflito não resolvido disjuntor geral × medidor** (`DIS-NOR-031` §7.8.3 vs `DIS-NOR-030` §6.12.1.1).
- **Testes (TDD):** `backend/tests/test_golden_elektro.py`.

---

## Fase 7 — Cemig e Equatorial (Honestidade / Estacionados)

- **Arquivos:**
  - Criar `backend/app/services/utility_modules/cemig.py` (`Cemig-D`, `status_modulo="estacionado"`) e `backend/app/services/utility_modules/equatorial.py` (7 distribuidoras Equatorial, `status_modulo="estacionado"`), ambos registrados em `MODULES`.
  - Promessas rebaixadas: zero `"Carimbo Oficial"`, zero `"Apto para protocolo"`, ausências de templates oficiais (Cemig ND-5.30 / Equatorial Rev. 07 Anexos I/II) declaradas, regra monocromática (só preto) da Cemig declarada no manifesto, placa Cemig sem propaganda da integradora, exigência de procuração autenticada/registrada na Equatorial e alerta de FP na Equatorial preservados. Sem novo renderer CAD.
- **Testes (TDD):** `backend/tests/test_golden_cemig_equatorial.py` + contract tests rodando nos 7 grupos.

---

## Fase 8 — Fechamento, E2E, Acessibilidade, Autorrevisão e Relatório

- **E2E automatizado:** testar fluxo completo com servidores reais (backend + frontend) e/ou Playwright / browser subagent:
  1. Conta nova → criação de projeto Energisa Sul-Sudeste → percurso 1→7 (validando bloqueio de etapa não visitada, ausência de warnings nas etapas 1–5 e Visão geral, subetapas 4.1/4.2 e ocultação/exibição de 4.3, invalidação stale, Revisão final com deep-link, Dossiê);
  2. Projeto de outro grupo SP (ex.: CPFL Paulista / Neoenergia Elektro) validando troca dinâmica de subetapas/validações sem condicional fora do manifesto;
  3. Acessibilidade/teclado/mobile do stepper (alvos ≥ 44px, navegação por teclado, viewport mobile).
- **Autorrevisão do diff completo** (`git diff` + `git status`), garantindo zero regressões de segurança/RLS/LGPD, zero segredos, zero macros executadas, zero assinatura simulada.
- **Verificação integral antes de concluir:** `pytest` completo (backend), `npm --prefix frontend run lint`, `npm --prefix frontend run build`, E2E.
- **Mini-relatório final em português** + pergunta literal de commit/push (sem commitar nem dar push).
