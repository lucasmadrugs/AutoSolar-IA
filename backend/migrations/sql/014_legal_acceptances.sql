-- Expansão manual após 013, em transação. Não converter registros históricos de ciência.
CREATE TABLE IF NOT EXISTS public.legal_acceptances (
    usuario_id varchar(36) NOT NULL REFERENCES public.usuarios(id),
    integrador_id varchar(36) NOT NULL REFERENCES public.integradores(id),
    document varchar(16) NOT NULL CHECK (document IN ('terms','privacy','beta')),
    version varchar(32) NOT NULL,
    sha256 varchar(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    accepted_at timestamptz NOT NULL,
    ip_hash varchar(64) NOT NULL,
    user_agent_summary varchar(160) NOT NULL,
    PRIMARY KEY (usuario_id, document, version)
);

ALTER TABLE public.legal_acceptances ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.legal_acceptances FROM PUBLIC, autosolar_tenant;
DO $roles$
DECLARE restricted_role text;
BEGIN
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.legal_acceptances FROM %I', restricted_role);
    END LOOP;
END
$roles$;
GRANT SELECT, INSERT ON public.legal_acceptances TO autosolar_tenant;
DROP POLICY IF EXISTS legal_scope ON public.legal_acceptances;
CREATE POLICY legal_scope ON public.legal_acceptances TO autosolar_tenant
    USING (integrador_id = current_setting('app.current_integrador_id', true)
       AND usuario_id = current_setting('app.current_user_id', true));

CREATE OR REPLACE FUNCTION public.legal_receipt_immutable() RETURNS trigger
LANGUAGE plpgsql AS $immutable$
BEGIN
    RAISE EXCEPTION 'Recibos de aceite são imutáveis';
END
$immutable$;
DROP TRIGGER IF EXISTS legal_immutable ON public.legal_acceptances;
CREATE TRIGGER legal_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON public.legal_acceptances
    FOR EACH STATEMENT EXECUTE FUNCTION public.legal_receipt_immutable();
