import re
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from app.features.bookings import application as bookings
from app.features.bookings.domain import MAX_UPLOAD_BYTES, STATUS_LABELS, UPLOAD_SIZE_LABEL, BookingError
from app.features.identity.presentation import redirect, viewer
from app.features.payments.application import payout_status
from app.features.payments.infrastructure import sandbox_ready
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()
CSRF = [Depends(require_csrf)]
TABS = ("messages", "details", "terms")
ACTION_CONFIRMATIONS = {
    "draft": ({"draft_review"}, "Draft submitted for review."),
    "approve": ({"approved"}, "Draft approved."),
    "revision": ({"revision_requested"}, "Revision request sent."),
    "delivery": ({"approved", "delivered"}, "Delivery submitted."),
    "accepted": ({"delivered"}, "Final file accepted."),
    "review": ({"completed"}, "Review saved."),
}



def page(request, screen, user, status=200, *, template="bookings.html", **context):
    csrf = csrf_token(request)
    response = templates.TemplateResponse(
        request, template,
        {
            "screen": screen, "user": user, "labels": STATUS_LABELS, "csrf": csrf,
            "upload_size": UPLOAD_SIZE_LABEL, **context,
        },
        status_code=status, headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, csrf, 3600)
    return response


def conversations(user_id):
    return [item for item in bookings.list_bookings(user_id) if item["status"] in bookings.CHAT_STATES]


def room_page(request, booking_id, user, status=200, error="", tab="details"):
    result = bookings.booking_room(booking_id, user["id"])
    if result is None:
        raise HTTPException(404, "Booking not found.")
    booking, messages, deliverables, dispute, review = result
    drafts = [item for item in deliverables if item["kind"] == "draft"]
    for item in drafts:
        item["deadline"] = item["review_due_at"].astimezone(ZoneInfo(booking["timezone"])).strftime("%d %b, %I:%M %p IST")
    update = request.query_params.get("updated")
    confirmation = None
    if not error and tab == "details" and update in ACTION_CONFIRMATIONS:
        states, message = ACTION_CONFIRMATIONS[update]
        if booking["status"] in states:
            confirmation = message
    if not error and tab == "messages" and update == "message":
        confirmation = "Message sent."
    if tab == "messages":
        return page(
            request, "conversation", user, status, template="booking-messages.html",
            booking=booking, messages=messages, conversations=conversations(user["id"]),
            message_timezone=ZoneInfo(booking["timezone"]),
            current_draft=drafts[-1] if drafts else None,
            error=error, confirmation=confirmation,
            chat_enabled=booking["status"] in bookings.CHAT_STATES, message_request_id=uuid4(),
        )
    return page(
        request, "room", user, status, booking=booking, messages=messages, deliverables=deliverables,
        current_draft=drafts[-1] if drafts else None, dispute=dispute, review=review, tab=tab if tab in TABS else "details",
        business=booking["business_id"] == user["id"], error=error, confirmation=confirmation,
        payout=payout_status(booking_id, user['id']), sandbox=sandbox_ready(),
    )


@router.get("/bookings")
def booking_list(request: Request, view: str = ""):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    if view == "messages":
        return page(
            request, "inbox", user, template="booking-messages.html",
            conversations=conversations(user["id"]),
        )
    return page(request, "list", user, bookings=bookings.list_bookings(user["id"]))


@router.get("/bookings/{booking_id}")
def room(request: Request, booking_id: UUID, tab: str = "details"):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    return room_page(request, booking_id, user, tab=tab)


@router.post("/bookings/select", dependencies=CSRF)
def book_creator(request: Request, campaign_id: Annotated[UUID, Form()], invite_id: Annotated[UUID, Form()]):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    if user["role"] != "business":
        raise HTTPException(403, "Only the campaign owner can book a creator.")
    try:
        booking_id = bookings.choose_creator(campaign_id, invite_id, user["id"])
    except BookingError:
        return redirect(f"/campaigns/{campaign_id}?booking_unavailable=1")
    return redirect(f"/checkout/{booking_id}")


def mutate(request, booking_id, action, *args, tab="details", feedback="", **kwargs):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    try:
        action(booking_id, user["id"], *args, **kwargs)
    except LookupError as error:
        raise HTTPException(404, "Booking not found.") from error
    except BookingError as error:
        return room_page(request, booking_id, user, 400, error=str(error), tab=tab)
    suffix = f"&updated={feedback}" if feedback else ""
    return redirect(f"/bookings/{booking_id}?tab={tab}{suffix}")


@router.get("/bookings/{booking_id}/messages")
def message_updates(request: Request, booking_id: UUID, after: Annotated[int, Query(ge=0, le=2**63-1)] = 0):
    user = viewer(request)
    if user is None:
        raise HTTPException(401, "Sign in to see booking messages.")
    try:
        messages, more = bookings.recent_messages(booking_id, user["id"], after)
    except LookupError as error:
        raise HTTPException(404, "Conversation unavailable.") from error
    return JSONResponse({"messages": messages, "more": more}, headers={"Cache-Control": "private, no-store"})


@router.post("/bookings/{booking_id}/messages", dependencies=CSRF)
def send_message(
    request: Request, booking_id: UUID, body: Annotated[str, Form()],
    request_id: Annotated[UUID | None, Form()] = None,
):
    if "application/json" not in request.headers.get("accept", ""):
        return mutate(request, booking_id, bookings.send_message, body, request_id, tab="messages", feedback="message")
    user = viewer(request)
    if user is None:
        raise HTTPException(401, "Sign in again to send your message.")
    if request_id is None:
        raise HTTPException(422, "Refresh this conversation before sending a message.")
    try:
        bookings.send_message(booking_id, user["id"], body, request_id)
    except LookupError as error:
        raise HTTPException(404, "Conversation unavailable.") from error
    except BookingError as error:
        raise HTTPException(400, str(error)) from error
    return JSONResponse(
        {"next_request_id": str(uuid4())},
        headers={"Cache-Control": "private, no-store"},
    )


@router.post("/bookings/{booking_id}/drafts", dependencies=CSRF)
def upload_draft(request: Request, booking_id: UUID, video: Annotated[UploadFile, File()]):
    return mutate(request, booking_id, bookings.upload_draft, video.file.read(MAX_UPLOAD_BYTES + 1), feedback="draft")


@router.post("/bookings/{booking_id}/review-draft", dependencies=CSRF)
def review_draft(
    request: Request, booking_id: UUID, draft_id: Annotated[UUID, Form()],
    decision: Annotated[str, Form()], note: Annotated[str, Form()] = "",
):
    if decision not in ("approve", "revision"):
        raise HTTPException(422, "Choose Approve or Request revision.")
    return mutate(request, booking_id, bookings.review_draft, draft_id, decision == "approve", note, feedback=decision)


@router.post("/bookings/{booking_id}/deliver", dependencies=CSRF)
def deliver(
    request: Request, booking_id: UUID,
    video: Annotated[UploadFile | None, File()] = None, live_url: Annotated[str | None, Form()] = None,
):
    content = video.file.read(MAX_UPLOAD_BYTES + 1) if video else None
    return mutate(request, booking_id, bookings.deliver, content=content, live_url=live_url, feedback="delivery")


@router.post("/bookings/{booking_id}/accept-file", dependencies=CSRF)
def accept_file(request: Request, booking_id: UUID):
    return mutate(request, booking_id, bookings.accept_file, feedback="accepted")


@router.post("/bookings/{booking_id}/support", dependencies=CSRF)
def request_support(
    request: Request, booking_id: UUID, kind: Annotated[str, Form()], description: Annotated[str, Form()],
):
    return mutate(request, booking_id, bookings.report_issue, kind, description, tab="details")


@router.post("/bookings/{booking_id}/review", dependencies=CSRF)
def leave_review(request: Request, booking_id: UUID, rating: Annotated[int, Form()], body: Annotated[str, Form()]):
    return mutate(request, booking_id, bookings.leave_review, rating, body, feedback="review")


@router.get("/bookings/{booking_id}/assets/{asset_id}")
def private_asset(request: Request, booking_id: UUID, asset_id: UUID):
    user = viewer(request)
    asset = bookings.load_asset(booking_id, user["id"], asset_id) if user else None
    if asset is None:
        raise HTTPException(404, "Video not found.")
    headers = {"Cache-Control": "private, no-store", "Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff"}
    if not (range_header := request.headers.get("range")):
        return Response(asset, media_type="video/mp4", headers=headers)
    size = len(asset)
    match = re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})", range_header)
    if not match or not any(match.groups()):
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
    start, end = match.groups()
    first = int(start) if start else max(0, size - int(end))
    last = min(size - 1, int(end)) if start and end else size - 1
    if first > last:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
    headers["Content-Range"] = f"bytes {first}-{last}/{size}"
    return Response(asset[first:last + 1], status_code=206, media_type="video/mp4", headers=headers)
