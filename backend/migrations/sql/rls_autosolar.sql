-- Executado em uma única transação após a criação das tabelas.
-- O FastAPI autentica com a conexão de serviço e assume este papel por transação.
DO $rls$
DECLARE
    tbl text;
    col text;
    scope text;
    readable text;
    writable text;
    tenant text := 'NULLIF(current_setting(''app.current_integrador_id'', true), '''')';
    api_role text;
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'autosolar_tenant') THEN
        CREATE ROLE autosolar_tenant NOLOGIN NOINHERIT;
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'autosolar_tenant'
               AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolinherit)) THEN
        RAISE EXCEPTION 'O papel autosolar_tenant deve ser restrito e sem login';
    END IF;
    -- Desde o PostgreSQL 16, quem cria o papel pode receber ADMIN sem SET.
    -- A API precisa assumir o papel explicitamente, sem herdar seus privilégios.
    IF current_setting('server_version_num')::int >= 160000 THEN
        IF NOT EXISTS (
            SELECT FROM pg_auth_members WHERE roleid = 'autosolar_tenant'::regrole
              AND member = current_user::regrole AND set_option
        ) THEN
            EXECUTE format('GRANT autosolar_tenant TO %I WITH SET TRUE, INHERIT FALSE', current_user);
        END IF;
    ELSIF NOT EXISTS (
        SELECT FROM pg_auth_members WHERE roleid = 'autosolar_tenant'::regrole
          AND member = current_user::regrole
    ) THEN
        EXECUTE format('GRANT autosolar_tenant TO %I', current_user);
    END IF;
    GRANT USAGE ON SCHEMA public TO autosolar_tenant;
    -- O código é único no banco inteiro. Inicialização sob lock até o fim desta transação.
    IF to_regclass('public.autosolar_project_code_seq') IS NULL THEN
        ALTER TABLE public.projects NO FORCE ROW LEVEL SECURITY;
        CREATE SEQUENCE public.autosolar_project_code_seq;
        PERFORM setval('public.autosolar_project_code_seq',
            COALESCE(MAX(substring(code FROM '^AS-[0-9]{4}-([0-9]+)$')::bigint), 0) + 1, false)
            FROM public.projects;
    END IF;
    GRANT USAGE ON SEQUENCE public.autosolar_project_code_seq TO autosolar_tenant;
    FOR tbl, col IN SELECT * FROM (VALUES
        ('integradores','id'), ('usuarios','integrador_id'), ('recovery_limits',NULL),
        ('auth_rate_limits',NULL), ('auth_security_events',NULL), ('operation_locks',NULL),
        ('used_refresh_tokens',NULL), ('user_sessions','integrador_id'),
        ('clientes','integrador_id'), ('technical_profiles','integrador_id'),
        ('projects','integrador_id'), ('project_attachments','integrador_id'),
        ('project_mutation_receipts','integrador_id'),
        ('propostas','integrador_id'), ('projeto_acompanhamento','tenant_id'),
        ('audit_logs','integrador_id'), ('tenant_usage_events','integrador_id'),
        ('equipment_documents','integrador_id'),
        ('concessionarias',NULL), ('normas_concessionaria_documentos','tenant_id'),
        ('normas_concessionaria_regras','tenant_id')
    ) AS tables(name, tenant_column)
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, autosolar_tenant', tbl);
        FOR api_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
            EXECUTE format('REVOKE ALL ON public.%I FROM %I', tbl, api_role);
        END LOOP;
        -- Contadores, eventos de abuso e histórico de refresh tokens são de uso exclusivo do serviço.
        IF tbl IN ('recovery_limits', 'auth_rate_limits', 'auth_security_events', 'used_refresh_tokens') THEN CONTINUE; END IF;
        scope := CASE WHEN col IS NULL THEN 'false' ELSE format('%I = %s', col, tenant) END;
        readable := scope;
        writable := scope;
        IF tbl IN ('integradores','usuarios','concessionarias') THEN
            EXECUTE format('GRANT SELECT ON public.%I TO autosolar_tenant', tbl);
            IF tbl = 'concessionarias' THEN
                readable := tenant || ' IS NOT NULL';
                writable := 'false';
            END IF;
        ELSIF tbl = 'user_sessions' THEN
            GRANT SELECT, UPDATE (revoked_at, revoked_reason) ON public.user_sessions TO autosolar_tenant;
            readable := scope || ' AND usuario_id = NULLIF(current_setting(''app.current_user_id'', true), '''')';
            writable := readable;
        ELSIF tbl = 'tenant_usage_events' THEN
            GRANT SELECT, INSERT, UPDATE (status, bytes_processed, duration_ms)
                ON public.tenant_usage_events TO autosolar_tenant;
        ELSIF tbl = 'audit_logs' THEN
            EXECUTE format('GRANT SELECT, INSERT ON public.%I TO autosolar_tenant', tbl);
        ELSIF tbl = 'project_mutation_receipts' THEN
            GRANT SELECT, INSERT, DELETE ON public.project_mutation_receipts TO autosolar_tenant;
        ELSIF tbl = 'operation_locks' THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON public.operation_locks TO autosolar_tenant;
            readable := 'current_setting(''app.current_platform_role'', true) IN (''platform_admin'', ''platform_editor'')';
            writable := readable;
        ELSE
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO autosolar_tenant', tbl);
        END IF;
        IF tbl IN ('equipment_documents','normas_concessionaria_documentos','normas_concessionaria_regras') THEN
            readable := format('(%s OR (%I IS NULL AND %s IS NOT NULL))', scope, col, tenant);
            writable := format('(%s OR (%I IS NULL AND %s IS NOT NULL AND %s))', scope, col, tenant,
                CASE WHEN tbl = 'equipment_documents' THEN
                    'current_setting(''app.catalog_sync'', true) = ''on'' AND current_setting(''app.current_platform_role'', true) IN (''platform_admin'', ''platform_editor'')'
                     ELSE
                    'current_setting(''app.current_platform_role'', true) IN (''platform_admin'', ''platform_editor'')'
                END);
            -- O proprietário inicializa os catálogos globais fora das requisições.
            EXECUTE format('ALTER TABLE public.%I NO FORCE ROW LEVEL SECURITY', tbl);
        ELSIF tbl IN ('project_attachments','project_mutation_receipts','propostas','projeto_acompanhamento') THEN
            readable := format('(%s AND EXISTS (SELECT FROM public.projects p WHERE p.id = %I.%I AND p.integrador_id = %I.%I))',
                scope, tbl, CASE WHEN tbl = 'projeto_acompanhamento' THEN 'projeto_id' ELSE 'project_id' END, tbl, col);
            writable := readable;
        ELSIF tbl = 'projects' THEN
            writable := scope || ' AND (cliente_id IS NULL OR EXISTS (SELECT FROM public.clientes c WHERE c.id = projects.cliente_id AND c.integrador_id = projects.integrador_id))';
        END IF;
        IF tbl IN ('projects','clientes','technical_profiles','audit_logs','tenant_usage_events','propostas','project_attachments','project_mutation_receipts','projeto_acompanhamento','operation_locks') THEN
            EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', tbl);
        END IF;
        -- As políticas restritivas continuam válidas junto às permissivas das migrations legadas.
        EXECUTE format('DROP POLICY IF EXISTS autosolar_access ON public.%I', tbl);
        EXECUTE format('CREATE POLICY autosolar_access ON public.%I TO autosolar_tenant USING (%s) WITH CHECK (%s)', tbl, readable, writable);
        EXECUTE format('DROP POLICY IF EXISTS autosolar_scope ON public.%I', tbl);
        EXECUTE format('CREATE POLICY autosolar_scope ON public.%I AS RESTRICTIVE TO autosolar_tenant USING (%s) WITH CHECK (%s)', tbl, readable, writable);
        EXECUTE format('DROP POLICY IF EXISTS autosolar_update ON public.%I', tbl);
        EXECUTE format('CREATE POLICY autosolar_update ON public.%I AS RESTRICTIVE FOR UPDATE TO autosolar_tenant USING (%s)', tbl, writable);
        EXECUTE format('DROP POLICY IF EXISTS autosolar_delete ON public.%I', tbl);
        IF tbl = 'normas_concessionaria_documentos' THEN
            writable := format('(%s OR (tenant_id IS NULL AND %s IS NOT NULL AND current_setting(''app.current_platform_role'', true) = ''platform_admin''))', scope, tenant);
        END IF;
        EXECUTE format('CREATE POLICY autosolar_delete ON public.%I AS RESTRICTIVE FOR DELETE TO autosolar_tenant USING (%s)', tbl, writable);
    END LOOP;
END
$rls$;
