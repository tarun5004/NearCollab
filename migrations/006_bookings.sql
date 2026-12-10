CREATE TABLE bookings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id uuid NOT NULL REFERENCES campaigns (id) ON DELETE CASCADE,
    invite_id uuid NOT NULL REFERENCES campaign_invites (id) ON DELETE CASCADE,
    business_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    creator_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'awaiting_payment' CHECK (status IN (
        'awaiting_payment', 'confirmed', 'draft_review', 'revision_requested',
        'approved', 'delivered', 'completed', 'cancelled', 'disputed'
    )),
    slot_expires_at timestamptz NOT NULL,
    confirmed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_activity_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX bookings_one_active_slot ON bookings (campaign_id) WHERE status <> 'cancelled';
CREATE INDEX bookings_by_business ON bookings (business_id, created_at DESC);
CREATE INDEX bookings_by_creator ON bookings (creator_id, created_at DESC);

CREATE TABLE terms_snapshots (
    booking_id uuid PRIMARY KEY REFERENCES bookings (id) ON DELETE CASCADE,
    project_title text NOT NULL,
    business_name text NOT NULL,
    creator_name text NOT NULL,
    locality text NOT NULL,
    shoot_date date NOT NULL,
    timezone text NOT NULL,
    posting text NOT NULL CHECK (posting IN ('create', 'post')),
    deliverables text NOT NULL,
    payout_paise integer NOT NULL CHECK (payout_paise > 0),
    platform_fee_paise integer NOT NULL CHECK (platform_fee_paise >= 0),
    revisions smallint NOT NULL CHECK (revisions BETWEEN 0 AND 5),
    usage_rights text NOT NULL,
    review_days smallint NOT NULL CHECK (review_days BETWEEN 1 AND 14),
    cancellation_policy text NOT NULL,
    release_condition text NOT NULL,
    policy_version text NOT NULL
);

CREATE TABLE messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 2000),
    sent_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_by_booking ON messages (booking_id, id DESC);

CREATE TABLE deliverables (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('draft', 'file', 'live')),
    version smallint NOT NULL CHECK (version >= 1),
    asset bytea,
    live_url text,
    review text NOT NULL DEFAULT 'pending' CHECK (review IN ('pending', 'revision_requested', 'approved', 'accepted')),
    review_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    review_due_at timestamptz,
    CHECK ((kind = 'live' AND live_url IS NOT NULL AND asset IS NULL) OR
           (kind IN ('draft', 'file') AND live_url IS NULL AND asset IS NOT NULL)),
    UNIQUE (booking_id, kind, version)
);

CREATE TABLE disputes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    opened_by uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('issue', 'cancellation')),
    description text NOT NULL CHECK (char_length(description) BETWEEN 3 AND 2000),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    previous_booking_status text NOT NULL,
    opened_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX disputes_one_open_per_booking ON disputes (booking_id) WHERE status = 'open';

CREATE TABLE reviews (
    booking_id uuid PRIMARY KEY REFERENCES bookings (id) ON DELETE CASCADE,
    rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body text NOT NULL CHECK (char_length(body) BETWEEN 3 AND 1000),
    created_at timestamptz NOT NULL DEFAULT now()
);
