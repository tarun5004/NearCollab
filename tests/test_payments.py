import os
import secrets
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.db.connection import connect
from app.features.payments import infrastructure
from app.features.payments.application import complete_refund, resolve_dispute
from app.features.payments.domain import ProviderEvent
from test_bookings import BookingFixture


@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class PaymentTests(BookingFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        variables = patch.dict(os.environ, {"PAYMENTS_MODE": "sandbox", "PAYMENT_WEBHOOK_SECRET": secrets.token_hex(32)})
        variables.start()
        self.addCleanup(variables.stop)
        self.reserve()
        self.assertEqual(self.business.get(self.checkout).status_code, 200)
        self.assertEqual(self.post(self.business, self.checkout, {}).status_code, 303)
        with connect() as connection:
            self.order = connection.execute("SELECT * FROM payment_orders WHERE booking_id = %s", (self.booking_id,)).fetchone()

    def event(self, kind, amount=None, reference=None):
        return ProviderEvent(
            event_id=uuid4(), type=kind, order=self.order["provider_order_id"],
            reference=reference or f"payment_test_{self.order['id'].hex}",
            amount=amount or self.order["amount_paise"],
        ).model_dump_json().encode()

    def webhook(self, body, signature=None):
        return self.business.post("/webhooks/payments/sandbox", content=body, headers={
            "X-NearCollab-Signature": infrastructure.signature(body) if signature is None else signature,
        })

    def capture(self):
        self.assertEqual(self.webhook(self.event("payment.captured")).status_code, 200)
        self.creator.get(self.room)

    def test_webhook_checks_signature_amount_and_replay(self):
        capture = self.event("payment.captured")
        self.assertEqual(self.webhook(capture, "invalid").status_code, 401)
        self.assertEqual(self.webhook(self.event("payment.captured", 100)).status_code, 409)
        self.assertEqual(self.creator.get(self.room).status_code, 404)
        self.assertEqual(self.webhook(capture).json(), {"applied": True})
        self.assertEqual(self.webhook(capture).json(), {"applied": False})
        self.assertEqual(self.webhook(self.event("payment.failed")).status_code, 200)
        self.assertIn("Payment confirmed", self.creator.get(self.room).text)
        with connect() as connection:
            invite = connection.execute("SELECT invite_id FROM bookings WHERE id = %s", (self.booking_id,)).fetchone()
        offer = self.creator.get(f"/offers/{invite['invite_id']}").text
        self.assertIn("Booking confirmed", offer)
        self.assertNotIn("Waiting for business to book", offer)
        self.assertIn(f'href="{self.room}">Open booking</a>', offer)
        self.assertIn("Payment confirmed", self.business.get(self.checkout).text)
        self.assertEqual(self.creator.get(self.checkout).status_code, 404)

    def test_payout_separate_from_capture_and_delivery(self):
        self.capture()
        with connect() as connection:
            payout = infrastructure.payout(connection, self.booking_id)
        settle = self.event("payout.settled", payout["amount_paise"], payout["provider_ref"])
        self.assertEqual(self.webhook(settle).status_code, 409)
        self.assertEqual(self.draft().status_code, 303)
        self.post(self.business, f"{self.room}/review-draft", {"decision": "approve", "draft_id": self.latest_asset()})
        self.post(self.creator, f"{self.room}/deliver", {"live_url": "https://example.com/live"})
        self.assertEqual(self.webhook(settle).status_code, 409)
        self.assertEqual(self.webhook(self.event("payout.processing", payout["amount_paise"], payout["provider_ref"])).status_code, 200)
        self.assertEqual(self.webhook(settle).status_code, 200)
        self.assertIn("Creator payout settled", self.business.get(self.room).text)
        self.assertIn("Leave a review", self.business.get(self.room).text)

    def test_late_capture_routes_to_refund_without_confirmation(self):
        with connect() as connection:
            connection.execute("UPDATE bookings SET slot_expires_at = now() WHERE id = %s", (self.booking_id,))
        self.assertEqual(self.webhook(self.event("payment.captured")).status_code, 200)
        self.assertEqual(self.creator.get(self.room).status_code, 404)
        self.assertIn("Refund pending", self.business.get(self.checkout).text)
        complete_refund(self.booking_id, "integration-test")
        self.assertIn("Sandbox refund processed", self.business.get(self.checkout).text)

    def test_support_refund_uses_audited_operator_action(self):
        self.capture()
        self.post(self.business, f"{self.room}/support", {"kind": "cancellation", "description": "Please cancel this booking."})
        resolve_dispute(self.booking_id, "integration-test", "refund")
        self.assertIn("Refund pending", self.business.get(self.checkout).text)
        complete_refund(self.booking_id, "integration-test")
        self.assertIn("Sandbox refund processed", self.business.get(self.checkout).text)
        with connect() as connection:
            audits = connection.execute("SELECT action FROM audit_events WHERE booking_id = %s ORDER BY id", (self.booking_id,)).fetchall()
        self.assertEqual([row["action"] for row in audits], ["support.refund", "refund.processed"])
