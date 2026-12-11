import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

from app.db.connection import connect
from test_campaigns import CampaignFixture

# Minimal ISO media boxes for route and byte-range tests. Browser verification uses a playable clip.
VIDEO = b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00\x00\x00\x00\x08moov\x00\x00\x00\x08mdat"


class BookingFixture(CampaignFixture):
    def reserve(self):
        offer = self.send_invite()
        campaign_id = self.campaign.rsplit("/", 1)[1]
        invite_id = offer.rsplit("/", 1)[1]
        self.post(self.creator, offer, {"status": "interested"})
        booked = self.post(self.business, "/bookings/select", {"campaign_id": campaign_id, "invite_id": invite_id})
        self.assertEqual(booked.status_code, 303)
        self.checkout = booked.headers["location"]
        self.booking_id = UUID(self.checkout.rsplit("/", 1)[1])
        self.room = f"/bookings/{self.booking_id}"
        return campaign_id, invite_id

    def simulate_confirmed_capture(self):
        with connect() as connection:
            connection.execute(
                "UPDATE bookings SET status = 'confirmed', confirmed_at = now() WHERE id = %s", (self.booking_id,)
            )
        self.creator.get(self.room)

    def draft(self, payload=VIDEO):
        return self.creator.post(f"{self.room}/drafts", data={"csrf": self.creator.cookies["nearcollab_csrf"]},
                                 files={"video": ("draft.mp4", payload, "video/mp4")})

    def latest_asset(self):
        with connect() as connection:
            return connection.execute(
                "SELECT id FROM deliverables WHERE booking_id = %s ORDER BY created_at DESC LIMIT 1",
                (self.booking_id,),
            ).fetchone()["id"]

@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class BookingTests(BookingFixture, unittest.TestCase):
    def test_booking_hides_room_until_confirmation_and_locks_terms(self):
        campaign_id, invite_id = self.reserve()
        self.assertEqual(self.creator.get(self.room).status_code, 404)
        self.assertEqual(self.post(self.business, f"{self.room}/messages", {"body": "Hello"}).status_code, 400)
        retry = self.post(self.business, "/bookings/select", {"campaign_id": campaign_id, "invite_id": invite_id})
        self.assertEqual(retry.headers["location"], self.checkout)
        with connect() as connection:
            connection.execute("UPDATE campaign_invites SET usage_rights = 'Changed' WHERE id = %s", (invite_id,))
            snapshot = connection.execute("SELECT * FROM terms_snapshots WHERE booking_id = %s", (self.booking_id,)).fetchone()
        self.assertEqual(snapshot["usage_rights"], "Brand ads for 90 days")
        self.assertEqual(snapshot["platform_fee_paise"], 0)

    def test_chat_cursor_and_concurrent_retry_are_participant_scoped(self):
        self.reserve()
        path = f"{self.room}/messages"
        self.assertEqual(self.creator.get(path).status_code, 404)
        self.simulate_confirmed_capture()
        other, _ = self.user("creator")
        self.assertEqual(other.get(path).status_code, 404)
        data = {"body": "Same message retried.", "request_id": str(uuid4())}
        with ThreadPoolExecutor(max_workers=3) as executor:
            statuses = list(executor.map(lambda _: self.post(self.business, path, data).status_code, range(3)))
        self.assertEqual(statuses, [303, 303, 303])
        updates = self.creator.get(path).json()
        message, = updates["messages"]
        self.assertEqual(message["author"], "Demo shop")
        self.assertFalse(message["own"])
        self.assertTrue(self.business.get(path).json()["messages"][0]["own"])
        self.assertEqual(self.creator.get(path, params={"after": message["id"]}).json()["messages"], [])
        with connect() as connection:
            count = connection.execute(
                "SELECT count(*) FROM notifications WHERE href = %s", (f"{self.room}?tab=messages",),
            ).fetchone()["count"]
        self.assertEqual(count, 1)

    def test_json_message_receipt_can_be_retried_without_duplicate(self):
        self.reserve()
        self.simulate_confirmed_capture()
        path = f"{self.room}/messages"
        key = str(uuid4())
        csrf = self.business.cookies["nearcollab_csrf"]
        headers = {"Accept": "application/json"}
        data = {"csrf": csrf, "body": "Can we shoot at noon?", "request_id": key}
        for _ in range(2):
            receipt = self.business.post(path, data=data, headers=headers)
            self.assertEqual(receipt.status_code, 200)
            self.assertNotEqual(str(UUID(receipt.json()["next_request_id"])), key)
        messages = self.creator.get(path).json()["messages"]
        self.assertEqual([message["body"] for message in messages], ["Can we shoot at noon?"])
        listing = self.creator.get("/bookings").text
        self.assertIn("Agreed payout", listing)
        self.assertIn("₹3,000", listing)
        self.assertEqual(self.business.post(path, data={**data, "body": " "}, headers=headers).status_code, 400)

    def test_booking_revisions_delivery_and_asset_ownership(self):
        self.reserve()
        self.simulate_confirmed_capture()
        self.assertEqual(self.post(self.business, f"{self.room}/messages", {"body": "Shoot confirmed."}).status_code, 303)
        self.assertIn("Shoot confirmed.", self.creator.get(self.room).text)
        self.assertEqual(self.draft(b"not video").status_code, 400)
        submitted = self.draft()
        self.assertEqual(submitted.status_code, 303)
        self.assertIn("Draft submitted for review.", self.creator.get(submitted.headers["location"]).text)
        first = self.latest_asset()
        self.assertEqual(self.creator.get(f"{self.room}/assets/{first}", headers={"Range": "bytes=0-7"}).content, VIDEO[:8])
        other, _ = self.user("creator")
        self.assertEqual(other.get(f"{self.room}/assets/{first}").status_code, 404)
        path = f"{self.room}/review-draft"
        self.assertEqual(self.post(self.business, path, {"decision": "revision", "draft_id": first, "note": "Add the store address."}).status_code, 303)
        refreshed = self.creator.get(submitted.headers["location"]).text
        self.assertIn("Add the store address.", refreshed)
        self.assertNotIn("Draft submitted for review.", refreshed)
        inbox = self.creator.get("/notifications").text
        self.assertIn("You have a new booking message · Demo shop · Product demo", inbox)
        self.assertIn("Open messages", inbox)
        self.assertEqual(self.draft().status_code, 303)
        second = self.latest_asset()
        self.assertEqual(self.post(self.business, path, {"decision": "approve", "draft_id": first}).status_code, 400)
        self.assertEqual(self.post(self.business, path, {"decision": "revision", "draft_id": second, "note": "Second revision."}).status_code, 400)
        self.assertEqual(self.post(self.business, path, {"decision": "approve", "draft_id": second}).status_code, 303)
        self.assertEqual(self.post(self.creator, f"{self.room}/deliver", {"live_url": "https://example.com/live"}).status_code, 303)
        self.assertIn("Work delivered", self.business.get(self.room).text)

    def test_create_only_requires_final_file_acceptance(self):
        self.terms["posting"] = "create"
        self.reserve()
        self.simulate_confirmed_capture()
        self.assertEqual(self.draft().status_code, 303)
        self.assertEqual(self.post(self.business, f"{self.room}/review-draft", {
            "decision": "approve", "draft_id": self.latest_asset(),
        }).status_code, 303)
        self.assertEqual(self.post(self.business, f"{self.room}/accept-file", {}).status_code, 400)
        file_response = self.creator.post(f"{self.room}/deliver", data={"csrf": self.creator.cookies["nearcollab_csrf"]},
                                          files={"video": ("final.mp4", VIDEO, "video/mp4")})
        self.assertEqual(file_response.status_code, 303)
        self.assertIn("Accept final file", self.business.get(self.room).text)
        self.assertEqual(self.post(self.business, f"{self.room}/accept-file", {}).status_code, 303)
        self.assertIn("Work delivered", self.creator.get(self.room).text)
        self.assertEqual(self.post(self.business, f"{self.room}/support", {
            "kind": "cancellation", "description": "Please review the cancellation request.",
        }).status_code, 303)
        self.assertIn("Cancellation requested", self.creator.get(self.room).text)

    def test_rebook_prefills_the_completed_booking_for_owner(self):
        self.reserve()
        self.simulate_confirmed_capture()
        path = f"/campaigns/new?rebook={self.booking_id}"
        self.assertEqual(self.business.get(path).status_code, 404)
        with connect() as connection:
            connection.execute("UPDATE bookings SET status = 'completed' WHERE id = %s", (self.booking_id,))
        self.assertIn('value="Demo shop"', self.business.get(path).text)
        self.assertEqual(self.creator.get(path).status_code, 403)
        other, _ = self.user("business")
        self.assertEqual(other.get(path).status_code, 404)
