import hashlib
import hmac
import logging
import os
import secrets
import smtplib

from psycopg import OperationalError
from psycopg_pool import PoolTimeout, TooManyRequests

from app.db.connection import connect
from app.features.identity import google, social_provider, infrastructure as store
from app.features.identity.domain import CodeDeliveryUnavailable, ROLES, SignInError, normalize_email, profile_name, social_profile

logger = logging.getLogger(__name__)


def _otp_digest(value: str) -> str:
    secret = os.environ["OTP_SECRET"]
    if len(secret) < 32:
        raise ValueError("OTP_SECRET must contain at least 32 characters")
    return hmac.digest(secret.encode(), value.encode(), "sha256").hex()


def _session_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def request_code(email: str, client: str) -> str:
    email = normalize_email(email)
    challenge = secrets.token_urlsafe(24)
    code = f"{secrets.randbelow(1_000_000):06d}"
    stage = "database"
    try:
        with connect() as connection:
            store.reserve_challenge(
                connection, email, challenge, _otp_digest(f"{challenge}:{code}"), _otp_digest(f"client:{client}")
            )
            stage = "smtp"
            store.send_code(email, code)
            stage = "commit"
    except SignInError:
        raise
    except (KeyError, ValueError, OSError, OperationalError, PoolTimeout, TooManyRequests) as error:
        if isinstance(error, (KeyError, ValueError)):
            stage = "configuration"
        smtp_status = error.smtp_code if isinstance(error, smtplib.SMTPResponseException) else None
        logger.warning("OTP request failed stage=%s error=%s smtp_status=%s", stage, type(error).__name__, smtp_status)
        raise CodeDeliveryUnavailable("Code delivery is unavailable right now. Try again shortly.") from None
    return challenge


def pending_challenge(challenge: str):
    if challenge:
        with connect() as connection:
            return store.load_challenge(connection, challenge)
    return None


def verify_code(challenge: str, code: str):
    token = secrets.token_urlsafe(32)
    with connect() as connection:
        pending = store.load_challenge(connection, challenge, lock=True)
        if pending is None or pending["attempts_left"] == 0:
            return None
        if not hmac.compare_digest(pending["digest"], _otp_digest(f"{challenge}:{code}")):
            store.record_failure(connection, challenge)
            return None
        user = store.create_session(connection, pending["email"], challenge, _session_digest(token))
    return token, user


def current_user(token: str):
    if token:
        with connect() as connection:
            return store.load_user(connection, _session_digest(token))
    return None


def begin_google_sign_in(config: tuple[str, str, str]) -> tuple[str, str]:
    state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    with connect() as connection:
        store.store_google_attempt(connection, _session_digest(state), _session_digest(browser), nonce, verifier)
    client, _, callback = config
    return browser, google.authorization_url(client, callback, state=state, nonce=nonce, verifier=verifier)


def finish_google_sign_in(config: tuple[str, str, str], browser: str, state: str, code: str):
    with connect() as connection:
        attempt = store.consume_google_attempt(connection, _session_digest(state), _session_digest(browser))
    if not attempt:
        raise SignInError("Google sign-in expired. Start again.")
    if not code:
        raise SignInError("Google sign-in was cancelled. Try again or use email.")

    claims = google.claims(config, code, attempt["verifier"])
    if claims.get("nonce") != attempt["nonce"]:
        raise SignInError("Google sign-in could not be verified. Start again.")
    subject, email = claims.get("sub"), claims.get("email")
    if not isinstance(subject, str) or not subject or not isinstance(email, str):
        raise SignInError("Google did not provide a verified email. Use an email code.")
    email = normalize_email(email)
    if claims.get("email_verified") is not True or not (email.endswith("@gmail.com") or claims.get("hd")):
        raise SignInError("Verify this email with an email code to continue.")
    token = secrets.token_urlsafe(32)
    with connect() as connection:
        user = store.google_user(connection, subject, email)
        store.store_session(connection, user["id"], _session_digest(token))
    return token, user


def choose_role(user_id, role: str) -> None:
    if role not in ROLES:
        raise SignInError("Choose Business / Shop or Creator.")
    with connect() as connection:
        store.update_role(connection, user_id, role)


def sign_out(token: str) -> None:
    if token:
        with connect() as connection:
            store.delete_session(connection, _session_digest(token))


def preview_enabled() -> bool:
    return os.getenv("DEMO_SIGN_IN") == "1" and os.getenv("PAYMENTS_MODE") == "sandbox"


def preview_directory():
    if not preview_enabled():
        return []
    with connect() as connection:
        return store.preview_directory(connection)


def preview_session(role: str, slug: str = "") -> str | None:
    if not preview_enabled() or role not in ROLES:
        return None
    token = secrets.token_urlsafe(32)
    with connect() as connection:
        account = store.preview_account(connection, role, slug or role)
        if account is None:
            return None
        store.store_session(connection, account["user_id"], _session_digest(token))
    return token


def account_details(user_id):
    with connect() as connection:
        return store.account_details(connection, user_id)


def complete_account_setup(user, fields):
    creator = user["role"] == "creator"
    details = {
        "full_name": profile_name(fields["full_name"], "your full name", 100),
        "locality": profile_name(fields["locality"], "your city or locality", 120),
        "specialty": profile_name(fields["specialty"], "what you do", 120),
        "business_name": "" if creator else profile_name(fields["business_name"], "your business name", 80),
        "shop_area": "" if creator else profile_name(fields["shop_area"], "your shop or service area", 120),
        "instagram": social_profile(fields["instagram"], "Instagram", required=creator),
        "tiktok": social_profile(fields["tiktok"], "TikTok") if creator else "",
        "youtube": social_profile(fields["youtube"], "YouTube"),
    }
    with connect() as connection:
        store.save_account_details(connection, user["id"], details)


def public_social_links(user_id):
    with connect() as connection:
        return store.social_connections(connection, user_id)


def begin_social_connection(user_id, session, provider, config):
    state, verifier = (secrets.token_urlsafe(32) for _ in range(2))
    with connect() as connection:
        store.store_social_attempt(connection, user_id, _session_digest(session), provider, _session_digest(state), verifier)
    return social_provider.authorization_url(provider, config, state, verifier)


def finish_social_connection(user_id, session, provider, config, state, code):
    with connect() as connection:
        attempt = store.consume_social_attempt(connection, user_id, _session_digest(session), provider, _session_digest(state))
    if not attempt:
        raise SignInError("This connection request expired. Start again.")
    if not code:
        raise SignInError("Connection cancelled. You can start again whenever you’re ready.")
    identifier, url = social_provider.exchange(provider, config, code, attempt["verifier"])
    with connect() as connection:
        store.save_social_connection(connection, user_id, provider, identifier, url)


def disconnect_social(user_id, provider):
    with connect() as connection:
        store.delete_social_connection(connection, user_id, provider)
