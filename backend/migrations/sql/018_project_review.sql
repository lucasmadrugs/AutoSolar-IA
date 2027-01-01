-- Aplicação manual após backup e criação da role autosolar_tenant.
CREATE TABLE IF NOT EXISTS public.project_review_events (
    id varchar(36) PRIMARY KEY,
    integrador_id varchar(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    project_id varchar(36) NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    usuario_id varchar(36) NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    kind varchar(12) NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    body text,
    created_at timestamptz NOT NULL,
    CHECK ((kind = 'comment' AND body IS NOT NULL) OR (kind = 'approval' AND body IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_review_timeline ON public.project_review_events (integrador_id, project_id, created_at, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_review_approval ON public.project_review_events (project_id, version)
    WHERE kind = 'approval';

ALTER TABLE public.project_review_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.project_review_events FROM PUBLIC, autosolar_tenant;
DO $review$
DECLARE restricted_role text;
BEGIN
    FOR restricted_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.project_review_events FROM %I', restricted_role);
    END LOOP;
END
$review$;
-- DELETE necessário para anonimização LGPD. A API de revisão não oferece edição nem exclusão.
GRANT SELECT, INSERT, DELETE ON public.project_review_events TO autosolar_tenant;
DROP POLICY IF EXISTS review_scope ON public.project_review_events;
CREATE POLICY review_scope ON public.project_review_events FOR ALL TO autosolar_tenant
USING (integrador_id = NULLIF(current_setting('app.current_integrador_id', true), ''))
WITH CHECK (
    integrador_id = NULLIF(current_setting('app.current_integrador_id', true), '')
    AND usuario_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_review_events.project_id
                AND p.integrador_id = project_review_events.integrador_id AND NOT p.anonimizado_lgpd)
    AND EXISTS (SELECT 1 FROM public.usuarios u WHERE u.id = project_review_events.usuario_id
                AND u.integrador_id = project_review_events.integrador_id)
);
