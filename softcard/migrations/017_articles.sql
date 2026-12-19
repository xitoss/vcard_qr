-- Articles, written in the admin panel (admin_articles.py) and shown at /articles.
-- draft is what the editor works on, live is what visitors see (NULL: not published).
-- Both hold {title, slug, description, body (Markdown), cover}.
CREATE TABLE articles (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug          text        UNIQUE,              -- address of the live version
    draft         jsonb       NOT NULL,
    live          jsonb,
    published_at  timestamptz,                     -- first time
    updated_at    timestamptz,                     -- last real change of the live version
    saved_at      timestamptz NOT NULL DEFAULT now(),
    saved_by      bigint      REFERENCES admins (id) ON DELETE SET NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- Every address an article was ever published at: earlier ones lead to the current one.
CREATE TABLE article_addresses (
    slug        text   PRIMARY KEY,
    article_id  bigint NOT NULL REFERENCES articles (id) ON DELETE CASCADE
);

-- Pictures. The name holds the size: <random>-<width>x<height>
CREATE TABLE article_images (
    name        text        PRIMARY KEY,
    article_id  bigint      NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
    image       bytea       NOT NULL,              -- WebP
    preview     bytea       NOT NULL,              -- JPEG, 1200 x 630, for link previews and the overview
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX article_images_article ON article_images (article_id, created_at);
