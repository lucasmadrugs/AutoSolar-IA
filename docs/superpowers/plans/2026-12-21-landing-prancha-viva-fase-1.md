# Landing prancha viva — fase 1: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fundação visual da landing na identidade de prancha técnica, em branch + PR draft, sem tocar backend/auth/telas do produto.

**Architecture:** Edição isolada em `frontend/src/app/page.tsx` e `frontend/src/components/landing/*` (CSS Modules existentes, nenhuma dependência nova). Validação por preview do PR (lint/build), nunca commit direto na `main`.

**Tech Stack:** Next 16, React 19, TypeScript, Tailwind 4, CSS Modules, Lucide (reduzido).

**Spec:** `docs/superpowers/specs/2026-12-21-landing-prancha-viva-design.md`

## Global Constraints

- Nenhum fato, preço, depoimento ou dado de empresa inventado.
- Nenhuma dependência nova; nenhum efeito de "IA gerando UI".
- `prefers-reduced-motion`, foco visível e alvos de 44px preservados.
- CTAs continuam cientes de sessão; demo e busca mantêm comportamento.

## Review Focus

- Âncoras da navegação após remover seções (nenhum link órfão).
- Imports órfãos ao cortar ícones/seções (lint de unused).
- Import de `distribuidoras` em componente client (FAQ) e peso no bundle.
- Fechamento animado do `<dialog>` sem travar Escape/backdrop/foco.
- Contraste do âmbar oficial em texto pequeno sobre papel claro.

---

### Task 1: Tokens e motion (CSS)
- [ ] Paleta oficial + papel quente + tokens de motion em `landing.module.css`
- [ ] Dialog/FAQ/botões/busca nas durações da escala; reduced-motion intacto
- [ ] Verificar: nenhum hex slate/amber de fábrica restante na landing

### Task 2: Estrutura e copy (TSX)
- [ ] Remover Audience/Access da página; navegação na ordem das seções
- [ ] Títulos específicos, CTA nomeando a ação, menos ícones decorativos
- [ ] Número de concessionárias vindo de `distribuidoras.length` em todo lugar
- [ ] Metadata com canonical e imagem OG
- [ ] Verificar: grep por imports/âncoras órfãos e pelo literal antigo

### Task 3: Publicação revisável
- [ ] Branch a partir da `main`, push dos arquivos, PR draft com resumo e riscos
- [ ] Conferir preview (lint/build) antes de pedir merge ao Lucas
