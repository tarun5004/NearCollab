import hashlib
import os
import secrets
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.connection import connect
from app.features.creators.application import update_profile
from app.features.creators.domain import Profile
from app.main import app


class CampaignFixture:
    def setUp(self):
        settings = patch.dict(os.environ, {"DATABASE_URL": os.environ["NEARCOLLAB_INTEGRATION_DATABASE_URL"]})
        settings.start()
        self.addCleanup(settings.stop)
        self.ids = []
        self.addCleanup(self.delete_test_users)
        self.business, self.business_id = self.user("business")
        self.creator, self.creator_id = self.user("creator")
        self.shoot = date.today() + timedelta(days=2)
        update_profile(self.creator_id, Profile(
            display_name="Demo creator", locality="Noida", travel_km=25, niches="Product demo",
            languages="Hindi", video_rate=2500, post_rate=3000, available_from=date.today(),
            available_until=self.shoot + timedelta(days=2), portfolio=[], published=True,
        ))
        self.business.get("/campaigns/new")
        self.creator.get("/offers")
        created = self.post(self.business, "/campaigns/new", {
            "business_name": "Demo shop", "goal": "Product demo", "locality": "Noida",
            "shoot_date": self.shoot.isoformat(), "budget": 3000,
        })
        self.assertEqual(created.status_code, 303, created.text)
        self.campaign = created.headers["location"]
        self.review = f"{self.campaign}/invite/{self.creator_id}"
        self.terms = {
            "posting": "post", "deliverables": "One Reel", "payout": 3000,
            "revisions": 1, "usage_rights": "Brand ads for 90 days", "review_days": 3,
        }

    def delete_test_users(self):
        with connect() as connection:
            connection.execute("DELETE FROM users WHERE id = ANY(%s)", (self.ids,))

    def user(self, role):
        token = secrets.token_urlsafe(32)
        with connect() as connection:
            user_id = connection.execute(
                "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id",
                (f"{secrets.token_hex(10)}@example.test", role),
            ).fetchone()["id"]
            self.ids.append(user_id)
            connection.execute(
                "INSERT INTO user_sessions VALUES (%s, %s, now() + interval '1 day')",
                (hashlib.sha256(token.encode()).hexdigest(), user_id),
            )
        client = TestClient(app, base_url="https://testserver", follow_redirects=False)
        self.addCleanup(client.close)
        client.cookies.set("nearcollab_session", token)
        return client, user_id

    def post(self, client, path, data):
        return client.post(path, data={"csrf": client.cookies["nearcollab_csrf"], **data})

    def send_invite(self):
        sent = self.post(self.business, self.review, self.terms)
        self.assertEqual(sent.status_code, 303, sent.text)
        with connect() as connection:
            row = connection.execute(
                "SELECT id FROM campaign_invites WHERE creator_id = %s", (self.creator_id,)
            ).fetchone()
        return f"/offers/{row['id']}"

@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class CampaignTests(CampaignFixture, unittest.TestCase):
    def test_invite_requires_terms_and_is_unique_and_recipient_scoped(self):
        self.assertIn("Demo creator", self.business.get(self.campaign).text)
        self.assertIn("Create + post", self.business.get(self.review).text)
        self.assertEqual(self.post(self.business, self.review, {**self.terms, "payout": 2900}).status_code, 400)
        other_business, _ = self.user("business")
        self.assertEqual(other_business.get(self.campaign).status_code, 404)
        self.assertEqual(self.creator.get(self.review).status_code, 403)
        offer = self.send_invite()
        self.assertEqual(self.post(self.business, self.review, self.terms).status_code, 400)
        other_creator, _ = self.user("creator")
        self.assertEqual(other_creator.get(offer).status_code, 404)
        response = self.creator.get(offer)
        self.assertIn("You’ll receive ₹3,000", response.text)
        self.assertIn("Brand ads for 90 days", response.text)
        self.assertIn("3 days after draft submission", response.text)
        self.assertEqual(self.post(self.creator, offer, {"status": "interested"}).status_code, 303)
        self.assertIn("Waiting for business to book", self.creator.get(offer).text)
        self.post(self.creator, offer, {"status": "declined"})
        self.assertIn("Waiting for business to book", self.creator.get(offer).text)
        with connect() as connection:
            notifications = connection.execute(
                """
                SELECT n.recipient_id FROM notifications n JOIN outbox_events e ON e.notification_id = n.id
                WHERE n.recipient_id = ANY(%s)
                """, ([self.creator_id, self.business_id],),
            ).fetchall()
        self.assertCountEqual([row["recipient_id"] for row in notifications], [self.creator_id, self.business_id])

    def test_expired_invite_cannot_be_accepted(self):
        offer = self.send_invite()
        with connect() as connection:
            connection.execute("UPDATE campaign_invites SET expires_at = now() WHERE creator_id = %s", (self.creator_id,))
        self.post(self.creator, offer, {"status": "interested"})
        self.assertIn("This invite expired", self.creator.get(offer).text)

    def test_discovery_handoff_keeps_creator_budget_date_and_posting(self):
        results = self.business.get("/discover", params={
            "locality": "Noida", "q": "Product demo", "budget": 3000,
            "shoot_date": self.shoot.isoformat(), "format": "post",
        })
        self.assertIn(f"/campaigns/new?creator={self.creator_id}", results.text)
        draft = self.business.get("/campaigns/new", params={
            "creator": self.creator_id, "locality": "Noida", "budget": 3000,
            "shoot_date": self.shoot.isoformat(), "posting": "post",
        })
        self.assertIn("Selected creator", draft.text)
        self.assertIn("Demo creator", draft.text)
        self.assertIn('value="3000"', draft.text)
        next_page = self.post(self.business, "/campaigns/new", {
            "business_name": "Demo shop", "goal": "Product demo", "locality": "Noida",
            "shoot_date": self.shoot.isoformat(), "budget": 3000,
            "creator": str(self.creator_id), "posting": "post",
        })
        self.assertEqual(next_page.status_code, 303, next_page.text)
        self.assertTrue(next_page.headers["location"].endswith(f"/invite/{self.creator_id}?posting=post"))
        brief = self.business.get(next_page.headers["location"])
        self.assertIn('name="posting" value="post" checked', brief.text)
