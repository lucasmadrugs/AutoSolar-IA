# AutoSolar IA — Plataforma SaaS de Engenharia Fotovoltaica (Brasil)

Plataforma SaaS completa projetada para integradores de energia solar no Brasil, unindo interface operacional de alto contraste (**Solar Tech**) a uma engine determinística de engenharia fotovoltaica, geração de PDFs técnicos, arquivos CAD `.dxf` nativos e dossiês completos de homologação em Python (FastAPI).

## Abrir Online em 1 Clique (Sem Instalar Nada)

- **GitHub Codespaces (Grátis, direto no navegador):** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/lucasmadrugs/AutoSolar-IA)
  - Instala todas as dependências automaticamente (`.devcontainer/devcontainer.json`), inicia o backend e o frontend e abre a porta `3000` direto no navegador.
- **Publicar com URL HTTPS Permanente no Render.com (Grátis):** [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/lucasmadrugs/AutoSolar-IA)
  - Usa o [`Dockerfile`](Dockerfile) unificado + [`render.yaml`](render.yaml) para publicar frontend e backend na mesma URL pública.

Para testar a jornada sem dados reais, use o [seed local de homologação](docs/seed-homologacao.md).

Para acompanhar o gasto dos provedores, consulte [alertas e tetos operacionais](docs/operacao/gastos.md).

## Stack Tecnológica

- **Frontend (`/frontend`):** Next.js 16 (App Router), TypeScript, Tailwind CSS, Shadcn/UI e Lucide Icons.
- **Backend / Engine Determinística (`/backend`):** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 + Alembic, `WeasyPrint`, `Matplotlib`, `ezdxf`, `ReportLab`, `pypdf`, `pytesseract` e Pillow.
- **Banco de Dados:** SQLite local (`autosolar.db`) com modelagem pronta para migração imediata para PostgreSQL via variável `DATABASE_URL`.

## Módulos Implementados

### Base da Plataforma (Etapa 1)
- **Menu Lateral Enxuto (4 itens):** `Dashboard`, `Novo Projeto (Wizard)`, `Meus Projetos` e `Meu Perfil Técnico`.
- **Meu Perfil Técnico (Persistente):** Dados da empresa integradora (Razão Social, CNPJ, Logotipo, Telefone, Endereço) e do Responsável Técnico (Nome, Título, CREA/CFT, RNP e upload de assinatura digitalizada em PNG transparente).
- **Wizard "Novo Projeto" & Extração Inteligente de Fatura:** Upload *drag-and-drop* (PDF, JPG, PNG), extração via PDF/OCR Tesseract PT-BR + fallback manual para 8 concessionárias (**CPFL, Enel, Cemig, Energisa, Neoenergia, Copel, Celesc, Equatorial**) e dimensionamento rápido determinístico (NBR 5410 / NBR 16690).

### Módulo 1 — Gerador de Proposta Comercial em PDF
- **Motor Financeiro Solar (Lei 14.300/2022):** Geração mensal com [irradiação solar](docs/mapa.md#irradiação-no-orçamento) por localização (estimativa interna por cidade/UF ou climatologia NASA POWER), perdas do sistema, transição gradual do Fio B, custo de disponibilidade, CIP, inflação energética, Payback Simples e Descontado, TIR, VPL e fluxo de caixa de 25 anos.
- **PDF A4 Profissional (`WeasyPrint` + `Matplotlib` SVG):** Capa com logo do integrador, resumo executivo, gráfico Consumo × Geração, escopo técnico, curva de retorno, condições comerciais/financiamento e campo de aceite.

### Módulo 2 — Gerador Automático de ART / TRT
- Preenchimento automático a partir do Perfil Técnico e do Projeto ativo, presets de atividades com 1 clique, espelho oficial em PDF (2 páginas A4) com suporte à **assinatura digitalizada** ou **espaço ICP-Brasil / Gov.br** e exportação de **Dados Estruturados** (texto limpo e JSON) para transcrição rápida no portal CREA/CFT.

### Módulo 3 — Gerador de Diagrama Unifilar AutoCAD (`.DXF`)
- **Motor CAD Paramétrico (`ezdxf`):** Geração vetorial com 7 layers organizados (`0-BORDA`, `1-CARIMBO`, `2-CABOS-CC`, `3-CABOS-CA`, `4-EQUIPAMENTOS`, `5-PROTECOES`, `6-TEXTOS`), comutável entre **Unifilar Simplificado** e **Unifilar Completo (NBR 16690)** em formatos A3/A4 com pré-visualização SVG na tela e download `.dxf` compatível com AutoCAD, ZWCAD e LibreCAD.
- **Regras por Concessionária (`concessionarias_rules.py`):** Carimbo, simbologia (ex.: seccionadora visível CA Enel, DPG Cemig) e notas obrigatórias adaptadas à distribuidora (CPFL GED 13, Enel, Cemig ND 5.30, Energisa, Neoenergia, Copel, Celesc, Equatorial).

### Módulo 4 — Memorial Descritivo Técnico e Dossiê Completo de Homologação
- **Memorial Descritivo e de Cálculo (PDF A4 — 4 páginas):** Identificação da UC, mapa vetorial estático WGS-84, fundamentação normativa (Lei 14.300, ANEEL REN 1.000/1.059, PRODIST Módulo 3, NBR 16690, NBR 5410, NBR 16149/16150/IEC 62116), memória de cálculo com fórmulas explícitas ($V_{oc,\max}$, ampacidade, $\Delta V_{\text{CC/CA}} \le 2\%$), geração mensal/anual, anexo fotográfico do padrão de entrada/disjuntor, arte da placa de advertência e assinatura RT.
- **Documentos Complementares & Biblioteca INMETRO:** Formulário de Solicitação de Acesso (com **Lista de Rateio de Créditos** para Autoconsumo Remoto validando 100%), Procuração Simples, Arte da Placa de Advertência (250 × 180 mm) e Biblioteca persistente de Datasheets/Certificados INMETRO (Portaria 140/2022) em `/backend/assets/equipamentos/`.
- **Checklist Anti-Reprovação & Empacotador:** Auditoria automática ($P_{\text{geração}} \le P_{\text{disponibilizada}}$, $V_{oc,\max}$, $\Delta V \le 2\%$, consistência entre documentos, INMETRO, rateio = 100%) e exportação em **Dossiê Completo (.ZIP com 8 arquivos padronizados)** ou **Dossiê Unificado (PDF Único com Capa e Índice Paginado)**.

### Arquitetura Multi-Tenant & Conformidade LGPD (100% Gratuita em Dev → Upgrade sem Reescrever Código)
- **Autenticação & Isolamento Multi-Tenant:** Login/Cadastro de integradores via JWT com Access + Refresh tokens em cookies `HttpOnly` (e suporte opcional a **Supabase Auth** via `SUPABASE_JWT_SECRET`). Coluna `integrador_id` indexada em todas as tabelas de negócio + dependency `get_current_integrador` bloqueando qualquer acesso cruzado com **`HTTP 403`** + migration SQL de **Row-Level Security (RLS)** para PostgreSQL em [`backend/migrations/sql/001_multi_tenant_rls_lgpd.sql`](backend/migrations/sql/001_multi_tenant_rls_lgpd.sql).
- **Criptografia LGPD em Repouso (`cryptography.fernet`):** `cpf_cnpj`, `telefone`, `email` e `endereco_completo` criptografados automaticamente antes de gravar no banco via `LGPD_ENCRYPTION_KEY`, com índice cego **`cpf_cnpj_hash` (HMAC-SHA256)** para busca sem expor texto puro.
- **Storage 100% Privado com Signed URLs (10 min):** Arquivos organizados em `tenants/{integrador_id}/projetos/{projeto_id}/{tipo_documento}/{arquivo}` servidos via `GET /api/documentos/{id}/download-url`. Funciona **100% grátis** em desenvolvimento (`STORAGE_BACKEND=local_private`) e troca por 1 variável de ambiente para **Supabase Storage (1 GB grátis)** ou **Cloudflare R2 (10 GB grátis) / AWS S3**.
- **Auditoria & Direito ao Esquecimento (Art. 18 LGPD):** Trilha `audit_logs` + rota `POST /api/clientes/{id}/anonimizar` e botão na tela do projeto que exclui permanentemente todos os arquivos do bucket e substitui os dados pessoais por `[ANONIMIZADO_LGPD]`, preservando `kWp`, concessionária e data para métricas internas.

## Como Executar Simultaneamente

```bash
chmod +x start.sh
./start.sh
```

Ou via npm na raiz:

```bash
npm run dev
```

- **Frontend:** `http://localhost:3000`
- **Backend / Swagger:** `http://localhost:8000/docs`

## Testes Automatizados & Build

```bash
# Backend (pytest)
cd backend && .venv/bin/pytest -v

# Frontend (ESLint + Next.js Build)
cd frontend && npm run lint && npm run build
```
