CREATE TABLE feed_posts (
    id uuid PRIMARY KEY,
    author_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    caption text NOT NULL CHECK (char_length(caption) <= 2200),
    media_type text NOT NULL CHECK (media_type IN ('image/jpeg', 'image/png', 'image/webp', 'video/mp4', 'video/quicktime')),
    media_size integer NOT NULL CHECK (media_size BETWEEN 1 AND 26214400),
    expires_at timestamptz NOT NULL DEFAULT now() + interval '20 minutes',
    published_at timestamptz
);
CREATE INDEX feed_posts_published ON feed_posts (published_at DESC, id DESC) WHERE published_at IS NOT NULL;
CREATE INDEX feed_posts_pending ON feed_posts (author_id, expires_at) WHERE published_at IS NULL;

-- Local development transport. AWS stores bytes in its private media bucket.
CREATE TABLE feed_local_media (
    post_id uuid PRIMARY KEY REFERENCES feed_posts (id) ON DELETE CASCADE,
    content bytea NOT NULL
);
