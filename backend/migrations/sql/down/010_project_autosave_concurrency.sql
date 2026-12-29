-- Reversão manual da migration 010 após backup fresco.
-- Preserva projetos, anexos, dados criptografados e demais políticas RLS.

DROP TABLE IF EXISTS public.project_mutation_receipts;
DROP INDEX IF EXISTS public.ix_projects_updated_by;

ALTER TABLE public.projects
    DROP CONSTRAINT IF EXISTS ck_projects_versao_pos,
    DROP COLUMN IF EXISTS draft_subetapa,
    DROP COLUMN IF EXISTS draft_etapa,
    DROP COLUMN IF EXISTS last_saved_fields,
    DROP COLUMN IF EXISTS last_saved_section,
    DROP COLUMN IF EXISTS updated_by,
    DROP COLUMN IF EXISTS versao;
