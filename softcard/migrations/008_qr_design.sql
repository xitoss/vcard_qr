-- Custom QR code design for a profile (Premium): colours, module and eye
-- shapes, and an optional logo (a small PNG data URL). Validated by
-- softcard/qr_design.py. Kept when the owner's Premium ends; the plain code
-- is shown until Premium starts again.

ALTER TABLE profiles ADD COLUMN qr_design jsonb NOT NULL DEFAULT '{}'::jsonb;
