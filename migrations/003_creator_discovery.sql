CREATE TABLE creator_profiles (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    display_name text NOT NULL CHECK (char_length(display_name) BETWEEN 2 AND 80),
    locality text NOT NULL,
    service_center geography(Point, 4326) NOT NULL,
    travel_km smallint NOT NULL CHECK (travel_km BETWEEN 1 AND 50),
    niches text NOT NULL,
    languages text NOT NULL,
    video_rate_paise integer NOT NULL CHECK (video_rate_paise > 0),
    post_rate_paise integer CHECK (post_rate_paise >= video_rate_paise),
    available_from date NOT NULL,
    available_until date NOT NULL CHECK (available_until >= available_from),
    published boolean NOT NULL DEFAULT false,
    search_document tsvector GENERATED ALWAYS AS (
        to_tsvector('simple', display_name || ' ' || niches || ' ' || languages)
    ) STORED
);
CREATE INDEX creator_profiles_discoverable_location
    ON creator_profiles USING gist (service_center) WHERE published;
CREATE INDEX creator_profiles_discoverable_text
    ON creator_profiles USING gin (search_document) WHERE published;

CREATE TABLE portfolio_items (
    creator_id uuid NOT NULL REFERENCES creator_profiles (user_id) ON DELETE CASCADE,
    position smallint NOT NULL CHECK (position BETWEEN 1 AND 5),
    work_url text NOT NULL CHECK (work_url LIKE 'https://%'),
    PRIMARY KEY (creator_id, position)
);
