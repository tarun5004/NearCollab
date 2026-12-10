import hashlib
import os
import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.connection import connect
from app.features.notifications.application import dispatch_pending
from app.features.notifications.infrastructure import add_notification
from app.main import app


@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class NotificationTests(unittest.TestCase):
    def setUp(self):
        variables = patch.dict(os.environ, {
            "DATABASE_URL": os.environ["NEARCOLLAB_INTEGRATION_DATABASE_URL"],
            "APP_PUBLIC_URL": "https://nearcollab.example",
        })
        variables.start()
        self.addCleanup(variables.stop)
        self.ids = []
        self.addCleanup(self.delete_users)
        self.client, self.user_id = self.user()
        self.client.get("/notifications")

    def delete_users(self):
        with connect() as connection:
            connection.execute("DELETE FROM users WHERE id = ANY(%s)", (self.ids,))

    def user(self):
        token = secrets.token_urlsafe(32)
        with connect() as connection:
            user_id = connection.execute(
                "INSERT INTO users (email, role) VALUES (%s, 'creator') RETURNING id",
                (f"{secrets.token_hex(10)}@example.test",),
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

    def seed(self, category):
        with connect() as connection:
            add_notification(connection, self.user_id, "Draft feedback ready.", "/offers", category)
            item = connection.execute(
                "SELECT id FROM notifications WHERE recipient_id = %s ORDER BY created_at DESC LIMIT 1",
                (self.user_id,),
            ).fetchone()
            connection.execute(
                "UPDATE outbox_events SET next_attempt_at = '2000-01-01' WHERE notification_id = %s",
                (item["id"],),
            )
            return item["id"]

    def post(self, client, path, **data):
        return client.post(path, data={"csrf": client.cookies["nearcollab_csrf"], **data})

    def test_inbox_filters_ownership_and_read_redirect(self):
        item = self.seed("feedback")
        self.assertIn("unread-dot", self.client.get("/notifications?category=feedback").text)
        self.assertNotIn("Draft feedback ready.", self.client.get("/notifications?category=payouts").text)
        other, _ = self.user()
        other.get("/notifications")
        self.assertEqual(self.post(other, f"/notifications/{item}").status_code, 404)
        opened = self.post(self.client, f"/notifications/{item}")
        self.assertEqual(opened.headers["location"], "/offers")
        self.assertNotIn("unread-dot", self.client.get("/notifications").text)

    def test_dispatch_retries_and_respects_preferences(self):
        item = self.seed("feedback")
        with patch("app.features.notifications.application.send_mail", side_effect=OSError("unavailable")):
            self.assertEqual(dispatch_pending(limit=1), 0)
        with connect() as connection:
            state = connection.execute(
                "SELECT attempts, sent_at FROM outbox_events WHERE notification_id = %s", (item,)
            ).fetchone()
            self.assertEqual(state["attempts"], 1)
            self.assertIsNone(state["sent_at"])
            connection.execute(
                "UPDATE outbox_events SET next_attempt_at = '2000-01-01' WHERE notification_id = %s", (item,)
            )
        with patch("app.features.notifications.application.send_mail") as send:
            self.assertEqual(dispatch_pending(limit=1), 1)
            self.assertIn("https://nearcollab.example/offers", send.call_args.args[2])
        settings = self.post(self.client, "/account/settings", locality="Noida", email_categories=["offers"])
        self.assertEqual(settings.status_code, 303)
        item = self.seed("feedback")
        with patch("app.features.notifications.application.send_mail") as send:
            self.assertEqual(dispatch_pending(limit=1), 0)
            send.assert_not_called()
        with connect() as connection:
            state = connection.execute(
                "SELECT discarded_at FROM outbox_events WHERE notification_id = %s", (item,)
            ).fetchone()
            self.assertIsNotNone(state["discarded_at"])
