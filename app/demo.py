"""Seed the board artwork and example records in an isolated preview database."""

import json
from datetime import datetime, timedelta
from pathlib import Path

from app.db.connection import connect
from app.features.campaigns.domain import TIMEZONE
from app.features.creators.domain import Profile
from app.features.creators.infrastructure import save_profile


def seed() -> None:
    today = datetime.now(TIMEZONE).date()
    shoot = today + timedelta(days=9)
    with connect() as connection:
        connection.execute("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE")
        if connection.execute(
            "SELECT 1 FROM users u LEFT JOIN preview_accounts p ON u.id = p.user_id WHERE p.user_id IS NULL LIMIT 1"
        ).fetchone():
            raise ValueError("Use a dedicated database containing only preview accounts.")
        if not connection.execute("SELECT 1 FROM preview_accounts WHERE slug = 'business'").fetchone():
            seed_board(connection, today, shoot)
        seed_directory(connection, today)


def seed_board(connection, today, shoot):
    accounts = {}
    for role in ("business", "creator"):
        row = connection.execute(
            "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id",
            (f"preview-{role}@example.test", role),
        ).fetchone()
        accounts[role] = row["id"]
        connection.execute("INSERT INTO preview_accounts (role, user_id, slug) VALUES (%s, %s, %s)", (role, row["id"], role))
    business_id, creator_id = accounts["business"], accounts["creator"]
    save_profile(connection, creator_id, Profile(
        display_name="Riya Sharma", locality="Noida Sector 18", travel_km=25,
        niches="Electronics product demo", languages="Hindi, English",
        video_rate=2500, post_rate=3000, available_from=today, available_until=shoot + timedelta(days=7),
        portfolio=[], published=True,
    ))
    connection.execute(
        "UPDATE creator_profiles SET avatar_url = '/static/demo/riya.webp', is_demo = true WHERE user_id = %s",
        (creator_id,),
    )
    for position, name in enumerate(("headphones", "phone", "laptop"), start=1):
        connection.execute(
            "INSERT INTO portfolio_items VALUES (%s, %s, %s)", (creator_id, position, f"/static/demo/{name}.webp"),
        )
    connection.execute("INSERT INTO business_profiles VALUES (%s, 'TechPoint', true)", (business_id,))
    campaign_id = connection.execute(
        """
        INSERT INTO campaigns (business_id, goal, locality, shoot_date, budget_paise)
        VALUES (%s, 'Product demo', 'Noida Sector 18', %s, 300000) RETURNING id
        """,
        (business_id, shoot),
    ).fetchone()["id"]
    invite = connection.execute(
        """
        INSERT INTO campaign_invites (
            campaign_id, creator_id, posting, deliverables, payout_paise, revisions,
            usage_rights, review_days, expires_at
        ) VALUES (%s, %s, 'post', 'One Reel', 300000, 1, 'Brand ads for 90 days', 3, now() + interval '72 hours')
        RETURNING id
        """,
        (campaign_id, creator_id),
    ).fetchone()
    connection.execute(
        """
        INSERT INTO notifications (recipient_id, message, href, category)
        VALUES (%s, 'New offer from TechPoint', %s, 'offers')
        """,
        (creator_id, f"/offers/{invite['id']}"),
    )


def load_fixtures(role):
    root = Path(__file__).resolve().parents[1] / "demo" / role
    for record in sorted(root.glob("*.json")):
        yield json.loads(record.read_text())


def fixture_account(connection, role, slug):
    existing = connection.execute("SELECT user_id FROM preview_accounts WHERE slug = %s", (slug,)).fetchone()
    if existing:
        return existing["user_id"]
    row = connection.execute(
        "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id",
        (f"preview-{slug}@example.test", role),
    ).fetchone()
    user_id = row["id"]
    connection.execute("INSERT INTO preview_accounts (role, user_id, slug) VALUES (%s, %s, %s)", (role, user_id, slug))
    return user_id


def seed_directory(connection, today):
    for fixture in load_fixtures("creators"):
        user_id = fixture_account(connection, "creator", fixture["slug"])
        if connection.execute("SELECT 1 FROM demo_creator_details WHERE creator_id = %s", (user_id,)).fetchone():
            continue
        if not connection.execute("SELECT 1 FROM creator_profiles WHERE user_id = %s", (user_id,)).fetchone():
            start = today + timedelta(days=fixture["availability_start"])
            save_profile(connection, user_id, Profile(
                **{key: fixture[key] for key in ("display_name", "locality", "niches", "languages", "travel_km", "video_rate", "post_rate")},
                available_from=start, available_until=start + timedelta(days=fixture["availability_days"]),
                portfolio=[], published=True,
            ))
        portrait = Path(__file__).parent / "web" / fixture["portrait"].lstrip("/")
        if not portrait.is_file():
            raise ValueError(f"Missing demo portrait for {fixture['display_name']}")
        connection.execute(
            """
            UPDATE creator_profiles SET avatar_url = %s, is_demo = true
            WHERE user_id = %s AND (avatar_url IS NULL OR avatar_url = '/static/demo/riya.webp')
            """,
            (fixture["portrait"], user_id),
        )
        connection.execute(
            """
            INSERT INTO demo_creator_details (
                creator_id, bio, instagram, followers, average_views, audience_city, observed_on, sample_title, sample_brief
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, fixture["bio"], fixture["instagram"], fixture["followers"], fixture["average_views"],
             fixture["audience_city"], today, fixture["sample_title"], fixture["sample_brief"]),
        )
    for fixture in load_fixtures("businesses"):
        user_id = fixture_account(connection, "business", fixture["slug"])
        connection.execute(
            "INSERT INTO business_profiles (user_id, business_name) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (user_id, fixture["business_name"]),
        )
        connection.execute(
            """
            INSERT INTO demo_business_details (business_id, owner_name, category, locality, objective, typical_budget)
            VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING
            """,
            (user_id, fixture["owner_name"], fixture["category"], fixture["locality"], fixture["objective"], fixture["typical_budget"]),
        )


if __name__ == "__main__":
    seed()
    print("Board preview data is ready")
