-- PostgreSQL. Execute como proprietário das tabelas antes da atualização da API.
BEGIN;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_digest VARCHAR(64);
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_expiry INTEGER;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS password_changed_at INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS recovery_limits (
    bucket VARCHAR(64) PRIMARY KEY,
    expires INTEGER NOT NULL,
    requests INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_recovery_limits_expires ON recovery_limits (expires);
-- A API usa a conexão do proprietário. Não expor contadores na API pública do Supabase.
ALTER TABLE recovery_limits ENABLE ROW LEVEL SECURITY;
COMMIT;
