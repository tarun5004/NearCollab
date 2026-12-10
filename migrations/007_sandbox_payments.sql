CREATE TABLE payment_orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid UNIQUE NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    provider_order_id text UNIQUE NOT NULL,
    provider_payment_id text UNIQUE,
    amount_paise integer NOT NULL CHECK (amount_paise > 0),
    currency text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'captured', 'failed', 'refund_pending', 'refunded')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE payment_events (
    provider_event_id uuid PRIMARY KEY,
    order_id uuid NOT NULL REFERENCES payment_orders (id) ON DELETE CASCADE,
    event_type text NOT NULL,
    payload_digest text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE payouts (
    booking_id uuid PRIMARY KEY REFERENCES bookings (id) ON DELETE CASCADE,
    provider_ref text UNIQUE NOT NULL,
    amount_paise integer NOT NULL CHECK (amount_paise > 0),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'settled', 'failed')),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE refunds (
    order_id uuid PRIMARY KEY REFERENCES payment_orders (id) ON DELETE CASCADE,
    provider_ref text UNIQUE NOT NULL,
    amount_paise integer NOT NULL CHECK (amount_paise > 0),
    reason text NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'settled')),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    actor text NOT NULL,
    action text NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now()
);
