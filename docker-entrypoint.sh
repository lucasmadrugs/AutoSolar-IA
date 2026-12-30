#!/usr/bin/env bash
set -euo pipefail

export PORT="${PORT:-3000}"
export BACKEND_INTERNAL_URL="http://127.0.0.1:8000"
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"

mkdir -p /app/backend/private_storage /app/backend/assets/equipamentos

BACKEND_PID=""

cleanup() {
  echo "[AutoSolar IA] Encerrando processos..."
  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "[AutoSolar IA] Subindo Backend FastAPI em http://127.0.0.1:8000 ..."
(
  cd /app/backend
  exec uvicorn app.main:app --no-proxy-headers --host 127.0.0.1 --port 8000 --workers 1 --timeout-keep-alive 120 --limit-concurrency 8
) &
BACKEND_PID=$!

# O FastAPI já recebeu as credenciais. Não as repasse ao Next.js nem ao healthcheck.
unset DATABASE_URL JWT_SECRET_KEY SUPABASE_JWT_SECRET LGPD_ENCRYPTION_KEY
unset ENTITLEMENT_HMAC_KEY ENTITLEMENT_HMAC_LEGACY_KEYS
unset SUPABASE_SERVICE_ROLE_KEY S3_ACCESS_KEY_ID S3_SECRET_ACCESS_KEY
unset OPENAI_API_KEY GEMINI_API_KEY RESEND_API_KEY AUTH_CAPTCHA_SECRET AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN

# Exponha as rotas de diagnóstico mesmo em degradação. O Render consulta /health.
BACKEND_READY=0
for ((i=0; i<${BACKEND_STARTUP_SECONDS:-150}; i++)); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "[AutoSolar IA] Backend encerrou no boot. Confira o erro acima e as migrações SQL." >&2
    exit 1
  fi
  if curl --max-time 2 -fsS http://127.0.0.1:8000/live >/dev/null 2>&1; then
    echo "[AutoSolar IA] Backend FastAPI pronto!"
    BACKEND_READY=1
    break
  fi
  sleep 1
done

if [[ "$BACKEND_READY" -ne 1 ]]; then
  echo "[AutoSolar IA] ERRO: Backend FastAPI não ficou saudável dentro do tempo limite." >&2
  exit 1
fi

echo "[AutoSolar IA] Subindo Frontend Next.js em 0.0.0.0:${PORT} ..."
cd /app/frontend
export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=160}"
exec ./node_modules/.bin/next start -H 0.0.0.0 -p "${PORT}"
