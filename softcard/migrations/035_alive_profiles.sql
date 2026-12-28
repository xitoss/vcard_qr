-- Alive profiles (plan W): a profile page with a 3D character, separate from normal profiles.

CREATE TABLE alive_profiles (
    id          bigserial PRIMARY KEY,
    user_id     bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    code        text NOT NULL UNIQUE,              -- /a/<code>: random, always has a digit (repo.new_slug)
    address     text UNIQUE,                       -- /a/<address>: the owner's own address (Premium)
    source_slug text NOT NULL DEFAULT '',          -- the normal profile it was copied from ('' = started empty)
    data        jsonb NOT NULL DEFAULT '{}',       -- the details, in the same format as a normal profile
    look        jsonb NOT NULL DEFAULT '{}',       -- gender, head, skin, hair, hijab, wheelchair, colours
    choices     jsonb NOT NULL DEFAULT '{}',       -- job title, character, theme, sections, own greeting, accent
    photo       bytea,                             -- copied from the profile
    still       bytea,                             -- the still picture of the character (WebP), made by the creator
    thanks_count    integer NOT NULL DEFAULT 0,    -- "Thanks to the 23 people who wished me luck!"
    thanks_from     timestamptz,                   -- when that thank-you started to show
    wishes_thanked  timestamptz,                   -- wishes up to here are thanked
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX alive_profiles_user ON alive_profiles (user_id);

-- "Wish me luck" on an alive profile that is out of energy: once per visitor per day.
-- visitor is a hash of the IP address and the day, never the address itself.
CREATE TABLE alive_wishes (
    alive_id   bigint NOT NULL REFERENCES alive_profiles (id) ON DELETE CASCADE,
    visitor    text NOT NULL,
    day        date NOT NULL DEFAULT current_date,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (alive_id, visitor, day)
);

-- Job searches with no match in the alive job list, so we know which jobs to add next.
-- Only the text (60 characters at most), never who searched.
CREATE TABLE alive_job_misses (
    query     text PRIMARY KEY,
    count     integer NOT NULL DEFAULT 1,
    last_seen timestamptz NOT NULL DEFAULT now()
);
