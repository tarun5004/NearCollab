from io import BytesIO
import json
import os
import re
import secrets
import time
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from fastapi.testclient import TestClient
from google.auth import crypt, jwt
import rsa
import urllib3

from app.db.connection import connect
from app.features.identity import google
from app.features.identity import social_provider
from app.features.identity.domain import SignInError, normalize_email
from app.main import app


class EmailValidationTests(unittest.TestCase):
    def test_normalizes_email(self):
        self.assertEqual(normalize_email(" Shop+Owner@Example.com "), "shop+owner@example.com")

    def test_rejects_header_injection(self):
        with self.assertRaises(SignInError):
            normalize_email("owner@example.com\nBcc: other@example.com")


class GoogleProviderTests(unittest.TestCase):
    def test_token_verification_fetches_certificates_with_a_transport(self):
        config = ("test-client", "test-only", "https://testserver/sign-in/google-callback")
        public_key, private_key = rsa.newkeys(2048)
        signer = crypt.RSASigner.from_string(private_key.save_pkcs1(), key_id="test-key")
        now = int(time.time())
        claims = {"iss": "https://accounts.google.com", "aud": config[0], "iat": now, "exp": now + 300,
                  "sub": "test-subject", "nonce": "test-nonce"}
        token = jwt.encode(signer, claims).decode()
        exchange = BytesIO(json.dumps({"id_token": token}).encode())
        keys = json.dumps({"test-key": public_key.save_pkcs1().decode()}).encode()
        with patch.object(google, "urlopen", return_value=exchange), patch(
            "urllib3.PoolManager.request", return_value=urllib3.HTTPResponse(body=keys, status=200),
        ) as certificates:
            self.assertEqual(google.claims(config, "test-code", "test-verifier"), claims)

        certificates.assert_called_once()
        self.assertEqual(urlsplit(certificates.call_args.args[1]).hostname, "www.googleapis.com")

    def test_instagram_connection_reads_professional_identity_without_storing_token(self):
        config = social_provider.Configuration("test-app", "test-only", "https://testserver/callback", "v25.0")
        params = parse_qs(urlsplit(
            social_provider.authorization_url("instagram", config, "test-state", "test-verifier")
        ).query)
        self.assertEqual(params["scope"], ["instagram_business_basic"])
        with patch.object(social_provider, "provider_json", side_effect=[
            {"access_token": "test-provider-token"},
            {"user_id": "1234", "username": "local.creator"},
        ]) as provider:
            self.assertEqual(social_provider.exchange("instagram", config, "test-code", "test-verifier"),
                             ("1234", "https://www.instagram.com/local.creator"))
            self.assertEqual(provider.call_args.args[0], "https://graph.instagram.com/v25.0/me?fields=user_id,username")
            self.assertEqual(provider.call_args.kwargs["token"], "test-provider-token")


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

    def finish_setup(self, role, **overrides):
        self.assertEqual(self.post("/sign-in/role", role=role).headers["location"], "/account/setup")
        self.assertEqual(self.client.get("/account/setup").status_code, 200)
        fields = dict(full_name="Aanya Sharma", locality="Noida", specialty="Product reels")
        fields.update(
            {"instagram": "@local.creator"} if role == "creator" else
            {"business_name": "Sunday Ceramics", "shop_area": "Sector 18"}
        )
        return self.post("/account/setup", **{**fields, **overrides})

    def test_verifies_and_consumes_code_then_persists_role(self):
        code = self.start_sign_in()
        challenge = self.client.cookies["nearcollab_otp"]
        response = self.post("/sign-in/verify", code=code)
        self.assertEqual(response.headers["location"], "/sign-in/role")
        self.assertRegex(response.headers.get_list("set-cookie")[0], re.compile("HttpOnly.*Secure"))
        self.assertEqual(self.finish_setup("business").headers["location"], "/account")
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
        response = self.post("/sign-in", email=self.email)
        self.assertEqual(response.status_code, 503)
        self.assertIn("Code delivery is unavailable", response.text)
        self.send_code.side_effect = None
        self.assertEqual(self.post("/sign-in", email=self.email).status_code, 303)

    def test_campaign_intent_survives_email_verification_and_role_selection(self):
        target = "/campaigns/new?creator=9bb6bf90-f257-4ef2-941c-4517397272f9&budget=3000"
        self.client.get("/sign-in", params={"next": target})
        code = self.start_sign_in()
        self.assertEqual(self.post("/sign-in/verify", code=code).headers["location"], "/sign-in/role")
        self.assertEqual(self.finish_setup("business").headers["location"], target)
        self.assertNotIn("nearcollab_continue", self.client.cookies)

    def test_new_creator_lands_on_setup_and_external_continuation_is_ignored(self):
        self.client.get("/sign-in", params={"next": "//outside.example/redirect"})
        self.assertNotIn("nearcollab_continue", self.client.cookies)
        code = self.start_sign_in()
        self.post("/sign-in/verify", code=code)
        self.assertEqual(self.finish_setup("creator").headers["location"], "/creator/profile")

    def test_create_account_uses_verified_email_and_role_selection(self):
        self.assertIn("Create an account", self.client.get("/create-account").text)
        self.assertEqual(self.post("/create-account", email=self.email).headers["location"], "/sign-in/verify")
        self.assertIn("Verify your email", self.client.get("/sign-in/verify").text)
        code = self.send_code.call_args.args[1]
        self.assertEqual(self.post("/sign-in/verify", code=code).headers["location"], "/sign-in/role")
        self.assertNotIn("nearcollab_signup", self.client.cookies)
        self.assertEqual(self.post("/sign-in/role", role="business").headers["location"], "/account/setup")
        self.assertIn("Finish setup", self.client.get("/account").text)
        self.assertIn("Finish setup", self.client.get("/notifications").text)
        self.assertEqual(self.client.get("/campaigns/new").headers["location"], "/account/setup")
        self.assertEqual(self.client.get("/feed", headers={"accept": "application/json"}).status_code, 403)
        self.assertEqual(self.client.post("/account/setup", data={}).status_code, 422)
        self.assertEqual(self.post("/account/setup", full_name="Aanya Sharma", locality="Noida",
                                   specialty="Ceramics", business_name="Sunday Ceramics").status_code, 400)
        saved = self.post("/account/setup", full_name="Aanya Sharma", locality="Noida",
                          specialty="Ceramics", business_name="Sunday Ceramics", shop_area="Sector 18")
        self.assertEqual(saved.headers["location"], "/account")
        self.assertNotIn("Finish setup", self.client.get("/account").text)
        self.assertNotIn("Finish setup", self.client.get("/notifications").text)
        self.assertEqual(self.client.get("/campaigns/new").status_code, 200)

    def test_social_connection_requires_matching_session_and_can_disconnect(self):
        code = self.start_sign_in()
        self.post("/sign-in/verify", code=code)
        self.assertEqual(self.finish_setup("creator").headers["location"], "/creator/profile")
        settings = {
            "SOCIAL_CONNECT_ORIGIN": "https://testserver",
            "YOUTUBE_CLIENT_ID": "test-channel-client",
            "YOUTUBE_CLIENT_SECRET": "test-only",
            "INSTAGRAM_CLIENT_ID": "",
        }
        with patch.dict(os.environ, settings):
            page = self.client.get("/account/social")
            self.assertIn("Connect YouTube", page.text)
            self.assertIn("Instagram link", page.text)
            target = urlsplit(self.post("/account/social/youtube/connect").headers["location"])
            query = parse_qs(target.query)
            self.assertEqual(target.hostname, "accounts.google.com")
            self.assertEqual(query["code_challenge_method"], ["S256"])
            self.assertNotIn("client_secret", query)
            callback = {"state": query["state"][0], "code": "provider-test"}
            with TestClient(app, base_url="https://testserver", follow_redirects=False) as stranger:
                self.assertEqual(stranger.get("/account/social/youtube/callback", params=callback).headers["location"], "/sign-in")
            with patch("app.features.identity.social_provider.provider_json", side_effect=[
                {"access_token": "test-access"},
                {"items": [{"id": "UCabcdefghijklmnopqrstuv"}]},
            ]) as provider:
                self.assertEqual(self.client.get("/account/social/youtube/callback", params=callback).status_code, 303)
                self.assertEqual(provider.call_args.kwargs["token"], "test-access")
                self.assertEqual(self.client.get("/account/social/youtube/callback", params=callback).status_code, 400)
                self.assertEqual(provider.call_count, 2)
            self.assertIn("View connected profile", self.client.get("/account/social").text)
            self.assertEqual(self.post("/account/social/youtube/disconnect").status_code, 303)
            self.assertNotIn("View connected profile", self.client.get("/account/social").text)

    def test_google_signup_cancellation_keeps_the_create_account_screen(self):
        config = {
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-only",
            "GOOGLE_REDIRECT_URI": "https://testserver/sign-in/google-callback",
        }
        with patch.dict(os.environ, config):
            self.client.get("/create-account")
            response = self.post("/sign-in/google", creating=1)
            params = parse_qs(urlsplit(response.headers["location"]).query)
            callback = self.client.get("/sign-in/google-callback", params={"state": params["state"][0]})
            self.assertEqual(callback.status_code, 400)
            self.assertIn("Create an account", callback.text)
            self.assertIn("Google sign-in was cancelled", callback.text)

    def test_google_callback_binds_browser_uses_nonce_and_links_existing_user(self):
        email = f"{secrets.token_hex(8)}@gmail.com"
        with connect() as connection:
            user = connection.execute(
                "INSERT INTO users (email, role) VALUES (%s, 'creator') RETURNING id", (email,)
            ).fetchone()
        config = {
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-only",
            "GOOGLE_REDIRECT_URI": "https://testserver/sign-in/google-callback",
        }
        with patch.dict(os.environ, config), patch("app.features.identity.google.claims") as verify:
            self.client.get("/create-account", params={"next": "/creator/profile"})
            response = self.post("/sign-in/google")
            target = urlsplit(response.headers["location"])
            params = parse_qs(target.query)
            self.assertEqual(target.hostname, "accounts.google.com")
            self.assertEqual(params["code_challenge_method"], ["S256"])
            self.assertNotIn("client_secret", params)
            callback = {"state": params["state"][0], "code": "test-code"}
            with TestClient(app, base_url="https://testserver") as stranger:
                self.assertEqual(stranger.get("/sign-in/google-callback", params=callback).status_code, 400)
            verify.assert_not_called()

            browser = self.client.cookies["nearcollab_google"]
            verify.return_value = {
                "sub": secrets.token_hex(10), "email": email, "email_verified": True, "nonce": params["nonce"][0],
            }
            response = self.client.get("/sign-in/google-callback", params=callback)
            self.assertEqual(response.headers["location"], "/creator/profile")
            self.assertIn("no-referrer", response.headers["referrer-policy"])
            with connect() as connection:
                linked = connection.execute("SELECT user_id FROM google_identities WHERE subject = %s",
                                            (verify.return_value["sub"],)).fetchone()
            self.assertEqual(linked["user_id"], user["id"])

            self.client.get("/sign-in")
            self.post("/sign-out")
            self.client.cookies.set("nearcollab_google", browser)
            self.assertEqual(self.client.get("/sign-in/google-callback", params=callback).status_code, 400)
            verify.assert_called_once()

    def test_google_rejects_untrusted_email_or_nonce(self):
        config = {
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-only",
            "GOOGLE_REDIRECT_URI": "https://testserver/sign-in/google-callback",
        }
        with patch.dict(os.environ, config), patch("app.features.identity.google.claims") as verify:
            for email, matching_nonce in (("outside@example.test", True), ("creator@gmail.com", False)):
                self.client.get("/sign-in")
                params = parse_qs(urlsplit(self.post("/sign-in/google").headers["location"]).query)
                verify.return_value = {
                    "sub": secrets.token_hex(10), "email": email, "email_verified": True,
                    "nonce": params["nonce"][0] if matching_nonce else "unexpected",
                }
                result = self.client.get("/sign-in/google-callback", params={"state": params["state"][0], "code": "test"})
                self.assertEqual(result.status_code, 400)
                self.assertNotIn("nearcollab_session", self.client.cookies)

    def test_new_google_user_chooses_role(self):
        config = {
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-only",
            "GOOGLE_REDIRECT_URI": "https://testserver/sign-in/google-callback",
        }
        with patch.dict(os.environ, config), patch("app.features.identity.google.claims") as verify:
            self.client.get("/create-account")
            params = parse_qs(urlsplit(self.post("/sign-in/google").headers["location"]).query)
            verify.return_value = {
                "sub": secrets.token_hex(10), "email": f"{secrets.token_hex(8)}@gmail.com",
                "email_verified": True, "nonce": params["nonce"][0],
            }
            result = self.client.get("/sign-in/google-callback", params={"state": params["state"][0], "code": "test"})
            self.assertEqual(result.headers["location"], "/sign-in/role")
            rejected = self.finish_setup("creator", instagram="")
            self.assertEqual(rejected.status_code, 400)
            self.assertIn("Creators need an Instagram profile", rejected.text)
            invalid = self.post("/account/setup", full_name="Aanya Sharma", locality="Noida",
                                specialty="Product reels", instagram="https://instagram.com.example.test/handle")
            self.assertEqual(invalid.status_code, 400)
            saved = self.post("/account/setup", full_name="Aanya Sharma", locality="Noida",
                              specialty="Product reels", instagram="@local.creator",
                              tiktok="@localcreator", youtube="@localcreator")
            self.assertEqual(saved.headers["location"], "/creator/profile")
            self.assertIn("https://www.instagram.com/local.creator", self.client.get("/account/setup").text)
