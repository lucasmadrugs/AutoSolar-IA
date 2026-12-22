-- P1.1: Tabelas de registro de uso operacional (quotas sem PII) e travas de sincronização global
-- Idempotente para execução em PostgreSQL / Supabase.

CREATE TABLE IF NOT EXISTS public.tenant_usage_events (
    id VARCHAR(36) PRIMARY KEY,
    integrador_id VARCHAR(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    usuario_id VARCHAR(36) NULL REFERENCES public.usuarios(id) ON DELETE SET NULL,
    operation VARCHAR(48) NOT NULL,
    units INTEGER NOT NULL DEFAULT 1,
    bytes_processed INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(24) NOT NULL DEFAULT 'ok',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_tenant_usage_events_tenant_op_created
    ON public.tenant_usage_events (integrador_id, operation, created_at);

CREATE INDEX IF NOT EXISTS ix_tenant_usage_events_user_op_created
    ON public.tenant_usage_events (usuario_id, operation, created_at);

ALTER TABLE public.tenant_usage_events ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.operation_locks (
    lock_key VARCHAR(64) PRIMARY KEY,
    owner_id VARCHAR(64) NOT NULL DEFAULT '',
    locked_until INTEGER NOT NULL DEFAULT 0,
    last_run_at INTEGER NOT NULL DEFAULT 0,
    last_status VARCHAR(32) NOT NULL DEFAULT '',
    last_actor_id VARCHAR(36) NULL,
    last_summary JSONB NOT NULL DEFAULT '{}'::jsonb
);

ALTER TABLE public.operation_locks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.operation_locks FROM PUBLIC;
