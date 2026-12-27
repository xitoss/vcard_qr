-- Analytics (V3) and referrals (V4).

-- Where an account came from, saved at sign-up from a first-party cookie that
-- the site set on the visitor's first page (analytics.py). Empty for accounts
-- made before this release.
ALTER TABLE users
    ADD COLUMN signup_source text NOT NULL DEFAULT '',     -- google, google-ads, facebook, friend, softcard:event, direct, ...
    ADD COLUMN signup_detail text NOT NULL DEFAULT '',     -- the campaign, the referring site, the ref= value
    ADD COLUMN signup_page   text NOT NULL DEFAULT '',     -- the first page opened: home, article, job, profile, ...
    -- Referrals: the account's own invite code (made when first shown), and who invited it.
    ADD COLUMN referral_code text,
    ADD COLUMN referred_by   bigint REFERENCES users (id) ON DELETE SET NULL;
CREATE UNIQUE INDEX users_referral_code_key ON users (referral_code) WHERE referral_code IS NOT NULL;
CREATE INDEX users_referred_by_idx ON users (referred_by) WHERE referred_by IS NOT NULL;

-- Every completed Paddle payment with an amount (transaction.completed, or the
-- daily check): what was bought, how much, Paddle's fee and the buyer's country.
-- Amounts are in the lowest unit of the currency (cents), as Paddle sends them.
CREATE TABLE payments (
    id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    paddle_transaction_id   text        NOT NULL,
    user_id                 bigint      REFERENCES users (id) ON DELETE SET NULL,
    kind                    text        NOT NULL CHECK (kind IN ('month', 'year', 'credits', 'sponsor', 'other')),
    paddle_subscription_id  text        NOT NULL DEFAULT '',
    paddle_customer_id      text        NOT NULL DEFAULT '',
    currency                text        NOT NULL DEFAULT '',
    total                   bigint      NOT NULL DEFAULT 0,     -- what the buyer paid, tax included
    tax                     bigint      NOT NULL DEFAULT 0,
    fee                     bigint      NOT NULL DEFAULT 0,     -- Paddle's fee
    earnings                bigint      NOT NULL DEFAULT 0,     -- what Softcard gets
    country                 text        NOT NULL DEFAULT '',    -- two letters, when Paddle tells it
    refunded_at             timestamptz,
    paid_at                 timestamptz NOT NULL DEFAULT now(),
    created_at              timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX payments_transaction_key ON payments (paddle_transaction_id);
CREATE INDEX payments_paid_idx ON payments (paid_at);
CREATE INDEX payments_user_idx ON payments (user_id);

-- Credits for inviting people: 'referral' when an invited friend pays for
-- Premium (ref: the friend's payment), 'referral_back' when that payment is refunded.
ALTER TABLE credit_entries DROP CONSTRAINT credit_entries_reason_check;
ALTER TABLE credit_entries ADD CONSTRAINT credit_entries_reason_check
    CHECK (reason IN ('event', 'invitation', 'job', 'grant', 'purchase', 'referral', 'referral_back'));
CREATE UNIQUE INDEX credit_entries_referral_idx ON credit_entries (reason, ref) WHERE reason IN ('referral', 'referral_back');
