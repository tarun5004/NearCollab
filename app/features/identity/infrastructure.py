import os
import smtplib
import ssl
from email.message import EmailMessage

from app.features.identity.domain import RESEND_SECONDS, SESSION_SECONDS, SignInError


def send_code(email: str, code: str) -> None:
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = email
    message["Subject"] = "Your NearCollab sign-in code"
    message.set_content(f"Your NearCollab sign-in code is {code}. It expires in 10 minutes.")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=5) as smtp:
        if os.getenv("SMTP_STARTTLS", "1") == "1":
            smtp.starttls(context=ssl.create_default_context())
        if username := os.getenv("SMTP_USERNAME"):
            smtp.login(username, os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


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
    connection.execute("DELETE FROM user_sessions WHERE expires_at <= now()")
    connection.execute(
        "INSERT INTO user_sessions VALUES (%s, %s, now() + %s * interval '1 second')",
        (digest, user["id"], SESSION_SECONDS),
    )
    return user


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
