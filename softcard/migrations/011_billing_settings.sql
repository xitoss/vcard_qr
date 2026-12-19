-- Prices and sponsorship settings, managed in the admin panel (pricing.py).
--
-- Every save adds a row: the newest one of an environment is in use, the older
-- ones are the record of who changed what. The sandbox and the live Paddle
-- account have different price IDs, so each environment has its own rows.
-- While an environment has no row, the settings in .env are used.
CREATE TABLE billing_settings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text        NOT NULL CHECK (environment IN ('sandbox', 'production')),
    data        jsonb       NOT NULL,
    from_env    boolean     NOT NULL DEFAULT false,       -- copied from .env at the first save
    admin_id    bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX billing_settings_current_idx ON billing_settings (environment, id DESC);

-- What this subscriber pays, e.g. "$2": a new price on the website doesn't
-- change existing subscriptions.
ALTER TABLE subscriptions ADD COLUMN price_label text NOT NULL DEFAULT '';
