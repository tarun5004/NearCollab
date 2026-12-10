import re

ROLES = ("business", "creator")
RESEND_SECONDS = 30
SESSION_SECONDS = 7 * 24 * 60 * 60
EMAIL_PATTERN = re.compile(r"[a-z0-9.!#$%&'*+/=?^_{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+")


class SignInError(ValueError):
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
