-- Após backup e criação de autosolar_tenant. Sem linhas iniciais ou dados de clientes.
CREATE TABLE IF NOT EXISTS public.utility_pauses (utility_key varchar(80) PRIMARY KEY);
ALTER TABLE public.utility_pauses ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.utility_pauses FROM PUBLIC, autosolar_tenant;
DO $pause$
DECLARE restricted_role text;
BEGIN
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.utility_pauses FROM %I', restricted_role);
    END LOOP;
END
$pause$;
GRANT SELECT ON public.utility_pauses TO autosolar_tenant;
DROP POLICY IF EXISTS utility_pause_read ON public.utility_pauses;
CREATE POLICY utility_pause_read ON public.utility_pauses FOR SELECT TO autosolar_tenant USING (true);
