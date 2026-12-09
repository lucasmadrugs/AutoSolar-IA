#!/usr/bin/env bash
set -euo pipefail

echo "[AutoSolar IA — Codespaces] Instalando bibliotecas do sistema (WeasyPrint, Tesseract PT-BR e fontes)..."
sudo apt-get update -qq
sudo apt-get install -y -qq \
  libpango-1.0-0 \
  libpangocairo-1.0-0 \
  libcairo2 \
  libgdk-pixbuf-2.0-0 \
  libffi-dev \
  shared-mime-info \
  tesseract-ocr \
  tesseract-ocr-por \
  fonts-liberation \
  fonts-dejavu-core

chmod +x start.sh docker-entrypoint.sh || true

echo "[AutoSolar IA — Codespaces] Preparando ambiente virtual Python do backend..."
if [[ ! -x backend/.venv/bin/uvicorn ]]; then
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install --upgrade pip -q
  backend/.venv/bin/pip install -r backend/requirements.txt -q
fi

echo "[AutoSolar IA — Codespaces] Instalando dependências Node.js do frontend..."
if [[ ! -d frontend/node_modules ]]; then
  (cd frontend && npm install --no-audit --no-fund)
fi

echo "[AutoSolar IA — Codespaces] Ambiente pronto! Iniciando servidores com ./start.sh..."
