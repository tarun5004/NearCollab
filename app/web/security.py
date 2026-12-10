import hmac
import os
import secrets
from typing import Annotated

from fastapi import Form, HTTPException, Request, Response

CSRF_COOKIE = "nearcollab_csrf"


def set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, samesite="lax",
        secure=os.getenv("COOKIE_SECURE", "1") == "1",
    )


def csrf_token(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)


def require_csrf(request: Request, csrf: Annotated[str, Form()]) -> None:
    verify_csrf(request, csrf)


def verify_csrf(request: Request, csrf: str) -> None:
    cookie = request.cookies.get(CSRF_COOKIE)
    if not cookie or not hmac.compare_digest(cookie.encode(), csrf.encode()):
        raise HTTPException(403, "This form expired. Reload the page and try again.")
