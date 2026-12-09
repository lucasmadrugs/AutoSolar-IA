-- =============================================================================
-- AutoSolar IA — Migration SQL PostgreSQL: Multi-Tenant + LGPD + RLS
-- Compatível com Supabase Free/Pro, Neon Free e AWS RDS PostgreSQL 15+
-- =============================================================================
-- Como aplicar no Supabase (SQL Editor) ou psql:
--   psql "$DATABASE_URL" -f backend/migrations/sql/001_multi_tenant_rls_lgpd.sql
-- =============================================================================

BEGIN;

-- 1. Tabelas raiz de organizações (integradores) e usuários
CREATE TABLE IF NOT EXISTS integradores (
    id VARCHAR(36) PRIMARY KEY,
    nome_empresa VARCHAR(200) NOT NULL,
    cnpj VARCHAR(24) NOT NULL DEFAULT '',
    plano VARCHAR(32) NOT NULL DEFAULT 'free_dev',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS usuarios (
    id VARCHAR(36) PRIMARY KEY,
    integrador_id VARCHAR(36) NOT NULL REFERENCES integradores(id) ON DELETE CASCADE,
    nome VARCHAR(200) NOT NULL,
    email VARCHAR(200) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'admin',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    supabase_user_id VARCHAR(64) UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_usuarios_integrador_id ON usuarios(integrador_id);

-- 2. Clientes com criptografia Fernet e índice cego HMAC-SHA256 (LGPD)
CREATE TABLE IF NOT EXISTS clientes (
    id VARCHAR(36) PRIMARY KEY,
    integrador_id VARCHAR(36) NOT NULL REFERENCES integradores(id) ON DELETE CASCADE,
    nome VARCHAR(200) NOT NULL,
    cpf_cnpj TEXT NOT NULL DEFAULT '',
    cpf_cnpj_hash VARCHAR(64) NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    endereco_completo TEXT NOT NULL DEFAULT '',
    anonimizado_lgpd BOOLEAN NOT NULL DEFAULT FALSE,
    anonimizado_em TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_clientes_integrador_id ON clientes(integrador_id);
CREATE INDEX IF NOT EXISTS ix_clientes_cpf_cnpj_hash ON clientes(integrador_id, cpf_cnpj_hash);

-- 3. Propostas comerciais isoladas por integrador_id
CREATE TABLE IF NOT EXISTS propostas (
    id VARCHAR(36) PRIMARY KEY,
    integrador_id VARCHAR(36) NOT NULL REFERENCES integradores(id) ON DELETE CASCADE,
    project_id VARCHAR(36) NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
    titulo VARCHAR(240) NOT NULL DEFAULT '',
    valor_final_brl DOUBLE PRECISION NOT NULL DEFAULT 0,
    margem_percent DOUBLE PRECISION NOT NULL DEFAULT 0,
    payback_simples_anos DOUBLE PRECISION NOT NULL DEFAULT 0,
    config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_propostas_integrador_id ON propostas(integrador_id);

-- 4. Trilha de auditoria LGPD (audit_logs)
CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    integrador_id VARCHAR(36) NOT NULL REFERENCES integradores(id) ON DELETE CASCADE,
    usuario_id VARCHAR(36) REFERENCES usuarios(id) ON DELETE SET NULL,
    acao VARCHAR(64) NOT NULL,
    entidade VARCHAR(64) NOT NULL,
    entidade_id VARCHAR(64),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ip VARCHAR(64) NOT NULL DEFAULT '',
    detalhes JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_integrador_ts ON audit_logs(integrador_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS ix_audit_logs_entidade ON audit_logs(entidade, entidade_id);

-- 5. Garantir colunas integrador_id e índices nas tabelas de negócio existentes
ALTER TABLE IF EXISTS technical_profiles ADD COLUMN IF NOT EXISTS integrador_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE;
ALTER TABLE IF EXISTS technical_profiles ADD COLUMN IF NOT EXISTS proposal_branding JSONB NOT NULL DEFAULT '{}'::jsonb;
CREATE UNIQUE INDEX IF NOT EXISTS uq_technical_profiles_integrador_id ON technical_profiles(integrador_id);

ALTER TABLE IF EXISTS projects ADD COLUMN IF NOT EXISTS integrador_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE;
ALTER TABLE IF EXISTS projects ADD COLUMN IF NOT EXISTS cliente_id VARCHAR(36) REFERENCES clientes(id) ON DELETE SET NULL;
ALTER TABLE IF EXISTS projects ADD COLUMN IF NOT EXISTS anonimizado_lgpd BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX IF NOT EXISTS ix_projects_integrador_id ON projects(integrador_id);
CREATE INDEX IF NOT EXISTS ix_projects_cliente_id ON projects(cliente_id);

ALTER TABLE IF EXISTS project_attachments ADD COLUMN IF NOT EXISTS integrador_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE;
ALTER TABLE IF EXISTS project_attachments ADD COLUMN IF NOT EXISTS storage_provider VARCHAR(32) NOT NULL DEFAULT 'local_private';
ALTER TABLE IF EXISTS project_attachments ADD COLUMN IF NOT EXISTS storage_key VARCHAR(500) NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS ix_project_attachments_integrador_id ON project_attachments(integrador_id);

ALTER TABLE IF EXISTS equipment_documents ADD COLUMN IF NOT EXISTS integrador_id VARCHAR(36) REFERENCES integradores(id) ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS ix_equipment_documents_integrador_id ON equipment_documents(integrador_id);

-- =============================================================================
-- 6. POLÍTICAS DE ROW-LEVEL SECURITY (RLS) NO POSTGRESQL
-- A aplicação define `SET LOCAL app.current_integrador_id = '<uuid>'` em cada
-- transação autenticada (em Supabase Auth também é possível usar auth.jwt()).
-- =============================================================================

-- Função auxiliar para resolver o tenant ativo na sessão PostgreSQL
CREATE OR REPLACE FUNCTION current_integrador_id() RETURNS VARCHAR(36) AS $$
    SELECT NULLIF(current_setting('app.current_integrador_id', true), '')::VARCHAR(36);
$$ LANGUAGE SQL STABLE;

-- 6.1 technical_profiles
ALTER TABLE technical_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE technical_profiles FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_technical_profiles ON technical_profiles;
CREATE POLICY tenant_isolation_technical_profiles ON technical_profiles
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.2 clientes
ALTER TABLE clientes ENABLE ROW LEVEL SECURITY;
ALTER TABLE clientes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_clientes ON clientes;
CREATE POLICY tenant_isolation_clientes ON clientes
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.3 projects
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_projects ON projects;
CREATE POLICY tenant_isolation_projects ON projects
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.4 propostas
ALTER TABLE propostas ENABLE ROW LEVEL SECURITY;
ALTER TABLE propostas FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_propostas ON propostas;
CREATE POLICY tenant_isolation_propostas ON propostas
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.5 project_attachments (documentos)
ALTER TABLE project_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE project_attachments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_project_attachments ON project_attachments;
CREATE POLICY tenant_isolation_project_attachments ON project_attachments
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.6 equipment_documents (catálogo global integrador_id IS NULL visível para leitura + customizados isolados)
ALTER TABLE equipment_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_documents FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_equipment_select ON equipment_documents;
CREATE POLICY tenant_isolation_equipment_select ON equipment_documents
    FOR SELECT
    USING (integrador_id IS NULL OR integrador_id = current_integrador_id());
DROP POLICY IF EXISTS tenant_isolation_equipment_write ON equipment_documents;
CREATE POLICY tenant_isolation_equipment_write ON equipment_documents
    FOR ALL
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

-- 6.7 audit_logs (cada integrador enxerga e grava apenas seus próprios logs)
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_audit_logs ON audit_logs;
CREATE POLICY tenant_isolation_audit_logs ON audit_logs
    USING (integrador_id = current_integrador_id())
    WITH CHECK (integrador_id = current_integrador_id());

COMMIT;
