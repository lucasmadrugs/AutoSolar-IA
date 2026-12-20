-- Aplicar após rls_autosolar.sql. O backend grava o JSON cifrado com EncryptedJSON.
CREATE TABLE IF NOT EXISTS public.projeto_diagrama_overrides (
    id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    tenant_id varchar(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    projeto_id varchar(36) NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    variante varchar(360) NOT NULL,
    revisao integer NOT NULL CHECK (revisao > 0),
    schema_version integer NOT NULL DEFAULT 1,
    overrides json NOT NULL,
    criado_em timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_diagrama_revisao UNIQUE (tenant_id, projeto_id, variante, revisao)
);
ALTER TABLE public.projeto_diagrama_overrides ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.projeto_diagrama_overrides FORCE ROW LEVEL SECURITY;
REVOKE ALL ON public.projeto_diagrama_overrides FROM PUBLIC, autosolar_tenant;
DO $cad$
DECLARE api_role text;
BEGIN
    FOR api_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.projeto_diagrama_overrides FROM %I', api_role);
    END LOOP;
END
$cad$;
-- DELETE permite a anonimização LGPD. Edições sempre criam outra revisão.
GRANT SELECT, INSERT, DELETE ON public.projeto_diagrama_overrides TO autosolar_tenant;
DROP POLICY IF EXISTS diagrama_tenant ON public.projeto_diagrama_overrides;
CREATE POLICY diagrama_tenant ON public.projeto_diagrama_overrides FOR ALL TO autosolar_tenant
    USING (
        tenant_id = NULLIF(current_setting('app.current_integrador_id', true), '')
        AND EXISTS (SELECT 1 FROM public.projects p
                    WHERE p.id = projeto_diagrama_overrides.projeto_id
                      AND p.integrador_id = projeto_diagrama_overrides.tenant_id)
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_integrador_id', true), '')
        AND EXISTS (SELECT 1 FROM public.projects p
                    WHERE p.id = projeto_diagrama_overrides.projeto_id
                      AND p.integrador_id = projeto_diagrama_overrides.tenant_id
                      AND NOT p.anonimizado_lgpd)
    );
