import unittest

from app.lambda_handler import handler


def request(path: str, query: str = "") -> dict:
    """Send the API Gateway HTTP API event shape to the Lambda entrypoint."""
    event = {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"host": "example.test"},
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
        self.assertIn("Selected locality: Greater Noida.", response["body"])
        self.assertIn("Demo data", response["body"])

        for asset in ("landing.css", "landing.js", "creator.webp", "shop.webp"):
            with self.subTest(asset=asset):
                path = f"/static/{asset}"
                self.assertIn(path, response["body"])
                self.assertEqual(request(path)["statusCode"], 200)

    def test_unknown_locality_falls_back_to_noida(self):
        response = request("/", "locality=Unknown")
        self.assertIn("<option selected>Noida</option>", response["body"])
        self.assertIn('id="locality-preview" class="preview" role="status" hidden', response["body"])


    def test_sign_in_screen_and_assets(self):
        response = request("/sign-in")
        self.assertEqual(response["statusCode"], 200)
        self.assertIn("Enter your email", response["body"])
        self.assertEqual(request("/static/sign-in.css")["statusCode"], 200)
        self.assertEqual(request("/static/sign-in.js")["statusCode"], 200)
