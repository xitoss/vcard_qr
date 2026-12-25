-- More event details (events.py, docs/IMPROVEMENTS.md R2).
-- kind: in_person, online or both. venue: the venue's name; place stays the address.
-- agenda: [{"time", "title"}]; info: {"dress_code", "bring", "parking"}; questions: [{"text", "required"}], the owner's
-- own questions for guests; contact: {"name", "email", "phone", "whatsapp"}; profile_id: one of the owner's profiles.
ALTER TABLE events ADD COLUMN kind text NOT NULL DEFAULT 'in_person' CHECK (kind IN ('in_person', 'online', 'both'));
ALTER TABLE events ADD COLUMN venue text NOT NULL DEFAULT '';
ALTER TABLE events ADD COLUMN price text NOT NULL DEFAULT '';
ALTER TABLE events ADD COLUMN agenda jsonb NOT NULL DEFAULT '[]';
ALTER TABLE events ADD COLUMN info jsonb NOT NULL DEFAULT '{}';
ALTER TABLE events ADD COLUMN questions jsonb NOT NULL DEFAULT '[]';
ALTER TABLE events ADD COLUMN phone_required boolean NOT NULL DEFAULT false;
ALTER TABLE events ADD COLUMN contact jsonb NOT NULL DEFAULT '{}';
ALTER TABLE events ADD COLUMN profile_id bigint REFERENCES profiles (id) ON DELETE SET NULL;
UPDATE events SET kind = CASE WHEN online_url <> '' AND place <> '' THEN 'both' WHEN online_url <> '' THEN 'online' ELSE 'in_person' END;

-- answers: [{"q", "a"}], the questions as they were when the guest joined.
ALTER TABLE event_guests ADD COLUMN answers jsonb NOT NULL DEFAULT '[]';

-- pass_hash: SHA-256 of the guest's own link to their event card (/e/pass?t=...); its QR code can be used at the door.
ALTER TABLE event_guests ADD COLUMN pass_hash text UNIQUE;

-- Premium designs: {"accent": a profile theme, "layout": banner | split | minimal}, and the owner's logo (PNG).
ALTER TABLE events ADD COLUMN design jsonb NOT NULL DEFAULT '{}';
ALTER TABLE events ADD COLUMN logo bytea;
