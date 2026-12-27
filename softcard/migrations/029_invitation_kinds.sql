-- Invitations, step 2: Engagement and Birthday join Wedding.
ALTER TABLE invitations DROP CONSTRAINT IF EXISTS invitations_kind_check;
ALTER TABLE invitations ADD CONSTRAINT invitations_kind_check CHECK (kind IN ('wedding', 'engagement', 'birthday'));
-- "Made with Softcard" now simply follows the plan: shown on Basic, never on Premium.
ALTER TABLE invitations DROP COLUMN IF EXISTS branding;
