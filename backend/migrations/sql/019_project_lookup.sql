-- Manual após backup, em janela de manutenção. Executar em uma transação.
CREATE INDEX IF NOT EXISTS ix_projects_integrador_utility
    ON public.projects (integrador_id, utility_company);
