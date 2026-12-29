-- Livro de concessões, foto de identidade, livro de extrações e sinais antifraude.
-- Aplicação EXCLUSIVAMENTE MANUAL após backup fresco. Nunca aplicado pelo init_db().
-- Apenas a conexão administrativa da API lê/escreve nestas tabelas. Nunca conceder acesso à role de tenant.
-- Sem ON DELETE CASCADE/SET NULL para projetos/integradores/usuarios: exclusões nunca apagam o livro.

ALTER TABLE public.integradores
  ADD COLUMN IF NOT EXISTS suspension_scope varchar(24),
  ADD COLUMN IF NOT EXISTS suspended_at timestamptz,
  ADD COLUMN IF NOT EXISTS suspension_reason_public text;

ALTER TABLE public.usuarios
  ADD COLUMN IF NOT EXISTS suspension_scope varchar(24),
  ADD COLUMN IF NOT EXISTS suspended_at timestamptz,
  ADD COLUMN IF NOT EXISTS suspension_reason_public text;

DO $susp$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'ck_integradores_suspension_scope'
      AND conrelid = 'public.integradores'::regclass
  ) THEN
    ALTER TABLE public.integradores
      ADD CONSTRAINT ck_integradores_suspension_scope
      CHECK (suspension_scope IS NULL OR suspension_scope IN ('login', 'extraction'));
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'ck_usuarios_suspension_scope'
      AND conrelid = 'public.usuarios'::regclass
  ) THEN
    ALTER TABLE public.usuarios
      ADD CONSTRAINT ck_usuarios_suspension_scope
      CHECK (suspension_scope IS NULL OR suspension_scope IN ('login', 'extraction'));
  END IF;
END
$susp$;

CREATE TABLE IF NOT EXISTS public.entitlement_ledger_events (
  id varchar(36) PRIMARY KEY,
  cnpj_hash varchar(80) NOT NULL,
  event_type varchar(48) NOT NULL CHECK (event_type IN (
    'consume_free_project',
    'designate_free_project',
    'grant_extra_free_project',
    'grant_access_window',
    'revoke_grant',
    'suspend_company',
    'reactivate_company',
    'suspend_user',
    'reactivate_user',
    'correct_company_cnpj',
    'correct_identity_snapshot',
    'correction_note',
    'grant_dxf_access',
    'paid_project_right'
  )),
  integrador_id varchar(36),
  usuario_id varchar(36),
  project_id varchar(36),
  reference_event_id varchar(36) REFERENCES public.entitlement_ledger_events(id),
  actor_usuario_id varchar(36),
  scope varchar(24) CHECK (scope IS NULL OR scope IN ('login', 'extraction')),
  expires_at timestamptz,
  reason text NOT NULL DEFAULT '',
  public_reason text,
  metadata_json json NOT NULL DEFAULT '{}'::json,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_cnpj_hash
  ON public.entitlement_ledger_events(cnpj_hash);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_cnpj_created
  ON public.entitlement_ledger_events(cnpj_hash, created_at);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_integrador_id
  ON public.entitlement_ledger_events(integrador_id);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_usuario_id
  ON public.entitlement_ledger_events(usuario_id);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_project_id
  ON public.entitlement_ledger_events(project_id);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_reference_event_id
  ON public.entitlement_ledger_events(reference_event_id);
CREATE INDEX IF NOT EXISTS ix_entitlement_ledger_event_type
  ON public.entitlement_ledger_events(event_type);

CREATE TABLE IF NOT EXISTS public.project_identity_snapshots (
  id varchar(36) PRIMARY KEY,
  project_id varchar(36) NOT NULL,
  integrador_id varchar(36) NOT NULL,
  cnpj_hash varchar(80) NOT NULL,
  uc_hash varchar(80) NOT NULL,
  holder_doc_hash varchar(80) NOT NULL,
  holder_name_hash varchar(80) NOT NULL,
  utility_company_norm varchar(80) NOT NULL DEFAULT '',
  address_hash varchar(80) NOT NULL,
  coords_hash varchar(80) NOT NULL,
  entitlement_event_id varchar(36) REFERENCES public.entitlement_ledger_events(id),
  supersedes_snapshot_id varchar(36) REFERENCES public.project_identity_snapshots(id),
  captured_by_usuario_id varchar(36),
  captured_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_project_identity_snapshots_project_id
  ON public.project_identity_snapshots(project_id);
CREATE INDEX IF NOT EXISTS ix_project_identity_snapshots_project_captured
  ON public.project_identity_snapshots(project_id, captured_at, id);
CREATE INDEX IF NOT EXISTS ix_project_identity_snapshots_integrador_id
  ON public.project_identity_snapshots(integrador_id);
CREATE INDEX IF NOT EXISTS ix_project_identity_snapshots_cnpj_hash
  ON public.project_identity_snapshots(cnpj_hash);

CREATE TABLE IF NOT EXISTS public.extraction_ledger_events (
  id varchar(36) PRIMARY KEY,
  project_id varchar(36),
  integrador_id varchar(36) NOT NULL,
  usuario_id varchar(36),
  cnpj_hash varchar(80) NOT NULL,
  extraction_type varchar(48) NOT NULL CHECK (extraction_type IN (
    'cad_pdf',
    'cad_dxf',
    'cad_svg',
    'library_dxf',
    'homologation_document',
    'dossier_zip',
    'dossier_unified_pdf',
    'module_conference_pdf'
  )),
  artifact_key varchar(120) NOT NULL DEFAULT '',
  entitlement_source varchar(32) NOT NULL CHECK (entitlement_source IN (
    'free_project',
    'extra_free_project',
    'access_window',
    'dxf_grant',
    'paid_project'
  )),
  file_sha256 varchar(64) NOT NULL,
  file_size_bytes integer NOT NULL CHECK (file_size_bytes >= 0),
  uc_hash varchar(80) NOT NULL,
  holder_doc_hash varchar(80) NOT NULL,
  holder_name_hash varchar(80) NOT NULL,
  utility_company_norm varchar(80) NOT NULL DEFAULT '',
  address_hash varchar(80) NOT NULL,
  coords_hash varchar(80) NOT NULL,
  drift_fields json NOT NULL DEFAULT '[]'::json,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_extraction_ledger_project_id
  ON public.extraction_ledger_events(project_id);
CREATE INDEX IF NOT EXISTS ix_extraction_ledger_integrador_id
  ON public.extraction_ledger_events(integrador_id);
CREATE INDEX IF NOT EXISTS ix_extraction_ledger_cnpj_hash
  ON public.extraction_ledger_events(cnpj_hash);
CREATE INDEX IF NOT EXISTS ix_extraction_ledger_created_at
  ON public.extraction_ledger_events(created_at);

CREATE TABLE IF NOT EXISTS public.entitlement_consumption_signals (
  id varchar(36) PRIMARY KEY,
  entitlement_event_id varchar(36) NOT NULL REFERENCES public.entitlement_ledger_events(id),
  cnpj_hash varchar(80) NOT NULL,
  integrador_id varchar(36) NOT NULL,
  project_id varchar(36),
  signal_type varchar(32) NOT NULL CHECK (signal_type IN (
    'rt_registration',
    'responsible_phone',
    'responsible_email'
  )),
  signal_hash varchar(80) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (entitlement_event_id, signal_type, signal_hash)
);

CREATE INDEX IF NOT EXISTS ix_entitlement_signals_type_hash
  ON public.entitlement_consumption_signals(signal_type, signal_hash);
CREATE INDEX IF NOT EXISTS ix_entitlement_signals_cnpj_hash
  ON public.entitlement_consumption_signals(cnpj_hash);
CREATE INDEX IF NOT EXISTS ix_entitlement_signals_integrador_id
  ON public.entitlement_consumption_signals(integrador_id);

CREATE OR REPLACE FUNCTION public.autosolar_deny_ledger_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $fn$
BEGIN
  RAISE EXCEPTION 'Tabela append-only: UPDATE, DELETE e TRUNCATE não são permitidos em %.', TG_TABLE_NAME
    USING ERRCODE = '55000';
END;
$fn$;

DO $ent$
DECLARE
  tbl text;
  restricted_role text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'entitlement_ledger_events',
    'project_identity_snapshots',
    'extraction_ledger_events',
    'entitlement_consumption_signals'
  ] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_append_only ON public.%I', tbl, tbl);
    EXECUTE format(
      'CREATE TRIGGER trg_%I_append_only BEFORE UPDATE OR DELETE ON public.%I '
      'FOR EACH ROW EXECUTE FUNCTION public.autosolar_deny_ledger_mutation()',
      tbl, tbl
    );
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_no_truncate ON public.%I', tbl, tbl);
    EXECUTE format(
      'CREATE TRIGGER trg_%I_no_truncate BEFORE TRUNCATE ON public.%I '
      'FOR EACH STATEMENT EXECUTE FUNCTION public.autosolar_deny_ledger_mutation()',
      tbl, tbl
    );
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, autosolar_tenant', tbl);
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') LOOP
      EXECUTE format('REVOKE ALL ON public.%I FROM %I', tbl, restricted_role);
    END LOOP;
    EXECUTE format('DROP POLICY IF EXISTS entitlement_isolation ON public.%I', tbl);
    EXECUTE format(
      'CREATE POLICY entitlement_isolation ON public.%I AS RESTRICTIVE TO autosolar_tenant '
      'USING (false) WITH CHECK (false)',
      tbl
    );
  END LOOP;
END
$ent$;

DROP POLICY IF EXISTS entitlement_audit_isolation ON public.audit_logs;
CREATE POLICY entitlement_audit_isolation ON public.audit_logs AS RESTRICTIVE TO autosolar_tenant
  USING (entidade <> 'entitlement_ledger') WITH CHECK (entidade <> 'entitlement_ledger');
