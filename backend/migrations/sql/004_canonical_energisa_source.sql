-- Tarefa 4: núcleo canônico titular/UC e snapshot versionado de engenharia em projects.
-- Colunas sensíveis (uc_number e canonical_data) são gravadas cifradas com Fernet pelo backend.
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS uc_number TEXT NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS consumer_class VARCHAR(80) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS subgroup VARCHAR(60) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS grid_voltage VARCHAR(30) NOT NULL DEFAULT '';
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS canonical_data JSON NOT NULL DEFAULT '{}'::json;
ALTER TABLE public.projects ADD COLUMN IF NOT EXISTS engineering_result JSON NOT NULL DEFAULT '{}'::json;
