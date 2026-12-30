-- Expansão manual. Nenhum corpo, link ou e-mail em claro.
CREATE TABLE IF NOT EXISTS transactional_emails (
    id varchar(36) PRIMARY KEY,
    kind varchar(16) NOT NULL CHECK (kind IN ('invite','recovery','created','deleted')),
    subject_id varchar(36) NOT NULL,
    event_key varchar(100) NOT NULL UNIQUE,
    state varchar(16) NOT NULL CHECK (state IN ('pending','sent','failed','disabled')),
    reason varchar(40),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    created_at bigint NOT NULL,
    available_at bigint NOT NULL,
    expires_at bigint NOT NULL,
    finished_at bigint,
    sealed text,
    CHECK ((state = 'pending' AND sealed IS NOT NULL AND finished_at IS NULL)
        OR (state <> 'pending' AND sealed IS NULL AND finished_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_email_due ON transactional_emails(available_at) WHERE state = 'pending';
CREATE INDEX IF NOT EXISTS ix_email_subject ON transactional_emails(kind, subject_id, created_at);
