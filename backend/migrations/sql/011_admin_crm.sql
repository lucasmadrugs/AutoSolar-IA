-- Apenas a conexão administrativa da API. Nunca conceder acesso à role de tenant.
CREATE TABLE IF NOT EXISTS public.admin_crm_cards (
  id varchar(36) PRIMARY KEY,
  version integer NOT NULL CHECK (version > 0),
  name text NOT NULL,
  city text NOT NULL,
  data json NOT NULL,
  stage varchar(32) NOT NULL CHECK (stage IN ('prospectada','reuniao_agendada','apresentacao_feita',
      'beta_convidado','ativou','primeiro_projeto_gratis','pagante','perdida')),
  reason varchar(32) CHECK (reason IN ('sem_interesse','preco','concorrente','sem_retorno','fora_escopo','outro')),
  owner_id varchar(36) NOT NULL REFERENCES public.usuarios(id),
  company_id varchar(36) REFERENCES public.integradores(id),
  due_on date,
  archived boolean NOT NULL,
  updated_at timestamptz NOT NULL,
  CHECK ((stage = 'perdida') = (reason IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS public.admin_crm_events (
  id varchar(36) PRIMARY KEY,
  card_id varchar(36) NOT NULL REFERENCES public.admin_crm_cards(id),
  version integer NOT NULL,
  author_id varchar(36) NOT NULL REFERENCES public.usuarios(id),
  occurred_at timestamptz NOT NULL,
  action varchar(24) NOT NULL CHECK (action IN ('create','edit','move','note','link','grant','exception','archive')),
  data json NOT NULL,
  grant_cnpj varchar(64),
  UNIQUE (card_id, version)
);
CREATE INDEX IF NOT EXISTS ix_admin_crm_events_grant_cnpj ON public.admin_crm_events(grant_cnpj);
CREATE INDEX IF NOT EXISTS ix_admin_crm_due ON public.admin_crm_cards(archived, due_on, id);
DO $crm$
DECLARE tbl text; restricted_role text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['admin_crm_cards', 'admin_crm_events'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, autosolar_tenant', tbl);
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
      EXECUTE format('REVOKE ALL ON public.%I FROM %I', tbl, restricted_role);
    END LOOP;
    EXECUTE format('DROP POLICY IF EXISTS crm_isolation ON public.%I', tbl);
    EXECUTE format('CREATE POLICY crm_isolation ON public.%I AS RESTRICTIVE TO autosolar_tenant USING (false) WITH CHECK (false)', tbl);
  END LOOP;
END
$crm$;
-- Nem mesmo os colegas da empresa do sócio devem enxergar eventos internos.
DROP POLICY IF EXISTS crm_audit_isolation ON public.audit_logs;
CREATE POLICY crm_audit_isolation ON public.audit_logs AS RESTRICTIVE TO autosolar_tenant
  USING (entidade <> 'crm_card') WITH CHECK (entidade <> 'crm_card');
