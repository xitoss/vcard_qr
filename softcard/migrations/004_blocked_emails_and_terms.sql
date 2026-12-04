-- Emails that may not register again: accounts deleted for breaking the Terms
-- of Use, or addresses blocked by an admin in advance.
CREATE TABLE blocked_emails (
    email      text        PRIMARY KEY,
    reason     text        NOT NULL DEFAULT '',
    blocked_by bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT blocked_emails_lower CHECK (email = lower(email))
);

-- When the user accepted the Terms of Use and Privacy Policy at registration.
-- NULL for accounts created before the checkbox existed.
ALTER TABLE users ADD COLUMN terms_accepted_at timestamptz;
