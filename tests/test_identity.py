import os
import re
import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.connection import connect
from app.features.identity.domain import SignInError, normalize_email
from app.main import app


class EmailValidationTests(unittest.TestCase):
    def test_normalizes_email(self):
        self.assertEqual(normalize_email(" Shop+Owner@Example.com "), "shop+owner@example.com")

    def test_rejects_header_injection(self):
        with self.assertRaises(SignInError):
            normalize_email("owner@example.com\nBcc: other@example.com")


@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class SignInTests(unittest.TestCase):
    def setUp(self):
        self.settings = patch.dict(os.environ, {
            "DATABASE_URL": os.environ["NEARCOLLAB_INTEGRATION_DATABASE_URL"],
            "OTP_SECRET": secrets.token_hex(32),
        })
        self.settings.start()
        self.addCleanup(self.settings.stop)
        self.mail = patch("app.features.identity.infrastructure.send_code")
        self.send_code = self.mail.start()
        self.addCleanup(self.mail.stop)
        self.client = TestClient(app, base_url="https://testserver", follow_redirects=False)
        self.addCleanup(self.client.close)
        self.email = f"{secrets.token_hex(8)}@example.test"

    def post(self, path, **data):
        return self.client.post(path, data={"csrf": self.client.cookies["nearcollab_csrf"], **data})

    def start_sign_in(self):
        self.assertEqual(self.client.get("/sign-in").status_code, 200)
        self.assertEqual(self.post("/sign-in", email=self.email).headers["location"], "/sign-in/verify")
        return self.send_code.call_args.args[1]

    def test_verifies_and_consumes_code_then_persists_role(self):
        code = self.start_sign_in()
        challenge = self.client.cookies["nearcollab_otp"]
        response = self.post("/sign-in/verify", code=code)
        self.assertEqual(response.headers["location"], "/sign-in/role")
        self.assertRegex(response.headers.get_list("set-cookie")[0], re.compile("HttpOnly.*Secure"))
        self.assertEqual(self.post("/sign-in/role", role="business").headers["location"], "/account")
        self.assertIn("Business / Shop", self.client.get("/account").text)
        self.post("/sign-in/role", role="creator")
        self.assertIn("Business / Shop", self.client.get("/account").text)
        self.assertEqual(self.post("/sign-out").headers["location"], "/")
        self.assertEqual(self.client.get("/account").headers["location"], "/sign-in")
        self.client.get("/sign-in")
        self.client.cookies.set("nearcollab_otp", challenge)
        self.assertEqual(self.post("/sign-in/verify", code=code).status_code, 400)

    def test_enforces_csrf_attempts_expiry_and_resend(self):
        code = self.start_sign_in()
        wrong = "000000" if code != "000000" else "111111"
        self.assertEqual(self.client.post("/sign-in/verify", data={"csrf": "wrong", "code": code}).status_code, 403)
        self.assertEqual(self.post("/sign-in/resend").status_code, 400)
        for _ in range(5):
            self.assertEqual(self.post("/sign-in/verify", code=wrong).status_code, 400)
        self.assertEqual(self.post("/sign-in/verify", code=code).status_code, 400)
        with connect() as connection:
            connection.execute(
                "UPDATE email_otp_challenges SET sent_at = now() - interval '31 seconds' WHERE email = %s",
                (self.email,),
            )
        self.assertEqual(self.post("/sign-in/resend").status_code, 303)
        self.assertEqual(self.send_code.call_count, 2)
        new_code = self.send_code.call_args.args[1]
        with connect() as connection:
            connection.execute(
                "UPDATE email_otp_challenges SET expires_at = now() WHERE email = %s", (self.email,)
            )
        self.assertEqual(self.post("/sign-in/verify", code=new_code).status_code, 400)

    def test_retries_delivery_failure(self):
        self.client.get("/sign-in")
        self.send_code.side_effect = OSError("mail service unavailable")
        self.assertIn("Code delivery is unavailable", self.post("/sign-in", email=self.email).text)
        self.send_code.side_effect = None
        self.assertEqual(self.post("/sign-in", email=self.email).status_code, 303)

    def test_campaign_intent_survives_email_verification_and_role_selection(self):
        target = "/campaigns/new?creator=9bb6bf90-f257-4ef2-941c-4517397272f9&budget=3000"
        self.client.get("/sign-in", params={"next": target})
        code = self.start_sign_in()
        self.assertEqual(self.post("/sign-in/verify", code=code).headers["location"], "/sign-in/role")
        self.assertEqual(self.post("/sign-in/role", role="business").headers["location"], target)
        self.assertNotIn("nearcollab_continue", self.client.cookies)

    def test_new_creator_lands_on_setup_and_external_continuation_is_ignored(self):
        self.client.get("/sign-in", params={"next": "//outside.example/redirect"})
        self.assertNotIn("nearcollab_continue", self.client.cookies)
        code = self.start_sign_in()
        self.post("/sign-in/verify", code=code)
        self.assertEqual(self.post("/sign-in/role", role="creator").headers["location"], "/creator/profile")
