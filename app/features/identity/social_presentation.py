from fastapi import APIRouter, Depends, HTTPException, Request

from app.features.identity import application as identity, social_provider
from app.features.identity.domain import SignInError
from app.features.identity.presentation import CSRF, SESSION, redirect, screen, viewer

router = APIRouter()


def social_page(request, user, *, status=200, error=""):
    return screen(
        request, "social", status, user=user, error=error,
        linked=identity.public_social_links(user["id"]),
        providers={key: (label, bool(social_provider.configuration(key))) for key, label in social_provider.PROVIDERS.items()},
        manual=identity.account_details(user["id"]) or {},
    )


@router.get("/account/social")
def social_accounts(request: Request):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    return social_page(request, user) if user["role"] else redirect("/sign-in/role")


@router.post("/account/social/{provider}/connect", dependencies=CSRF)
def connect_social(request: Request, provider: str):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if not user["role"]:
        return redirect("/sign-in/role")
    if provider not in social_provider.PROVIDERS:
        raise HTTPException(404)
    config = social_provider.configuration(provider)
    if not config:
        return social_page(request, user, status=503, error="Direct connection is unavailable. You can still add a public profile link.")
    response = redirect(identity.begin_social_connection(user["id"], request.cookies[SESSION], provider, config))
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.get("/account/social/{provider}/callback")
def social_callback(request: Request, provider: str, state: str = "", code: str = ""):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if not user["role"]:
        return redirect("/sign-in/role")
    config = social_provider.configuration(provider)
    try:
        if not config or not 20 <= len(state) <= 128 or len(code) > 2048:
            raise SignInError("This connection request expired. Start again.")
        identity.finish_social_connection(user["id"], request.cookies[SESSION], provider, config, state, code)
        response = redirect("/account/social?updated=1")
    except SignInError as error:
        response = social_page(request, user, status=400, error=str(error))
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.post("/account/social/{provider}/disconnect", dependencies=CSRF)
def disconnect_social(request: Request, provider: str):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if not user["role"]:
        return redirect("/sign-in/role")
    if provider not in social_provider.PROVIDERS:
        raise HTTPException(404)
    identity.disconnect_social(user["id"], provider)
    return redirect("/account/social?updated=1")
