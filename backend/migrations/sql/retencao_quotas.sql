-- Executar diariamente com papel de manutenção autorizado, após conferir backup.
-- A janela de quota é 24 h. Exclua em lotes e repita enquanto houver registros.
DELETE FROM public.tenant_usage_events WHERE id IN (
    SELECT id FROM public.tenant_usage_events
    WHERE created_at < now() - interval '30 days'
    ORDER BY created_at LIMIT 10000
);
