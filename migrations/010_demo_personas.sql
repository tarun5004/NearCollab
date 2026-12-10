ALTER TABLE preview_accounts ADD COLUMN slug text;
UPDATE preview_accounts SET slug = role;
ALTER TABLE preview_accounts ALTER COLUMN slug SET NOT NULL;
ALTER TABLE preview_accounts DROP CONSTRAINT preview_accounts_pkey;
ALTER TABLE preview_accounts ADD PRIMARY KEY (slug);

CREATE TABLE demo_creator_details (
    creator_id uuid PRIMARY KEY REFERENCES creator_profiles (user_id) ON DELETE CASCADE,
    bio text NOT NULL,
    instagram text NOT NULL UNIQUE,
    followers integer NOT NULL CHECK (followers >= 0),
    average_views integer NOT NULL CHECK (average_views >= 0),
    audience_city text NOT NULL,
    observed_on date NOT NULL,
    sample_title text NOT NULL,
    sample_brief text NOT NULL
);

CREATE TABLE demo_business_details (
    business_id uuid PRIMARY KEY REFERENCES business_profiles (user_id) ON DELETE CASCADE,
    owner_name text NOT NULL,
    category text NOT NULL,
    locality text NOT NULL,
    objective text NOT NULL,
    typical_budget integer NOT NULL CHECK (typical_budget > 0)
);
