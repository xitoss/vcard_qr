-- The account picture (auth.py): shown only to the account itself, in the header's account menu.
-- Profile photos aren't used for it, because a profile can be for someone else.
ALTER TABLE users ADD COLUMN avatar bytea;
ALTER TABLE users ADD COLUMN avatar_at timestamptz;
