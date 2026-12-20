-- Após a migration base rls_autosolar.sql. O snapshot 1:1 fica em
-- projects.sizing_details.bom e herda a RLS e o ciclo de vida do projeto.
CREATE TABLE IF NOT EXISTS public.bom_catalogo_itens (
    id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    tenant_id varchar(36) REFERENCES public.integradores(id) ON DELETE CASCADE,
    chave varchar(180) NOT NULL, categoria varchar(80) NOT NULL, subcategoria varchar(100) NOT NULL,
    fabricante varchar(120) NOT NULL DEFAULT '', modelo varchar(260) NOT NULL,
    codigo_sku varchar(120), unidade varchar(12) NOT NULL, especificacoes_json json NOT NULL DEFAULT '{}',
    preco_unitario numeric(16,4) CHECK (preco_unitario >= 0),
    datasheet_url varchar(500), certificacao_ref varchar(180),
    CONSTRAINT uq_bom_preco UNIQUE (tenant_id, chave)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_bom_global ON public.bom_catalogo_itens(chave) WHERE tenant_id IS NULL;
CREATE INDEX IF NOT EXISTS ix_bom_categoria ON public.bom_catalogo_itens(tenant_id,categoria);
CREATE TABLE IF NOT EXISTS public.bom_presets (
    id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    tenant_id varchar(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    nome varchar(100) NOT NULL, config json NOT NULL,
    CONSTRAINT uq_bom_preset UNIQUE (tenant_id,nome)
);
CREATE TABLE IF NOT EXISTS public.bom_kits (
    id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    tenant_id varchar(36) NOT NULL REFERENCES public.integradores(id) ON DELETE CASCADE,
    nome varchar(100) NOT NULL, nome_normalizado varchar(300) NOT NULL,
    descricao varchar(400) NOT NULL DEFAULT '', favorito boolean NOT NULL DEFAULT false,
    config json NOT NULL, resumo json NOT NULL,
    atualizado_em timestamptz NOT NULL DEFAULT now(), versao integer NOT NULL DEFAULT 1,
    CONSTRAINT uq_bom_kit UNIQUE (tenant_id,nome_normalizado)
);
CREATE INDEX IF NOT EXISTS ix_bom_kits_empresa ON public.bom_kits(tenant_id,favorito DESC,atualizado_em DESC);
ALTER TABLE public.bom_kits ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bom_kits FORCE ROW LEVEL SECURITY;
ALTER TABLE public.bom_catalogo_itens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bom_presets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bom_presets FORCE ROW LEVEL SECURITY;
DO $bom$
DECLARE
    tbl text;
    api_role text;
    own_row text := 'tenant_id = NULLIF(current_setting(''app.current_integrador_id'', true), '''')';
    readable text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['bom_catalogo_itens','bom_presets','bom_kits'] LOOP
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, autosolar_tenant',tbl);
        FOR api_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
            EXECUTE format('REVOKE ALL ON public.%I FROM %I',tbl,api_role);
        END LOOP;
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO autosolar_tenant',tbl);
        readable := own_row;
        IF tbl = 'bom_catalogo_itens' THEN
            readable := own_row || ' OR (tenant_id IS NULL AND NULLIF(current_setting(''app.current_integrador_id'',true),'''') IS NOT NULL)';
        END IF;
        EXECUTE format('DROP POLICY IF EXISTS bom_read ON public.%I',tbl);
        EXECUTE format('DROP POLICY IF EXISTS bom_write ON public.%I',tbl);
        EXECUTE format('CREATE POLICY bom_read ON public.%I FOR SELECT TO autosolar_tenant USING (%s)',tbl,readable);
        EXECUTE format('CREATE POLICY bom_write ON public.%I FOR ALL TO autosolar_tenant USING (%s) WITH CHECK (%s)',tbl,own_row,own_row);
    END LOOP;
END
$bom$;
