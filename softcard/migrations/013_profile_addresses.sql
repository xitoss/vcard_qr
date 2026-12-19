-- Custom profile addresses (Premium): /p/jane-doe next to the permanent
-- /p/<slug>, which stays in the QR code. The rules are in softcard/addresses.py.

-- Every address in use, always lowercase. The primary key makes sure that no
-- two profiles have the same one. A profile's earlier addresses stay here for
-- a while, so that old links still lead to it and nobody else can take them.
CREATE TABLE profile_addresses (
    address    text        PRIMARY KEY CHECK (address ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND length(address) BETWEEN 3 AND 30),
    profile_id bigint      NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    chosen_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX profile_addresses_profile_idx ON profile_addresses (profile_id);

-- The current one. Kept when the owner's Premium ends, but it only opens the
-- profile while profiles.premium is true.
ALTER TABLE profiles ADD COLUMN address text UNIQUE;
