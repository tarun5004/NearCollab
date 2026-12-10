CREATE TABLE preview_accounts (
    role text PRIMARY KEY CHECK (role IN ('business', 'creator')),
    user_id uuid NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE
);

ALTER TABLE portfolio_items DROP CONSTRAINT portfolio_items_work_url_check;
ALTER TABLE portfolio_items ADD CHECK (work_url LIKE 'https://%' OR work_url LIKE '/static/demo/%');
ALTER TABLE creator_profiles ADD COLUMN is_demo boolean NOT NULL DEFAULT false;
ALTER TABLE business_profiles ADD COLUMN demo_art boolean NOT NULL DEFAULT false;
