CREATE TABLE social_connections (
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    provider text NOT NULL CHECK (provider IN ('instagram', 'youtube')),
    provider_id text NOT NULL,
    profile_url text NOT NULL,
    connected_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, provider)
);

CREATE TABLE social_connection_attempts (
    state_digest text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    session_digest text NOT NULL,
    provider text NOT NULL CHECK (provider IN ('instagram', 'youtube')),
    verifier text NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '10 minutes'
);
CREATE INDEX social_connection_attempts_expiry ON social_connection_attempts (expires_at);
