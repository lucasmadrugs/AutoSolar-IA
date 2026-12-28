-- Após add_projeto_bom_detalhado.sql. Mantém bom_read e bom_write por tenant.
ALTER TABLE public.bom_catalogo_itens
    ADD COLUMN IF NOT EXISTS ativo boolean NOT NULL DEFAULT true,
    ADD COLUMN IF NOT EXISTS favorito boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS observacao varchar(400),
    ADD COLUMN IF NOT EXISTS fornecedor varchar(120);
ALTER TABLE public.bom_catalogo_itens ENABLE ROW LEVEL SECURITY;
