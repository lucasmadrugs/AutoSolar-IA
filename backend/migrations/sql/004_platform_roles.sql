-- P0.1 — Separação entre papel do tenant (role) e papel de plataforma (platform_role)
-- Migração idempotente para PostgreSQL / Supabase.

ALTER TABLE public.usuarios
    ADD COLUMN IF NOT EXISTS platform_role VARCHAR(32) DEFAULT NULL;

CREATE INDEX IF NOT EXISTS ix_usuarios_platform_role
    ON public.usuarios (platform_role);

COMMENT ON COLUMN public.usuarios.platform_role IS
    'Papel administrativo de plataforma (platform_admin, platform_editor, platform_support, platform_billing) — separado do papel interno da empresa (role).';
