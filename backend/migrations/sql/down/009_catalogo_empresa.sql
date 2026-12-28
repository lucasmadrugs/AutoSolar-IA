-- Reversão manual após backup. Preserva preços, documentos e políticas RLS.
ALTER TABLE public.bom_catalogo_itens
    DROP COLUMN IF EXISTS ativo,
    DROP COLUMN IF EXISTS favorito,
    DROP COLUMN IF EXISTS observacao,
    DROP COLUMN IF EXISTS fornecedor;
