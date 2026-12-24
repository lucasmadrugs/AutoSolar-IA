# Regras Elétricas e Fronteiras de Validação — Recorte Energisa Sul-Sudeste (ESS)

**Versão das regras:** `eng-bt-v1.0`  
**Escopo:** Baixa tensão (Grupo B), 1 inversor string, medição direta, sem transformador de acoplamento, sem bateria/BESS, sem microinversor, sem grid zero/redução de potência, sem EMUC e sem ampliação de GD existente.

---

## 1. Taxonomia de Severidade

| Severidade | Comportamento | Efeito no Fluxo |
| --- | --- | --- |
| `hard_blocker` | Violação objetiva de limite elétrico, incompatibilidade de fase/tensão, INMETRO inativo/suspenso/cancelado/vencido, modelo divergente ou fora de escopo | Bloqueia estudo (`422` onde exigido) e bloqueia `export_mode="pronto"` (`422`, `apto_para_protocolo=False`) |
| `pronto_blocker` | Prova documental incompleta (datasheet/INMETRO não enviado pelo integrador) ou grandeza de campo não informada/não medida (`Isc max` do inversor, `In/Imax` do DPS, resistência de aterramento, `Icc`/`Icu`) | Permite exportar pacote de **estudo** (`export_mode="estudo"`), mas **bloqueia** `export_mode="pronto"` (`422`, `apto_para_protocolo=False`) |
| `warning` / `info` | Premissas conservadoras documentadas ou incertezas normativas aguardando confirmação do RT/Lucas | Não bloqueia sozinho, mas permanece registrado no `EngineeringResult` e no manifesto |

---

## 2. Regras, Fórmulas e Fronteiras Exatas

| Regra / Código | Limite / Condição | Fronteira OK vs Bloqueio | Fonte Normativa | Severidade |
| --- | --- | --- | --- | --- |
| `VMP_QUENTE_ABAIXO_MPPT` | `Vmp_min_hot(70 °C) ≥ mppt_min_v` | `== mppt_min_v` OK; `-0,01 V` bloqueia | ABNT NBR 16690 / datasheet inversor | `hard_blocker` |
| `VMP_FRIO_ACIMA_MPPT` | `Vmp_max_cold(T_min) ≤ mppt_max_v` | `== mppt_max_v` OK; `+0,01 V` bloqueia | ABNT NBR 16690 / datasheet inversor | `hard_blocker` |
| `MPPT_IMP_EXCEDIDO` | `Imp × paralelo_MPPT ≤ I_in_max_MPPT` | `== limite` OK; `+0,01 A` bloqueia | Datasheet inversor / ABNT NBR 16690 | `hard_blocker` |
| `MPPT_ISC_EXCEDIDO` | `Isc × paralelo_MPPT ≤ Isc_max_MPPT` | `== limite` OK; `+0,01 A` bloqueia | Datasheet inversor / ABNT NBR 16690 | `hard_blocker` |
| `MPPT_ISC_DESCONHECIDO` | `Isc_max_MPPT` presente na ficha | Ausente não passa silenciosamente | ABNT NBR 16690 | `pronto_blocker` |
| `FUSIVEL_GPV_NECESSARIO` / `INSUFICIENTE` / `COORDENACAO` | `paralelo ≥ 3`: gPV obrigatório nos 2 polos; `1,5 × Isc ≤ In ≤ min(I_mod_max_fuse, Iz_cc)` | Exato OK; fora da faixa bloqueia | ABNT NBR 16690 (ver incerteza `1,4×` vs `1,5×`) | `hard_blocker` |
| `AMPACIDADE_CC_EXCEDIDA` | `1,25 × Isc ≤ Iz_cc` | `== Iz_cc` OK; `+0,01 A` bloqueia | ABNT NBR 16612 / NBR 16690 | `hard_blocker` |
| `QUEDA_TENSAO_CC_EXCEDIDA` | `ΔV_CC ≤ 3,00%` | `3,00%` OK; `3,01%` bloqueia | ABNT NBR 16690 | `hard_blocker` |
| `QUEDA_TENSAO_CA_EXCEDIDA` | `ΔV_CA ≤ 2,00%` | `2,00%` OK; `2,01%` bloqueia | ABNT NBR 5410 / NDU 013 v9.0 | `hard_blocker` |
| `DPS_CC_UCPV_BAIXA` / `DPS_CC_IMAX_MENOR_IN` | `Ucpv ≥ 1,1 × Voc_max_corr` e `Imax ≥ In` | Exato OK; abaixo bloqueia | ABNT NBR 16690 / NBR 5410 | `hard_blocker` |
| `DPS_CA_INCOMPATIVEL` | `Uc ≥ V_fase` e `Imax ≥ In` | Exato OK; abaixo bloqueia | ABNT NBR 5410 / NDU 001 v7.0 p. 51 | `hard_blocker` |
| `DPS_PARAMETROS_AUSENTES` | `In` e `Imax` CC/CA informados | Ausente bloqueia pronto | ABNT NBR 5410 / NDU 001 v7.0 p. 51 | `pronto_blocker` |
| `ATERRAMENTO_R_EXCEDIDA` | `R_terra ≤ 20,0 Ω` (NDU 001 v7.0 p. 54) | `20,0 Ω` OK; `20,01 Ω` bloqueia | NDU 001 v7.0 p. 54 / NBR 5410 | `hard_blocker` |
| `ATERRAMENTO_NAO_MEDIDO` | Medição real de aterramento registrada | Sem valor medido bloqueia pronto (sem texto fixo `"R <= 10 Ω"`) | NDU 001 v7.0 p. 54 | `pronto_blocker` |
| `CURTO_CIRCUITO_ICU_INSUFICIENTE` | `Icu ≥ Icc_presumido` | `== Icc` OK; abaixo bloqueia | ABNT NBR 5410 / NBR IEC 60898/60947-2 | `hard_blocker` |
| `CURTO_CIRCUITO_NAO_INFORMADO` | `Icu` e `Icc_presumido` informados | Ausente declara limitação e bloqueia pronto | ABNT NBR 5410 | `pronto_blocker` |
| `SELETIVIDADE_CA_VIOLADA` | `In_FV ≤ In_geral_entrada` | `== In_geral` OK; acima bloqueia | ABNT NBR 5410 / NDU 013 v9.0 | `hard_blocker` |
| `COORDENACAO_CA_VIOLADA` | `Ib_proj ≤ In_FV ≤ Iz_CA` | Exato OK; fora bloqueia | ABNT NBR 5410 | `hard_blocker` |
| `LIMITE_TABELA5_ESS` | `ESS 127/220 V`: Mono `≤ 8,80 kW`, Bi `≤ 17,70 kW`, Tri `≤ 75,00 kW` | Exato OK; `+0,01 kW` bloqueia | NDU 013 v9.0 §8.2 Tabela 5 | `hard_blocker` |
| `POTENCIA_DISPONIVEL_EXCEDIDA` | `P_inversor ≤ P_disponibilizada` | Exato OK; `+0,01 kW` bloqueia | REN ANEEL 1.000/2021 / NDU 013 v9.0 | `hard_blocker` |
| `FASE_INVERSOR_INCOMPATIVEL` | Trifásico exige inversor trifásico | Inversor mono em rede trifásica bloqueia | NDU 013 v9.0 §8.2 | `hard_blocker` |
| `INMETRO_NAO_ATIVO` | Status INMETRO ≠ `inativo`/`suspenso`/`cancelado`/`vencido` | Qualquer status não ativo bloqueia | Portaria INMETRO 140/2022 e 515/2023 | `hard_blocker` |
| `EQUIPAMENTO_MODELO_DIVERGENTE` | Modelo da ficha vinculada coincide com modelo do projeto | Divergência bloqueia | Portaria INMETRO 140/2022 / NDU 013 v9.0 | `hard_blocker` |
| `EQUIPAMENTO_SEM_DATASHEET` / `EQUIPAMENTO_SEM_INMETRO` | Upload de datasheet e certificado INMETRO pelo integrador | Ausente bloqueia pronto | Portaria INMETRO 140/2022 e 515/2023 | `pronto_blocker` |

---

## 3. Incertezas Normativas e Decisões Pendentes de Lucas

1. **Fator do fusível gPV (`1,4 × Isc` vs `1,5 × Isc`):**  
   - `bom_electrical.py` (legado) aplica `1,4 × Isc`, alinhado ao limite inferior de algumas fichas antigas.  
   - `engineering_validations.py` aplica **`1,5 × Isc`** (critério conservador ABNT NBR 16690 / IEC 62548 para corrente nominal de proteção de sobrecorrente de string). **Decisão necessária:** confirmar se o legado `bom_electrical.py` deve ser elevado para `1,5 × Isc` em todos os grupos.
2. **Coeficiente térmico `βVmp`:**  
   - Quando ausente no datasheet vinculado, assume-se premissa conservadora **`-0,35 %/°C`** a `T_célula = 70 °C`, registrada em `EngineeringResult.premises` e emitida como alerta `BETA_VMP_DEFAULT`.
3. **Resistência de aterramento (`≤ 20 Ω`):**  
   - Substituído o texto fixo antigo `"R <= 10 Ω"` (sem medição). Adotado o limite **`≤ 20 Ω`** referenciado na NDU 001 v7.0 p. 54 / `energisa_anexos/survey.py`, exigindo medição real em campo para `export_mode="pronto"`.
4. **Curto-circuito presumido (`Icc`):**  
   - Não havendo carta de curto-circuito da Energisa nem valor medido/informado pelo RT, o motor não assume `Icc` silenciosamente — emite `CURTO_CIRCUITO_NAO_INFORMADO` (`pronto_blocker`).
5. **Desequilíbrio de fases em conexões mono/bifásicas:**  
   - A checagem objetiva implementada cobre compatibilidade de fase do inversor × ligação e limites da Tabela 5 da NDU 013 (`8,8` / `17,7` / `75,0 kW`). Critério adicional de desequilíbrio percentual entre fases quando houver múltiplos circuitos permanece pendente de confirmação com Lucas.
