-- Usage settings, managed in the admin panel (Settings > Usage, usage.py): the free
-- credits of a Basic account and which optional emails are sent. Every save adds a
-- row: the newest one is in use, the older ones show who changed what. No row: the
-- defaults in usage.py.
CREATE TABLE usage_settings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    data        jsonb       NOT NULL,                     -- {"free_credits": 3, "emails": {kind: bool}}
    admin_id    bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Credits of Basic accounts. A Basic account has the free credits of the settings,
-- plus every row here: a new event or invitation takes one away (delta -1), a gift
-- from an admin or a purchase adds some. Premium accounts use no credits. Counting
-- starts with this release: what was made before uses none.
CREATE TABLE credit_entries (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    delta       integer     NOT NULL CHECK (delta <> 0),
    reason      text        NOT NULL CHECK (reason IN ('event', 'invitation', 'grant', 'purchase')),
    ref         text        NOT NULL DEFAULT '',          -- the event or invitation link, the admin's note, the payment
    admin_id    bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX credit_entries_user_idx ON credit_entries (user_id, id DESC);
-- One purchase adds its credits once, however often the payment is reported.
CREATE UNIQUE INDEX credit_entries_purchase_idx ON credit_entries (ref) WHERE reason = 'purchase';

-- How long a Basic event or invitation stays live (Settings > Usage): set when it is
-- made, its date must fall before it. NULL: no end (Premium, or made before this
-- release). Cleared when the account becomes Premium.
ALTER TABLE events ADD COLUMN live_until timestamptz;
ALTER TABLE invitations ADD COLUMN live_until timestamptz;
