-- Events (events.py): an owner creates an event, shares its private link, and guests join without an account.
-- users.events_created: how many events the account has ever created. Basic may create
-- plans.FREE_EVENT_QUOTA in total; deleting an event doesn't give one back.
ALTER TABLE users ADD COLUMN events_created integer NOT NULL DEFAULT 0;

-- starts_at, ends_at and closes_at are stored in UTC. utc_offset is the owner's offset from UTC in minutes
-- at the start, so the page shows the time as the owner typed it (for example 18:30 GMT+6).
-- edits: how many times the details were changed (events.EDIT_LIMIT).
-- past_people: once the guests are deleted (events.KEEP_GUESTS_DAYS after the event), how many people had joined.
CREATE TABLE events (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    slug         text NOT NULL UNIQUE,
    title        text NOT NULL,
    host         text NOT NULL DEFAULT '',
    starts_at    timestamptz NOT NULL,
    ends_at      timestamptz,
    utc_offset   smallint NOT NULL DEFAULT 0,
    place        text NOT NULL DEFAULT '',
    online_url   text NOT NULL DEFAULT '',
    description  text NOT NULL DEFAULT '',
    cover        bytea,
    max_people   integer,
    closes_at    timestamptz,
    notify       boolean NOT NULL DEFAULT true,
    edits        integer NOT NULL DEFAULT 0,
    past_people  integer,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (ends_at IS NULL OR ends_at >= starts_at),
    CHECK (max_people IS NULL OR max_people > 0)
);
CREATE INDEX events_user ON events (user_id, starts_at DESC);

-- cancel_hash: SHA-256 of the "Can't come" link that the guest got by email.
CREATE TABLE event_guests (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id     bigint NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    name         text NOT NULL,
    email        text NOT NULL,
    phone        text NOT NULL DEFAULT '',
    people       smallint NOT NULL DEFAULT 1 CHECK (people BETWEEN 1 AND 10),
    note         text NOT NULL DEFAULT '',
    cancel_hash  text NOT NULL UNIQUE,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX event_guests_email ON event_guests (event_id, lower(email));
