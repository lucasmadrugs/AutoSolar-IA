-- =============================================================================
-- AutoSolar IA — Migration SQL PostgreSQL: Normas & Concessionárias + RLS
-- Compatível com Supabase Free/Pro, Neon Free e AWS RDS PostgreSQL 15+
-- =============================================================================
-- Como aplicar no Supabase (SQL Editor) ou psql:
--   psql "$DATABASE_URL" -f backend/migrations/sql/002_normas_concessionarias_rls.sql
-- =============================================================================

BEGIN;

-- 1. Cadastro persistente das 66 concessionárias/permissionárias brasileiras
CREATE TABLE IF NOT EXISTS concessionarias (
    id VARCHAR(64) PRIMARY KEY,
    utility_key VARCHAR(80) NOT NULL UNIQUE,
    sigla VARCHAR(80) NOT NULL,
    nome_oficial VARCHAR(240) NOT NULL,
    grupo_economico VARCHAR(120) NOT NULL,
    ufs JSONB NOT NULL DEFAULT '[]'::jsonb,
    regiao VARCHAR(16) NOT NULL DEFAULT 'SE',
    tipo_agente VARCHAR(32) NOT NULL DEFAULT 'Concessionária',
    url_portal_gd VARCHAR(500) NOT NULL DEFAULT '',
    url_pagina_normas VARCHAR(500) NOT NULL DEFAULT '',
    canal_tecnico VARCHAR(300) NOT NULL DEFAULT '',
    ultima_verificacao_em TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_concessionarias_grupo ON concessionarias(grupo_economico);
CREATE INDEX IF NOT EXISTS ix_concessionarias_utility_key ON concessionarias(utility_key);

-- 2. Documentos normativos e modelos editáveis (global tenant_id IS NULL ou privado por tenant_id)
CREATE TABLE IF NOT EXISTS normas_concessionaria_documentos (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE,
    concessionaria_id VARCHAR(64) REFERENCES concessionarias(id) ON DELETE CASCADE,
    categoria VARCHAR(40) NOT NULL,
    titulo VARCHAR(240) NOT NULL,
    codigo_norma VARCHAR(120) NOT NULL DEFAULT '',
    revisao VARCHAR(80) NOT NULL DEFAULT '',
    data_publicacao VARCHAR(40) NOT NULL DEFAULT '',
    formato VARCHAR(24) NOT NULL DEFAULT 'PDF',
    url_oficial VARCHAR(700),
    storage_key VARCHAR(500),
    original_filename VARCHAR(260),
    content_type VARCHAR(120),
    file_size INTEGER NOT NULL DEFAULT 0,
    resumo_exigencias TEXT NOT NULL DEFAULT '',
    notas_praticas TEXT NOT NULL DEFAULT '',
    status_verificacao VARCHAR(32) NOT NULL DEFAULT 'pendente_upload_manual',
    ultima_verificacao_em TIMESTAMPTZ,
    observacao_verificacao TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_normas_docs_tenant ON normas_concessionaria_documentos(tenant_id);
CREATE INDEX IF NOT EXISTS ix_normas_docs_conc ON normas_concessionaria_documentos(concessionaria_id);
CREATE INDEX IF NOT EXISTS ix_normas_docs_categoria ON normas_concessionaria_documentos(categoria);
CREATE INDEX IF NOT EXISTS ix_normas_docs_status ON normas_concessionaria_documentos(status_verificacao);

-- 3. Regras e checklist estruturado de projeto por concessionária
CREATE TABLE IF NOT EXISTS normas_concessionaria_regras (
    id VARCHAR(36) PRIMARY KEY,
    concessionaria_id VARCHAR(64) NOT NULL REFERENCES concessionarias(id) ON DELETE CASCADE,
    tenant_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE,
    regras_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    ultima_verificacao_em TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_normas_regras_conc_tenant UNIQUE (concessionaria_id, tenant_id)
);
CREATE INDEX IF NOT EXISTS ix_normas_regras_conc ON normas_concessionaria_regras(concessionaria_id);
CREATE INDEX IF NOT EXISTS ix_normas_regras_tenant ON normas_concessionaria_regras(tenant_id);

-- 4. Row-Level Security (RLS) Multi-Tenant no PostgreSQL
-- Garante que documentos/regras globais (tenant_id IS NULL) sejam legíveis por todos
-- e documentos/regras privados sejam estritamente isolados por current_integrador_id().

ALTER TABLE normas_concessionaria_documentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE normas_concessionaria_documentos FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_select_normas_documentos ON normas_concessionaria_documentos;
CREATE POLICY tenant_select_normas_documentos ON normas_concessionaria_documentos
    FOR SELECT
    USING (tenant_id IS NULL OR tenant_id = current_integrador_id());

DROP POLICY IF EXISTS tenant_write_normas_documentos ON normas_concessionaria_documentos;
CREATE POLICY tenant_write_normas_documentos ON normas_concessionaria_documentos
    FOR ALL
    USING (
        tenant_id = current_integrador_id()
        OR (tenant_id IS NULL AND COALESCE(current_setting('app.current_user_role', true), '') = 'admin')
    )
    WITH CHECK (
        tenant_id = current_integrador_id()
        OR (tenant_id IS NULL AND COALESCE(current_setting('app.current_user_role', true), '') = 'admin')
    );

ALTER TABLE normas_concessionaria_regras ENABLE ROW LEVEL SECURITY;
ALTER TABLE normas_concessionaria_regras FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_select_normas_regras ON normas_concessionaria_regras;
CREATE POLICY tenant_select_normas_regras ON normas_concessionaria_regras
    FOR SELECT
    USING (tenant_id IS NULL OR tenant_id = current_integrador_id());

DROP POLICY IF EXISTS tenant_write_normas_regras ON normas_concessionaria_regras;
CREATE POLICY tenant_write_normas_regras ON normas_concessionaria_regras
    FOR ALL
    USING (
        tenant_id = current_integrador_id()
        OR (tenant_id IS NULL AND COALESCE(current_setting('app.current_user_role', true), '') = 'admin')
    )
    WITH CHECK (
        tenant_id = current_integrador_id()
        OR (tenant_id IS NULL AND COALESCE(current_setting('app.current_user_role', true), '') = 'admin')
    );

COMMIT;
