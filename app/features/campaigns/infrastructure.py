from app.features.campaigns.domain import CampaignDraft, InviteTerms


def save_draft(connection, business_id, draft: CampaignDraft):
    connection.execute(
        """
        INSERT INTO business_profiles VALUES (%s, %s) ON CONFLICT (user_id)
        DO UPDATE SET business_name = excluded.business_name
        """,
        (business_id, draft.business_name),
    )
    campaign = connection.execute(
        """
        INSERT INTO campaigns (business_id, goal, locality, shoot_date, budget_paise)
        VALUES (%s, %s, %s, %s, %s) RETURNING id
        """,
        (business_id, draft.goal, draft.locality, draft.shoot_date, draft.budget * 100),
    ).fetchone()
    return campaign["id"]


def list_campaigns(connection, business_id):
    return connection.execute(
        """
        SELECT c.id, c.goal, c.locality, c.shoot_date, count(i.id) AS invite_count,
               count(i.id) FILTER (
                   WHERE i.status = 'interested' AND i.expires_at > now()
                   AND NOT EXISTS (
                       SELECT 1 FROM bookings b WHERE b.campaign_id = c.id AND b.status <> 'cancelled'
                   )
               ) AS bookable_replies
        FROM campaigns c LEFT JOIN campaign_invites i ON i.campaign_id = c.id
        WHERE c.business_id = %s GROUP BY c.id ORDER BY c.created_at DESC LIMIT 100
        """,
        (business_id,),
    ).fetchall()


def load_campaign(connection, campaign_id, business_id, *, lock=False):
    query = """
        SELECT c.*, c.budget_paise / 100 AS budget, b.business_name, b.demo_art
        FROM campaigns c JOIN business_profiles b ON b.user_id = c.business_id
        WHERE c.id = %s AND c.business_id = %s
    """
    if lock:
        query += " FOR UPDATE OF c"
    return connection.execute(query, (campaign_id, business_id)).fetchone()


def create_invite(connection, campaign, creator_id, terms: InviteTerms):
    return connection.execute(
        """
        INSERT INTO campaign_invites (
            campaign_id, creator_id, posting, deliverables, payout_paise, revisions,
            usage_rights, review_days, expires_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s,
                LEAST(now() + interval '72 hours', (%s::date + time '23:59:59') AT TIME ZONE 'Asia/Kolkata'))
        ON CONFLICT (campaign_id, creator_id) DO NOTHING RETURNING id
        """,
        (
            campaign["id"], creator_id, terms.posting, terms.deliverables, terms.payout * 100,
            terms.revisions, terms.usage_rights, terms.review_days, campaign["shoot_date"],
        ),
    ).fetchone()


def campaign_invites(connection, campaign_id):
    return connection.execute(
        """
        SELECT i.id, i.creator_id, p.display_name, booking.id AS booking_id,
               CASE WHEN i.status = 'sent' AND i.expires_at <= now() THEN 'expired' ELSE i.status END AS status
        FROM campaign_invites i JOIN creator_profiles p ON p.user_id = i.creator_id
        LEFT JOIN bookings booking ON booking.campaign_id = i.campaign_id AND booking.invite_id = i.id
            AND booking.confirmed_at IS NOT NULL AND booking.status <> 'cancelled'
        WHERE i.campaign_id = %s ORDER BY i.sent_at DESC
        """,
        (campaign_id,),
    ).fetchall()


def creator_offers(connection, creator_id):
    return connection.execute(
        """
        SELECT i.id, c.goal, c.locality, c.shoot_date, b.business_name, booking.status AS booking_status,
               CASE WHEN i.status = 'sent' AND i.expires_at <= now() THEN 'expired' ELSE i.status END AS status
        FROM campaign_invites i
        JOIN campaigns c ON c.id = i.campaign_id JOIN business_profiles b ON b.user_id = c.business_id
        LEFT JOIN LATERAL (
            SELECT id, status FROM bookings
            WHERE campaign_id = i.campaign_id AND invite_id = i.id AND confirmed_at IS NOT NULL
            ORDER BY created_at DESC LIMIT 1
        ) booking ON true
        WHERE i.creator_id = %s ORDER BY i.sent_at DESC LIMIT 100
        """,
        (creator_id,),
    ).fetchall()


def load_offer(connection, offer_id, creator_id):
    return connection.execute(
        """
        SELECT i.*, i.payout_paise / 100 AS payout, c.goal, c.locality, c.shoot_date, b.business_name, b.demo_art,
               booking.id AS booking_id, booking.status AS booking_status,
               CASE WHEN i.status = 'sent' AND i.expires_at <= now() THEN 'expired' ELSE i.status END AS display_status
        FROM campaign_invites i
        JOIN campaigns c ON c.id = i.campaign_id JOIN business_profiles b ON b.user_id = c.business_id
        LEFT JOIN LATERAL (
            SELECT id, status FROM bookings
            WHERE campaign_id = i.campaign_id AND invite_id = i.id AND confirmed_at IS NOT NULL
            ORDER BY created_at DESC LIMIT 1
        ) booking ON true
        WHERE i.id = %s AND i.creator_id = %s
        """,
        (offer_id, creator_id),
    ).fetchone()


def respond(connection, offer_id, creator_id, status):
    return connection.execute(
        """
        UPDATE campaign_invites i SET status = %s, responded_at = now()
        FROM campaigns c
        WHERE i.id = %s AND i.creator_id = %s AND i.campaign_id = c.id
              AND i.status = 'sent' AND i.expires_at > now()
        RETURNING c.business_id, c.id AS campaign_id
        """,
        (status, offer_id, creator_id),
    ).fetchone()


def load_business(connection, business_id):
    return connection.execute(
        """
        SELECT b.business_name, d.owner_name, d.category, d.locality, d.objective, d.typical_budget
        FROM business_profiles b LEFT JOIN demo_business_details d ON d.business_id = b.user_id
        WHERE b.user_id = %s
        """,
        (business_id,),
    ).fetchone()
