-- Emails to all users, written in the admin panel (mailings.py).

-- When the user switched on emails about new features. NULL: off.
ALTER TABLE users ADD COLUMN news_at timestamptz;

CREATE TABLE mailings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind        text        NOT NULL CHECK (kind IN ('notice', 'news')),
    subject     text        NOT NULL,
    body        text        NOT NULL DEFAULT '',      -- Markdown
    status      text        NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'sending', 'paused', 'done')),
    base_url    text        NOT NULL DEFAULT '',      -- the site, for the links in the email
    problem     text        NOT NULL DEFAULT '',      -- why it paused or waits
    retry_at    timestamptz,                          -- the mail server had a problem: not before this time
    saved_at    timestamptz NOT NULL DEFAULT now(),
    tested_at   timestamptz,                          -- last test email
    started_by  bigint      REFERENCES admins (id) ON DELETE SET NULL,
    started_at  timestamptz,
    finished_at timestamptz
);

-- Who gets it, fixed when the sending starts. Only the number of the account:
-- the address is read when the email is sent.
--   sending: handed to the mail server right now
--   unsure:  the connection broke at that moment; never sent again, so that
--            nobody gets the same email twice
--   skipped: account deleted, emails switched off, or the rest was cancelled
CREATE TABLE mailing_recipients (
    mailing_id  bigint      NOT NULL REFERENCES mailings (id) ON DELETE CASCADE,
    user_id     bigint      NOT NULL,
    status      text        NOT NULL DEFAULT 'waiting'
                CHECK (status IN ('waiting', 'sending', 'sent', 'failed', 'unsure', 'skipped')),
    at          timestamptz,
    PRIMARY KEY (mailing_id, user_id)
);
CREATE INDEX mailing_recipients_status ON mailing_recipients (mailing_id, status);
CREATE INDEX mailing_recipients_at ON mailing_recipients (at);

CREATE TABLE mailing_settings (
    only_row    boolean PRIMARY KEY DEFAULT true CHECK (only_row),
    per_day     integer NOT NULL CHECK (per_day BETWEEN 1 AND 100000)
);
-- Hostinger's free email plan allows 100 a day. The rest is for codes and password links.
INSERT INTO mailing_settings (per_day) VALUES (80);
