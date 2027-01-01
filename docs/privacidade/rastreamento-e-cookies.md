# Rastreamento, cookies e armazenamento local — auditoria

Auditoria de código feita em 2026-12-31 sobre a `main` em `7bd5665`
(checklist itens 8, 11 e 17). Escopo: código do repositório
(frontend, dependências e emissão de cookies no backend). Variáveis de
ambiente de produção e logs da hospedagem não foram auditados; onde o
valor é configurável, este documento registra o padrão do código.

Este documento não define empresa controladora, encarregado (DPO) nem
canal oficial de privacidade — esses dados não constam do código e
seguem pendentes de decisão dos sócios antes da abertura pública. A
política vigente (`/politica-de-dados`) já informa que o canal oficial
ainda não foi publicado.

## Veredito

- **Não há analytics nem rastreamento de marketing.** Nenhum Google
  Analytics, Google Tag Manager, Plausible, PostHog, Mixpanel, Segment,
  Hotjar, Microsoft Clarity, Meta Pixel, Sentry ou Vercel Analytics nas
  dependências do frontend (`frontend/package.json`) ou do backend
  (`backend/requirements.txt`), e nenhum script de terceiro de medição
  é carregado. As fontes são locais (`next/font/local`), sem Google
  Fonts em produção.
- **Os únicos cookies são os de sessão**, essenciais para manter o
  acesso autenticado (tabela abaixo).
- **Não criar banner de cookies agora.** Sem cookie não essencial, um
  banner de consentimento não ofereceria escolha real: recusar
  impediria o login. O aviso proporcional já existe — a tela de login
  informa o uso de cookies para manter o acesso e a política de dados
  descreve cookies para manter e renovar a sessão. Se um dia entrar
  analytics ou qualquer cookie não essencial, vale o bloqueador da
  última seção antes de ligar.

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

Durações e `SameSite` são configuráveis por ambiente; confirmar os
valores de produção antes de publicar qualquer número para o usuário.

## Armazenamento local (`localStorage`, sem envio a terceiros)

Nada abaixo é cookie nem é enviado a serviço de medição; fica no
navegador de quem usa.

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

- Todas as imagens (`<img>`/`next/image`) têm `alt`; a logo oficial
  (`AutoSolarLogo`) anuncia "AUTOSOLAR IA" uma vez por tema (a cópia do
  outro tema fica `display: none`); imagem social tem `alt` exportado;
  iframes de prévia têm `title`; SVGs informativos usam
  `role="img"` + `aria-label`.
- Ícones Lucide são decorativos ao lado de texto na imensa maioria dos
  casos, mas 264 de 712 usos ainda não declaram `aria-hidden`
  explicitamente. Correção em massa ficou fora desta tarefa leve; este
  PR cobre um subconjunto seguro (política de dados, catálogo) e o
  achado funcional: os botões só-ícone de diminuir/aumentar quantidade
  de módulos em `projetos/novo` não tinham nome acessível e ganharam
  `aria-label`.
- Registrado sem corrigir, por colisão com PRs abertos e fora de
  escopo: `alt` em inglês ("Logo preview"/"Assinatura preview") em
  `perfil/page.tsx` (PRs #92/#96/#97 tocam o arquivo) e na proposta
  comercial.

## Bloqueador: antes de qualquer rastreamento não essencial

Se os sócios decidirem ligar analytics, pixel ou cookie não essencial,
nada entra em produção antes de, nesta ordem:

1. Decisão registrada dos sócios (ferramenta, finalidade, base legal).
2. Consentimento prévio e revogável na interface, com o script
   bloqueado até o aceite — banner só então faz sentido.
3. Atualização da política de dados e desta tabela de cookies.
4. Ajuste da CSP para as novas origens, de forma explícita.
