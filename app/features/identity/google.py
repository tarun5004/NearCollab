"""Google's OpenID Connect endpoints and token verification."""

from base64 import urlsafe_b64encode
from functools import partial
from hashlib import sha256
import json
import os
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from google.auth import exceptions
from google.auth.transport.urllib3 import Request as GoogleRequest
from google.oauth2 import id_token

from app.features.identity.domain import SignInError


def configuration() -> tuple[str, str, str] | None:
    client, secret, callback = (
        os.getenv(key, "") for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI")
    )
    try:
        target = urlsplit(callback)
    except ValueError:
        return None
    allowed_scheme = target.scheme == "https" or (
        target.scheme == "http" and target.hostname in {"localhost", "127.0.0.1"}
    )
    if (client and secret and allowed_scheme and target.hostname and not target.username
            and target.path == "/sign-in/google-callback" and not (target.query or target.fragment)):
        return client, secret, callback
    return None


def authorization_url(client: str, callback: str, *, state: str, nonce: str, verifier: str) -> str:
    challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": client, "redirect_uri": callback, "response_type": "code", "scope": "openid email",
        "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
    })


def claims(config: tuple[str, str, str], code: str, verifier: str) -> dict:
    client, secret, callback = config
    request = Request("https://oauth2.googleapis.com/token", data=urlencode({
        "client_id": client, "client_secret": secret, "redirect_uri": callback,
        "grant_type": "authorization_code", "code": code, "code_verifier": verifier,
    }).encode())
    try:
        with urlopen(request, timeout=8) as response:
            encoded = json.load(response)["id_token"]
        return id_token.verify_oauth2_token(encoded, partial(GoogleRequest(), timeout=8), audience=client)
    except (OSError, KeyError, TypeError, ValueError, exceptions.GoogleAuthError):
        raise SignInError("Google sign-in could not be verified. Try again or use email.") from None
