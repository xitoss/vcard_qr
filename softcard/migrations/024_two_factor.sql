-- Two-step sign-in with an authenticator app (twofactor.py), for users and admins.
-- totp_secret is set when setup starts; 2FA is on only once totp_on_at is set.
-- totp_last_step: the last code that was used, so each code works once.
-- totp_recovery: hashes of the unused recovery codes.
ALTER TABLE users
    ADD COLUMN totp_secret    text,
    ADD COLUMN totp_on_at     timestamptz,
    ADD COLUMN totp_last_step bigint NOT NULL DEFAULT 0,
    ADD COLUMN totp_recovery  jsonb  NOT NULL DEFAULT '[]';

ALTER TABLE admins
    ADD COLUMN totp_secret    text,
    ADD COLUMN totp_on_at     timestamptz,
    ADD COLUMN totp_last_step bigint NOT NULL DEFAULT 0,
    ADD COLUMN totp_recovery  jsonb  NOT NULL DEFAULT '[]';
