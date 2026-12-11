import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

from app.db.connection import connect
from app.features.feed import infrastructure as store
from app.features.feed.video_worker import process_one
from app.features.feed.domain import FeedError, validate_content
from app.main import app
from test_campaigns import CampaignFixture


def photo():
    data = BytesIO()
    Image.new("RGB", (10, 10), "green").save(data, "PNG")
    return data.getvalue()


class FeedMediaTests(unittest.TestCase):
    def test_storage_target_scopes_size_key_content_type_and_expiration(self):
        uid = uuid4()
        row = {"id": uid, "media_type": "video/mp4", "media_size": 4321}
        with patch.dict(os.environ, {"FEED_MEDIA_BUCKET": "private-feed"}), patch.object(store, "s3_client") as client:
            store.upload_target(row)
            client.return_value.generate_presigned_post.assert_called_once_with(
                Bucket="private-feed", Key=f"pending/{uid}",
                Fields={"Content-Type": "video/mp4"},
                Conditions=[{"Content-Type": "video/mp4"}, ["content-length-range", 4321, 4321]],
                ExpiresIn=600,
            )

    def test_image_type_and_video_track_are_verified(self):
        image = photo()
        validate_content(image, "image/png", len(image))
        with self.assertRaises(FeedError):
            validate_content(image, "image/jpeg", len(image))

        def box(tag, body):
            return (len(body) + 8).to_bytes(4, "big") + tag + body

        media = box(b"ftyp", b"isom") + box(b"free", b"") + box(b"mdat", b"pixels")
        for track_type in (b"soun", b"vide"):
            movie = media + box(b"moov", box(b"trak", box(b"mdia", box(b"hdlr", b"\0" * 8 + track_type))))
            if track_type == b"vide":
                validate_content(movie, "video/mp4", len(movie))
            else:
                with self.assertRaises(FeedError):
                    validate_content(movie, "video/mp4", len(movie))


@unittest.skipUnless(os.getenv("NEARCOLLAB_INTEGRATION_DATABASE_URL"), "set a disposable test database URL")
class FeedTests(CampaignFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {"FEED_MEDIA_BUCKET": "", "FEED_BLOB_ACCOUNT_URL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.owner_token = {"X-CSRF-Token": self.business.cookies["nearcollab_csrf"]}
        self.creator_token = {"X-CSRF-Token": self.creator.cookies["nearcollab_csrf"]}

    def test_both_roles_can_publish_and_replay_has_one_post(self):
        image = photo()
        for author, token in ((self.business, self.owner_token), (self.creator, self.creator_token)):
            payload = {"caption": "<b>New work</b>", "media_type": "image/png", "size": len(image)}
            self.assertEqual(author.post("/feed/uploads", json=payload).status_code, 403)
            reservation = author.post("/feed/uploads", headers=token, json=payload).json()
            post_id = reservation["id"]
            url = reservation["url"]
            publish = f"/feed/uploads/{post_id}/publish"
            media = f"/feed/media/{post_id}"
            if author is self.business:
                self.assertEqual(self.creator.put(url, content=image, headers=self.creator_token).status_code, 404)
            self.assertEqual(author.get(media).status_code, 404)
            self.assertEqual(author.put(url, content=image + b"over", headers=token).status_code, 413)
            self.assertEqual(author.put(url, content=image, headers=token).status_code, 204)
            with ThreadPoolExecutor(max_workers=2) as requests:
                statuses = list(requests.map(lambda _: author.post(publish, headers=token).status_code, range(2)))
            self.assertEqual(statuses, [204, 204])
            self.assertEqual(author.put(url, content=image, headers=token).status_code, 404)
            with TestClient(app) as anonymous:
                self.assertEqual(anonymous.get(media).status_code, 401)
            sample = self.creator.get(media, headers={"Range": "bytes=0-7"})
            self.assertEqual(sample.status_code, 206)
            self.assertEqual(sample.content, image[:8])
        feed = self.creator.get("/feed")
        self.assertEqual(feed.text.count("&lt;b&gt;New work&lt;/b&gt;"), 2)

    def test_profile_photo_is_optimized_and_kept_out_of_feed(self):
        image = photo()
        payload = {"caption": "", "purpose": "avatar", "media_type": "image/png", "size": len(image)}
        self.assertEqual(self.business.post("/feed/uploads", headers=self.owner_token, json=payload).status_code, 403)
        upload = self.creator.post("/feed/uploads", headers=self.creator_token, json=payload).json()
        self.assertEqual(self.creator.put(upload["url"], content=image, headers=self.creator_token).status_code, 204)
        self.assertEqual(self.creator.post(
            f"/feed/uploads/{upload['id']}/publish", headers=self.creator_token,
        ).status_code, 204)
        avatar = f"/creator/avatar/{upload['id']}"
        self.assertIn(avatar, self.creator.get("/creator/profile").text)
        save = self.post(self.creator, "/creator/profile", {
            "display_name": "Updated creator", "locality": "Noida", "travel_km": 25,
            "niches": "Product shoots", "languages": "Hindi", "video_rate": 2500,
            "available_from": str(self.shoot), "available_until": str(self.shoot),
            "avatar_url": "", "published": "true",
        })
        self.assertEqual(save.status_code, 303, save.text)
        self.assertIn(avatar, self.creator.get("/creator/profile").text)
        self.assertEqual(self.business.get(avatar).headers["content-type"], "image/webp")
        self.assertNotIn(avatar, self.business.get("/feed").text)
        self.assertEqual(self.creator.get(f"/feed/media/{upload['id']}").status_code, 404)
        with connect() as connection:
            connection.execute("UPDATE creator_profiles SET published = false WHERE user_id = %s", (self.creator_id,))
        self.assertEqual(self.business.get(avatar).status_code, 404)
        self.assertEqual(self.creator.get(avatar).status_code, 200)

    def test_video_is_hidden_until_worker_finishes(self):
        def box(tag, body):
            return (len(body) + 8).to_bytes(4, "big") + tag + body

        video = (box(b"ftyp", b"isom") + box(b"mdat", b"video bytes")
                 + box(b"moov", box(b"trak", box(b"mdia", box(b"hdlr", b"\0" * 8 + b"vide")))))
        payload = {"caption": "Queued clip", "media_type": "video/mp4", "size": len(video)}
        upload = self.creator.post("/feed/uploads", headers=self.creator_token, json=payload).json()
        path = f"/feed/uploads/{upload['id']}"
        self.assertEqual(self.creator.put(upload["url"], content=video, headers=self.creator_token).status_code, 204)
        with patch.dict(os.environ, {"FEED_VIDEO_WORKER": "1"}):
            self.assertEqual(self.creator.post(f"{path}/publish", headers=self.creator_token).status_code, 202)
            self.assertEqual(self.creator.post(f"{path}/publish", headers=self.creator_token).status_code, 202)
        self.assertEqual(self.business.get(path).status_code, 404)
        self.assertEqual(self.creator.get(path).json()["state"], "processing")
        self.assertNotIn("Queued clip", self.business.get("/feed").text)
        with patch("app.features.feed.video_worker.transcode", return_value=(video, "video/mp4")):
            self.assertTrue(process_one())
        self.assertEqual(self.creator.get(path).json()["state"], "published")
        self.assertIn("Queued clip", self.business.get("/feed").text)

    def test_keyset_page_has_no_overlap(self):
        with connect() as connection:
            connection.execute(
                """
                INSERT INTO feed_posts (id, author_id, caption, media_type, media_size, published_at)
                SELECT gen_random_uuid(), %s, 'page test ' || n, 'image/png', 1, now()
                FROM generate_series(1, 14) AS n
                """,
                (self.business_id,),
            )
        first = self.creator.get("/feed").text
        cursor = re.search(r'href="(/feed\?before=[^"]+)"', first).group(1)
        second = self.creator.get(unescape(cursor))
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(len(re.findall(r"<p class=\"feed-caption\">page test", first)), 12)
        self.assertEqual(len(re.findall(r"<p class=\"feed-caption\">page test", second.text)), 2)
