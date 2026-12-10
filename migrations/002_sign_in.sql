CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL UNIQUE,
    email_verified_at timestamptz NOT NULL DEFAULT now(),
    role text CHECK (role IN ('business', 'creator'))
);

CREATE TABLE email_otp_challenges (
    email text PRIMARY KEY,
    id text NOT NULL UNIQUE,
    digest text NOT NULL,
    sent_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL DEFAULT now() + interval '10 minutes',
    attempts_left smallint NOT NULL DEFAULT 5 CHECK (attempts_left BETWEEN 0 AND 5)
);

CREATE TABLE email_otp_requests (
    client_digest text NOT NULL,
    sent_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX email_otp_requests_by_client ON email_otp_requests (client_digest, sent_at);
CREATE INDEX email_otp_requests_by_time ON email_otp_requests (sent_at);

CREATE TABLE user_sessions (
    digest text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX user_sessions_by_expiry ON user_sessions (expires_at);
