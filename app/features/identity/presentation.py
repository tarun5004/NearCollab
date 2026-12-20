from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from psycopg import OperationalError

from app.features.identity import application as identity
from app.features.identity import google
from app.features.identity.domain import CodeDeliveryUnavailable, SESSION_SECONDS, SignInError
from app.features.workspace.application import load_workspace
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()
SESSION = "nearcollab_session"
CHALLENGE = "nearcollab_otp"
CONTINUE = "nearcollab_continue"
GOOGLE_BROWSER = "nearcollab_google"
SIGNUP = "nearcollab_signup"
CONTINUE_ROLES = {"/creator/profile": "creator", "/campaigns/new": "business"}
CSRF = [Depends(require_csrf)]
SETUP_PATH = "/account/setup"
SETUP_ACCESS = frozenset({
    SETUP_PATH, "/account/social", "/account", "/notifications", "/discover", "/sign-out", "/create-account", "/sign-in",
})


def needs_setup(user) -> bool:
    return bool(user and user["requires_profile_setup"] and not user["completed_at"])


def viewer(request: Request):
    user = identity.current_user(request.cookies.get(SESSION, ""))
    path = request.url.path
    if needs_setup(user) and path not in SETUP_ACCESS and not path.startswith(("/sign-in/", "/account/social/")):
        destination = SETUP_PATH if user["role"] else "/sign-in/role"
        if path.startswith("/api/") or "application/json" in request.headers.get("accept", ""):
            raise HTTPException(403, "Complete your profile setup before using this feature.")
        raise HTTPException(303, headers={"Location": destination, "Cache-Control": "no-store"})
    return user


def redirect(path: str):
    return RedirectResponse(path, status_code=303, headers={"Cache-Control": "no-store"})



def continuation(request: Request) -> str:
    target = request.query_params.get("next", request.cookies.get(CONTINUE, ""))
    if not target.startswith("/") or target.startswith("//") or len(target) > 600:
        return ""
    if any(ord(char) < 32 or char == "\\" for char in target):
        return ""
    parts = urlsplit(target)
    return target if parts.path in CONTINUE_ROLES and not parts.fragment else ""


def continue_after_sign_in(request: Request, role: str, *, new_account: bool = False, destination_default="/account"):
    target = continuation(request)
    needed_role = CONTINUE_ROLES[urlsplit(target).path] if target else ""
    if role == needed_role:
        destination = target
    elif needed_role:
        destination = f"/account?requires={needed_role}"
    elif new_account and role == "creator":
        destination = "/creator/profile"
    else:
        destination = destination_default
    response = redirect(destination)
    response.delete_cookie(CONTINUE)
    return response


def screen(request: Request, step: str, status_code: int = 200, **context):
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request,
        {"account": "workspace.html", "setup": "account-setup.html", "social": "social-accounts.html"}.get(step, "sign-in.html"),
        {"step": step, "csrf": token, "preview": identity.preview_enabled(),
         "google_available": step == "email" and google.configuration() is not None,
         "intent_role": CONTINUE_ROLES.get(urlsplit(continuation(request)).path), **context},
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    if "next" in request.query_params:
        target = continuation(request)
        if target:
            set_cookie(response, CONTINUE, target, 1800)
        else:
            response.delete_cookie(CONTINUE)
    return response


@router.get("/sign-in")
@router.get("/create-account", name="create_account")
def sign_in(request: Request):
    user = viewer(request)
    if user:
        if user["role"]:
            if needs_setup(user):
                return redirect(SETUP_PATH)
            return continue_after_sign_in(request, user["role"], destination_default="/feed")
        response = redirect("/sign-in/role")
        if target := continuation(request):
            set_cookie(response, CONTINUE, target, 1800)
        return response
    return screen(request, "email", creating=request.url.path == "/create-account")


def send(request: Request, email: str, pending=None, *, creating=False):
    try:
        challenge = identity.request_code(email, request.client.host if request.client else "unknown")
    except SignInError as error:
        status = 503 if isinstance(error, CodeDeliveryUnavailable) else 400
        if pending:
            return screen(request, "otp", status, pending=pending, error=str(error), creating=creating)
        return screen(request, "email", status, email=email, error=str(error), creating=creating)
    response = redirect("/sign-in/verify")
    set_cookie(response, CHALLENGE, challenge, 600)
    remember_signup(response, creating)
    return response


@router.post("/sign-in", dependencies=CSRF)
@router.post("/create-account", dependencies=CSRF, name="request_account_code")
def request_code(request: Request, email: Annotated[str, Form(max_length=254)]):
    if viewer(request):
        return redirect("/sign-in")
    return send(request, email, creating=request.url.path == "/create-account")


def signed_in(request: Request, token: str, user):
    if not user["role"]:
        response = redirect("/sign-in/role")
    elif needs_setup(user):
        response = redirect(SETUP_PATH)
    else:
        response = continue_after_sign_in(request, user["role"], destination_default="/feed")
    set_cookie(response, SESSION, token, SESSION_SECONDS)
    response.delete_cookie(CHALLENGE)
    response.delete_cookie(SIGNUP)
    return response


def remember_signup(response, creating: bool):
    if creating:
        set_cookie(response, SIGNUP, "1", 600)
    else:
        response.delete_cookie(SIGNUP)


@router.post("/sign-in/google", dependencies=CSRF)
def start_google(request: Request, creating: Annotated[bool, Form()] = False):
    if not (config := google.configuration()):
        return screen(request, "email", 503, creating=creating, error="Google sign-in is unavailable. Use email to continue.")
    try:
        if viewer(request):
            return redirect("/sign-in")
        browser, authorization = identity.begin_google_sign_in(config)
    except OperationalError:
        return screen(request, "email", 503, creating=creating, error="Sign-in is temporarily unavailable. Try again shortly.")
    response = redirect(authorization)
    response.headers["Referrer-Policy"] = "no-referrer"
    set_cookie(response, GOOGLE_BROWSER, browser, 600)
    remember_signup(response, creating)
    return response


@router.get("/sign-in/google-callback")
def google_callback(request: Request, state: str = "", code: str = ""):
    browser = request.cookies.get(GOOGLE_BROWSER, "")
    creating = request.cookies.get(SIGNUP) == "1"
    config = google.configuration()
    try:
        if config is None or not browser or not state or len(state) > 128 or len(code) > 2048:
            raise SignInError("Google sign-in expired. Start again.")
        if viewer(request):
            response = redirect("/sign-in")
        else:
            token, user = identity.finish_google_sign_in(config, browser, state, code)
            response = signed_in(request, token, user)
    except SignInError as error:
        response = screen(request, "email", 400, creating=creating, error=str(error))
    except OperationalError:
        response = screen(request, "email", 503, creating=creating, error="Sign-in is temporarily unavailable. Try again shortly.")
    response.delete_cookie(GOOGLE_BROWSER)
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.get("/sign-in/verify")
def otp_form(request: Request):
    if viewer(request):
        return redirect("/sign-in")
    pending = identity.pending_challenge(request.cookies.get(CHALLENGE, ""))
    creating = request.cookies.get(SIGNUP) == "1"
    if pending:
        return screen(request, "otp", pending=pending, creating=creating)
    return redirect("/create-account" if creating else "/sign-in")


@router.post("/sign-in/verify", dependencies=CSRF)
def check_code(request: Request, code: Annotated[str, Form(max_length=6)]):
    if viewer(request):
        return redirect("/sign-in")
    challenge = request.cookies.get(CHALLENGE, "")
    if challenge and len(code) == 6 and code.isascii() and code.isdecimal():
        verified = identity.verify_code(challenge, code)
        if verified:
            token, user = verified
            return signed_in(request, token, user)
    pending = identity.pending_challenge(challenge)
    creating = request.cookies.get(SIGNUP) == "1"
    if pending is None:
        return screen(request, "email", 400, creating=creating, error="This code expired. Request a new one.")
    message = "That code doesn’t match. Try again." if pending["attempts_left"] else "Request a new code to continue."
    return screen(request, "otp", 400, pending=pending, creating=creating, error=message)


@router.post("/sign-in/resend", dependencies=CSRF)
def resend_code(request: Request):
    if viewer(request):
        return redirect("/sign-in")
    pending = identity.pending_challenge(request.cookies.get(CHALLENGE, ""))
    creating = request.cookies.get(SIGNUP) == "1"
    if pending:
        return send(request, pending["email"], pending, creating=creating)
    return redirect("/create-account" if creating else "/sign-in")


@router.get("/sign-in/role")
def role_form(request: Request):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    if user["role"]:
        return redirect(SETUP_PATH if needs_setup(user) else "/account")
    return screen(request, "role")


@router.post("/sign-in/role", dependencies=CSRF)
def select_role(request: Request, role: Annotated[str, Form()]):
    user = viewer(request)
    if user is None or user["role"]:
        return redirect("/sign-in")
    try:
        identity.choose_role(user["id"], role)
    except SignInError as error:
        return screen(request, "role", 400, error=str(error))
    return redirect(SETUP_PATH)


@router.get(SETUP_PATH)
def profile_setup(request: Request):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if not user["role"]:
        return redirect("/sign-in/role")
    fields = identity.account_details(user["id"]) or {}
    linked = identity.public_social_links(user["id"])
    for provider, url in linked.items():
        fields[provider] = fields.get(provider) or url
    return screen(request, "setup", user=user, fields=fields)


@router.post(SETUP_PATH, dependencies=CSRF)
def save_profile_setup(
    request: Request,
    full_name: Annotated[str, Form(max_length=100)],
    locality: Annotated[str, Form(max_length=120)],
    specialty: Annotated[str, Form(max_length=120)],
    business_name: Annotated[str, Form(max_length=80)] = "",
    shop_area: Annotated[str, Form(max_length=120)] = "",
    instagram: Annotated[str, Form(max_length=240)] = "",
    tiktok: Annotated[str, Form(max_length=240)] = "",
    youtube: Annotated[str, Form(max_length=240)] = "",
):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if not user["role"]:
        return redirect("/sign-in/role")
    fields = dict(full_name=full_name, locality=locality, specialty=specialty, business_name=business_name,
                  shop_area=shop_area, instagram=instagram, tiktok=tiktok, youtube=youtube)
    try:
        identity.complete_account_setup(user, fields)
    except SignInError as error:
        return screen(request, "setup", 400, user=user, fields=fields, error=str(error))
    if user["completed_at"]:
        return redirect(f"{SETUP_PATH}?saved=1")
    return continue_after_sign_in(request, user["role"], new_account=True)


@router.get("/account")
def account(request: Request):
    user = viewer(request)
    if user is None or user["role"] is None:
        return redirect("/sign-in")
    return screen(request, "account", user=user, **load_workspace(user))


@router.get("/sign-out")
def confirm_sign_out(request: Request):
    if viewer(request) is None:
        return redirect("/")
    return screen(request, "signout")


@router.post("/sign-out", dependencies=CSRF)
def sign_out(request: Request):
    identity.sign_out(request.cookies.get(SESSION, ""))
    response = redirect("/")
    response.delete_cookie(SESSION)
    response.delete_cookie(CSRF_COOKIE)
    response.delete_cookie(CONTINUE)
    response.delete_cookie(GOOGLE_BROWSER)
    response.delete_cookie(SIGNUP)
    return response


@router.get("/sign-in/demo")
def demo_directory(request: Request):
    if not identity.preview_enabled():
        raise HTTPException(404, "Demo accounts unavailable.")
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "demo-directory.html", {"csrf": token, "personas": identity.preview_directory()},
        headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


@router.post("/sign-in/demo", dependencies=CSRF)
def enter_demo(request: Request, role: Annotated[str, Form()], persona: Annotated[str, Form(max_length=80)] = ""):
    if not (token := identity.preview_session(role, persona)):
        raise HTTPException(404, "Demo account unavailable.")
    response = continue_after_sign_in(request, role)
    set_cookie(response, SESSION, token, SESSION_SECONDS)
    response.delete_cookie(CHALLENGE)
    return response
