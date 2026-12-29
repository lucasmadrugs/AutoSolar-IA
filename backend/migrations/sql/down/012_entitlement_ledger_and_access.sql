-- Reversão manual e idempotente após backup fresco e retirada da versão que grava no livro.
-- Nunca apaga histórico existente. Se já houve uso ou suspensão registrada,
-- reverta apenas a aplicação e preserve as tabelas e colunas protegidas.
DO $rollback_entitlement$
BEGIN
    IF to_regclass('public.entitlement_ledger_events') IS NOT NULL THEN
        LOCK TABLE public.entitlement_ledger_events IN ACCESS EXCLUSIVE MODE;
    END IF;
    IF to_regclass('public.project_identity_snapshots') IS NOT NULL THEN
        LOCK TABLE public.project_identity_snapshots IN ACCESS EXCLUSIVE MODE;
    END IF;
    IF to_regclass('public.extraction_ledger_events') IS NOT NULL THEN
        LOCK TABLE public.extraction_ledger_events IN ACCESS EXCLUSIVE MODE;
    END IF;
    IF to_regclass('public.entitlement_consumption_signals') IS NOT NULL THEN
        LOCK TABLE public.entitlement_consumption_signals IN ACCESS EXCLUSIVE MODE;
    END IF;

    IF to_regclass('public.entitlement_ledger_events') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM public.entitlement_ledger_events) THEN
            RAISE EXCEPTION 'Livro de concessões com eventos. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    IF to_regclass('public.project_identity_snapshots') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM public.project_identity_snapshots) THEN
            RAISE EXCEPTION 'Fotos de identidade existentes. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    IF to_regclass('public.extraction_ledger_events') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM public.extraction_ledger_events) THEN
            RAISE EXCEPTION 'Livro de extrações com eventos. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    IF to_regclass('public.entitlement_consumption_signals') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM public.entitlement_consumption_signals) THEN
            RAISE EXCEPTION 'Sinais de consumo existentes. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'integradores' AND column_name = 'suspension_scope'
    ) THEN
        IF EXISTS (SELECT 1 FROM public.integradores WHERE suspension_scope IS NOT NULL OR suspended_at IS NOT NULL) THEN
            RAISE EXCEPTION 'Empresas com suspensão registrada. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'usuarios' AND column_name = 'suspension_scope'
    ) THEN
        IF EXISTS (SELECT 1 FROM public.usuarios WHERE suspension_scope IS NOT NULL OR suspended_at IS NOT NULL) THEN
            RAISE EXCEPTION 'Usuários com suspensão registrada. Preserve os dados e reverta apenas a aplicação.';
        END IF;
    END IF;

    IF to_regclass('public.entitlement_consumption_signals') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_entitlement_consumption_signals_no_truncate ON public.entitlement_consumption_signals;
        DROP TRIGGER IF EXISTS trg_entitlement_consumption_signals_append_only ON public.entitlement_consumption_signals;
    END IF;
    IF to_regclass('public.extraction_ledger_events') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_extraction_ledger_events_no_truncate ON public.extraction_ledger_events;
        DROP TRIGGER IF EXISTS trg_extraction_ledger_events_append_only ON public.extraction_ledger_events;
    END IF;
    IF to_regclass('public.project_identity_snapshots') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_project_identity_snapshots_no_truncate ON public.project_identity_snapshots;
        DROP TRIGGER IF EXISTS trg_project_identity_snapshots_append_only ON public.project_identity_snapshots;
    END IF;
    IF to_regclass('public.entitlement_ledger_events') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_entitlement_ledger_events_no_truncate ON public.entitlement_ledger_events;
        DROP TRIGGER IF EXISTS trg_entitlement_ledger_events_append_only ON public.entitlement_ledger_events;
    END IF;

    DROP TABLE IF EXISTS public.entitlement_consumption_signals;
    DROP TABLE IF EXISTS public.extraction_ledger_events;
    DROP TABLE IF EXISTS public.project_identity_snapshots;
    DROP TABLE IF EXISTS public.entitlement_ledger_events;

    DROP FUNCTION IF EXISTS public.autosolar_deny_ledger_mutation();

    IF to_regclass('public.integradores') IS NOT NULL THEN
        ALTER TABLE public.integradores
          DROP CONSTRAINT IF EXISTS ck_integradores_suspension_scope,
          DROP COLUMN IF EXISTS suspension_reason_public,
          DROP COLUMN IF EXISTS suspended_at,
          DROP COLUMN IF EXISTS suspension_scope;
    END IF;

    IF to_regclass('public.usuarios') IS NOT NULL THEN
        ALTER TABLE public.usuarios
          DROP CONSTRAINT IF EXISTS ck_usuarios_suspension_scope,
          DROP COLUMN IF EXISTS suspension_reason_public,
          DROP COLUMN IF EXISTS suspended_at,
          DROP COLUMN IF EXISTS suspension_scope;
    END IF;

    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        IF NOT EXISTS (SELECT 1 FROM public.audit_logs WHERE entidade = 'entitlement_ledger') THEN
            DROP POLICY IF EXISTS entitlement_audit_isolation ON public.audit_logs;
        END IF;
    END IF;
END
$rollback_entitlement$;
