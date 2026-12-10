CREATE TABLE business_profiles (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    business_name text NOT NULL CHECK (char_length(business_name) BETWEEN 2 AND 80)
);

CREATE TABLE campaigns (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    business_id uuid NOT NULL REFERENCES business_profiles (user_id) ON DELETE CASCADE,
    goal text NOT NULL,
    locality text NOT NULL,
    shoot_date date NOT NULL,
    budget_paise integer NOT NULL CHECK (budget_paise > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX campaigns_by_owner ON campaigns (business_id, created_at DESC);

CREATE TABLE campaign_invites (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id uuid NOT NULL REFERENCES campaigns (id) ON DELETE CASCADE,
    creator_id uuid NOT NULL REFERENCES creator_profiles (user_id) ON DELETE CASCADE,
    posting text NOT NULL CHECK (posting IN ('create', 'post')),
    deliverables text NOT NULL,
    payout_paise integer NOT NULL CHECK (payout_paise > 0),
    revisions smallint NOT NULL CHECK (revisions BETWEEN 0 AND 5),
    usage_rights text NOT NULL,
    review_days smallint NOT NULL CHECK (review_days BETWEEN 1 AND 14),
    status text NOT NULL DEFAULT 'sent' CHECK (status IN ('sent', 'interested', 'declined', 'expired')),
    sent_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    responded_at timestamptz,
    UNIQUE (campaign_id, creator_id)
);
CREATE INDEX campaign_invites_by_creator ON campaign_invites (creator_id, sent_at DESC);

CREATE TABLE notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recipient_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    message text NOT NULL,
    href text NOT NULL CHECK (href LIKE '/%' AND href NOT LIKE '//%'),
    created_at timestamptz NOT NULL DEFAULT now(),
    read_at timestamptz
);
CREATE INDEX notifications_by_recipient ON notifications (recipient_id, created_at DESC);

CREATE TABLE outbox_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    notification_id uuid NOT NULL UNIQUE REFERENCES notifications (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    sent_at timestamptz,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    attempts integer NOT NULL DEFAULT 0
);
CREATE INDEX outbox_ready ON outbox_events (next_attempt_at) WHERE sent_at IS NULL;
