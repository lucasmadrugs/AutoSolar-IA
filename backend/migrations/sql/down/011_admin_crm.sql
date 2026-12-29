-- Reversão manual após backup e retirada da versão que grava no CRM.
-- Não apaga fichas, histórico ou auditoria existentes. Se já houve uso,
-- reverta apenas a aplicação e preserve as tabelas protegidas.
DO $rollback_crm$
BEGIN
    IF to_regclass('public.admin_crm_cards') IS NOT NULL THEN
        LOCK TABLE public.admin_crm_cards IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT FROM public.admin_crm_cards) THEN
            RAISE EXCEPTION 'CRM com fichas. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    IF to_regclass('public.admin_crm_events') IS NOT NULL THEN
        LOCK TABLE public.admin_crm_events IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT FROM public.admin_crm_events) THEN
            RAISE EXCEPTION 'CRM com histórico. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    DROP TABLE IF EXISTS public.admin_crm_events;
    DROP TABLE IF EXISTS public.admin_crm_cards;
    IF NOT EXISTS (SELECT FROM public.audit_logs WHERE entidade = 'crm_card') THEN
        DROP POLICY IF EXISTS crm_audit_isolation ON public.audit_logs;
    END IF;
END
$rollback_crm$;
