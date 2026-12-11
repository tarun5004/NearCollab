from datetime import date
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from psycopg import OperationalError
from pydantic import ValidationError

from app.features.creators import application as creators
from app.features.creators.domain import BUDGET_OPTIONS, RADIUS_OPTIONS, Profile, Search
from app.features.identity.presentation import redirect, viewer
from app.localities import DEFAULT_LOCALITY, LOCALITIES
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()


def campaign_url(creator_id, filters: Search) -> str:
    settings = {
        "creator": creator_id, "locality": filters.locality,
        "budget": filters.budget, "shoot_date": filters.shoot_date,
        "posting": filters.format if filters.format != "either" else None,
    }
    values = urlencode({key: value for key, value in settings.items() if value is not None})
    return f"/campaigns/new?{values}"


def search_url(filters: Search, **changes) -> str:
    values = filters.model_dump(mode="json", exclude_none=True)
    return f"/discover?{urlencode({**values, **changes})}"


@router.get("/discover")
def discover(request: Request, filters: Annotated[Search, Query()]):
    if filters.locality not in LOCALITIES:
        return redirect(search_url(filters, locality=DEFAULT_LOCALITY))
    error = ""
    matches, cursor = [], None
    status = 200
    try:
        matches, cursor = creators.find_creators(filters, filters.after)
    except OperationalError:
        error, status = "Creator search is temporarily unavailable. Try again shortly.", 503
    except ValueError as invalid_page:
        error, status = str(invalid_page), 400
    expanded = next((radius for radius in RADIUS_OPTIONS if radius > filters.radius), None)
    user = viewer(request)
    business = user if user and user["role"] == "business" else None
    token = csrf_token(request) if business else None
    saved = {item["user_id"] for item in creators.saved_creators(business["id"])} if business else set()
    for match in matches:
        match["campaign_url"] = campaign_url(match["user_id"], filters)
    response = templates.TemplateResponse(
        request, "discovery.html",
        {
            "filters": filters, "localities": LOCALITIES, "matches": matches, "error": error,
            "radius_options": sorted({*RADIUS_OPTIONS, filters.radius}),
            "budget_options": sorted({*BUDGET_OPTIONS, *([filters.budget] if filters.budget else [])}),
            "next_url": search_url(filters, after=cursor) if cursor else None,
            "expand_url": search_url(filters, radius=expanded) if expanded else None,
            "expanded": expanded, "save_token": token, "saved": saved,
            "return_query": request.url.query, "viewer_role": user["role"] if user else None, "user": user,
        },
        status_code=status, headers={"Cache-Control": "private, no-store"},
    )
    if token:
        set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


def profile_screen(request: Request, profile, error: str = "", status: int = 200, user_id=None):
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "creator-profile.html",
        {"csrf": token, "profile": profile or {}, "localities": LOCALITIES, "error": error,
         "public_profile_url": f"/creators/{user_id}" if user_id and profile and profile["published"] else None},
        status_code=status, headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


def require_creator(request: Request):
    user = viewer(request)
    if user and user["role"] != "creator":
        raise HTTPException(403, "This page is for creator accounts.")
    return user


@router.get("/creator/profile")
def edit_profile(request: Request, user=Depends(require_creator)):
    if not user:
        return redirect("/sign-in")
    return profile_screen(request, creators.get_profile(user["id"]), user_id=user["id"])


@router.post("/creator/profile", dependencies=[Depends(require_csrf)])
def save_profile(
    request: Request,
    display_name: Annotated[str, Form()],
    locality: Annotated[str, Form()],
    travel_km: Annotated[int, Form()],
    niches: Annotated[str, Form()],
    languages: Annotated[str, Form()],
    video_rate: Annotated[int, Form()],
    available_from: Annotated[date, Form()],
    available_until: Annotated[date, Form()],
    post_rate: Annotated[int | None, Form()] = None,
    avatar_url: Annotated[str | None, Form()] = None,
    portfolio: Annotated[list[str] | None, Form()] = None,
    published: Annotated[bool, Form()] = False,
    user=Depends(require_creator),
):
    if not user:
        return redirect("/sign-in")
    submitted = {
        "display_name": display_name, "locality": locality, "travel_km": travel_km,
        "niches": niches, "languages": languages, "video_rate": video_rate, "post_rate": post_rate,
        "available_from": available_from, "available_until": available_until, "avatar_url": avatar_url,
        "portfolio": [url.strip() for url in (portfolio or []) if url.strip()], "published": published,
    }
    try:
        profile = Profile.model_validate(submitted)
    except ValidationError as error:
        message = error.errors(include_url=False, include_context=False, include_input=False)[0]["msg"]
        return profile_screen(request, submitted, message.removeprefix("Value error, "), 400)
    creators.update_profile(user["id"], profile)
    return redirect("/creator/profile?saved=1")


@router.get("/saved-creators")
def saved_creators(request: Request):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if user["role"] != "business":
        raise HTTPException(403, "Saved creators are available to businesses.")
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "saved-creators.html", {"creators": creators.saved_creators(user["id"]), "csrf": token},
        headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


@router.post("/saved-creators/{creator_id}", dependencies=[Depends(require_csrf)])
def update_saved(
    request: Request, creator_id: UUID, action: Annotated[str, Form()],
    return_query: Annotated[str, Form(max_length=1000)] = "",
):
    user = viewer(request)
    if not user:
        return redirect("/sign-in")
    if user["role"] != "business":
        raise HTTPException(403, "Saved creators are available to businesses.")
    if action not in ("save", "remove"):
        raise HTTPException(422, "Choose Save or Remove.")
    creators.set_saved(user["id"], creator_id, action == "save")
    if return_query and not any(c in return_query for c in ("\r", "\n", "#")):
        return redirect(f"/discover?{return_query}")
    return redirect("/saved-creators")


@router.get("/creators/{creator_id}")
def creator_portfolio(request: Request, creator_id: UUID):
    creator = creators.public_profile(creator_id)
    if creator is None:
        raise HTTPException(404, "Creator not found.")
    user = viewer(request)
    next_url = campaign_url(creator_id, Search(locality=creator["locality"]))
    return templates.TemplateResponse(
        request, "creator-public.html",
        {"creator": creator, "invite_url": next_url if not user or user["role"] == "business" else None},
        headers={"Cache-Control": "private, no-store"},
    )
