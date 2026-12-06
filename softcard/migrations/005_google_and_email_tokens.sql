-- Sign-in with Google, email verification codes and password reset links.

-- Accounts created with Google have no password until the user sets one.
ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL;

-- Google's stable account id ("sub"). An account can have a password, Google, or both.
ALTER TABLE users ADD COLUMN google_sub text;
CREATE UNIQUE INDEX users_google_sub_key ON users (google_sub) WHERE google_sub IS NOT NULL;

-- Accounts created before email verification existed count as verified.
UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;

-- One-time secrets sent by email. Only a hash is stored:
--   verify: a 6-digit code (HMAC with the app secret), 15 minutes, 5 attempts
--   reset:  a random link token (SHA-256), 1 hour, single use
CREATE TABLE email_tokens (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    purpose    text        NOT NULL CONSTRAINT email_tokens_purpose_check CHECK (purpose IN ('verify', 'reset')),
    token_hash text        NOT NULL,
    attempts   integer     NOT NULL DEFAULT 0,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX email_tokens_user_idx ON email_tokens (user_id, purpose);
CREATE INDEX email_tokens_hash_idx ON email_tokens (token_hash);
