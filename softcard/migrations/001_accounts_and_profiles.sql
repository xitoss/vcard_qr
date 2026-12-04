-- Accounts and dynamic profiles.

CREATE TABLE users (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email             text        NOT NULL,
    password_hash     text        NOT NULL,
    plan              text        NOT NULL DEFAULT 'free',
    -- Bumped on password change / "log out everywhere": invalidates old sessions.
    session_epoch     integer     NOT NULL DEFAULT 0,
    -- Reserved for email (OTP) verification.
    email_verified_at timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    last_login_at     timestamptz,
    CONSTRAINT users_plan_check  CHECK (plan IN ('free', 'premium')),
    CONSTRAINT users_email_lower CHECK (email = lower(email))
);
CREATE UNIQUE INDEX users_email_key ON users (email);

CREATE TABLE profiles (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    -- Public, unguessable identifier used in the QR code: /p/<slug>.
    slug        text        NOT NULL,
    -- Private name, shown only to the owner in the dashboard.
    label       text        NOT NULL DEFAULT '',
    -- Validated profile content (see profile_schema.py).
    data        jsonb       NOT NULL,
    -- 500 x 500 JPEG, re-encoded by the server.
    photo       bytea,
    view_count  bigint      NOT NULL DEFAULT 0,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX profiles_slug_key ON profiles (slug);
CREATE INDEX profiles_user_idx ON profiles (user_id, created_at);
