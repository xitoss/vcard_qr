-- Statistics of an Animated Profile: views and saved contacts (total and per day, UTC),
-- and how often each section was opened. Only numbers: nothing about the visitors is stored.
ALTER TABLE alive_profiles
    ADD COLUMN view_count bigint NOT NULL DEFAULT 0,
    ADD COLUMN save_count bigint NOT NULL DEFAULT 0,
    ADD COLUMN opens      jsonb  NOT NULL DEFAULT '{}';

CREATE TABLE alive_daily (
    alive_id bigint  NOT NULL REFERENCES alive_profiles (id) ON DELETE CASCADE,
    day      date    NOT NULL,
    views    integer NOT NULL DEFAULT 0,
    saves    integer NOT NULL DEFAULT 0,
    PRIMARY KEY (alive_id, day)
);
