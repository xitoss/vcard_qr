-- Invitations (invitations.py, docs/IMPROVEMENTS.md S): a live invitation that tells its story as the guest scrolls.
-- users.invitations_created: how many invitations the account has ever created. Basic may create
-- plans.FREE_INVITATION_QUOTA in total; deleting one doesn't give it back.
ALTER TABLE users ADD COLUMN invitations_created integer NOT NULL DEFAULT 0;

-- kind: the type (wedding for now). content: the type's own details (names, message, story, programme, venue, ...),
-- with photo keys pointing to invitation_photos. Times are stored in UTC; utc_offset is the owner's offset in minutes.
-- ends_at: when the invitation ends (by default the end of the day it starts, in the owner's time). After that the page
-- only says that it has ended. closes_at: replies close (NULL = when it starts).
-- palette, scenes (the order of the scenes in the middle, hidden ones left out) and branding ("Made with Softcard",
-- Premium can switch it off) are the design: changing them doesn't count as one of the changes (edits).
-- past_coming: once the replies are deleted (KEEP_DAYS after the end), how many people had said they are coming.
CREATE TABLE invitations (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    slug         text NOT NULL UNIQUE,
    kind         text NOT NULL CHECK (kind IN ('wedding')),
    title        text NOT NULL,
    content      jsonb NOT NULL DEFAULT '{}',
    starts_at    timestamptz NOT NULL,
    ends_at      timestamptz NOT NULL,
    closes_at    timestamptz,
    utc_offset   smallint NOT NULL DEFAULT 0,
    palette      text NOT NULL DEFAULT '',
    scenes       jsonb,
    branding     boolean NOT NULL DEFAULT true,
    replies_on   boolean NOT NULL DEFAULT true,
    notify       boolean NOT NULL DEFAULT true,
    edits        integer NOT NULL DEFAULT 0,
    past_coming  integer,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (ends_at >= starts_at)
);
CREATE INDEX invitations_user ON invitations (user_id, starts_at DESC);

-- Photos are uploaded one by one while the owner fills in the form (invitation_id still NULL), then attached
-- when the invitation is saved. Unattached ones are deleted after a day.
CREATE TABLE invitation_photos (
    key            text PRIMARY KEY,
    user_id        bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    invitation_id  bigint REFERENCES invitations (id) ON DELETE CASCADE,
    photo          bytea NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX invitation_photos_invitation ON invitation_photos (invitation_id);

-- A guest's reply. coming: yes or no; people: how many come, with the guest (0 when not coming).
CREATE TABLE invitation_replies (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invitation_id  bigint NOT NULL REFERENCES invitations (id) ON DELETE CASCADE,
    name           text NOT NULL,
    coming         boolean NOT NULL,
    people         smallint NOT NULL DEFAULT 1 CHECK (people BETWEEN 0 AND 10),
    message        text NOT NULL DEFAULT '',
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX invitation_replies_invitation ON invitation_replies (invitation_id, created_at);
