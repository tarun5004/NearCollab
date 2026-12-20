"""Provider adapters for connecting a public Instagram profile or YouTube channel."""

from base64 import urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
import os
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from app.features.identity.domain import SignInError, social_profile

PROVIDERS = {"instagram": "Instagram", "youtube": "YouTube"}


@dataclass(frozen=True)
class Configuration:
    client: str
    secret: str
    callback: str
    graph_version: str


def configuration(provider: str) -> Configuration | None:
    if provider not in PROVIDERS:
        return None
    origin = os.getenv("SOCIAL_CONNECT_ORIGIN", "").rstrip("/")
    prefix = provider.upper()
    client, secret = (os.getenv(f"{prefix}_{key}", "") for key in ("CLIENT_ID", "CLIENT_SECRET"))
    graph_version = os.getenv("INSTAGRAM_GRAPH_VERSION", "v25.0")
    try:
        target = urlsplit(origin)
        secure = target.scheme == "https" or (target.scheme == "http" and target.hostname in {"localhost", "127.0.0.1"})
        valid = secure and target.hostname and not (target.path or target.query or target.fragment or target.username)
    except ValueError:
        return None
    if not (valid and client and secret and (provider != "instagram" or re.fullmatch(r"v\d+\.\d+", graph_version))):
        return None
    return Configuration(client, secret, f"{origin}/account/social/{provider}/callback", graph_version)


def authorization_url(provider: str, config: Configuration, state: str, verifier: str) -> str:
    params = {"client_id": config.client, "redirect_uri": config.callback, "response_type": "code", "state": state}
    if provider == "instagram":
        url = "https://www.instagram.com/oauth/authorize"
        params.update(scope="instagram_business_basic", enable_fb_login="0", force_authentication="1")
    else:
        url = "https://accounts.google.com/o/oauth2/v2/auth"
        challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
        params.update(scope="https://www.googleapis.com/auth/youtube.readonly", code_challenge=challenge,
                      code_challenge_method="S256", prompt="select_account")
    return f"{url}?{urlencode(params)}"


def provider_json(url: str, *, form=None, token: str = ""):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=urlencode(form).encode() if form is not None else None, headers=headers)
    with urlopen(request, timeout=8) as response:
        return json.load(response)


def exchange(provider: str, config: Configuration, code: str, verifier: str) -> tuple[str, str]:
    form = {"client_id": config.client, "client_secret": config.secret, "redirect_uri": config.callback,
            "grant_type": "authorization_code", "code": code}
    try:
        if provider == "instagram":
            result = provider_json("https://api.instagram.com/oauth/access_token", form=form)
            result = result.get("data", [result])[0]
            profile = provider_json(
                f"https://graph.instagram.com/{config.graph_version}/me?fields=user_id,username",
                token=result["access_token"],
            )
            identifier = str(profile["user_id"])
            if not re.fullmatch(r"[0-9]{1,40}", identifier) or not profile["username"]:
                raise ValueError
            link = social_profile(profile["username"], "Instagram", required=True)
        else:
            form["code_verifier"] = verifier
            result = provider_json("https://oauth2.googleapis.com/token", form=form)
            channels = provider_json(
                "https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
                token=result["access_token"],
            ).get("items", [])
            if len(channels) != 1:
                raise SignInError("Choose a Google account that owns one YouTube channel, then try again.")
            identifier = channels[0]["id"]
            link = social_profile(f"https://www.youtube.com/channel/{identifier}", "YouTube")
    except SignInError:
        raise
    except (OSError, AttributeError, KeyError, TypeError, ValueError, IndexError):
        raise SignInError("The provider could not confirm your profile. Try connecting again.") from None
    return identifier, link
