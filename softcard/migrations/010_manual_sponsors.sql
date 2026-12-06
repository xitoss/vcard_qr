-- Sponsors added by hand in the admin panel (for sponsorships arranged
-- outside the website). They go live at once, with no Paddle transaction.
ALTER TABLE sponsors ADD COLUMN added_by bigint REFERENCES admins(id) ON DELETE SET NULL;
ALTER TABLE sponsors ADD COLUMN manual boolean NOT NULL DEFAULT false;
