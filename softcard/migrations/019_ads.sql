-- Google AdSense, managed in the admin panel (ads.py). Every save adds a row:
-- the newest one is in use, the older ones show who changed what. No row: no ads.
CREATE TABLE ad_settings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    data        jsonb       NOT NULL,                     -- {"on": bool, "publisher": "pub-...", "units": {place: id}}
    admin_id    bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
