import hashlib
import hmac
import os

from app.features.payments.domain import PaymentError


def sandbox_ready() -> bool:
    return os.getenv("PAYMENTS_MODE") == "sandbox" and len(os.getenv("PAYMENT_WEBHOOK_SECRET", "")) >= 32


def signing_key() -> bytes:
    if not sandbox_ready():
        raise PaymentError("Sandbox payments are disabled.")
    return os.environ["PAYMENT_WEBHOOK_SECRET"].encode()


def signature(body: bytes) -> str:
    return hmac.digest(signing_key(), body, "sha256").hex()


def authenticated(body: bytes, provided: str) -> bool:
    return hmac.compare_digest(signature(body).encode(), provided.encode())


def order(connection, booking_id, *, lock=False):
    query = "SELECT * FROM payment_orders WHERE booking_id = %s"
    if lock:
        query += " FOR UPDATE"
    return connection.execute(query, (booking_id,)).fetchone()


def create_order(connection, booking):
    return connection.execute(
        """
        INSERT INTO payment_orders (booking_id, provider_order_id, amount_paise)
        VALUES (%s, %s, %s) ON CONFLICT (booking_id) DO NOTHING RETURNING *
        """,
        (booking["id"], f"order_test_{booking['id'].hex}", booking["payout_paise"] + booking["platform_fee_paise"]),
    ).fetchone()


def lock_for_event(connection, provider_order):
    purchase = connection.execute(
        "SELECT booking_id FROM payment_orders WHERE provider_order_id = %s", (provider_order,)
    ).fetchone()
    if purchase is None:
        raise PaymentError("Unknown payment order.")
    booking = connection.execute(
        "SELECT *, slot_expires_at <= now() AS expired FROM bookings WHERE id = %s FOR UPDATE",
        (purchase["booking_id"],),
    ).fetchone()
    return booking, order(connection, booking["id"], lock=True)


def record_event(connection, event, purchase, body):
    digest = hashlib.sha256(body).hexdigest()
    record = connection.execute(
        """
        INSERT INTO payment_events (provider_event_id, order_id, event_type, payload_digest)
        VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING provider_event_id
        """,
        (event.event_id, purchase["id"], event.type, digest),
    ).fetchone()
    if record:
        return True
    original = connection.execute(
        "SELECT payload_digest FROM payment_events WHERE provider_event_id = %s", (event.event_id,)
    ).fetchone()
    if original["payload_digest"] != digest:
        raise PaymentError("Event identifier conflicts with an earlier payload.")
    return False


def update_order(connection, purchase_id, status, reference=None):
    connection.execute(
        "UPDATE payment_orders SET status = %s, provider_payment_id = coalesce(%s, provider_payment_id) WHERE id = %s",
        (status, reference, purchase_id),
    )


def confirm_booking(connection, booking_id):
    connection.execute(
        "UPDATE bookings SET status = 'confirmed', confirmed_at = now(), last_activity_at = now() WHERE id = %s",
        (booking_id,),
    )


def create_payout(connection, booking_id):
    connection.execute(
        """
        INSERT INTO payouts (booking_id, provider_ref, amount_paise)
        SELECT booking_id, %s, payout_paise FROM terms_snapshots WHERE booking_id = %s
        ON CONFLICT DO NOTHING
        """,
        (f"payout_test_{booking_id.hex}", booking_id),
    )


def payout(connection, booking_id):
    return connection.execute("SELECT * FROM payouts WHERE booking_id = %s", (booking_id,)).fetchone()


def change_payout(connection, booking_id, status):
    connection.execute("UPDATE payouts SET status = %s, updated_at = now() WHERE booking_id = %s", (status, booking_id))


def create_refund(connection, purchase, reason):
    connection.execute(
        """
        INSERT INTO refunds (order_id, provider_ref, amount_paise, reason)
        VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING
        """,
        (purchase["id"], f"refund_test_{purchase['id'].hex}", purchase["amount_paise"], reason),
    )


def refund(connection, order_id):
    return connection.execute("SELECT * FROM refunds WHERE order_id = %s", (order_id,)).fetchone()


def settle_refund(connection, order_id):
    connection.execute("UPDATE refunds SET status = 'settled', updated_at = now() WHERE order_id = %s", (order_id,))


def audit(connection, booking_id, actor, action):
    connection.execute(
        "INSERT INTO audit_events (booking_id, actor, action) VALUES (%s, %s, %s)", (booking_id, actor, action)
    )
