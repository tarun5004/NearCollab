from uuid import uuid4

from pydantic import ValidationError

from app.db.connection import connect
from app.features.bookings import infrastructure as booking_store
from app.features.notifications.infrastructure import add_notification
from app.features.payments import infrastructure as store
from app.features.payments.domain import PaymentError, ProviderEvent


def checkout(booking_id, user_id):
    with connect() as connection:
        booking = booking_store.room(connection, booking_id, user_id)
        if booking is None or booking["business_id"] != user_id:
            return None
        return booking, store.order(connection, booking_id)


def payout_status(booking_id, user_id):
    with connect() as connection:
        if booking_store.room(connection, booking_id, user_id) is None:
            return None
        return store.payout(connection, booking_id)


def begin_checkout(booking_id, user_id):
    store.signing_key()
    with connect() as connection:
        booking = booking_store.room(connection, booking_id, user_id, lock=True)
        if booking is None or booking["business_id"] != user_id:
            raise LookupError
        purchase = store.order(connection, booking_id, lock=True)
        if purchase and purchase["status"] in ("captured", "refund_pending", "refunded"):
            return purchase
        if booking["status"] != "awaiting_payment" or booking["checkout_expired"]:
            raise PaymentError("Checkout expired. Return to your campaign to reserve a new slot.")
        if purchase is None:
            return store.create_order(connection, booking)
        if purchase["status"] == "failed":
            store.update_order(connection, purchase["id"], "pending")
            purchase["status"] = "pending"
        return purchase


def _payment_event(connection, event, booking, purchase):
    if event.amount != purchase["amount_paise"] or event.currency != purchase["currency"]:
        raise PaymentError("Payment amount or currency does not match the checkout.")
    if purchase["status"] in ("captured", "refund_pending", "refunded"):
        if event.type == "payment.captured" and purchase["provider_payment_id"] != event.reference:
            raise PaymentError("A second capture requires reconciliation.")
        return
    if event.type == "payment.failed":
        store.update_order(connection, purchase["id"], "failed")
        return
    if booking["status"] != "awaiting_payment" or booking["expired"]:
        store.update_order(connection, purchase["id"], "refund_pending", event.reference)
        store.create_refund(connection, purchase, "Capture arrived after the booking slot expired.")
        if booking["status"] == "awaiting_payment":
            booking_store.update_status(connection, booking["id"], "cancelled")
        add_notification(connection, booking["business_id"], "Late capture sent for refund review.", f"/checkout/{booking['id']}", "bookings")
    else:
        store.update_order(connection, purchase["id"], "captured", event.reference)
        store.confirm_booking(connection, booking["id"])
        store.create_payout(connection, booking["id"])
        for recipient in (booking["business_id"], booking["creator_id"]):
            add_notification(connection, recipient, "Payment confirmed. Your booking is ready.", f"/bookings/{booking['id']}", "bookings")


def _payout_event(connection, event, booking, purchase):
    payout = store.payout(connection, booking["id"])
    if payout is None or event.reference != payout["provider_ref"] or event.amount != payout["amount_paise"]:
        raise PaymentError("Payout does not match the booking.")
    if payout["status"] == "settled":
        return
    if booking["status"] != "delivered" or purchase["status"] != "captured":
        raise PaymentError("Payout requires confirmed payment and completed delivery.")
    expected = {
        "payout.processing": {"pending", "failed"},
        "payout.settled": {"processing"},
        "payout.failed": {"processing"},
    }
    if payout["status"] not in expected[event.type]:
        if payout["status"] == event.type.split(".")[1]:
            return
        raise PaymentError("Payout event arrived before its required prior state.")
    status = event.type.split(".")[1]
    store.change_payout(connection, booking["id"], status)
    if status == "settled":
        booking_store.update_status(connection, booking["id"], "completed")
    add_notification(connection, booking["creator_id"], f"Creator payout {status}.", f"/bookings/{booking['id']}?tab=details", "payouts")


def _refund_event(connection, event, booking, purchase):
    refund = store.refund(connection, purchase["id"])
    if refund is None or refund["provider_ref"] != event.reference or refund["amount_paise"] != event.amount:
        raise PaymentError("Refund does not match the approved amount.")
    if purchase["status"] == "refunded":
        return
    if purchase["status"] != "refund_pending":
        raise PaymentError("Refund has not been approved.")
    store.settle_refund(connection, purchase["id"])
    store.update_order(connection, purchase["id"], "refunded")
    booking_store.update_status(connection, booking["id"], "cancelled")
    connection.execute("UPDATE disputes SET status = 'resolved' WHERE booking_id = %s AND status = 'open'", (booking["id"],))
    add_notification(connection, booking["business_id"], "Your sandbox refund was processed.", f"/checkout/{booking['id']}", "bookings")


def receive_event(body: bytes, signature: str) -> bool:
    if not store.authenticated(body, signature):
        raise PermissionError
    try:
        event = ProviderEvent.model_validate_json(body)
    except ValidationError as error:
        raise PaymentError("Invalid provider event.") from error
    with connect() as connection:
        booking, purchase = store.lock_for_event(connection, event.order)
        if not store.record_event(connection, event, purchase, body):
            return False
        if event.type.startswith("payment."):
            _payment_event(connection, event, booking, purchase)
        elif event.type.startswith("payout."):
            _payout_event(connection, event, booking, purchase)
        else:
            _refund_event(connection, event, booking, purchase)
        return True


def _emit(kind, purchase, reference, amount):
    event = ProviderEvent(
        event_id=uuid4(), type=kind, order=purchase["provider_order_id"], reference=reference, amount=amount,
    )
    body = event.model_dump_json().encode()
    return receive_event(body, store.signature(body))


def simulate_payment(booking_id, user_id, outcome):
    if outcome not in ("captured", "failed"):
        raise PaymentError("Choose a supported sandbox payment outcome.")
    store.signing_key()
    result = checkout(booking_id, user_id)
    if result is None:
        raise LookupError
    booking, purchase = result
    if purchase is None:
        raise PaymentError("Start sandbox checkout first.")
    if purchase["status"] not in ("pending", "failed"):
        return
    _emit(f"payment.{outcome}", purchase, f"payment_test_{purchase['id'].hex}", purchase["amount_paise"])


def simulate_payout(booking_id, user_id, outcome):
    if outcome not in ("processing", "settled", "failed"):
        raise PaymentError("Choose a supported sandbox payout outcome.")
    store.signing_key()
    with connect() as connection:
        booking = booking_store.room(connection, booking_id, user_id)
        if booking is None or booking["creator_id"] != user_id:
            raise LookupError
        purchase = store.order(connection, booking_id)
        payout = store.payout(connection, booking_id)
        if purchase is None or payout is None:
            raise PaymentError("There is no payout for this booking.")
    _emit(f"payout.{outcome}", purchase, payout["provider_ref"], payout["amount_paise"])


def resolve_dispute(booking_id, actor, resolution):
    store.signing_key()
    if resolution not in ("resume", "refund"):
        raise PaymentError("Choose resume or refund.")
    with connect() as connection:
        booking = connection.execute("SELECT * FROM bookings WHERE id = %s FOR UPDATE", (booking_id,)).fetchone()
        dispute = connection.execute(
            "SELECT * FROM disputes WHERE booking_id = %s AND status = 'open'", (booking_id,),
        ).fetchone()
        if booking is None or dispute is None or booking["status"] != "disputed":
            raise PaymentError("No open dispute on this booking.")
        purchase = store.order(connection, booking_id)
        payout = store.payout(connection, booking_id)
        if resolution == "refund":
            if purchase is None or purchase["status"] != "captured" or payout and payout["status"] in ("processing", "settled"):
                raise PaymentError("This payment cannot be refunded through this sandbox action.")
            store.update_order(connection, purchase["id"], "refund_pending")
            store.create_refund(connection, purchase, "Support approved cancellation.")
        else:
            booking_store.update_status(connection, booking_id, dispute["previous_booking_status"])
        connection.execute("UPDATE disputes SET status = 'resolved' WHERE id = %s", (dispute["id"],))
        store.audit(connection, booking_id, actor, f"support.{resolution}")


def complete_refund(booking_id, actor):
    store.signing_key()
    with connect() as connection:
        purchase = store.order(connection, booking_id)
        refund = store.refund(connection, purchase["id"]) if purchase else None
        if refund is None:
            raise PaymentError("No pending refund.")
    if _emit("refund.processed", purchase, refund["provider_ref"], refund["amount_paise"]):
        with connect() as connection:
            store.audit(connection, booking_id, actor, "refund.processed")
