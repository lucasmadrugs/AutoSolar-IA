-- Variante manual local, também utilizada nas bases descartáveis dos testes.
CREATE TABLE IF NOT EXISTS legal_acceptances (
    usuario_id TEXT NOT NULL REFERENCES usuarios(id),
    integrador_id TEXT NOT NULL REFERENCES integradores(id),
    document TEXT NOT NULL CHECK (document IN ('terms','privacy','beta')),
    version TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    accepted_at TEXT NOT NULL,
    ip_hash TEXT NOT NULL,
    user_agent_summary TEXT NOT NULL,
    PRIMARY KEY (usuario_id, document, version)
);
CREATE TRIGGER IF NOT EXISTS legal_no_update BEFORE UPDATE ON legal_acceptances
    BEGIN SELECT RAISE(ABORT, 'Recibo imutável'); END;
CREATE TRIGGER IF NOT EXISTS legal_no_delete BEFORE DELETE ON legal_acceptances
    BEGIN SELECT RAISE(ABORT, 'Recibo imutável'); END;
