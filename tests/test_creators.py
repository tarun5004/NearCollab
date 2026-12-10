import hashlib
import os
import secrets
import unittest
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.connection import connect
from app.main import app


@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        settings = patch.dict(os.environ, {"DATABASE_URL": os.environ["NEARCOLLAB_INTEGRATION_DATABASE_URL"]})
        settings.start()
        self.addCleanup(settings.stop)
        self.identities = []
        self.addCleanup(self.delete_identities)
        self.client = TestClient(app, base_url="https://testserver")
        self.addCleanup(self.client.close)
        self.identifier = f"demo{secrets.token_hex(6)}"

    def delete_identities(self):
        with connect() as connection:
            connection.execute("DELETE FROM users WHERE id = ANY(%s)", (self.identities,))

    def sign_in(self, role):
        token = secrets.token_urlsafe(32)
        with connect() as connection:
            user = connection.execute("INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id", (
                f"{secrets.token_hex(12)}@example.test", role,
            )).fetchone()
            self.identities.append(user["id"])
            connection.execute(
                "INSERT INTO user_sessions VALUES (%s, %s, now() + interval '1 day')",
                (hashlib.sha256(token.encode()).hexdigest(), user["id"]),
            )
        self.client.cookies.set("nearcollab_session", token)
        return user["id"]

    def profile(self, **overrides):
        payload = {
            "display_name": self.identifier, "locality": "Noida Sector 18", "travel_km": 20,
            "niches": f"electronics {self.identifier}", "languages": "Hindi, English",
            "video_rate": 2500, "post_rate": 3000, "available_from": date.today().isoformat(),
            "available_until": (date.today() + timedelta(days=10)).isoformat(),
            "portfolio": ["https://example.com/creator/work", ""], "published": "true",
            **overrides,
        }
        self.assertEqual(self.client.get("/creator/profile").status_code, 200)
        payload["csrf"] = self.client.cookies["nearcollab_csrf"]
        return self.client.post("/creator/profile", data=payload)

    def discover(self, **params):
        return self.client.get("/discover", params={
            "locality": "Noida", "q": self.identifier, "format": "post", "budget": 3000, **params,
        })

    def test_publishes_and_applies_postgis_and_eligibility_filters(self):
        self.sign_in("creator")
        saved = self.profile()
        self.assertEqual(saved.status_code, 200)
        self.assertIn("Profile published", saved.text)
        response = self.discover(shoot_date=(date.today() + timedelta(days=1)).isoformat())
        self.assertEqual(response.status_code, 200)
        self.assertIn(f">{self.identifier}</a></h2>", response.text)
        self.assertIn("Create + post from ₹3,000", response.text)
        self.assertIn("https://example.com/creator/work", response.text)
        self.assertIn("Audience city:</strong> Unknown", response.text)
        self.assertIn("No matches yet", self.discover(radius=2).text)
        self.assertIn("No matches yet", self.discover(budget=2999).text)
        self.assertIn("No matches yet", self.discover(shoot_date="2099-01-01").text)
        self.assertEqual(self.profile(travel_km=2).status_code, 200)
        self.assertIn("No matches yet", self.discover().text)
        self.assertEqual(self.profile(published="false").status_code, 200)
        self.assertNotIn(f">{self.identifier}</a></h2>", self.discover().text)

    def test_rejects_bad_portfolio_and_enforces_role(self):
        self.sign_in("creator")
        response = self.profile(portfolio=["javascript:alert(1)"])
        self.assertEqual(response.status_code, 400)
        self.assertIn("public HTTPS link", response.text)
        self.sign_in("business")
        self.assertEqual(self.client.get("/creator/profile").status_code, 403)

    def test_pagination_and_expand_radius(self):
        for index in range(13):
            self.sign_in("creator")
            self.assertEqual(self.profile(display_name=f"{self.identifier} {index}").status_code, 200)
        response = self.discover()
        self.assertEqual(response.text.count('class="creator-match"'), 12)
        next_url = response.text.split('class="action more-results" href="', 1)[1].split('"', 1)[0]
        query = parse_qs(urlparse(next_url.replace("&amp;", "&")).query)
        page_two = self.discover(after=query["after"][0])
        self.assertEqual(page_two.text.count('class="creator-match"'), 1)
        self.assertNotIn("Next results", page_two.text)
        empty = self.discover(q="nonexistent", radius=10, budget="", shoot_date="")
        self.assertIn("Expand radius to 25 km", empty.text)

    def test_business_can_save_and_remove_creators_privately(self):
        creator_id = self.sign_in("creator")
        self.assertEqual(self.profile(avatar_url="https://example.com/portrait.webp").status_code, 200)
        self.assertEqual(self.client.get("/saved-creators").status_code, 403)
        self.sign_in("business")
        listing = self.discover()
        self.assertIn("https://example.com/portrait.webp", listing.text)
        self.assertIn("Save creator", listing.text)
        path = f"/saved-creators/{creator_id}"
        csrf = self.client.cookies["nearcollab_csrf"]
        saved = self.client.post(path, data={"csrf": csrf, "action": "save"})
        self.assertIn(self.identifier, saved.text)
        self.assertIn("Remove saved creator", self.discover().text)
        self.client.post(path, data={"csrf": csrf, "action": "remove"})
        self.assertIn("No saved creators yet", self.client.get("/saved-creators").text)
        self.sign_in("business")
        self.assertNotIn(self.identifier, self.client.get("/saved-creators").text)
