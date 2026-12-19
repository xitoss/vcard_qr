-- Background checks: when each one last ran, and its result for the admin panel.
CREATE TABLE jobs (
    name        text        PRIMARY KEY,
    started_at  timestamptz NOT NULL,
    finished_at timestamptz,
    result      jsonb
);
