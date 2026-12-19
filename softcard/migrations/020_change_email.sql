-- Changing the email address of an account.
--   email:      a 6-digit code sent to the new address (new_email), like verify
--   email_undo: a link sent to the old address, which brings that address
--               (new_email) back. There can be several, one for each change.
ALTER TABLE email_tokens DROP CONSTRAINT email_tokens_purpose_check;
ALTER TABLE email_tokens ADD CONSTRAINT email_tokens_purpose_check
    CHECK (purpose IN ('verify', 'reset', 'email', 'email_undo'));
ALTER TABLE email_tokens ADD COLUMN new_email text;
