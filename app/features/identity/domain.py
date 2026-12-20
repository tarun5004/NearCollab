import re
from urllib.parse import urlsplit

ROLES = ("business", "creator")
RESEND_SECONDS = 30
SESSION_SECONDS = 7 * 24 * 60 * 60
EMAIL_PATTERN = re.compile(r"[a-z0-9.!#$%&'*+/=?^_{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+")


class SignInError(ValueError):
    pass


class CodeDeliveryUnavailable(SignInError):
    pass


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    local = value.partition("@")[0]
    if (
        len(value) > 254 or len(local) > 64 or not EMAIL_PATTERN.fullmatch(value)
        or local.startswith(".") or local.endswith(".") or ".." in local
    ):
        raise SignInError("Enter a valid email address.")
    return value


def profile_name(value: str, label: str, maximum: int) -> str:
    value = " ".join(value.split())
    if not 2 <= len(value) <= maximum or any(ord(char) < 32 for char in value):
        raise SignInError(f"Enter {label} between 2 and {maximum} characters.")
    return value


def social_profile(value: str, platform: str, *, required: bool = False) -> str:
    value = value.strip()
    if not value:
        if required:
            raise SignInError("Creators need an Instagram profile.")
        return ""
    host, handle_pattern = {
        "Instagram": ("instagram.com", r"[A-Za-z0-9._]{1,30}"),
        "TikTok": ("tiktok.com", r"@[A-Za-z0-9._]{1,24}"),
        "YouTube": ("youtube.com", r"(?:@[A-Za-z0-9._-]{3,30}|channel/UC[A-Za-z0-9_-]{22})"),
    }[platform]
    if value.startswith("@"):
        value = value[1:] if platform == "Instagram" else value
    elif "://" in value:
        try:
            url = urlsplit(value)
            if url.scheme != "https" or url.netloc.lower() not in (host, "www." + host):
                raise ValueError
            value = url.path.strip("/")
        except ValueError:
            raise SignInError(f"Enter a valid {platform} profile URL or @handle.") from None
    if not re.fullmatch(handle_pattern, value) or value.lower() in {"accounts", "explore", "direct", "reels"}:
        raise SignInError(f"Enter a valid {platform} profile URL or @handle.")
    return f"https://www.{host}/{value}"
