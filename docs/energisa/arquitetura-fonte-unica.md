# Arquitetura e Inventário — Recorte Energisa Sul-Sudeste (Fonte Única)

**Data:** 2026-12-23  
**Branch:** `feat/energisa-sul-sudeste-fonte-unica`  
**Escopo:** Energisa Sul-Sudeste (ESS), Baixa Tensão (Grupo B), 1 inversor string, medição direta, sem bateria/microinversor/múltiplos inversores/MT/minigeração/EMUC/grid zero/redução de injeção/ampliação de GD existente.

---

## 1. Abordagens Consideradas e Escolha Arquitetural

### 1.1 Fonte Canônica (Titular / UC / Fatura / Projeto)

| Alternativa | Prós | Contras | Decisão |
| --- | --- | --- | --- |
| **A. Normalização relacional completa (5+ novas tabelas: `ucs`, `beneficiarias`, `faturas_extraidas`, `field_provenance`, `engineering_results`)** | Alta normalização SQL, consultas granulares | Migração extensa de RLS (`rls_autosolar.sql`), replicação de criptografia Fernet, impacto amplo fora do recorte ESS | Descartada |
| **B. Manter chaves soltas em `homologation_config` com glue-code** | Menor esforço imediato | Mantém duplicação entre `Project`, `Cliente`, `homologation_config`, `official_forms`, `site_survey` e `art_config`, sem contrato tipado | Descartada |
| **C. Núcleo Canônico Híbrido (colunas explícitas + `canonical_data` EncryptedJSON + `engineering_result` JSON)** | Reaproveita RLS existente em `projects`, mantém criptografia Fernet em repouso, adiciona contrato tipado para `uc_number`/`consumer_class`/`subgroup`/`grid_voltage`, permite backfill lazy retrocompatível | Exige cuidado com `getattr` em fixtures `SimpleNamespace` | **ADOTADA** |

### 1.2 Proveniência por Campo (`provenance_v1`)

| Alternativa | Prós | Contras | Decisão |
| --- | --- | --- | --- |
| **A. Tabela EAV por campo no banco** | Consultável diretamente em SQL | N+1 pesado em renderizações de formulário/dossiê | Descartada |
| **B. Envelope JSON versionado `canonical_data["provenance_v1"]` em `EncryptedJSON`** | Criptografado (LGPD), atômico com a gravação do projeto, modelo Pydantic estrito (`FieldProvenance`) | Não indexável individualmente por SQL (desnecessário para leitura por projeto) | **ADOTADA** |

### 1.3 Resultado de Engenharia Único (`EngineeringResult`)

| Alternativa | Prós | Contras | Decisão |
| --- | --- | --- | --- |
| **A. Recalcular sob demanda em cada serviço compartilhando helpers** | Sem novo campo persistido | Permite divergência silenciosa quando um consumidor usa fallback ou parâmetro diferente | Descartada |
| **B. Snapshot `EngineeringResult` versionado (`engineering_result_v1`) em `projects.engineering_result` com `input_fingerprint` SHA-256** | Sizing, homologação, memorial, `.xlsm`, CAD, ART e proposta consomem exatamente o mesmo resultado; mudança em entrada invalida o snapshot | Requer regeneração controlada quando entradas mudam | **ADOTADA** |

---

## 2. Baseline de Testes (antes das alterações)

Executado na `origin/main` (`ced5302`):
- **Backend (`pytest -q`):** `513 passed, 6 skipped, 1 failed` (476.79s).
  - **Falha pré-existente na `origin/main`:** `backend/tests/test_equipment_catalog.py::test_aldo_manifest_and_pdfs` (`AssertionError: assert 'MIN7500TL-X2' in ' '` — `pypdf` extrai texto vazio em `backend/assets/equipamentos/official_growatt_min_7300_10500tl_x2.pdf`). **Não mascarada.**
- **Frontend (`npx tsc --noEmit`):** Exit code `0` (sem erros de tipo).
- **Ferramentas na VM:** `tesseract` (`por`, `eng`), `pymupdf` (`fitz`), `pytesseract`, `pypdf`, `ezdxf`, `openpyxl`, `pyproj`, `weasyprint`, `reportlab`. `soffice` (LibreOffice) ausente na VM (testes de renderização Calc usam `skipif`).

---

## 3. Matriz Campo a Campo — Documentos Energisa

| Documento | Campo / Célula | Origem Atual | Fonte Canônica Correta | Duplicação / Problema Identificado |
| --- | --- | --- | --- | --- |
| `SOLICITACAO` | `C7` (Código UC) | `homologation_config.uc_number` | `projects.uc_number` (EncryptedText) | Não era extraído da fatura; duplicado em `site_survey.uc` e `localizacao_v1.uc` |
| `SOLICITACAO` | `I7` (Classe) | `homologation_config.consumer_class` | `projects.consumer_class` (normalizada B1–B4) | `ClientUcStep.tsx` usava `"Residencial"` em vez de `"B1 — Residencial"`, falhando `SOLICITACAO I7` |
| `SOLICITACAO` | `C8`, `C13` (Titular, CPF/CNPJ) | `projects.client_name`, `client_document` | `projects.client_name`, `client_document` (sincronizados c/ `Cliente`) | `ClientSiteTab` e `ClientUcStep` exibiam dois formulários separados na Etapa 1 |
| `SOLICITACAO` | `C9`, `C10`, `E10`, `I10`, `I11`, `K10` (Endereço estruturado) | `homologation_config.official_forms.{street,number,district,state,city,postal_code}` | `canonical_data.installation_address_structured` | Fatura extraía só endereço livre; usuário precisava redigitar tudo em `official_forms` |
| `SOLICITACAO` | `C11`, `C12`, `I12` (E-mail, tel., cel.) | `official_forms.{email,phone,mobile}` | `Cliente.{email,telefone}` + `canonical_data.contacts.mobile` | Contatos de `Cliente` não alimentavam `official_forms` |
| `SOLICITACAO` | `D15` (Potência instalada kW) | Soma de `official_forms.loads` | `canonical_data.loads` (confirmada manualmente) | Sem editor assistido no fluxo guiado |
| `SOLICITACAO` | `J15`, `D16`, `D17` (Tensão, conexão, ramal) | `homologation_config.grid_voltage`, `projects.connection_type`, `official_forms.service` | `projects.grid_voltage`, `projects.connection_type`, `canonical_data.service_type` | `grid_voltage` não era extraído da fatura; `connection_type` fazia fallback silencioso p/ `"Bifásico"` |
| `SOLICITACAO` | `D20`, `H20` (Fonte/tipo) | Fixo `SOLICITACAO` lista `[0]`/`[1]` | `EngineeringResult.equipment` (fotovoltaica c/ inversor) | OK no escopo FV string |
| `SOLICITACAO` | `D26`, `C27`, `G27` (Solicitante) | `official_forms.{applicant,applicant_phone,applicant_email}` | Derivado de `canonical_data.applicant_role` (`titular` → Cliente, `integrador`/`rt` → `TechnicalProfile`, `terceiro` → manual + procuração) | Exigia digitação manual mesmo quando solicitante era titular ou RT |
| `RELACAO DE CARGA` | `B16:H35` | `official_forms.loads` | `canonical_data.loads` | Só acessível em `HomologationDossierTab` (fora do fluxo guiado) |
| `FORMULARIO` | `K6:K32`, `K29` | `official_forms.{declarations,inspection}` | `canonical_data.energisa_declarations` (confirmação humana explícita) | Fora do fluxo guiado |
| `MD-SOLAR` | `B15`, `D15`, `G15`, `G17` | `homologation_config.entrance_breaker_a`, `official_forms.{power_factor,contracted_*}` | `canonical_data.entry` + `homologation_config` | `_default_entrance_breaker()` inventava disjuntor quando ausente |
| `MD-SOLAR` | `B17` (Modalidade) | `official_forms.modality` | Derivado/sincronizado de `canonical_data.credit_allocations` | Duplicado entre `remote_self_consumption`, `official_forms.modality` e `credit_allocations` |
| `MD-SOLAR` | `E17`, `G22` (Hastes, terra mm²) | `bom.values.rods`, `official_forms.earth_mm2`, `site_survey.{rods,earth_mm2}` | `canonical_data.grounding` (unificado c/ BOM, levantamento e memorial) | Três fontes independentes para hastes/terra |
| `MD-SOLAR` | `I16`, `J16`, `K16`, `L16` (DPS CA/CC, DJ CA/CC) | `bom.values`, `projects.breaker_rating_a` | `EngineeringResult.{dc_circuit,ac_circuit}` | Divergência possível entre `sizing_details`, `bom` e cálculo local do dossiê |
| `MD-SOLAR` | `F19`, `H19`, `J19` (UTM entrada) | `official_forms.{entry_latitude,entry_longitude}` | `localizacao_v1.points.entrada` (ponto canônico único) | Duplicado entre `official_forms.entry_*`, `art_config.{latitude,longitude}` e `localizacao_v1` |
| `MD-SOLAR` | `B22`, `C22`, `E22`, `F22`, `G22`, `H22`, `I22`, `J22`, `K22` | `official_forms`, `homologation_config.{generation_installed,entrance_environment}` | `canonical_data.entry` + `projects.subgroup` | `generation_installed` e `existing_generation`/`existing_gd` tinham nomes confusos |
| `MD-SOLAR` | `C31:K31`, `C46:L46` (Módulos, inversor) | `projects`, `sizing_details`, `bom` | `EngineeringResult.equipment` | Sem bloqueio unificado para INMETRO inativo/divergente |
| `UC BENEFICIARIAS` / `Anexo III PDF` | `B15:K24`, titular, telefones, assinatura | `homologation_config.credit_allocations`, `projects`, `official_forms.{phone,business_phone,signing_*}` | `canonical_data.credit_allocations` + `Cliente` + `canonical_data.signing` | Beneficiária não podia ser criada de fatura; telefone não vinha de `Cliente` |
| `Unifilar 013.01/013.09` | Strings, correntes, cabos, DPS, cargas | `cad_service._compute_strings`, `sizing_details`, `bt_entry` | `EngineeringResult` + `canonical_source` | `_compute_strings` recalculava strings localmente com fallback próprio |
| `Trifilar 013.04` | Circuitos, DPS CA lado | `energisa_trifilar.py`, `homologation_config.ac_spd_side` | `EngineeringResult` + `homologation_config.ac_spd_side` | Dependia de `HomologationDossierTab` para configurar |
| `Planta/Vista 013.11/013.13` | Vértices, ramal, centroide, cotas, terra | `homologation_config.site_survey`, `localizacao_v1.points.centroide` | `canonical_data.site_survey` + `localizacao_v1.points.centroide` | `ENERGISA_GT10_PRANCHAS` no fluxo guiado bloqueava mesmo com levantamento válido |
| `ART/TRT` | Potência, tensão, cabos, coord., valor | `art_service.py` (recalculava fallbacks e lia `CITY_COORDINATES`) | `EngineeringResult` + `localizacao_v1` | Fallback de valor `kwp * 3000`, coordenada estimada e texto próprio de cabos |
| `Proposta` | Geração, economia, valor contratual | `financial_engine.py` | `EngineeringResult.energy_and_commercial` | Reavaliada separadamente em sizing/ART/memorial/proposta |

---

## 4. Mapa de Recálculos Duplicados

| Conceito | Onde é recalculado hoje | Divergência encontrada | Correção planejada |
| --- | --- | --- | --- |
| Parâmetros STC de módulo | `solar_engine.MODULE_CATALOG` e `homologation_service.MODULE_ELECTRICAL_STC` | Módulo 610 W: `Voc=52.84 / Vmpp=44.36 / Isc=14.62 / Imp=13.75` vs `Voc=52.3 / Vmpp=44.0 / Isc=14.65 / Imp=13.86` | Tarefa 6 (`EngineeringResult`) |
| Corrente nominal CA | `solar_engine.inverter_phase_current` (`FP=0.99`) vs `homologation_service.fallback_ac_i` (sem `FP`) vs `_recommended_min_breaker_a` (sem `FP`) | Diferença de ~1% entre disjuntor/queda em sizing vs memorial | Tarefa 6 (`EngineeringResult`) |
| Ampacidade CC | `bom_electrical.py` (tabela NBR 5410 B1 `28/36/50/68` × `factor`) vs `homologation_service.py` (`55/41` × `0.82`) | Ampacidade diverge entre BOM e memorial | Tarefa 6 (`EngineeringResult`) |
| Queda de tensão CA | `solar_engine.py` (`ρ=0.01724` a 20°C) vs `bom_electrical.py` (`ρ` corrigido a 70/90°C) vs `homologation_service.py` (`ρ=0.01724` a 20°C) | ΔV CA diverge ~18–25% em cabo 70/90°C | Tarefa 6 (`EngineeringResult`) |
| Disjuntor geral da entrada | `homologation_service._default_entrance_breaker()` (fabricava 50/63 A ou maior) vs `bt_entry.py` (marca pendente) | Valor estimado podia parecer disjuntor declarado no memorial | Tarefa 6 (sem fabricação silenciosa) |
| Strings CC por MPPT | `solar_engine.plan_dc_strings`, `bom_electrical.layout` e `cad_service._compute_strings` | Lógica de strings e fusíveis duplicada em 3 arquivos | Tarefa 6 (`EngineeringResult`) |
| Valor contratual | `financial_engine.project_price_brl` vs `art_service._detect_default_contract_value` (fallback `kwp * 3000`) vs `solar_engine._estimate_capex_brl_per_wp` | Três fontes distintas para CAPEX/valor contratual | Tarefa 6 (`EngineeringResult`) |
| Aterramento / hastes | `bom_documents.protection` vs `homologation_service` texto fixo `"R <= 10 Ω"` vs `energisa_anexos/survey.py` (`<= 20 Ω`) | Memorial afirmava `R <= 10 Ω` sem medição; NDU 001 p. 54 indica `<= 20 Ω` | Tarefa 7 |

---

## 5. Conciliação do Manifesto Energisa (Tarefa 1)

O código já possui os templates oficiais em `backend/assets/modelos_oficiais/energisa/ndu013-v9_ndu015-v8/` (hashes validados em `manifesto.json`), porém `energisa.get_manifest()` e `energisa.evaluate_findings()` ainda anunciavam que os templates `.xlsm` e Anexo III PDF estavam ausentes do repositório. Nesta Tarefa 1:
- `energisa_anexo_i_xlsm_pdf`, `energisa_anexo_ii_memorial` e `energisa_anexo_iii_pdf` passam a refletir `status_template="oficial_preenchido"` com `TemplateOficialMeta` real vindo de `energisa_anexos.MANIFEST`.
- `ENERGISA_TEMPLATES_OFICIAIS` só é emitido quando `not cfg.get("official_forms")` (ou seja, quando o usuário deixou o projeto em modo estudo genérico).
- `ENERGISA_GT10_PRANCHAS` só bloqueia `> 10 kW` quando faltar `site_survey`, centroide confirmado ou houver erros em `survey.errors(...)`.
- `ENERGISA_ANEXO_III_CONTINUACAO` registra explicitamente as 6 linhas úteis do PDF oficial (vs 10 vagas do XLSM), mantendo visibilidade honesta de continuação.

---

## 6. Decisões Normativas e Incertezas Registradas

1. **Vigência dos templates Energisa:** `NDU 013 v9.0` (capa 01/04/2026 vs histórico p. 69 26/10/2026), `NDU 001 v7.0` (01/11/2024 vs 01/07/2024), `NDU 015 v8.0` (25/04/2026 vs 26/10/2026), `NDU 003 v8.1` (01/11/2024 vs fev/2025). Confirmar no portal Energisa antes de protocolar.
2. **Rótulo `SOLICITACAO!E19`:** Exibe rótulo `kWp`, mas `CONFIG!U34` calcula `MIN(módulos, inversor)`. Mantida fórmula original + aviso explícito.
3. **DPS CA/CC `In` vs `Imax`:** `DU-SOLAR` usa `"A"` e `MD-SOLAR` pede `kA`. Requer confirmação humana pelo RT (`spd_rating`).
4. **Posição do DPS CA (`rede` vs `inversor`):** `013.01` p. 72 mostra lado da rede; `013.04` p. 75 mostra lado do inversor. Requer confirmação pelo RT.
5. **Anexo III > 6 linhas no PDF:** PDF oficial possui 6 linhas úteis e o XLSM 10 vagas; aceitação da folha de continuação depende da Energisa.
6. **Fator de corrente do fusível gPV:** `bom_electrical.py` usa `1.4 * Isc` legado; na Tarefa 7 registraremos explicitamente o critério `1.5 * Isc` vs `1.4 * Isc` conforme ABNT NBR 16690 para decisão final de Lucas.
