from app.db.connection import connect
from app.features.bookings import infrastructure as store
from app.features.bookings.domain import BookingError, check_text, validate_post_url, validate_video
from app.features.notifications.infrastructure import add_notification

CHAT_STATES = {"confirmed", "draft_review", "revision_requested", "approved", "delivered", "completed", "disputed"}


def choose_creator(campaign_id, invite_id, business_id):
    with connect() as connection:
        result = store.start_booking(connection, campaign_id, invite_id, business_id)
        if result is None:
            raise BookingError("This creator is unavailable for checkout.")
        if result["invite_id"] != invite_id:
            raise BookingError("This campaign already has a booking.")
        return result["id"]


def list_bookings(user_id):
    with connect() as connection:
        return store.list_bookings(connection, user_id)


def booking_room(booking_id, user_id):
    with connect() as connection:
        booking = store.room(connection, booking_id, user_id)
        if booking is None:
            return None
        return (
            booking, store.list_messages(connection, booking_id), store.list_deliverables(connection, booking_id),
            store.load_dispute(connection, booking_id), store.load_review(connection, booking_id),
        )


def _require_room(connection, booking_id, user_id, statuses, role=None):
    booking = store.room(connection, booking_id, user_id, lock=True)
    if booking is None:
        raise LookupError
    if booking["status"] not in statuses or role and booking[f"{role}_id"] != user_id:
        raise BookingError("This action is unavailable at the current booking stage.")
    return booking


def _notify(connection, booking, recipient, message, category="bookings", tab="details"):
    href = f"/bookings/{booking['id']}?tab={tab}"
    partner = booking["creator_name"] if recipient == "business" else booking["business_name"]
    activity = f"{message.rstrip('.')} · {partner} · {booking['project_title']}"
    add_notification(connection, booking[f"{recipient}_id"], activity, href, category)


def recent_messages(booking_id, user_id, after):
    with connect() as connection:
        booking = store.room(connection, booking_id, user_id)
        if booking is None or booking["status"] not in CHAT_STATES:
            raise LookupError
        messages = store.messages_after(connection, booking_id, after, 101)
        return [
            {
                "id": str(message["id"]),
                "author": booking["business_name"] if message["author_id"] == booking["business_id"] else booking["creator_name"],
                "body": message["body"],
                "sent_at": message["sent_at"].isoformat(),
                "own": message["author_id"] == user_id,
            }
            for message in messages[:100]
        ], len(messages) > 100


def send_message(booking_id, user_id, body, request_id=None):
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, CHAT_STATES)
        message = check_text(body, 1, 2000, "Message")
        if store.add_message(connection, booking_id, user_id, message, request_id):
            recipient = "creator" if booking["business_id"] == user_id else "business"
            _notify(connection, booking, recipient, "You have a new booking message.", tab="messages")


def upload_draft(booking_id, user_id, content):
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, {"confirmed", "revision_requested"}, "creator")
        validate_video(content)
        draft = store.current_draft(connection, booking_id)
        version = 1 if draft is None else draft["version"] + 1
        store.add_draft(connection, booking, version, content)
        store.update_status(connection, booking_id, "draft_review")
        _notify(connection, booking, "business", f"Draft v{version} is ready for review.", "feedback")


def review_draft(booking_id, user_id, expected_draft_id, approve, note):
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, {"draft_review"}, "business")
        draft = store.current_draft(connection, booking_id)
        if draft is None or draft["id"] != expected_draft_id:
            raise BookingError("This draft changed. Reload before reviewing it.")
        if approve:
            store.record_review(connection, draft["id"], "approved", None)
            store.update_status(connection, booking_id, "approved")
            _notify(connection, booking, "creator", "Your draft was approved.", "feedback")
            return
        if draft["version"] > booking["revisions"]:
            raise BookingError("The agreed revision limit has been reached.")
        notes = check_text(note, 3, 2000, "Revision feedback")
        store.record_review(connection, draft["id"], "revision_requested", notes)
        store.update_status(connection, booking_id, "revision_requested")
        _notify(connection, booking, "creator", "Draft feedback is ready.", "feedback")


def deliver(booking_id, user_id, *, content=None, live_url=None):
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, {"approved"}, "creator")
        if booking["posting"] == "post":
            if live_url is None:
                raise BookingError("Share the live post link to complete delivery.")
            store.add_delivery(connection, booking_id, "live", live_url=validate_post_url(live_url))
            store.update_status(connection, booking_id, "delivered")
            _notify(connection, booking, "business", "The live post was delivered.")
        else:
            if content is None:
                raise BookingError("Upload the final MP4 to deliver this booking.")
            validate_video(content)
            if not store.add_delivery(connection, booking_id, "file", content=content):
                return
            _notify(connection, booking, "business", "The final file is ready to accept.")


def accept_file(booking_id, user_id):
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, {"approved"}, "business")
        if booking["posting"] != "create" or not store.accept_file(connection, booking_id):
            raise BookingError("There is no final file pending acceptance.")
        store.update_status(connection, booking_id, "delivered")
        _notify(connection, booking, "creator", "The business accepted your final file.")


def load_asset(booking_id, user_id, asset_id):
    with connect() as connection:
        booking = store.room(connection, booking_id, user_id)
        if booking is None or booking["confirmed_at"] is None:
            return None
        item = store.load_content(connection, booking_id, asset_id)
        return item["asset"] if item else None


def report_issue(booking_id, user_id, kind, description):
    if kind not in ("issue", "cancellation"):
        raise BookingError("Choose a support request type.")
    with connect() as connection:
        booking = _require_room(connection, booking_id, user_id, {
            "confirmed", "draft_review", "revision_requested", "approved", "delivered",
        })
        store.create_dispute(connection, booking, user_id, kind, check_text(description, 3, 2000, "Description"))
        store.update_status(connection, booking_id, "disputed")
        recipient = "creator" if booking["business_id"] == user_id else "business"
        _notify(connection, booking, recipient, "A support request was opened for your booking.")


def leave_review(booking_id, user_id, rating, body):
    if not 1 <= rating <= 5:
        raise BookingError("Choose a rating from 1 to 5.")
    with connect() as connection:
        _require_room(connection, booking_id, user_id, {"completed"}, "business")
        store.save_review(connection, booking_id, rating, check_text(body, 3, 1000, "Review"))


def rebook_defaults(booking_id, business_id):
    with connect() as connection:
        booking = store.room(connection, booking_id, business_id)
        if booking and booking["business_id"] == business_id and booking["status"] == "completed":
            return {
                "business_name": booking["business_name"], "goal": booking["project_title"],
                "locality": booking["locality"], "budget": booking["payout_paise"] // 100,
            }
    return None
