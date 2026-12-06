-- Paid Premium through Paddle Billing subscriptions.
--
-- An account is Premium while it has an active subscription (trialing,
-- active or past_due) or a complimentary grant from the admin panel
-- (users.plan = 'premium'). profiles.premium now always follows the owner's
-- current Premium status (kept in sync by the app), so premium features stop
-- when Premium ends. Premium content is kept, hidden, and shown again if the
-- owner becomes Premium again.

CREATE TABLE subscriptions (
    id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Kept (as NULL) when the account is deleted: a record of what was billed.
    user_id                 bigint      REFERENCES users (id) ON DELETE SET NULL,
    paddle_subscription_id  text        NOT NULL,
    paddle_customer_id      text        NOT NULL,
    status                  text        NOT NULL,     -- trialing, active, past_due, paused, canceled
    price_id                text        NOT NULL DEFAULT '',
    billing_interval        text        NOT NULL DEFAULT '',   -- month, year
    current_period_end      timestamptz,
    scheduled_cancel_at     timestamptz,             -- set when the customer has cancelled at period end
    last_event_at           timestamptz NOT NULL,    -- Paddle's occurred_at of the last event applied
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX subscriptions_paddle_id_key ON subscriptions (paddle_subscription_id);
CREATE INDEX subscriptions_user_idx ON subscriptions (user_id);
CREATE INDEX subscriptions_customer_idx ON subscriptions (paddle_customer_id);

-- Webhook events already processed (Paddle may deliver an event more than once).
CREATE TABLE paddle_events (
    event_id    text        PRIMARY KEY,
    event_type  text        NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now()
);

-- Profiles follow their owner's current plan from now on.
UPDATE profiles p SET premium = (u.plan = 'premium') FROM users u WHERE u.id = p.user_id;
