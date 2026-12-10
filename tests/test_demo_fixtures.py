import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DemoFixturesTests(unittest.TestCase):
    def test_creator_personas_have_distinct_portraits_handles_and_concepts(self):
        rows = [json.loads(path.read_text()) for path in (ROOT / "demo/creators").glob("*.json")]
        self.assertEqual(len(rows), 25)
        for key in ("slug", "display_name", "instagram", "portrait", "sample_title"):
            self.assertEqual(len({row[key] for row in rows}), 25, key)
        portraits = [ROOT / "app/web" / row["portrait"].lstrip("/") for row in rows]
        self.assertTrue(all(path.is_file() for path in portraits))
        self.assertEqual(len({path.read_bytes() for path in portraits}), 25)

    def test_business_personas_cover_sixteen_distinct_owners_and_briefs(self):
        rows = [json.loads(path.read_text()) for path in (ROOT / "demo/businesses").glob("*.json")]
        self.assertEqual(len(rows), 16)
        for key in ("slug", "owner_name", "business_name", "objective"):
            self.assertEqual(len({row[key] for row in rows}), 16, key)
