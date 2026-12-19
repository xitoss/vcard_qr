-- "Share your details": visitors of a profile send their details to its owner.
-- share_back: may visitors do that on this profile? Off until the owner switches it on.
ALTER TABLE profiles ADD COLUMN share_back boolean NOT NULL DEFAULT false;

-- They belong to the account, so they stay when the profile is deleted.
CREATE TABLE received_contacts (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    profile_id   bigint REFERENCES profiles (id) ON DELETE SET NULL,
    name         text NOT NULL,
    phone        text NOT NULL DEFAULT '',
    email        text NOT NULL DEFAULT '',
    note         text NOT NULL DEFAULT '',
    seen         boolean NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (phone <> '' OR email <> '')
);
CREATE INDEX received_contacts_user ON received_contacts (user_id, id DESC);
CREATE INDEX received_contacts_profile ON received_contacts (profile_id);
