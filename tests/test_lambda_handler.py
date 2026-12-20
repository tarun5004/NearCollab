import unittest
from unittest.mock import patch

from app.lambda_handler import handler


def request(path: str, query: str = "", headers: dict | None = None) -> dict:
    """Send the API Gateway HTTP API event shape to the Lambda entrypoint."""
    event = {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"host": "example.test", **(headers or {})},
        "requestContext": {
            "http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"},
        },
        "isBase64Encoded": False,
    }
    return handler(event, None)


class FoundationTests(unittest.TestCase):
    def test_health(self):
        response = request("/health")
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(response["body"], '{"status":"ok"}')

    def test_landing_and_assets(self):
        response = request("/", "locality=Greater+Noida")
        self.assertEqual(response["statusCode"], 200)
        self.assertIn("<option selected>Greater Noida</option>", response["body"])
        self.assertIn('action="/discover"', response["body"])
        self.assertIn("Demo data", response["body"])

        for asset in ("landing.css", "public-entry.css", "marketplace.css", "creator-still-life.webp", "fonts/manrope-latin.woff2"):
            with self.subTest(asset=asset):
                path = f"/static/{asset}"
                self.assertIn(path, response["body"])
                self.assertEqual(request(path)["statusCode"], 200)

    def test_unknown_locality_falls_back_to_noida(self):
        response = request("/", "locality=Unknown")
        self.assertIn("<option selected>Noida</option>", response["body"])


    def test_sign_in_screen_and_assets(self):
        response = request("/sign-in")
        self.assertEqual(response["statusCode"], 200)
        self.assertIn("Sign in to NearCollab", response["body"])
        self.assertEqual(request("/static/sign-in.css")["statusCode"], 200)
        self.assertEqual(request("/static/sign-in.js")["statusCode"], 200)

    def test_wordmark_asset_and_public_support_address(self):
        self.assertEqual(request("/static/fonts/bricolage-latin.woff2")["statusCode"], 200)
        self.assertIn("/static/fonts/bricolage-latin.woff2", request("/static/landing.css")["body"])
        for path in ("/", "/for-business", "/for-creators", "/sign-in", "/create-account"):
            with self.subTest(path=path):
                self.assertIn('href="mailto:hello.nearcollab@gmail.com"', request(path)["body"])

    def test_create_account_and_google_configuration(self):
        self.assertIn('href="/create-account"', request("/sign-in")["body"])
        self.assertIn('action="/create-account"', request("/create-account")["body"])
        env = {
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-only",
            "GOOGLE_REDIRECT_URI": "https://example.test/sign-in/google-callback",
        }
        with patch.dict("os.environ", env):
            signup = request("/create-account")["body"]
            self.assertIn("Sign up with Google", signup)
            self.assertIn("Send verification code", signup)
            self.assertIn("Hire local creators", signup)
            self.assertIn("Get booked by brands", signup)
            self.assertIn("Continue with Google", request("/sign-in")["body"])
            self.assertEqual(request("/static/google-sign-in.png")["statusCode"], 200)
        with patch.dict("os.environ", {"GOOGLE_CLIENT_ID": ""}):
            self.assertNotIn("Continue with Google", request("/sign-in")["body"])


    def test_reference_artwork_is_packaged_and_demo_entry_is_disabled_by_default(self):
        self.assertEqual(request("/static/demo/riya.webp")["statusCode"], 200)
        self.assertEqual(request("/static/demo/offer.webp")["statusCode"], 200)
        with patch.dict("os.environ", {"DEMO_SIGN_IN": "0", "PAYMENTS_MODE": "sandbox"}):
            self.assertNotIn("Open business demo", request("/sign-in")["body"])


    def test_public_role_entries_expose_their_respective_next_actions(self):
        home = request("/", "locality=Greater+Noida")["body"]
        self.assertIn('href="/for-business?locality=Greater%20Noida"', home)
        self.assertIn('href="/for-creators"', home)

        business = request("/for-business", "locality=Greater+Noida")
        self.assertEqual(business["statusCode"], 200)
        self.assertIn("<option selected>Greater Noida</option>", business["body"])
        self.assertIn('formaction="/campaigns/new"', business["body"])

        creator = request("/for-creators")
        self.assertEqual(creator["statusCode"], 200)
        self.assertIn('href="/sign-in?next=/creator/profile"', creator["body"])
        self.assertIn("Creator payout ₹3,000", creator["body"])

    def test_editorial_font_and_demo_access_guard(self):
        self.assertEqual(request("/static/interior.css")["statusCode"], 200)
        self.assertEqual(request("/static/fonts/fraunces-latin.woff2")["statusCode"], 200)
        with patch.dict("os.environ", {"DEMO_SIGN_IN": "0", "PAYMENTS_MODE": "sandbox"}):
            self.assertEqual(request("/sign-in/demo")["statusCode"], 404)
            self.assertNotIn('class="demo-entry-link"', request("/")["body"])
        with patch.dict("os.environ", {"DEMO_SIGN_IN": "1", "PAYMENTS_MODE": "sandbox"}):
            self.assertIn('class="demo-entry-link" href="/sign-in/demo"', request("/")["body"])


    def test_responsive_public_images_and_conditional_asset_cache(self):
        home = request("/")["body"]
        self.assertIn("/static/campaign-still-life-400.webp 400w", request("/for-business")["body"])
        self.assertIn("/static/creator-still-life-800.webp 800w", home)
        self.assertIn("What’s new on NearCollab", home)
        self.assertNotIn("page-guide.js", home)
        image = request("/static/campaign-still-life-400.webp")
        self.assertEqual(image["statusCode"], 200)
        self.assertEqual(image["headers"]["cache-control"], "public, max-age=86400")
        cache_hit = request("/static/campaign-still-life-400.webp", headers={"if-none-match": image["headers"]["etag"]})
        self.assertEqual(cache_hit["statusCode"], 304)
        self.assertEqual(cache_hit["headers"]["cache-control"], "public, max-age=86400")
        self.assertEqual(request("/static/booking-chat.js")["headers"]["cache-control"], "public, max-age=300")
        self.assertEqual(request("/service-worker.js")["headers"]["cache-control"], "no-cache")
        self.assertNotIn("public", request("/sign-in")["headers"]["cache-control"])
