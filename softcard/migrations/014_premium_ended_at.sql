-- When the owner's Premium ended (NULL while Premium, or if it never was):
-- custom addresses keep working for some weeks after that (softcard/addresses.py).
ALTER TABLE profiles ADD COLUMN premium_ended_at timestamptz;
