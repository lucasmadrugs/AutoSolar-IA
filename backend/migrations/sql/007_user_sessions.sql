-- P1.2: Sessões persistidas com família de refresh token e detecção de reuso
-- Idempotente para execução em PostgreSQL / Supabase.

CREATE TABLE IF NOT EXISTS public.user_sessions (
    id VARCHAR(36) PRIMARY KEY,
    family_id VARCHAR(36) NOT NULL,
    usuario_id VARCHAR(36) NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    integrador_id VARCHAR(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    current_refresh_jti_hash VARCHAR(64) NOT NULL,
    ip_hash VARCHAR(64) NOT NULL DEFAULT '',
    user_agent_summary VARCHAR(160) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ NULL,
    revoked_reason VARCHAR(64) NULL
);

CREATE INDEX IF NOT EXISTS ix_user_sessions_family_id ON public.user_sessions (family_id);
CREATE INDEX IF NOT EXISTS ix_user_sessions_usuario_id ON public.user_sessions (usuario_id);
CREATE INDEX IF NOT EXISTS ix_user_sessions_integrador_id ON public.user_sessions (integrador_id);
CREATE INDEX IF NOT EXISTS ix_user_sessions_jti_hash ON public.user_sessions (current_refresh_jti_hash);
CREATE INDEX IF NOT EXISTS ix_user_sessions_expires_at ON public.user_sessions (expires_at);

ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.used_refresh_tokens (
    jti_hash VARCHAR(64) PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL,
    family_id VARCHAR(36) NOT NULL,
    used_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_used_refresh_tokens_family_id ON public.used_refresh_tokens (family_id);
CREATE INDEX IF NOT EXISTS ix_used_refresh_tokens_expires_at ON public.used_refresh_tokens (expires_at);

ALTER TABLE public.used_refresh_tokens ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.used_refresh_tokens FROM PUBLIC;
