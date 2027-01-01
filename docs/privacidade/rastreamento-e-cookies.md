# Rastreamento, cookies e armazenamento local — auditoria

Revalidação em 31/12/2026 (horário de Brasília), sobre a `main` em
`bcd2d46`, já com os PRs #98, #99, #96 e #101. **Os itens 8, 11 e 17 continuam
parciais.** Conferimos as dependências diretas, os arquivos de texto em
`frontend/src/` e `frontend/public/`, a emissão de cookies no backend e a
política publicada pelo código. Os prazos abaixo são os padrões do
repositório. Não consultamos produção, variáveis da hospedagem ou logs.

Este documento não define empresa controladora, encarregado (DPO) nem
canal oficial de privacidade — esses dados não constam do código e
seguem pendentes de decisão dos sócios antes da abertura pública. A
política vigente (`/politica-de-dados`) já informa que o canal oficial
ainda não foi publicado.

## Pendências para concluir o checklist

- **8 · Política pública e cookies — parcial.** O login e a política em
  `/politica-de-dados` explicam a sessão em termos gerais. Falta publicar
  os nomes, finalidades e durações efetivas dos cookies, identificar os
  terceiros funcionais e quando recebem dados, e explicar as chaves,
  finalidades, persistência e limpeza do `localStorage`. Conferir a
  configuração com a operação e revisar o texto público versionado
  (`frontend/src/legal/documents.json`) com os responsáveis antes da publicação.
- **11 · Rastreamento — parcial.** A verificação estática cobre os padrões
  conhecidos. A operação ainda precisa conferir as requisições e o
  armazenamento no navegador do ambiente publicado, inclusive scripts
  que a hospedagem possa injetar. Conferir a página inicial, o desafio
  antirrobô, o login e o mapa.
- **17 · Acessibilidade — parcial.** Falta validar os controles com
  leitor de tela e revisar os textos alternativos e ícones indicados
  abaixo.

## Resultado da revisão do código

- **Não identificamos analytics ou pixels de marketing.** O teste
  `frontend/tests/rastreamentoCookies.test.mjs` percorre o código e os
  arquivos públicos de texto, além de `frontend/package.json` e
  `backend/requirements.txt`. Cobre, entre outros, Google Analytics,
  GTM, Plausible, PostHog, Mixpanel, Segment, Hotjar, Clarity, Meta
  Pixel (`fbevents`), Umami, Matomo, Sentry e Vercel Analytics
  (`/_vercel/insights`). As fontes são locais (`next/font/local`).
- **O aplicativo emite apenas os dois cookies de sessão** descritos
  abaixo. O armazenamento dos provedores externos exige conferência
  separada.
- **Não criar banner de cookies agora.** Os dois cookies são essenciais
  ao login. Antes de ativar qualquer medição não essencial, seguir os
  passos da última seção.

## Cookies (essenciais, primeira parte)

Emitidos pelo backend em `backend/app/core/auth.py`
(`issue_auth_cookies`), sempre `HttpOnly`, `Path=/`, `SameSite=lax` por
padrão e `Secure` obrigatório quando `APP_ENV=production`
(`backend/app/core/config.py`). Não há cookie de CSRF separado: a
proteção usa conferência de origem (`CookieOriginGuard`). O frontend
apenas verifica a presença dos cookies para navegação
(`frontend/src/lib/sessionCookies.ts`); quem valida a sessão é a API.

| Cookie | Finalidade | Duração padrão no código |
|---|---|---|
| `autosolar_access_token` | Autenticar as chamadas à API | 30 minutos (`jwt_access_token_minutes`) |
| `autosolar_refresh_token` | Renovar a sessão sem novo login, com rotação e detecção de reuso | 14 dias (`jwt_refresh_token_days`), com teto absoluto de sessão de 30 dias (`session_max_days`) |

O teto de sessão é aplicado por `backend/app/services/session_service.py`.
Durações e `SameSite` são configuráveis por ambiente. Confirmar os
valores efetivos antes de publicar os prazos.

## Armazenamento local (`localStorage`, sem envio a terceiros)

O navegador conserva as preferências, os marcadores e o contador sem
prazo de expiração automático. Limpar os dados do site remove essas
chaves. A sincronização de abas usa uma chave transitória.

| Chave | Finalidade |
|---|---|
| `autosolar-theme`, `autosolar-landing-theme` | Preferência de tema claro/escuro |
| `autosolar.diagramas.zoomAutomatico` | Preferência de zoom do diagrama |
| `beta:welcome:<usuario_id>`, `beta:steps:<usuario_id>` | Não repetir boas-vindas/passos do beta |
| `autosolar_platform_usage_count_<integrador_id>` | Contador local de usos da amostra rápida; não sai do navegador |
| `autosolar:tab-sync` | Sincronia transitória do autosave entre abas; removida após o uso |

## Terceiros funcionais, só sob demanda

- **Anti-bot (login, cadastro e lista de espera):** conforme a
  configuração do backend, carrega o script do Cloudflare Turnstile
  (`challenges.cloudflare.com`) ou do hCaptcha (`js.hcaptcha.com`) —
  `frontend/src/components/auth/BetaChallenge.tsx`. Finalidade de
  segurança do acesso; o provedor pode usar armazenamento próprio no
  navegador, fora do nosso controle. Observação: a CSP atual é apenas
  `Content-Security-Policy-Report-Only` e não lista essas origens em
  `script-src`/`frame-src`; ao endurecer a CSP, incluí-las ou o
  anti-bot quebra.
- **Mapa (só ao abrir o seletor de localização):** mosaicos do
  OpenStreetMap (`tile.openstreetmap.org`), Terrascope/ESA Sentinel-2
  (`services.terrascope.be`) e OpenAerialMap/HOT
  (`global.imagery.hotosm.org`). O provedor recebe o IP e os mosaicos
  pedidos, que indicam a região consultada; há `referrerPolicy`
  restritiva (`strict-origin`/`no-referrer`). A geolocalização do
  aparelho só é pedida por ação da pessoa usuária.
- **Links externos** (WhatsApp, Google Maps) só são acessados por
  clique; nada é carregado deles ao abrir a página.

## Texto alternativo e ícones (item 17)

- Na base revisada, os 10 elementos `img` e os dois componentes `Image`
  têm `alt`. Os dois `iframe` têm `title`. A presença do atributo não
  comprova a qualidade da descrição.
- Em `projetos/novo`, os botões de quantidade já têm `aria-label` desde
  o #98. Esta revisão liga “Quantidade de Módulos” ao campo numérico
  com `htmlFor` e `id` iguais a `wizard-module-count`.
- O #99 ampliou a cobertura dos ícones decorativos. A regra em
  `frontend/tests/iconesAriaHidden.test.mjs` ainda permite até 11 ícones
  sem nome ou ocultação explícita em `ProposalBrandingPanel.tsx`.
  Revisar essa exceção e os textos em inglês das prévias do perfil
  e da proposta comercial.

## Bloqueador: antes de qualquer rastreamento não essencial

Se os sócios decidirem ligar analytics, pixel ou cookie não essencial,
nada entra em produção antes de, nesta ordem:

1. Decisão registrada dos sócios (ferramenta, finalidade, base legal).
2. Consentimento prévio e revogável na interface, com o script
   bloqueado até o aceite — banner só então faz sentido.
3. Atualização da política de dados e desta tabela de cookies.
4. Ajuste da CSP para as novas origens, de forma explícita.
