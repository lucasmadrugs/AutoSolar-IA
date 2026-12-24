-- Tarefa 4 (renumerada para 008 após PR #30 / migrations 004–007): núcleo canônico titular/UC e snapshot versionado de engenharia em projects.
-- Depende de 004–007 e rls_autosolar.sql (sem impacto nas políticas RLS, pois projects já aplica RLS por integrador_id).
-- Colunas sensíveis (uc_number e canonical_data) são gravadas cifradas com Fernet pelo backend.
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS uc_number TEXT NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS consumer_class VARCHAR(80) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS subgroup VARCHAR(60) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS grid_voltage VARCHAR(30) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS canonical_data JSON NOT NULL DEFAULT '{}'::json;
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS engineering_result JSON NOT NULL DEFAULT '{}'::json;
