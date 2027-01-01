-- Wish cards become motion posters (plan X.11): each card has a design (a key of wish_designs.DESIGNS) and a theme
-- (its number in that design's themes). The palette, the cover and the photo are gone. Cards made before keep
-- opening: an empty design is the occasion's first design (wishes.design_of), theme 0.
ALTER TABLE wishes ADD COLUMN design text NOT NULL DEFAULT '';
ALTER TABLE wishes ADD COLUMN theme smallint NOT NULL DEFAULT 0;
ALTER TABLE wishes DROP COLUMN palette;
ALTER TABLE wishes DROP COLUMN cover;
ALTER TABLE wishes DROP COLUMN photo;
