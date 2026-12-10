from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.features.identity.presentation import redirect, viewer
from app.features.payments import application as payments
from app.features.payments.domain import PaymentError
from app.features.payments.infrastructure import sandbox_ready
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()
CSRF = [Depends(require_csrf)]


def render_checkout(request, booking_id, user, error="", status=200):
    result = payments.checkout(booking_id, user["id"])
    if result is None:
        raise HTTPException(404, "Checkout not found.")
    booking, order = result
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "checkout.html",
        {"booking": booking, "order": order, "sandbox": sandbox_ready(), "csrf": token, "error": error},
        status_code=status, headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


@router.get("/checkout/{booking_id}")
def checkout(request: Request, booking_id: UUID):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    return render_checkout(request, booking_id, user)


@router.post("/checkout/{booking_id}", dependencies=CSRF)
def start_payment(request: Request, booking_id: UUID):
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    try:
        payments.begin_checkout(booking_id, user["id"])
    except LookupError as error:
        raise HTTPException(404, "Checkout not found.") from error
    except PaymentError as error:
        return render_checkout(request, booking_id, user, str(error), 400)
    return redirect(f"/checkout/{booking_id}")


@router.post("/checkout/{booking_id}/sandbox", dependencies=CSRF)
def sandbox_payment(request: Request, booking_id: UUID, outcome: Annotated[str, Form()]):
    if not sandbox_ready():
        raise HTTPException(404, "Sandbox checkout is unavailable.")
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    try:
        payments.simulate_payment(booking_id, user["id"], outcome)
    except LookupError as error:
        raise HTTPException(404, "Checkout not found.") from error
    except PaymentError as error:
        return render_checkout(request, booking_id, user, str(error), 400)
    return redirect(f"/checkout/{booking_id}")


@router.post("/payouts/{booking_id}/sandbox", dependencies=CSRF)
def sandbox_payout(request: Request, booking_id: UUID, outcome: Annotated[str, Form()]):
    if not sandbox_ready():
        raise HTTPException(404, "Sandbox payouts are unavailable.")
    user = viewer(request)
    if user is None:
        return redirect("/sign-in")
    try:
        payments.simulate_payout(booking_id, user["id"], outcome)
    except LookupError as error:
        raise HTTPException(404, "Payout not found.") from error
    except PaymentError as error:
        raise HTTPException(409, str(error)) from error
    return redirect(f"/bookings/{booking_id}?tab=details")


@router.post("/webhooks/payments/sandbox")
async def sandbox_webhook(request: Request):
    if not sandbox_ready():
        raise HTTPException(404, "Sandbox payments are unavailable.")
    body = await request.body()
    if len(body) > 16384:
        raise HTTPException(413, "Provider event exceeds the allowed size.")
    try:
        applied = await run_in_threadpool(payments.receive_event, body, request.headers.get("x-nearcollab-signature", ""))
    except PermissionError as error:
        raise HTTPException(401, "Invalid event signature.") from error
    except PaymentError as error:
        raise HTTPException(409, str(error)) from error
    return {"applied": applied}
