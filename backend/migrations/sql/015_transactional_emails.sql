-- Expansão manual. Nenhum corpo, link ou e-mail em claro.
CREATE TABLE IF NOT EXISTS public.transactional_emails (
    id varchar(36) PRIMARY KEY,
    kind varchar(16) NOT NULL CHECK (kind IN ('invite','recovery','created','deleted')),
    subject_id varchar(36) NOT NULL,
    event_key varchar(100) NOT NULL UNIQUE,
    state varchar(16) NOT NULL CHECK (state IN ('pending','sent','failed','disabled')),
    reason varchar(40),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    created_at bigint NOT NULL,
    available_at bigint NOT NULL,
    expires_at bigint NOT NULL,
    finished_at bigint,
    sealed text,
    CHECK ((state = 'pending' AND sealed IS NOT NULL AND finished_at IS NULL)
        OR (state <> 'pending' AND sealed IS NULL AND finished_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_email_due ON public.transactional_emails(available_at) WHERE state = 'pending';
CREATE INDEX IF NOT EXISTS ix_email_subject ON public.transactional_emails(kind, subject_id, created_at);

-- Apenas a conexão de serviço, antes da troca para a role da integradora.
ALTER TABLE public.transactional_emails ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.transactional_emails FROM PUBLIC, autosolar_tenant;
DO $mail$
DECLARE restricted_role text;
BEGIN
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.transactional_emails FROM %I', restricted_role);
    END LOOP;
END
$mail$;
DROP POLICY IF EXISTS email_private ON public.transactional_emails;
CREATE POLICY email_private ON public.transactional_emails AS RESTRICTIVE TO autosolar_tenant
    USING (false) WITH CHECK (false);
