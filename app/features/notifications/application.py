import logging
import os
from urllib.parse import urlsplit

from app.db.connection import connect
from app.features.notifications import infrastructure as store
from app.features.notifications.domain import CATEGORIES
from app.localities import LOCALITIES
from app.mail import send_mail

logger = logging.getLogger(__name__)


def inbox(user_id, category):
    with connect() as connection:
        return store.inbox(connection, user_id, category)


def open_notification(user_id, notification_id):
    with connect() as connection:
        return store.open_notification(connection, user_id, notification_id)


def preferences(user_id):
    with connect() as connection:
        return store.preferences(connection, user_id) or {"email_categories": list(CATEGORIES), "locality": None}


def save_preferences(user_id, categories, locality):
    if set(categories) - CATEGORIES.keys() or locality and locality not in LOCALITIES:
        raise ValueError("Choose an available notification category and locality.")
    with connect() as connection:
        store.save_preferences(connection, user_id, list(dict.fromkeys(categories)), locality or None)


def dispatch_pending(limit: int = 10) -> int:
    base = os.environ["APP_PUBLIC_URL"].rstrip("/")
    url = urlsplit(base)
    local = url.hostname in ("localhost", "127.0.0.1")
    if not url.hostname or url.scheme != "https" and not (url.scheme == "http" and local):
        raise ValueError("APP_PUBLIC_URL must use HTTPS or local HTTP.")
    delivered = 0
    for _ in range(limit):
        with connect() as connection:
            event = store.next_delivery(connection)
            if event is None:
                return delivered
            if event["email_categories"] is not None and event["category"] not in event["email_categories"]:
                store.discard(connection, event["id"])
                continue
            try:
                send_mail(
                    event["email"], "NearCollab notification",
                    f"{event['message']}\n\n{base}{event['href']}",
                    message_id=f"<{event['id']}@{url.hostname}>",
                )
            except (KeyError, OSError, ValueError):
                store.retry(connection, event["id"], event["attempts"] + 1)
                logger.warning("Notification delivery failed for event %s", event["id"])
            else:
                store.mark_delivered(connection, event["id"])
                delivered += 1
    return delivered


if __name__ == "__main__":
    print(f"Delivered {dispatch_pending()} notifications")
