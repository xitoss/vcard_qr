-- Profiles whose owner wants them to appear in search engines. Off at first.
ALTER TABLE profiles ADD COLUMN listed boolean NOT NULL DEFAULT false;

-- For /sitemap.xml
CREATE INDEX profiles_listed ON profiles (updated_at DESC) WHERE listed;
