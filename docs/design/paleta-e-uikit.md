# Paleta e governança do UIKit — AutoSolar IA

> Itens 2 (regra de proporção da paleta) e 4 (governança do UIKit) do checklist.
> Documento descritivo: registra o que **já existe** no código na `main`
> (`fe18366`, 2026-12-31). Nenhuma cor nova é criada aqui; mudar um valor é
> decisão separada, feita em `frontend/src/app/tokens.css` com revisão própria.

## 1. Fontes de verdade

| Camada | Arquivo | Papel |
|---|---|---|
| Tokens | `frontend/src/app/tokens.css` | Fonte única de verdade ("Prancha Viva") entre landing e plataforma autenticada. Define cor, raio, motion, vidro, foco e tipografia, nos modos claro e escuro. |
| Mapeamento semântico | `frontend/src/app/globals.css` | Liga os tokens aos nomes consumidos pelos componentes base (`--background`, `--primary`, `--card`, `--ring` etc.), expõe o tema ao Tailwind v4 (`@theme inline`) e define utilitários de superfície (`.surface-sheet`, `.document-paper`, vidro, foco, skeleton). |
| Componentes | `frontend/src/components/ui/` | UIKit: 17 componentes base (ver §5). Consomem tokens via `var(--…)`; não definem cor própria. |

Regra de ouro: **cor nova só nasce em `tokens.css`**. Componente, página ou
landing que precise de uma cor usa um token existente; se nenhum serve, a
proposta é um token novo revisado — nunca um hex solto no componente (ver §6
para as exceções atuais conhecidas).

## 2. Tokens de cor existentes

### 2.1 Marca e tinta (claro)

| Token | Valor | Uso |
|---|---|---|
| `--navy-950` | `#11182b` | Tinta principal, fundo escuro de marca, texto sobre âmbar (`--on-amber`, `--ink`). |
| `--navy-800` | `#232d47` | Navy secundário, links no claro (`--link`), `--info`. |
| `--navy-700` | `#2f3c5c` | Degrau intermediário de navy. |
| `--amber-400` | `#ffb52e` | Âmbar claro; foco sobre fundo escuro. |
| `--amber-500` | `#f5a114` | Âmbar de marca: ação primária (`--primary`), destaque. |
| `--amber-600` | `#d98a0b` | Hover da ação primária; `--amber` no claro. |
| `--amber-700` | `#9a6206` | Texto âmbar legível sobre papel (badge âmbar, `--accent-foreground`). |
| `--amber-bg` / `--amber-border` | `#fef6e6` / `#ebd096` | Fundo e borda de destaque âmbar suave. |

### 2.2 Papel quente e linhas (claro)

| Token | Valor | Uso |
|---|---|---|
| `--surface` | `#fffdf9` | Folha/papel principal (cards, inputs). |
| `--surface-subtle` | `#f6f2e9` | Fundo da página e superfícies rebaixadas. |
| `--surface-elevated` | `#ffffff` | Superfície elevada. |
| `--surface-hover` | `#ede7d9` | Hover de superfície secundária. |
| `--border` | `#e4ddcd` | Borda suave de folha. |
| `--line` | `#cfc6ae` | Linha de régua mais marcada (borda de controle). |
| `--ink` | `var(--navy-950)` | Texto principal. |
| `--ink-secondary` | `#2b354a` | Texto secundário forte. |
| `--ink-muted` | `#4b5568` | Texto de apoio. |
| `--ink-subtle` | `#5d677a` | Texto mais leve (placeholder, legenda) — piso de legibilidade, ver §7. |
| `--on-dark` / `--on-solid` | `#fffdf9` | Texto sobre navy/sólidos. |
| `--on-amber` | `#11182b` | Texto sobre âmbar. |

### 2.3 Estados semânticos (claro)

Cada estado tem quarteto `base / -bg / -border / -text` (mais `-icon` e
`-hover` onde aplicável). Texto de estado usa sempre o token `-text`, nunca a
cor base sobre o fundo `-bg`.

| Estado | Base | Fundo | Borda | Texto |
|---|---|---|---|---|
| Sucesso | `--success #0a7a5c` | `#e7f4ee` | `#a7d7c5` | `--success-text #07634a` |
| Aviso | `--warning #b46d04` | `#fef6e6` | `#e6c67e` | `--warning-text #854f03` |
| Erro | `--danger #b42318` | `#fdf2f2` | `#eab3b0` | `--danger-text #912018` |
| Info | `--info` = navy-800 | `--surface-subtle` | `--line` | `--ink` |

### 2.4 Modo escuro

O escuro **não é uma paleta paralela**: é o mesmo conjunto de tokens
semânticos redefinido em `html[data-theme="dark"]` dentro de `tokens.css`
(ex.: `--surface #11192b`, `--surface-subtle #0b101d`, `--ink #f4f1e8`,
`--ink-muted #c0c8d9`, `--amber-text #ffc14d`, `--link #93c5fd`, fundos de
estado escuros próprios). Quem usa token semântico ganha o escuro de graça;
quem usa `--navy-950`/`--amber-500` direto como fundo/texto depende dos
ajustes defensivos no fim de `globals.css` — prefira o token semântico
(`--active-bg`, `--chrome-dark`, `--on-dark`, `--amber-text`…).

Padrão de entrada é **claro**; escuro só por escolha manual
(`data-theme="dark"`), conforme decisão de 2026-12-31 registrada nos tokens.

### 2.5 Não-cor (resumo)

- **Raios:** `--radius-control 10px` (controles), `--radius-sheet 12px`
  (folhas), `--radius-stamp 6px` (carimbos/badges), `--radius-pill 999px`,
  escala `--radius-chrome-*` (14/20/28/36px) só para chrome flutuante.
- **Tipografia:** `--sans` (Inter) para interface e títulos; `--mono`
  (JetBrains) para dado técnico/carimbo. Números tabulares globais.
- **Motion:** durações por uso (`--duration-micro 80ms` … `--duration-very-slow
  500ms`), `--ease-smooth-out`; abrir mais lento que fechar (dialog/toast).
- **Foco:** `--focus-ring` (tinta no claro, `--amber-400` no escuro),
  contorno de 3px + `--focus-halo`; foco nunca entra em transição.
- **Vidro:** `--glass-*` e `--liquid-glass-*` **exclusivos de chrome
  flutuante** (header, menu mobile, dialog, toast, botão `glass`) — nunca
  superfície de conteúdo/documento.

## 3. Proporção da paleta (item 2)

### 3.1 Proporção observada no código

Contagem de referências `var(--…)` de cor em `frontend/src` (193 arquivos
`.ts/.tsx/.css`, `main` em `fe18366`), agrupadas por família:

| Família | Participação nas referências |
|---|---|
| Tinta/texto (`--ink`, `--ink-muted`, `--ink-subtle`, `--on-dark`) | ~35% |
| Papel e linhas (`--surface*`, `--border`, `--line`) | ~32% |
| Estados semânticos (sucesso/aviso/erro/info e seus `-bg/-border/-text`) | ~16% |
| Âmbar de marca (`--amber-*`) | ~12% |
| Navy/ativo (`--navy-*`, `--active-*`, `--chrome-dark`) | ~5% |

Leitura: a interface real já é **papel quente + tinta navy dominando**,
âmbar como acento pontual e cor semântica só onde há estado. É essa
proporção — não uma regra inventada — que a recomendação abaixo formaliza.

### 3.2 Proporção recomendada por tela (área visual)

Para uma tela típica da plataforma ou da landing, mirar:

- **~70% papel/neutro quente** — `--surface-subtle` de fundo, `--surface`
  nas folhas, `--border`/`--line` nas réguas. É o "papel da prancha".
- **~20% tinta navy** — texto (`--ink`/`--ink-muted`) e, quando houver,
  blocos escuros de chrome/navegação (`--chrome-dark`, `--active-bg`).
- **~5–10% âmbar** — uma ação primária por contexto, destaques e marcas de
  estado "em revisão/pendência". Âmbar é sinal, não preenchimento: se duas
  coisas âmbar competem na mesma tela, uma delas está errada.
- **Cor semântica só com estado real** — sucesso/aviso/erro aparecem quando
  comunicam um estado; fora isso, 0%. Nunca usar verde/vermelho como
  decoração ou cor de marca.

Corolários práticos:

1. **Uma ação primária âmbar por tela/contexto.** As demais são `navy`,
   `outline`, `secondary` ou `ghost` (variantes do `Button`, §5).
2. **Texto âmbar sobre papel usa `--amber-700`** (ou `--amber-text`); âmbar
   500/600 é fundo de ação com texto `--on-amber`, nunca texto corrido (§7).
3. **Fundo colorido pede o par do token** (`-bg` + `-border` + `-text` do
   mesmo estado), sem misturar famílias.
4. Landing e plataforma compartilham os mesmos tokens: a proporção vale
   para as duas; a landing pode concentrar o navy em blocos de chrome, mas
   não introduz cor fora da tabela do §2.

## 4. Papel claro de documentos (regra dura)

Documento, prancha/diagrama, preview de PDF/datasheet/norma e assinatura são
**sempre claros**, mesmo com a plataforma em modo escuro:

- A classe `.document-paper` (em `globals.css`) fixa `color-scheme: only
  light`, fundo `#ffffff`, tinta `#11182b` e redefine localmente
  `--surface/--surface-subtle/--surface-elevated/--border/--line/--ink/
  --ink-muted/--ink-subtle/--focus-*` nos valores claros. Todo preview de
  documento/prancha usa `.document-paper` + `data-document-paper="true"`
  (hoje: viewport do diagrama CAD, previews de biblioteca/datasheet/norma,
  proposta, perfil e demos da landing).
- Dentro do papel, valem os tokens claros do §2 — nunca os valores escuros,
  nunca vidro, nunca sombra de chrome. O que se vê no preview é o que sai
  no PDF/DXF: fidelidade de documento vence tema.
- Assinatura/logo com transparência usa `.transparency-checkerboard`
  (também `only light`), não o papel liso.
- Modelo oficial de concessionária e documento gerado seguem a norma do
  documento (ABNT/modelo oficial), não esta paleta: a paleta governa a
  **moldura** (preview, controles ao redor), não o conteúdo oficial.

## 5. UIKit — componentes e regras de uso (item 4)

Componentes em `frontend/src/components/ui/` (uso contado por imports em
`frontend/src`; os mais usados são `button`, `input`, `badge`, `card`,
`status-alert`):

| Componente | Variantes/observações | Regra de uso |
|---|---|---|
| `button` | `default` (âmbar), `navy`, `emerald`, `outline`, `secondary`, `glass`, `ghost`, `destructive`; tamanhos `default/sm/lg/icon`; `loading` com `aria-busy` | Uma primária âmbar por contexto (§3.2). `emerald` só para confirmação positiva final; `destructive` só para ação destrutiva; `glass` só sobre chrome flutuante. Alvo mínimo 44px (`min-h-11`; `sm` é exceção densa, não usar como ação principal). |
| `badge` + `Stamp` | `default/navy/amber/emerald/outline/destructive`; `Stamp` mapeia status do domínio (`rascunho/em_revisao/pronto/protocolado/pendencia/bloqueado/oficial`) com ícone + texto | Estado nunca é só cor: `Stamp` já combina ícone, borda e rótulo — reutilizar o status existente em vez de montar badge manual. |
| `status-alert` | Severidades `blocking/warning/info/success` | Bloqueante se distingue por borda tracejada + ícone + `role="alert"`, sem depender só de cor. Aviso de validação usa este componente, não texto vermelho solto. |
| `card` | `.surface-sheet`; `marks` ativa cantos de prancha | Folha padrão de conteúdo. `marks` só em folha de destaque, não em todo card. |
| `input`, `textarea`, `select`, `label` | Borda `--line`, fundo `--surface`, erro via `aria-invalid` → `--danger`/`--danger-bg`, altura mínima 44px | Todo campo tem `label` associado; erro é comunicado por texto + `aria-invalid`, não só borda vermelha. |
| `checkbox`, `radio` | Marcado em `--control-checked-bg/fg` (navy no claro, âmbar no escuro) | Não recolorir localmente; estado marcado vem do token. |
| `dialog` (`Dialog`, `ConfirmDialog`) | Vidro/chrome, abre 250ms / fecha 150ms, respeita reduced-motion | Confirmação destrutiva usa `ConfirmDialog`; dialog não é página — conteúdo longo vai para rota. |
| `tabs` | Ativo em `--active-bg/fg`, deslize `--tabs-dur` | Aba ativa é navy (não âmbar): âmbar fica para ação. |
| `table` | Folha com borda `--border`, rolagem horizontal focável | Dado técnico em `--mono`/tabular quando for número/medida. |
| `skeleton` | `--skeleton-from/via`, com texto `sr-only` | Carregamento de conteúdo; não usar spinner de página inteira onde o layout é conhecido. |
| `empty-state`, `separator`, `toast` | Toast abre 350ms / fecha 250ms | Vazio explica o próximo passo; toast é confirmação passageira, erro que exige ação vai para `status-alert`. |

Regras gerais de governança:

1. **Reutilizar antes de criar.** Tela nova monta com os componentes acima;
   componente novo só entra em `ui/` se for genérico (sem regra de
   concessionária/domínio) e consumindo tokens. Componente de domínio mora
   na pasta do domínio (`components/project/`, `components/cad/` etc.).
2. **Variante nova exige justificativa de estado/ação** que as existentes
   não cobrem — não criar variante "porque ficou bonito nesta tela".
3. **Sem cor, raio ou sombra hardcoded em componente/página**: usar
   `var(--token)`. Classes utilitárias de cor do Tailwind fora dos tokens
   (`bg-slate-*`, `text-emerald-*`…) não entram em código novo.
4. **Foco visível sempre**: componentes interativos usam o contorno de 3px
   `--focus-ring` + halo (padrão já presente em `button`, campos, `tabs`,
   `table`); nunca remover `outline` sem substituto equivalente.
5. **Motion com saída**: toda animação respeita `prefers-reduced-motion`
   (e vidro respeita `prefers-reduced-transparency`/`forced-colors`, já
   tratados em `globals.css`).
6. **Mudança em token ou componente base é mudança global**: revisar nos
   dois temas (claro/escuro), na landing e num preview `.document-paper`
   antes de propor merge; o raio de impacto é a plataforma inteira.

## 6. Exceções conhecidas (dívida registrada, não padrão)

Hex fora de `tokens.css` hoje, para não serem copiados como precedente:

- `components/project/UtilityDeliveryChecklistSidebar.tsx` e
  `components/proposal/ProposalBrandingPanel.tsx` concentram a maior parte
  dos hex soltos (cores de status/marca do integrador e prévia de proposta).
  Cor de marca **do integrador** na proposta é dado do cliente, não paleta
  AutoSolar — fica isolada na prévia em papel claro.
- `components/landing/landing.module.css`: origem histórica dos valores que
  viraram tokens; landing nova consome token.
- `app/opengraph-image.tsx`, `app/manifest.ts`, `components/brand/
  AutoSolarLogo.tsx`, `components/location/LocationMap.tsx`: contextos onde
  variável CSS não alcança (imagem OG, manifest, SVG de logo, mapa) — hex
  permitido apenas espelhando valor de token existente.

## 7. Acessibilidade e contraste

Contrastes calculados (WCAG 2.x) dos pares que o código realmente usa:

| Par | Contraste | Veredito |
|---|---|---|
| `--ink` sobre `--surface` | 17,4:1 | Texto principal, folgado. |
| `--ink-muted` sobre `--surface` | 7,4:1 | Texto de apoio, AA/AAA. |
| `--ink-subtle` sobre `--surface` / `--surface-subtle` | 5,6:1 / 5,1:1 | Passa AA para texto normal; é o piso — não clarear legenda além dele. |
| `--on-amber` sobre `--amber-500` (botão primário) | 8,4:1 | Correto: âmbar é fundo, tinta é texto. |
| `--amber-700` sobre `--surface` | 5,0:1 | Texto âmbar permitido. |
| `--amber-600` / `--amber-500` como texto sobre papel | 2,7:1 / 2,1:1 | **Proibido** como texto; só fundo/ícone grande com par correto. |
| `--success-text`/`-bg`, `--warning-text`/`-bg`, `--danger-text`/`-bg` | 6,4:1 / 6,3:1 / 7,9:1 | Quartetos semânticos aprovados no claro. |
| Escuro: `--ink`, `--ink-muted`, `--ink-subtle`, `--amber-text`, `--link` sobre `--surface` escuro | 15,5 / 10,4 / 7,5 / 10,8 / 9,7 :1 | Todos AA ou melhor. |
| `--border` / `--line` sobre `--surface` | 1,3:1 / 1,7:1 | Régua decorativa de folha — nunca é o único indicador de limite de controle focável ou de estado. |

Regras que decorrem da tabela:

1. Texto normal ≥ 4,5:1 (AA); texto grande/ícone essencial ≥ 3:1. Par novo
   só entra com o contraste calculado e registrado aqui.
2. **Estado nunca só por cor**: ícone + texto (padrão `Stamp`/`StatusAlert`),
   borda tracejada no bloqueante, `aria-invalid` + mensagem no campo.
3. Foco: contorno de 3px `--focus-ring` (tinta no claro, âmbar-400 no
   escuro) + halo; sobre fundo escuro, `--focus-outline-dark`.
4. Alvo de toque mínimo de 44px nos controles padrão (`min-h-11`).
5. `prefers-reduced-motion`, `prefers-reduced-transparency` e
   `forced-colors` já tratados em `globals.css` — componente novo não pode
   reintroduzir animação/vidro sem essas saídas.

## 8. Como propor mudança

1. Cor/raio/motion novo ou alterado: editar `tokens.css` (claro **e**
   escuro), atualizar as tabelas deste documento no mesmo PR e registrar o
   contraste do par novo.
2. Componente/variante novo em `ui/`: justificar pelo §5, consumir só
   tokens, nascer com foco visível, reduced-motion e os dois temas.
3. Proporção fora do §3.2 numa tela: justificar no PR qual sinal a cor
   extra comunica; sem sinal, volta para papel/tinta.
