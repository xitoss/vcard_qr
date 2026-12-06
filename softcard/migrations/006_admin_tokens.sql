-- One-time links emailed to admins (admins have no verification codes or Google sign-in).
--   reset: choose a new password (30 minutes)
--   email: confirm a new email address, sent to that address (1 hour)
-- Only a SHA-256 hash of the link token is stored.
CREATE TABLE admin_tokens (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    admin_id   bigint      NOT NULL REFERENCES admins (id) ON DELETE CASCADE,
    purpose    text        NOT NULL CONSTRAINT admin_tokens_purpose_check CHECK (purpose IN ('reset', 'email')),
    token_hash text        NOT NULL,
    new_email  text,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX admin_tokens_admin_idx ON admin_tokens (admin_id, purpose);
CREATE INDEX admin_tokens_hash_idx ON admin_tokens (token_hash);
