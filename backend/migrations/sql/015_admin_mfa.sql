-- Manual, após backup. Somente o serviço de autenticação acessa o fator.
CREATE TABLE IF NOT EXISTS public.user_mfa (
    usuario_id varchar(36) PRIMARY KEY REFERENCES public.usuarios(id) ON DELETE CASCADE,
    secret text,
    last_step integer,
    recovery json NOT NULL DEFAULT '[]'::json,
    recovery_session varchar(36),
    pending text,
    pending_until bigint,
    pending_session varchar(36)
);
ALTER TABLE public.user_mfa ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.user_mfa FROM PUBLIC, autosolar_tenant;
DO $mfa$
DECLARE restricted_role text;
BEGIN
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.user_mfa FROM %I', restricted_role);
    END LOOP;
END
$mfa$;
DROP POLICY IF EXISTS mfa_private ON public.user_mfa;
CREATE POLICY mfa_private ON public.user_mfa AS RESTRICTIVE TO autosolar_tenant USING (false) WITH CHECK (false);

-- A trilha administrativa só é lida pela sessão de serviço do painel.
DROP POLICY IF EXISTS admin_audit_private ON public.audit_logs;
CREATE POLICY admin_audit_private ON public.audit_logs AS RESTRICTIVE FOR SELECT TO autosolar_tenant
USING (acao !~ '^(ADMIN_|PLATFORM_ROLE_|GLOBAL_|CRM_|ENTITLEMENT_)');
