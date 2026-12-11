import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.features.feed import application as feed
from app.features.feed.domain import FeedError
from app.features.identity.presentation import redirect, viewer
from app.web.security import CSRF_COOKIE, csrf_token, set_cookie, verify_csrf
from app.web.views import templates

router = APIRouter()
PRIVATE = {"Cache-Control": "private, no-store"}


class UploadSelection(BaseModel):
    caption: str = Field(max_length=2200)
    media_type: str = Field(max_length=32)
    size: int
    purpose: Literal["post", "avatar"] = "post"


def require_member(request: Request):
    user = viewer(request)
    if user is None:
        raise HTTPException(401, "Sign in to use the community feed.")
    return user


def require_feed_csrf(request: Request, x_csrf_token: Annotated[str, Header()] = ""):
    verify_csrf(request, x_csrf_token)


@router.get("/feed")
def index(request: Request, before: datetime | None = None, post: UUID | None = None):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    if (before is None) != (post is None) or before and before.utcoffset() is None:
        raise HTTPException(422, "Invalid feed page.")
    posts, has_more = feed.feed_page((before, post) if before else None)
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "feed.html",
        {"user": user, "csrf": token, "posts": posts, "has_more": has_more, "older": before is not None},
        headers=PRIVATE,
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


def run_action(action, *args):
    try:
        return action(*args)
    except LookupError as error:
        raise HTTPException(404, "Post or upload unavailable.") from error
    except FeedError as error:
        raise HTTPException(400, str(error)) from error


@router.post("/feed/uploads", dependencies=[Depends(require_feed_csrf)], status_code=201)
def start_upload(selection: UploadSelection, user=Depends(require_member)):
    if selection.purpose == "avatar" and user["role"] != "creator":
        raise HTTPException(403, "Only creators can add a creator profile photo.")
    return run_action(feed.reserve_upload, user["id"], selection.caption, selection.media_type, selection.size, selection.purpose)


@router.put("/feed/uploads/{post_id}/bytes", dependencies=[Depends(require_feed_csrf)], status_code=204)
async def local_bytes(post_id: UUID, request: Request, user=Depends(require_member)):
    size = await run_in_threadpool(run_action, feed.pending_local_size, post_id, user["id"])
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > size:
            raise HTTPException(413, "The file exceeds its requested upload size.")
        content.extend(chunk)
    await run_in_threadpool(run_action, feed.stage_local, post_id, user["id"], bytes(content))
    return Response(status_code=204)


@router.post("/feed/uploads/{post_id}/publish", dependencies=[Depends(require_feed_csrf)], status_code=204)
def publish(post_id: UUID, user=Depends(require_member)):
    published = run_action(feed.publish, post_id, user["id"])
    return Response(status_code=204 if published else 202)


@router.get("/feed/uploads/{post_id}")
def status(post_id: UUID, user=Depends(require_member)):
    return JSONResponse(run_action(feed.upload_status, post_id, user["id"]), headers=PRIVATE)


@router.get("/feed/media/{post_id}")
def media(post_id: UUID, request: Request, user=Depends(require_member)):
    return media_response(request, *run_action(feed.display_media, post_id))


@router.get("/creator/avatar/{post_id}")
def avatar(post_id: UUID, request: Request):
    user = viewer(request)
    try:
        media = feed.display_media(post_id, user["id"] if user else None, avatar=True)
    except LookupError as error:
        raise HTTPException(404, "Photo unavailable.") from error
    return media_response(request, *media)


def media_response(request, media_type, content):
    if isinstance(content, str):
        return RedirectResponse(content, headers=PRIVATE)
    headers = {**PRIVATE, "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
    byte_range = request.headers.get("range")
    if not byte_range:
        return Response(content, media_type=media_type, headers=headers)
    match = re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})", byte_range)
    size = len(content)
    if match and any(match.groups()):
        first, last = match.groups()
        start = int(first) if first else max(0, size - int(last))
        end = min(size - 1, int(last)) if first and last else size - 1
        if start <= end:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            return Response(content[start:end + 1], 206, headers, media_type=media_type)
    return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
