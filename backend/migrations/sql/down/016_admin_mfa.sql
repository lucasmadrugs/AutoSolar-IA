-- Não desative fatores existentes em um rollback acidental.
DO $$ BEGIN
    IF EXISTS (SELECT FROM public.user_mfa WHERE secret IS NOT NULL) THEN
        RAISE EXCEPTION 'Há fatores ativos. Interrompa o rollback e preserve os fatores.';
    END IF;
END $$;
DROP POLICY IF EXISTS admin_audit_private ON public.audit_logs;
DROP TABLE public.user_mfa;
