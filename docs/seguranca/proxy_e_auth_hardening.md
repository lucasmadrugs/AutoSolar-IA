# Cadeia de Proxy Confiável e Proteção Contra Abuso de Autenticação (P0.2)

## 1. Cadeia de proxy assumida em produção (Render + Next.js + FastAPI)

No deploy atual em container único no Render (`Dockerfile` + `docker-entrypoint.sh`):

```text
Navegador do integrador (IP real: ex. 203.0.113.5)
  └─▶ Edge / Reverse Proxy do Render (anexa o IP real do cliente à DIREITA de X-Forwarded-For)
        └─▶ Next.js (escutando em 0.0.0.0:$PORT; rewrites /api/* -> http://127.0.0.1:8000)
              └─▶ FastAPI / Uvicorn (escutando apenas em 127.0.0.1:8000)
```

## 2. Regra única de extração de IP (`app.core.client_ip.extract_client_ip`)

1. O backend verifica primeiro o peer TCP real (`request.client.host`).
2. Se o peer TCP **não** pertencer às redes em `TRUSTED_PROXIES` (padrão seguro local: `127.0.0.1/32,::1/128`), o cabeçalho `X-Forwarded-For` é **completamente ignorado**.
3. Se o peer TCP pertencer a `TRUSTED_PROXIES`, o cabeçalho `X-Forwarded-For` é lido **da direita para a esquerda**, ignorando apenas saltos que pertençam a `TRUSTED_PROXIES` (em produção no Render: `127.0.0.1/32,::1/128,10.0.0.0/8,172.16.0.0/12,100.64.0.0/10`) e retornando o primeiro IP externo válido.
4. Qualquer entrada malformada interrompe a leitura e cai no IP do peer (*fail-closed*).
5. Um atacante que envia `X-Forwarded-For: 1.2.3.4` à esquerda não altera o IP de auditoria nem contorna o rate limit.
6. Na recuperação de senha (`POST /api/v1/auth/forgot-password`), o limite por IP usa `extract_client_ip(request)` em vez de `request.client.host`, evitando que todos os clientes atrás do Next.js (`127.0.0.1`) dividam um único balde de IP.

## 3. Rate limit persistente, backoff progressivo e anti-bot

Os contadores vivem em `auth_rate_limits` (PostgreSQL/SQLite) usando chaves HMAC-SHA256 — sem gravar IP nem e-mail em claro:

- **Login (`POST /api/v1/auth/login`)**:
  - Limite por IP (`AUTH_LOGIN_IP_LIMIT`, padrão 30 / 15 min).
  - Backoff progressivo por par IP+conta a partir da 4ª falha consecutiva (5s, 15s, 45s, 120s, 300s) e por conta distribuída a partir da 6ª falha — erros simples de digitação (1–3 tentativas) nunca bloqueiam usuário legítimo.
  - Verificação PBKDF2 em tempo constante mesmo quando o e-mail não existe + resposta genérica `401`.
  - Desafio anti-bot opcional (Cloudflare Turnstile ou hCaptcha) configurável via `AUTH_CAPTCHA_PROVIDER` + `AUTH_CAPTCHA_SECRET`.
- **Cadastro (`POST /api/v1/auth/register`)**:
  - Limite por IP (`AUTH_REGISTER_IP_LIMIT`, padrão 10 / 15 min).
  - Não retorna mais `409 Conflict` nem confirma existência de e-mail; executa custo PBKDF2 equivalente.
  - Suporta `AUTH_REGISTER_UNIFORM_RESPONSE=true` (HTTP `202` idêntico para e-mail novo ou existente) para quando os sócios ativarem o fluxo obrigatório de confirmação por e-mail via Resend.
- **Refresh (`POST /api/v1/auth/refresh`)**: limite por IP e por usuário (`AUTH_REFRESH_IP_LIMIT`).
- **Recuperação (`forgot-password` / `reset-password`)**: limite por IP confiável + limite por e-mail (mantendo `202` idêntico no limite por e-mail para não vazar existência de conta).

## 4. Política unificada de senha (`app.core.password_policy`)

Cadastro, redefinição e troca de senha aplicam exatamente a mesma validação:
- Entre 8 e 128 caracteres, não vazia.
- Bloqueio de senhas muito comuns, sequenciais triviais ou iguais ao e-mail.
- Sem regras arbitrárias de símbolos obrigatórios (alinhado ao NIST SP 800-63B).

## 5. Auditoria de eventos de abuso (`auth_security_events`)

Eventos de abuso (`LOGIN_FAILED`, `LOGIN_RATE_LIMITED`, `LOGIN_CHALLENGE_REQUIRED`, `REGISTER_RATE_LIMITED`, `REGISTER_DUPLICATE_ATTEMPT`, `REFRESH_RATE_LIMITED`, `RECOVERY_RATE_LIMITED`, `RESET_RATE_LIMITED`) são registrados em tabela exclusiva do serviço (RLS ativo, sem acesso a `autosolar_tenant`), guardando apenas `ip_hash` e `subject_hash` (HMAC-SHA256) e metadados numéricos — nunca senha, token ou e-mail em claro.
