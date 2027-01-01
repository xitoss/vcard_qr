-- Sharing an alive profile (plan W.7): its own QR design, and the link preview picture.

ALTER TABLE alive_profiles
    ADD COLUMN qr_design jsonb NOT NULL DEFAULT '{}',   -- colours, shapes and logo of the alive QR code (qr_design.py)
    ADD COLUMN preview   bytea;                         -- the link preview picture (1200 x 630 JPEG), made by the creator
