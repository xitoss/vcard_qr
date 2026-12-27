-- Jobs (jobs.py): an account posts a job vacancy, shares its link and QR code,
-- and people apply without an account. All the tables of the feature are here,
-- so it needs one migration.

-- A job's number: on its page, in its address (/jobs/<words>-1042) and on the
-- applicants' documents. Numbers aren't reused.
CREATE SEQUENCE job_numbers START 1001;

CREATE TABLE job_posts (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number          integer     NOT NULL UNIQUE DEFAULT nextval('job_numbers'),
    user_id         bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    status          text        NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'open', 'paused', 'closed')),
    title           text        NOT NULL,
    company         text        NOT NULL,
    company_site    text        NOT NULL DEFAULT '',
    company_about   text        NOT NULL DEFAULT '',
    logo            bytea,
    job_type        text        NOT NULL,                 -- jobs.JOB_TYPES
    workplace       text        NOT NULL,                 -- on_site, hybrid, remote
    city            text        NOT NULL DEFAULT '',
    country         text        NOT NULL DEFAULT '',      -- ISO code; empty only for remote jobs
    remote_from     text[]      NOT NULL DEFAULT '{}',    -- remote: countries applicants can be from; empty = anywhere
    vacancies       integer     NOT NULL DEFAULT 1,
    salary_kind     text        NOT NULL CHECK (salary_kind IN ('range', 'fixed', 'negotiable')),
    salary_min      bigint,                               -- fixed: the amount; range: from
    salary_max      bigint,                               -- range: to
    currency        text        NOT NULL,
    salary_period   text        NOT NULL,                 -- hour, day, week, month, year
    experience      smallint,                             -- minimum years; 0 = freshers welcome; NULL = not given
    education       text        NOT NULL DEFAULT '',
    duties          text        NOT NULL,
    requirements    text        NOT NULL,
    benefits        text        NOT NULL DEFAULT '',
    hours           text        NOT NULL DEFAULT '',
    apply_until     timestamptz NOT NULL,                 -- the last date to apply
    utc_offset      smallint    NOT NULL,                 -- the owner's time zone, in minutes
    contact         jsonb       NOT NULL DEFAULT '{}',    -- {name, title, email, phone, whatsapp, show: {key: bool}}
    profile_id      bigint      REFERENCES profiles (id) ON DELETE SET NULL,
    form            jsonb       NOT NULL DEFAULT '{}',    -- {"fields": {key: required|optional|hidden}, "questions": [...]}
    listed          boolean     NOT NULL DEFAULT true,    -- in Find jobs and open to search engines
    approved_at     timestamptz,                          -- checked by an admin (or trusted account) for Find jobs
    hidden_at       timestamptz,                          -- hidden from Find jobs by an admin or by reports
    edits           integer     NOT NULL DEFAULT 0,       -- changes after publishing
    live_until      timestamptz,                          -- Basic: when it closes at the latest; NULL = no end
    published_at    timestamptz,                          -- first published: the posting date (credits are taken then)
    closed_at       timestamptz,                          -- closed by the owner
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX job_posts_user_idx ON job_posts (user_id, id DESC);
CREATE INDEX job_posts_listed_idx ON job_posts (published_at DESC) WHERE status = 'open' AND listed AND hidden_at IS NULL;

-- Applications. One reaches the owner once it is confirmed (confirmed_at): by the
-- applicant's click on the link in their email (email_checked), or at once when
-- no email is sent. Unconfirmed ones are deleted after 48 hours. The link is the
-- tracking page; only a hash of its code is kept.
CREATE TABLE job_applications (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id          bigint      NOT NULL REFERENCES job_posts (id) ON DELETE CASCADE,
    seq             integer     NOT NULL,                 -- the application number within the job
    token_hash      text        NOT NULL UNIQUE,
    confirmed_at    timestamptz,
    email_checked   boolean     NOT NULL DEFAULT false,
    resends         smallint    NOT NULL DEFAULT 0,
    name            text        NOT NULL,
    email           text        NOT NULL,
    phone           text        NOT NULL,
    city            text        NOT NULL,
    experience      numeric(4, 1) NOT NULL,               -- total years
    details         jsonb       NOT NULL DEFAULT '{}',    -- the fields the owner asked for
    answers         jsonb       NOT NULL DEFAULT '[]',    -- [{"q", "a"}] to the owner's questions
    status          text        NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'shortlisted', 'invited', 'interviewed',
                                                                         'selected', 'hired', 'not_selected', 'withdrawn')),
    rating          smallint    CHECK (rating BETWEEN 1 AND 5),
    notes           text        NOT NULL DEFAULT '',      -- private to the owner
    seen_at         timestamptz,                          -- the owner opened it
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (job_id, seq)
);
CREATE INDEX job_applications_job_idx ON job_applications (job_id, id DESC);
-- One application per email for each job; only confirmed ones count.
CREATE UNIQUE INDEX job_applications_email_idx ON job_applications (job_id, lower(email)) WHERE confirmed_at IS NOT NULL;
CREATE INDEX job_applications_unconfirmed_idx ON job_applications (created_at) WHERE confirmed_at IS NULL;

-- What happened to an application, for the owner's history. The applicant sees
-- only the statuses (jobs.applicant_timeline).
CREATE TABLE job_events (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id  bigint      NOT NULL REFERENCES job_applications (id) ON DELETE CASCADE,
    kind            text        NOT NULL,                 -- status, message, interview, answer
    status          text        NOT NULL DEFAULT '',
    detail          text        NOT NULL DEFAULT '',
    by_owner        boolean     NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX job_events_application_idx ON job_events (application_id, id);

CREATE TABLE job_interviews (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id  bigint      NOT NULL REFERENCES job_applications (id) ON DELETE CASCADE,
    starts_at       timestamptz NOT NULL,
    utc_offset      smallint    NOT NULL,
    kind            text        NOT NULL CHECK (kind IN ('in_person', 'phone', 'video')),
    place           text        NOT NULL DEFAULT '',
    link            text        NOT NULL DEFAULT '',
    note            text        NOT NULL DEFAULT '',
    response        text        CHECK (response IN ('coming', 'cannot', 'other_time')),
    responded_at    timestamptz,
    cancelled_at    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX job_interviews_application_idx ON job_interviews (application_id, id DESC);

-- "Report this job": one per visitor (a hash of their address) and job.
CREATE TABLE job_reports (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id          bigint      NOT NULL REFERENCES job_posts (id) ON DELETE CASCADE,
    visitor         text        NOT NULL,
    reason          text        NOT NULL,
    details         text        NOT NULL DEFAULT '',
    reviewed_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (job_id, visitor)
);

-- Publishing a job on Basic costs credits, like events and invitations.
ALTER TABLE credit_entries DROP CONSTRAINT credit_entries_reason_check;
ALTER TABLE credit_entries ADD CONSTRAINT credit_entries_reason_check
    CHECK (reason IN ('event', 'invitation', 'job', 'grant', 'purchase'));
