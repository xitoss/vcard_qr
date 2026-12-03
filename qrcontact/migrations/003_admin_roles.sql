-- Admin roles: manager (everything, including admin accounts), editor (manage
-- users), viewer (read only). Existing admins become managers.
ALTER TABLE admins ADD COLUMN role text NOT NULL DEFAULT 'manager'
    CONSTRAINT admins_role_check CHECK (role IN ('manager', 'editor', 'viewer'));
ALTER TABLE admins ALTER COLUMN role SET DEFAULT 'viewer';
