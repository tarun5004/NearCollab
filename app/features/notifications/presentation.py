from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException, Request

from app.features.identity.presentation import redirect, viewer
from app.features.notifications import application as notifications
from app.features.notifications.domain import ACTIONS, CATEGORIES
from app.localities import LOCALITIES
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()
CSRF = [Depends(require_csrf)]


def page(request, user, screen, **context):
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "notifications.html",
        {"screen": screen, "user": user, "csrf": token, "categories": CATEGORIES, **context},
        headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


@router.get("/notifications")
def inbox(request: Request, category: str = "all"):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    if category != "all" and category not in CATEGORIES:
        return redirect("/notifications")
    rows = notifications.inbox(user["id"], category)
    for row in rows:
        row["local_time"] = row["created_at"].astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b, %I:%M %p")
    return page(request, user, "inbox", rows=rows, category=category, actions=ACTIONS)


@router.post("/notifications/{notification_id}", dependencies=CSRF)
def open_notification(request: Request, notification_id: UUID):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    item = notifications.open_notification(user["id"], notification_id)
    if item is None:
        raise HTTPException(404, "Notification not found.")
    return redirect(item["href"])


@router.get("/account/settings")
def settings(request: Request):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    return page(
        request, user, "settings", preferences=notifications.preferences(user["id"]),
        localities=LOCALITIES,
    )


@router.post("/account/settings", dependencies=CSRF)
def save_settings(
    request: Request, locality: Annotated[str, Form()] = "",
    email_categories: Annotated[list[str] | None, Form()] = None,
):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    try:
        notifications.save_preferences(user["id"], email_categories or [], locality)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return redirect("/account/settings?saved=1")


@router.get("/account/tour")
def tour(request: Request):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    return page(request, user, "tour")
