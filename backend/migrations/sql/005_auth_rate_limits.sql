-- P0.2: Tabelas de rate limit persistente e eventos de abuso de autenticação (sem PII em claro)
-- Idempotente para execução em PostgreSQL / Supabase.

CREATE TABLE IF NOT EXISTS public.auth_rate_limits (
    bucket VARCHAR(64) PRIMARY KEY,
    hits INTEGER NOT NULL DEFAULT 0,
    window_expires INTEGER NOT NULL,
    locked_until INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_auth_rate_limits_window_expires
    ON public.auth_rate_limits (window_expires);

CREATE INDEX IF NOT EXISTS ix_auth_rate_limits_locked_until
    ON public.auth_rate_limits (locked_until);

ALTER TABLE public.auth_rate_limits ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.auth_rate_limits FROM PUBLIC;

CREATE TABLE IF NOT EXISTS public.auth_security_events (
    id VARCHAR(36) PRIMARY KEY,
    event_type VARCHAR(64) NOT NULL,
    ip_hash VARCHAR(64) NOT NULL,
    subject_hash VARCHAR(64) NOT NULL DEFAULT '',
    integrador_id VARCHAR(36) NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_auth_security_events_event_type
    ON public.auth_security_events (event_type);

CREATE INDEX IF NOT EXISTS ix_auth_security_events_ip_hash
    ON public.auth_security_events (ip_hash);

CREATE INDEX IF NOT EXISTS ix_auth_security_events_subject_hash
    ON public.auth_security_events (subject_hash);

CREATE INDEX IF NOT EXISTS ix_auth_security_events_created_at
    ON public.auth_security_events (created_at);

ALTER TABLE public.auth_security_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.auth_security_events FROM PUBLIC;
