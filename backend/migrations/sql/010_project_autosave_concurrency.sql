-- Migration 010: Autosave, recuperação de rascunho e concorrência otimista em projetos.
-- Janela única após backup manual fresco e após 009_catalogo_empresa.sql.
-- Nenhum dado pessoal do cliente em texto puro é armazenado em project_mutation_receipts.

ALTER TABLE public.projects
    ADD COLUMN IF NOT EXISTS versao integer NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS updated_by varchar(36) REFERENCES public.usuarios(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS last_saved_section varchar(48),
    ADD COLUMN IF NOT EXISTS last_saved_fields jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS draft_etapa varchar(48),
    ADD COLUMN IF NOT EXISTS draft_subetapa varchar(80);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_projects_versao_pos'
          AND conrelid = 'public.projects'::regclass
    ) THEN
        ALTER TABLE public.projects
            ADD CONSTRAINT ck_projects_versao_pos CHECK (versao >= 1);
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS ix_projects_updated_by
    ON public.projects (updated_by);

CREATE TABLE IF NOT EXISTS public.project_mutation_receipts (
    id varchar(36) PRIMARY KEY,
    integrador_id varchar(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    project_id varchar(36) NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    usuario_id varchar(36) REFERENCES public.usuarios(id) ON DELETE SET NULL,
    mutation_id varchar(128) NOT NULL,
    section varchar(48) NOT NULL,
    base_version integer NOT NULL CHECK (base_version >= 1),
    resulting_version integer NOT NULL CHECK (resulting_version >= 1),
    payload_sha256 varchar(64) NOT NULL,
    changed_fields jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_project_mutation_receipt UNIQUE (integrador_id, project_id, mutation_id)
);

CREATE INDEX IF NOT EXISTS ix_project_mutation_receipts_project_ver
    ON public.project_mutation_receipts (integrador_id, project_id, resulting_version);
CREATE INDEX IF NOT EXISTS ix_project_mutation_receipts_created_at
    ON public.project_mutation_receipts (created_at);
CREATE INDEX IF NOT EXISTS ix_project_mutation_receipts_usuario_id
    ON public.project_mutation_receipts (usuario_id);

ALTER TABLE public.project_mutation_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.project_mutation_receipts FORCE ROW LEVEL SECURITY;

DO $rls010$
DECLARE
    api_role text;
    expr text := '(integrador_id = NULLIF(current_setting(''app.current_integrador_id'', true), '''') AND EXISTS (SELECT FROM public.projects p WHERE p.id = project_mutation_receipts.project_id AND p.integrador_id = project_mutation_receipts.integrador_id))';
BEGIN
    REVOKE ALL ON public.project_mutation_receipts FROM PUBLIC;
    FOR api_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.project_mutation_receipts FROM %I', api_role);
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autosolar_tenant') THEN
        REVOKE ALL ON public.project_mutation_receipts FROM autosolar_tenant;
        GRANT SELECT, INSERT, DELETE ON public.project_mutation_receipts TO autosolar_tenant;

        DROP POLICY IF EXISTS autosolar_access ON public.project_mutation_receipts;
        EXECUTE format('CREATE POLICY autosolar_access ON public.project_mutation_receipts TO autosolar_tenant USING (%s) WITH CHECK (%s)', expr, expr);
        DROP POLICY IF EXISTS autosolar_scope ON public.project_mutation_receipts;
        EXECUTE format('CREATE POLICY autosolar_scope ON public.project_mutation_receipts AS RESTRICTIVE TO autosolar_tenant USING (%s) WITH CHECK (%s)', expr, expr);
        DROP POLICY IF EXISTS autosolar_update ON public.project_mutation_receipts;
        EXECUTE format('CREATE POLICY autosolar_update ON public.project_mutation_receipts AS RESTRICTIVE FOR UPDATE TO autosolar_tenant USING (%s)', expr);
        DROP POLICY IF EXISTS autosolar_delete ON public.project_mutation_receipts;
        EXECUTE format('CREATE POLICY autosolar_delete ON public.project_mutation_receipts AS RESTRICTIVE FOR DELETE TO autosolar_tenant USING (%s)', expr);
    END IF;
END
$rls010$;
