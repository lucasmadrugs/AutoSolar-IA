#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  echo "[AutoSolar IA] Encerrando servidores..."
  if [[ -n "$FRONTEND_PID" ]] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
  echo "[AutoSolar IA] Servidores encerrados."
}

trap cleanup INT TERM EXIT

# Verifica ambiente Python do backend
if [[ ! -x "$BACKEND_DIR/.venv/bin/uvicorn" ]]; then
  echo "[AutoSolar IA] Criando ambiente virtual Python e instalando dependências do backend..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$BACKEND_DIR/.venv/bin/pip" install --upgrade pip -q
  "$BACKEND_DIR/.venv/bin/pip" install -r "$BACKEND_DIR/requirements.txt" -q
fi

# Verifica node_modules do frontend
if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
  echo "[AutoSolar IA] Instalando dependências Node.js do frontend..."
  (cd "$FRONTEND_DIR" && npm install)
fi

echo "[AutoSolar IA] Iniciando Backend FastAPI em http://127.0.0.1:${BACKEND_PORT} ..."
(
  cd "$BACKEND_DIR"
  exec "$BACKEND_DIR/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" --reload
) &
BACKEND_PID=$!

echo "[AutoSolar IA] Iniciando Frontend Next.js em http://localhost:${FRONTEND_PORT} ..."
(
  cd "$FRONTEND_DIR"
  export BACKEND_INTERNAL_URL="http://127.0.0.1:${BACKEND_PORT}"
  exec npm run dev -- --port "$FRONTEND_PORT"
) &
FRONTEND_PID=$!

echo "[AutoSolar IA] Plataforma pronta:"
echo "  -> Frontend: http://localhost:${FRONTEND_PORT}"
echo "  -> Backend:  http://localhost:${BACKEND_PORT}/docs"
echo "  (Pressione Ctrl+C para encerrar ambos simultaneamente)"

wait -n "$BACKEND_PID" "$FRONTEND_PID"
