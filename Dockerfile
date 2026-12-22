# Stage 1: Build de produção do Frontend Next.js
FROM node:22-bookworm-slim AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
RUN npm run build

# Stage 2: Runtime unificado (Python 3.12 FastAPI + Node 22 Next.js)
FROM python:3.12-slim-bookworm AS runtime

ENV APP_ENV=production
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
ENV MALLOC_ARENA_MAX=2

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
    tesseract-ocr \
    tesseract-ocr-por \
    fonts-liberation \
    libreoffice-calc \
    fonts-crosextra-carlito \
    fonts-dejavu-core \
  && fc-cache -f \
  && rm -rf /var/lib/apt/lists/*

# Copia somente o runtime Node.js/npm do estágio anterior sem sobrescrever Python
COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-builder /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

WORKDIR /app

# Instala dependências Python do Backend
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r /app/backend/requirements.txt

# Copia código e biblioteca INMETRO do Backend
COPY backend/ /app/backend/
COPY specs/unifilar/ /app/specs/unifilar/

# Copia build pronto do Frontend Next.js
COPY --from=frontend-builder /app/frontend/package.json /app/frontend/package.json
COPY --from=frontend-builder /app/frontend/next.config.ts /app/frontend/next.config.ts
COPY --from=frontend-builder /app/frontend/public /app/frontend/public
COPY --from=frontend-builder /app/frontend/.next /app/frontend/.next
COPY --from=frontend-builder /app/frontend/node_modules /app/frontend/node_modules

# Script de inicialização simultânea em produção
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 3000

CMD ["/app/docker-entrypoint.sh"]
