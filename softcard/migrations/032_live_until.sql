-- How long a Basic event or invitation stays live (Settings > Usage): set when it is
-- made, its date must fall before it. NULL: no end (Premium, or made before this
-- release). Cleared when the account becomes Premium.
-- Its own file (and IF NOT EXISTS) because databases that ran an early 031 don't have it.
ALTER TABLE events ADD COLUMN IF NOT EXISTS live_until timestamptz;
ALTER TABLE invitations ADD COLUMN IF NOT EXISTS live_until timestamptz;
