-- Executar diariamente com papel de manutenção autorizado, após conferir backup.
-- Preserve o mês UTC corrente para os limites de IA. Exclua em lotes.
DELETE FROM public.tenant_usage_events WHERE id IN (
    SELECT id FROM public.tenant_usage_events
    WHERE created_at < now() - interval '30 days'
      AND (operation NOT IN ('ocr', 'ai_api')
           OR created_at < (date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'))
    ORDER BY created_at LIMIT 10000
);
