-- Após 012. Somente a conexão de serviço pode acessar convites e recibos de contato.
CREATE TABLE IF NOT EXISTS public.beta_invites (
    id varchar(36) PRIMARY KEY, digest varchar(64) NOT NULL UNIQUE,
    email text NOT NULL, email_hash varchar(64) NOT NULL, cnpj_hash varchar(64),
    created_by varchar(36) NOT NULL REFERENCES public.usuarios(id),
    card_id varchar(36) REFERENCES public.admin_crm_cards(id),
    created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
    revoked_at timestamptz, revoked_by varchar(36) REFERENCES public.usuarios(id),
    used_at timestamptz, company_id varchar(36) UNIQUE REFERENCES public.integradores(id)
);
CREATE TABLE IF NOT EXISTS public.beta_interest (
    email_hash varchar(64) PRIMARY KEY,
    card_id varchar(36) NOT NULL REFERENCES public.admin_crm_cards(id),
    consented_at timestamptz NOT NULL, purpose varchar(96) NOT NULL
);
DO $beta$
DECLARE tbl text; restricted_role text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['beta_invites','beta_interest'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, autosolar_tenant', tbl);
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
      EXECUTE format('REVOKE ALL ON public.%I FROM %I', tbl, restricted_role);
    END LOOP;
    EXECUTE format('DROP POLICY IF EXISTS beta_private ON public.%I', tbl);
    EXECUTE format('CREATE POLICY beta_private ON public.%I AS RESTRICTIVE TO autosolar_tenant USING (false) WITH CHECK (false)', tbl);
  END LOOP;
END
$beta$;
