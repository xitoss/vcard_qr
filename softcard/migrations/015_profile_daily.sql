-- Statistics: how often a profile was opened and its contact saved, as a total
-- and per day (UTC). Only numbers: nothing about the visitors is stored.
ALTER TABLE profiles ADD COLUMN save_count bigint NOT NULL DEFAULT 0;

CREATE TABLE profile_daily (
    profile_id bigint  NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    day        date    NOT NULL,
    views      integer NOT NULL DEFAULT 0,
    saves      integer NOT NULL DEFAULT 0,
    PRIMARY KEY (profile_id, day)
);
