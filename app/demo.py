"""Seed the board artwork and example records in an isolated preview database."""

from datetime import datetime, timedelta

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
        if connection.execute("SELECT 1 FROM preview_accounts LIMIT 1").fetchone():
            return
        accounts = {}
        for role in ("business", "creator"):
            row = connection.execute(
                "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id",
                (f"preview-{role}@example.test", role),
            ).fetchone()
            accounts[role] = row["id"]
            connection.execute("INSERT INTO preview_accounts VALUES (%s, %s)", (role, row["id"]))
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


if __name__ == "__main__":
    seed()
    print("Board preview data is ready")
