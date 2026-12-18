-- Requer projects, integradores e current_integrador_id() da migration 001.
BEGIN;

CREATE TABLE IF NOT EXISTS projeto_acompanhamento (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES integradores(id) ON DELETE CASCADE,
    projeto_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    data_contato DATE,
    aceite BOOLEAN NOT NULL DEFAULT FALSE,
    data_aceite DATE,
    contrato BOOLEAN NOT NULL DEFAULT FALSE,
    data_contrato DATE,
    pagamento BOOLEAN NOT NULL DEFAULT FALSE,
    data_pagamento DATE,
    data_instalacao DATE,
    instalado BOOLEAN NOT NULL DEFAULT FALSE,
    concluido BOOLEAN NOT NULL DEFAULT FALSE,
    data_concluido DATE,
    observacoes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_projeto_acompanhamento_tenant_id
    ON projeto_acompanhamento(tenant_id);
CREATE UNIQUE INDEX IF NOT EXISTS ix_projeto_acompanhamento_projeto_id
    ON projeto_acompanhamento(projeto_id);

ALTER TABLE projeto_acompanhamento ENABLE ROW LEVEL SECURITY;
ALTER TABLE projeto_acompanhamento FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_projeto_acompanhamento ON projeto_acompanhamento;
CREATE POLICY tenant_isolation_projeto_acompanhamento ON projeto_acompanhamento
    USING (tenant_id = current_integrador_id())
    WITH CHECK (
        tenant_id = current_integrador_id()
        AND EXISTS (
            SELECT 1 FROM projects p
            WHERE p.id = projeto_acompanhamento.projeto_id
              AND p.integrador_id = projeto_acompanhamento.tenant_id
        )
    );

COMMIT;
