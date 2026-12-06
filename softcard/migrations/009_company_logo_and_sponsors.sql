-- Company logo of a profile (a clean PNG, see photo.process_logo), shown on
-- the profile page, the visiting card and the email signature.
ALTER TABLE profiles ADD COLUMN logo bytea;

-- Sponsors: anyone can pay a one-time Paddle price to show their logo on the
-- home page for a fixed time. A row is created when the form is sent
-- (status 'pending'); the Paddle webhook marks it 'active' with its dates.
-- Pending rows that were never paid are removed after a day.
CREATE TABLE sponsors (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token                  text        NOT NULL UNIQUE,      -- sent to Paddle as customData; not guessable
    name                   text        NOT NULL,
    website                text        NOT NULL DEFAULT '',
    email                  text        NOT NULL DEFAULT '',
    logo                   bytea       NOT NULL,
    status                 text        NOT NULL DEFAULT 'pending',   -- pending, active
    hidden                 boolean     NOT NULL DEFAULT false,       -- removed from the home page by an admin
    paddle_transaction_id  text,
    starts_at              timestamptz,
    ends_at                timestamptz,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX sponsors_transaction_key ON sponsors (paddle_transaction_id);
CREATE INDEX sponsors_active_idx ON sponsors (status, ends_at);
