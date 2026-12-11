from app.features.identity.domain import RESEND_SECONDS, SESSION_SECONDS, SignInError
from app.mail import send_mail


def send_code(email: str, code: str) -> None:
    send_mail(email, "Your NearCollab sign-in code", f"Your NearCollab sign-in code is {code}. It expires in 10 minutes.")


def reserve_challenge(connection, email: str, challenge: str, digest: str, client: str) -> None:
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"otp:{client}",))
    recent = connection.execute(
        """
        SELECT count(*) AS count FROM email_otp_requests
        WHERE client_digest = %s AND sent_at > now() - interval '15 minutes'
        """,
        (client,),
    ).fetchone()
    if recent["count"] >= 10:
        raise SignInError("Too many requests. Try again in a few minutes.")
    connection.execute("DELETE FROM email_otp_requests WHERE sent_at <= now() - interval '15 minutes'")
    connection.execute("DELETE FROM email_otp_challenges WHERE expires_at <= now()")
    row = connection.execute(
        """
        INSERT INTO email_otp_challenges (email, id, digest) VALUES (%s, %s, %s)
        ON CONFLICT (email) DO UPDATE
            SET id = excluded.id, digest = excluded.digest, expires_at = excluded.expires_at,
                attempts_left = excluded.attempts_left, sent_at = excluded.sent_at
            WHERE email_otp_challenges.sent_at <= now() - %s * interval '1 second'
        RETURNING id
        """,
        (email, challenge, digest, RESEND_SECONDS),
    ).fetchone()
    if not row:
        raise SignInError("Wait 30 seconds before requesting another code.")
    connection.execute("INSERT INTO email_otp_requests (client_digest) VALUES (%s)", (client,))


def load_challenge(connection, challenge: str, *, lock: bool = False):
    query = """
        SELECT email, digest, attempts_left,
               ceil(extract(epoch FROM sent_at + %s * interval '1 second' - now()))::int AS retry_after
        FROM email_otp_challenges WHERE id = %s AND expires_at > now()
    """
    if lock:
        query += " FOR UPDATE"
    return connection.execute(query, (RESEND_SECONDS, challenge)).fetchone()


def record_failure(connection, challenge: str) -> None:
    connection.execute(
        "UPDATE email_otp_challenges SET attempts_left = attempts_left - 1 WHERE id = %s", (challenge,)
    )


def create_session(connection, email: str, challenge: str, digest: str):
    connection.execute("UPDATE email_otp_challenges SET attempts_left = 0 WHERE id = %s", (challenge,))
    connection.execute("INSERT INTO users (email) VALUES (%s) ON CONFLICT (email) DO NOTHING", (email,))
    user = connection.execute("SELECT id, email, role FROM users WHERE email = %s", (email,)).fetchone()
    store_session(connection, user["id"], digest)
    return user


def store_session(connection, user_id, digest):
    connection.execute("DELETE FROM user_sessions WHERE expires_at <= now()")
    connection.execute(
        "INSERT INTO user_sessions VALUES (%s, %s, now() + %s * interval '1 second')",
        (digest, user_id, SESSION_SECONDS),
    )


def load_user(connection, digest: str):
    return connection.execute(
        """
        SELECT users.id, users.email, users.role FROM user_sessions
        JOIN users ON users.id = user_sessions.user_id
        WHERE user_sessions.digest = %s AND user_sessions.expires_at > now()
        """,
        (digest,),
    ).fetchone()


def update_role(connection, user_id, role: str) -> None:
    connection.execute("UPDATE users SET role = %s WHERE id = %s AND role IS NULL", (role, user_id))


def delete_session(connection, digest: str) -> None:
    connection.execute("DELETE FROM user_sessions WHERE digest = %s", (digest,))


def store_google_attempt(connection, state, browser, nonce, verifier):
    connection.execute("DELETE FROM google_sign_in_attempts WHERE expires_at <= now()")
    connection.execute(
        "INSERT INTO google_sign_in_attempts (state, browser, nonce, verifier) VALUES (%s, %s, %s, %s)",
        (state, browser, nonce, verifier),
    )


def consume_google_attempt(connection, state, browser):
    return connection.execute(
        """
        DELETE FROM google_sign_in_attempts WHERE state = %s AND browser = %s AND expires_at > now()
        RETURNING nonce, verifier
        """,
        (state, browser),
    ).fetchone()


def google_user(connection, subject, email):
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"google:{subject}",))
    linked = connection.execute(
        "SELECT u.id, u.email, u.role FROM google_identities g JOIN users u ON u.id = g.user_id WHERE g.subject = %s",
        (subject,),
    ).fetchone()
    if linked:
        return linked
    connection.execute("INSERT INTO users (email) VALUES (%s) ON CONFLICT (email) DO NOTHING", (email,))
    user = connection.execute(
        """
        SELECT u.id, u.email, u.role FROM users u
        WHERE u.email = %s AND NOT EXISTS (SELECT 1 FROM preview_accounts p WHERE p.user_id = u.id)
        FOR UPDATE
        """,
        (email,),
    ).fetchone()
    if user and connection.execute(
        "INSERT INTO google_identities (subject, user_id) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING subject",
        (subject, user["id"]),
    ).fetchone():
        return user
    raise SignInError("This email cannot be linked to Google. Sign in with an email code.")


def preview_account(connection, role, slug):
    return connection.execute(
        "SELECT user_id FROM preview_accounts WHERE role = %s AND slug = %s", (role, slug)
    ).fetchone()


def preview_directory(connection):
    return connection.execute(
        """
        SELECT a.slug, a.role, coalesce(p.display_name, b.business_name) AS name,
               coalesce(p.locality, d.locality) AS locality, p.avatar_url,
               coalesce(p.niches, d.category) AS specialty, d.owner_name
        FROM preview_accounts a
        LEFT JOIN creator_profiles p ON p.user_id = a.user_id
        LEFT JOIN business_profiles b ON b.user_id = a.user_id
        LEFT JOIN demo_business_details d ON d.business_id = b.user_id
        WHERE p.user_id IS NOT NULL OR b.user_id IS NOT NULL
        ORDER BY a.role, name
        """
    ).fetchall()
