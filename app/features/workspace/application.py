from app.db.connection import connect
from app.features.bookings import infrastructure as bookings
from app.features.bookings.domain import STATUS_LABELS
from app.features.campaigns import infrastructure as campaigns
from app.features.creators import infrastructure as creators


def load_workspace(user):
    creator = user["role"] == "creator"
    with connect() as connection:
        profile = creators.load_profile(connection, user["id"]) if creator else None
        recent_bookings = bookings.list_bookings(connection, user["id"])
        activity = campaigns.creator_offers(connection, user["id"]) if creator else campaigns.list_campaigns(connection, user["id"])
        business = None if creator else campaigns.load_business(connection, user["id"])
        preview = connection.execute("SELECT 1 FROM preview_accounts WHERE user_id = %s", (user["id"],)).fetchone()
    active_bookings = [booking for booking in recent_bookings if booking["status"] not in ("completed", "cancelled")]
    for booking in active_bookings:
        booking["next_action"] = next_booking_action(booking, creator)
    campaigns_to_book = [item for item in activity if item["bookable_replies"]] if not creator else []
    recent_offers = [offer for offer in activity if offer["status"] == "sent" and not offer["booking_status"]] if creator else []
    return {
        "profile": profile, "business_details": business, "is_preview_account": bool(preview), "name": profile["display_name"] if profile else business["business_name"] if business else None,
        "recent_bookings": recent_bookings[:3], "active_bookings": active_bookings,
        "activity": activity[:4], "pending_offers": recent_offers, "campaigns_to_book": campaigns_to_book,
        "status_labels": STATUS_LABELS,
    }


def next_booking_action(booking, creator):
    status = booking["status"]
    if creator:
        if status == "approved":
            if booking["posting"] == "post":
                return "Share your live post"
            return "Check file acceptance" if booking["final_file_shared"] else "Deliver the final video"
        return {
            "confirmed": "Upload your first draft",
            "revision_requested": "Submit your revised draft",
            "draft_review": "Check your draft feedback",
            "delivered": "Check your payout",
        }.get(status, "Open booking")
    if status == "approved" and booking["final_file_shared"]:
        return "Accept the final video"
    return {
        "awaiting_payment": "Finish checkout",
        "draft_review": "Review the latest draft",
        "delivered": "See delivery and payout",
    }.get(status, "Open booking")
