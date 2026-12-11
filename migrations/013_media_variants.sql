ALTER TABLE feed_posts ADD COLUMN purpose text NOT NULL DEFAULT 'post' CHECK (purpose IN ('post', 'avatar'));
ALTER TABLE feed_posts ADD COLUMN processing_at timestamptz;
ALTER TABLE feed_posts ADD COLUMN lease_token uuid;
ALTER TABLE feed_posts ADD COLUMN lease_until timestamptz;
ALTER TABLE feed_posts ADD COLUMN processing_error text;

CREATE INDEX feed_video_queue ON feed_posts (processing_at, id)
WHERE processing_at IS NOT NULL AND published_at IS NULL AND processing_error IS NULL;
DROP INDEX feed_posts_published;
CREATE INDEX feed_posts_published ON feed_posts (published_at DESC, id DESC)
WHERE published_at IS NOT NULL AND purpose = 'post';
