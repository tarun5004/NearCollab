ALTER TABLE notifications ADD COLUMN category text NOT NULL DEFAULT 'offers'
    CHECK (category IN ('offers', 'bookings', 'feedback', 'payouts'));

ALTER TABLE outbox_events ADD COLUMN discarded_at timestamptz;

CREATE TABLE notification_preferences (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    email_categories text[] NOT NULL CHECK (email_categories <@ ARRAY['offers', 'bookings', 'feedback', 'payouts']::text[]),
    locality text
);
