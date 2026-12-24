# Stage 1: Build de produção do Frontend Next.js
FROM node:22.24.0-bookworm-slim AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
RUN npm run build

# Stage 2: Runtime unificado (Python 3.12 FastAPI + Node 22 Next.js) — compatível com deploy manual no Render
FROM python:3.12.16-slim-bookworm AS runtime

ENV APP_ENV=production
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
ENV MALLOC_ARENA_MAX=2
ENV HOME=/home/autosolar

# Dependências de sistema para WeasyPrint (PDF rápido com HarfBuzz-Subset nativo), Tesseract OCR PT-BR e fontes
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    fontconfig \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libpangocairo-1.0-0 \
    libharfbuzz-subset0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    libseccomp2 \
    tesseract-ocr \
    tesseract-ocr-por \
    fonts-liberation \
    libreoffice-calc \
    fonts-crosextra-carlito \
    fonts-dejavu-core \
  && fc-cache -f \
  && rm -rf /var/lib/apt/lists/*

# Copia somente o runtime Node.js do estágio anterior sem sobrescrever Python
COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-builder /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# Cria usuário sem privilégios (non-root) dedicado ao runtime
RUN groupadd --gid 10001 --system autosolar \
 && useradd --uid 10001 --gid 10001 --system --create-home --home-dir /home/autosolar --shell /usr/sbin/nologin autosolar

WORKDIR /app

# Instala dependências Python de produção via lockfile reproduzível com verificação SHA-256 (sem pytest)
COPY backend/requirements.lock /app/backend/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /app/backend/requirements.lock

# Copia código e ativos do Backend (backend/tests excluído via .dockerignore)
COPY backend/ /app/backend/
RUN python -I /app/backend/app/services/invoice_worker.py verify
COPY specs/unifilar/ /app/specs/unifilar/

# Copia build pronto do Frontend Next.js
COPY --from=frontend-builder /app/frontend/package.json /app/frontend/package.json
COPY --from=frontend-builder /app/frontend/next.config.ts /app/frontend/next.config.ts
COPY --from=frontend-builder /app/frontend/public /app/frontend/public
COPY --from=frontend-builder /app/frontend/.next /app/frontend/.next
COPY --from=frontend-builder /app/frontend/node_modules /app/frontend/node_modules

# Script de inicialização simultânea em produção
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod 0755 /app/docker-entrypoint.sh \
 && mkdir -p \
      /app/backend/private_storage \
      /app/backend/uploads \
      /app/backend/assets/equipamentos \
      /app/frontend/.next/cache \
      /home/autosolar/.cache \
 && chown -R 10001:10001 \
      /app/backend/private_storage \
      /app/backend/uploads \
      /app/backend/assets/equipamentos \
      /app/frontend/.next/cache \
      /home/autosolar

USER autosolar

EXPOSE 3000

CMD ["/app/docker-entrypoint.sh"]
