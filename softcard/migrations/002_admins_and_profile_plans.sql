-- Admin accounts, user suspension, and the plan stored per profile.

-- A profile created (or upgraded) while its owner is on Premium keeps its
-- premium features even if the owner is later moved back to Basic.
ALTER TABLE profiles ADD COLUMN premium boolean NOT NULL DEFAULT false;
UPDATE profiles p SET premium = true FROM users u WHERE u.id = p.user_id AND u.plan = 'premium';

-- Suspended accounts cannot log in and their profiles are not served.
ALTER TABLE users ADD COLUMN disabled_at timestamptz;
CREATE INDEX users_created_idx ON users (created_at);

CREATE TABLE admins (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         text        NOT NULL,
    password_hash text        NOT NULL,
    session_epoch integer     NOT NULL DEFAULT 0,
    created_by    bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_login_at timestamptz,
    CONSTRAINT admins_email_lower CHECK (email = lower(email))
);
CREATE UNIQUE INDEX admins_email_key ON admins (email);
