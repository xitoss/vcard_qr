-- Wish cards (wishes.py): a private wish for one person, live for 7 days from when it's made.
-- code: the long random part of /w/<code>. occasion and palette are keys of wishes.OCCASIONS and wishes.PALETTES;
-- an unknown key falls back to the plain card, so renaming an occasion never breaks an old wish card.
-- content: {to, relation, greeting, message, sender, number}. photo: one JPEG. preview: the link preview picture
-- (1200 x 630, made by the creator in the browser). opens: how many times it was opened (not by the owner or programs).
-- Ended wish cards are deleted KEEP_DAYS after their end (wishes.forget_old).
CREATE TABLE wishes (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    code        text        NOT NULL UNIQUE,
    occasion    text        NOT NULL,
    palette     text        NOT NULL,
    cover       text        NOT NULL DEFAULT 'own' CHECK (cover IN ('own', 'envelope')),
    content     jsonb       NOT NULL,
    photo       bytea,
    preview     bytea,
    opens       integer     NOT NULL DEFAULT 0,
    ends_at     timestamptz NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX wishes_user ON wishes (user_id, created_at DESC);
CREATE INDEX wishes_ends ON wishes (ends_at);

-- A new wish card on Basic (and during the trial) costs a credit (ref: its code).
ALTER TABLE credit_entries DROP CONSTRAINT credit_entries_reason_check;
ALTER TABLE credit_entries ADD CONSTRAINT credit_entries_reason_check
    CHECK (reason IN ('event', 'invitation', 'job', 'wish', 'grant', 'purchase', 'referral', 'referral_back'));
