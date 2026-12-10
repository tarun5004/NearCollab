ALTER TABLE creator_profiles ADD COLUMN avatar_url text;

CREATE TABLE saved_creators (
    business_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    creator_id uuid NOT NULL REFERENCES creator_profiles (user_id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (business_id, creator_id)
);
