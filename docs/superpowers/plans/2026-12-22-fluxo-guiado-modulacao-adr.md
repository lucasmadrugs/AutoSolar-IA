# ADR & Glossário de Domínio — Fluxo Guiado Universal e Modulação Declarativa por Concessionária

**Data:** 2026-12-22  
**Branch base:** `work` (`715df55`)  
**Status:** Aprovado (decisão arquitetural definida; Fase 0 — auditoria concluída no código real)

---

## 1. Inventário Real do Repositório (Auditoria Fase 0)

A tabela abaixo contrasta o estado descrito no prompt de trabalho com o estado **verificado no código-fonte** da branch `work`:

| Item | Estado real verificado no código | Status vs. prompt |
|---|---|---|
| Stack e segurança | Next.js 16.5 / React 19 / Tailwind 4 + FastAPI / SQLAlchemy / Postgres RLS (`rls_autosolar.sql`) + Fernet (`EncryptedText`/`EncryptedJSON`) + `audit_logs` + storage privado criptografado (`tenants/{tid}/...`) | **Confirmado** |
| Abas atuais em `/projetos/[id]` | **6 abas** (`Resumo`, `Equipamentos`, `Proposta`, `ART/TRT`, `Diagramas`, `Dossiê`) + sidebar lateral fixa `UtilityDeliveryChecklistSidebar` exibindo pendências o tempo todo | **Divergência registrada**: não existe aba separada `Cliente e UC` hoje |
| Módulo Energisa | Existe `backend/app/services/utility_modules/energisa.py`, `protocol.py`, `documents.py`, `coordinates.py`, `__init__.py` com `apto_para_protocolo=False`, travas de escopo NDU 013 v9 e prancha A1. **Não existem** o pacote `energisa_anexos/` nem templates `.xlsm`/PDF oficiais em `backend/assets/modelos_oficiais/energisa/`; os Anexos I, II e III gerados hoje são modelos genéricos com aviso explícito (`documents.GENERIC`) | **Divergência registrada** (ausência de templates oficiais `.xlsm` e `energisa_anexos/` no repo) |
| Mapa SIRGAS2000 | **Não existe** mapa interativo nem biblioteca de mapa em `frontend/package.json`. Coordenadas hoje são editadas apenas em 2 `<Input>` de texto na aba `ART/TRT` (`art_config.latitude/longitude`), com conversão `pyproj` para SIRGAS 2000 / UTM Sul em `utility_modules/coordinates.py` exibida apenas no banner da Energisa >10 kW | **Divergência registrada** (será construído componente de pino/coordenadas SIRGAS2000 fonte única com Decimal/GMS/UTM na Etapa 1) |
| Demais grupos | CPFL, Enel SP, EDP SP, Neoenergia Elektro, Cemig e Equatorial não possuem módulo em `utility_modules/` (`MODULES = (energisa,)`). Existem `specs/unifilar/*.json`, cadernos PDF de recortes em `backend/assets/modelos_norma/` (exceto Cemig-D) e renderers em `backend/engine/unifilar/overrides/` (exceto Cemig-D) | **Confirmado** |
| Templates oficiais editáveis (`.xlsm`/`.docx`/PDF) | **Zero** templates oficiais editáveis versionados em todo o repositório; `storage/normas_brutas/` não existe no repo | **Confirmado / Não evidenciado** |
| Itens específicos de norma não evidenciados no repo | Enel SP `ET 0005` (no repo existe `GRI-EDBR-CNC-GRI-0005 v05` + `Anexo A.2` antigo); EDP SP `Anexo C-001` (no repo existe `PT.DT.PDN.00059 v8` + formulários a partir da p. 23); Elektro/Neoenergia campos detalhados do Passo 1 do Portal GD (no repo há apenas menção ao gerador do Portal GD e `Projeto MMGD .xlsm`); Equatorial SP não existe (`PA/MA/PI/AL/GO/AP/CEEE`) | **Não evidenciado no repo** (tratado com transparência nos manifestos) |
| Aliases e promessas infladas | `LEGACY_UTILITY_ALIASES` ainda tem `"Enel": "Enel SP"` e `"EDP": "EDP SP"`; `normas_seed.py:957` tem `"exige_dsv_ca": True` para Enel; `concessionarias_rules.py:1762` retorna `"Carimbo Oficial"` para CPFL/Enel/EDP/Neoenergia/Cemig; `homologation_service.py:853` gera placa genérica com nome da integradora para Cemig (violando ND-5.30 §5.4); `protocol.py` não bloqueia exportação com erro grave para grupos sem módulo | **Confirmado** (serão corrigidos nas Fases 1–7) |
| Baseline automatizado | Backend: `278 passed, 8 skipped` (`pytest`). Frontend: `eslint` (0 erros) e `next build` (sucesso, 17 rotas) | **Confirmado** |

---

## 2. Vocabulário Canônico de Domínio (Glossário)

Estes termos são obrigatórios no código (módulos, schemas, tipos TypeScript, rotas) e na interface. Não introduzir sinônimos paralelos:

| Termo | Significado no AutoSolar IA | Representação no código |
|---|---|---|
| **Etapa** | Passo do fluxo guiado universal (`visao_geral`, `1. cliente_uc`, `2. equipamentos`, `3. rt_art`, `4. documentos_concessionaria`, `5. diagramas`, `6. revisao_final`, `7. dossie` + trilha paralela `proposta`) | `EtapaFluxoId`, `EtapaEstado` |
| **Subetapa de documento** | Divisão interna da Etapa 4 (`documentos_concessionaria`) declarada exclusivamente pelo manifesto do grupo (ex.: Energisa `4.1 Anexo I`, `4.2 Anexo II`, `4.3 Anexo III`) | `SubetapaDocumento`, `SubetapaAvaliada` |
| **Manifesto do módulo** | Declaração versionada por norma contendo apenas o delta da concessionária: identidade, escopo, subetapas, campos extras, documentos, validações, requisitos de diagrama e instruções de protocolo | `ManifestoModulo` |
| **Aplicabilidade** | Condição booleana testável avaliada no backend que decide se subetapa, campo ou documento existe para o projeto (potência, ligação, beneficiárias, solicitante ≠ titular, Grupo A/B, inversor mono em tri etc.) | `RegraAplicabilidade`, `avaliar_aplicabilidade()` |
| **Pendência** | Falta de dado/documento ou condição pendente que impede o estado "pronto"; **listada exclusivamente na Etapa 6 (Revisão final) e na barreira de exportação** | `PendenciaItem` (`severidade="pendencia"`) |
| **Erro grave** | Violação objetiva de norma ou critério elétrico/escopo; cita norma e item e **bloqueia exportação** em qualquer grupo | `PendenciaItem` (`severidade="erro_grave"`), `bloqueios_exportacao` |
| **Desatualizado (stale)** | Artefato (documento, prancha CAD ou dossiê) gerado com um snapshot de dados-base anterior à última alteração de concessionária, UC, equipamentos, RT ou coordenadas; exige regeração antes de ir para o dossiê | `desatualizado: bool`, `base_fingerprint` vs. `generated_fingerprints` |

---

## 3. Decisão de Arquitetura (Seam Único + Módulos Profundos)

```
┌────────────────────────────────────────────────────────────────────────────┐
│ Frontend (Next.js / React) — SEM `if (concessionaria === ...)`            │
│  Visão geral (hub) · Stepper acessível (1..7) · Proposta (trilha paralela) │
│  Etapa 1..5: zero lista de pendências; validação inline só de formato      │
│  Etapa 4: renderiza subetapas/campos/docs dinamicamente do manifesto       │
│  Etapa 6 (Revisão final): único lugar da lista de pendências + deep-link   │
│  Etapa 7 (Dossiê): exportação (redireciona p/ Etapa 6 se revisão pendente) │
└───────────────────────────────▲────────────────────────────────────────────┘
                                │ GET/PUT /api/v1/projects/{id}/guided-flow
                                │ GET     /api/v1/concessionarias/{key}/manifesto
┌───────────────────────────────▼────────────────────────────────────────────┐
│ Motor Transversal Único (Backend)                                          │
│  - utility_modules/manifest.py  (contrato Pydantic único do Manifesto)     │
│  - utility_modules/registry.py  (registro único MODULES + lookup)          │
│  - utility_modules/protocol.py  (bloqueio universal por erro grave)        │
│  - guided_flow.py               (estado 1..7, desbloqueio, aplicabilidade, │
│                                  fingerprints/stale, troca de grupo)       │
└───────────────────────────────▲────────────────────────────────────────────┘
                                │ Interface pequena (UtilityModuleContract)
        ┌───────────┬───────────┼───────────┬───────────┬───────────┬────────┐
        ▼           ▼           ▼           ▼           ▼           ▼        ▼
    energisa.py   cpfl.py   enel_sp.py   edp_sp.py  neoenergia.py cemig.py equatorial.py
   (referência)   (SP)        (SP)         (SP)      (Elektro SP)  (estac.)  (estac.)
```

### Invariantes Obrigatórias
1. **Fonte única de dados canônicos:** cliente, UC, ligação/tensão/disjuntor, equipamentos, RT e coordenada SIRGAS2000 residem em um único lugar no projeto (`Project`, `art_config`, `homologation_config`). Módulos nunca criam campos paralelos para dados canônicos; campos extras vivem em `homologation_config["module_fields"][group_id]`.
2. **Isolamento entre normas:** um módulo nunca importa regra de outro grupo. Toda regra cita norma, revisão e item/página quando disponível no repositório.
3. **Honestidade documental:** ausência de template oficial é declarada na tela, no manifesto e na capa do dossiê. Nunca exibir `"Carimbo Oficial"` ou `"Apto para protocolo"` sem validação completa no escopo.
4. **Segurança intacta:** zero novos secrets, zero execução de macro no servidor, zero simulação de assinatura, preservação integral de auth server-side, multi-tenant RLS, Fernet `EncryptedJSON`, `audit_logs` e anonimização LGPD (inclusive novos uploads privados do fluxo guiado).
