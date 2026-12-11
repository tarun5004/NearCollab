CREATE TABLE google_sign_in_attempts (
    state text PRIMARY KEY,
    browser text NOT NULL UNIQUE,
    nonce text NOT NULL,
    verifier text NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '10 minutes'
);
CREATE INDEX google_sign_in_attempts_expiry ON google_sign_in_attempts (expires_at);

CREATE TABLE google_identities (
    subject text PRIMARY KEY,
    user_id uuid NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE
);
