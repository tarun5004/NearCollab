ALTER TABLE users ADD COLUMN requires_profile_setup boolean NOT NULL DEFAULT false;

CREATE TABLE account_details (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    full_name text NOT NULL CHECK (char_length(full_name) BETWEEN 2 AND 100),
    locality text NOT NULL CHECK (char_length(locality) BETWEEN 2 AND 120),
    specialty text NOT NULL CHECK (char_length(specialty) BETWEEN 2 AND 120),
    shop_area text NOT NULL DEFAULT '',
    instagram text NOT NULL DEFAULT '',
    tiktok text NOT NULL DEFAULT '',
    youtube text NOT NULL DEFAULT '',
    completed_at timestamptz NOT NULL DEFAULT now()
);
