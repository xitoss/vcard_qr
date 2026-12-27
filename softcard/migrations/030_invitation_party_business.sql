-- Invitations, step 3: House party and Business.
ALTER TABLE invitations DROP CONSTRAINT IF EXISTS invitations_kind_check;
ALTER TABLE invitations ADD CONSTRAINT invitations_kind_check
    CHECK (kind IN ('wedding', 'engagement', 'birthday', 'house_party', 'business'));
-- Business invitations also ask for the guest's company and job title, and, if the host wants, dietary needs and a
-- vehicle number. Empty for the other types.
ALTER TABLE invitation_replies
    ADD COLUMN company   text NOT NULL DEFAULT '',
    ADD COLUMN job_title text NOT NULL DEFAULT '',
    ADD COLUMN diet      text NOT NULL DEFAULT '',
    ADD COLUMN vehicle   text NOT NULL DEFAULT '';
