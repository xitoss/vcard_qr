-- Profiles added to Google Wallet (google_wallet.py). One pass per profile.
-- When the profile is deleted, profile_id becomes NULL and the row stays until
-- the pass is retired at Google.
CREATE TABLE wallet_passes (
    object_id    text        PRIMARY KEY,                  -- <issuer id>.p_<slug>, the pass at Google
    profile_id   bigint      UNIQUE REFERENCES profiles (id) ON DELETE SET NULL,
    content_hash text        NOT NULL DEFAULT '',          -- what Google has: changes are sent again
    added_at     timestamptz NOT NULL DEFAULT now(),
    checked_at   timestamptz NOT NULL DEFAULT now(),
    problem      text        NOT NULL DEFAULT ''           -- the last error from Google, for the logs
);
