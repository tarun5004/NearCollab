from app.features.bookings.domain import CANCELLATION_POLICY, PLATFORM_FEE_PAISE, POLICY_VERSION, RELEASE_CONDITION


def start_booking(connection, campaign_id, invite_id, business_id):
    # Serialize bookings per business, then take the campaign row before testing its slot and first-booking fee.
    profile = connection.execute(
        "SELECT business_name FROM business_profiles WHERE user_id = %s FOR UPDATE",
        (business_id,),
    ).fetchone()
    campaign = connection.execute(
        "SELECT * FROM campaigns WHERE id = %s AND business_id = %s FOR UPDATE",
        (campaign_id, business_id),
    ).fetchone()
    if campaign is None or profile is None:
        return None
    connection.execute(
        """
        UPDATE bookings SET status = 'cancelled' WHERE business_id = %s
        AND status = 'awaiting_payment' AND slot_expires_at <= now()
        """,
        (business_id,),
    )
    existing = connection.execute(
        "SELECT id, invite_id FROM bookings WHERE campaign_id = %s AND status <> 'cancelled'",
        (campaign_id,),
    ).fetchone()
    if existing:
        return {"existing": True, **existing}
    invite = connection.execute(
        """
        SELECT i.*, p.display_name FROM campaign_invites i
        JOIN creator_profiles p ON p.user_id = i.creator_id
        WHERE i.id = %s AND i.campaign_id = %s AND i.status = 'interested' AND i.expires_at > now()
        """,
        (invite_id, campaign_id),
    ).fetchone()
    if invite is None:
        return None
    prior = connection.execute(
        "SELECT 1 FROM bookings WHERE business_id = %s AND status <> 'cancelled' LIMIT 1", (business_id,)
    ).fetchone()
    booking = connection.execute(
        """
        INSERT INTO bookings (campaign_id, invite_id, business_id, creator_id, slot_expires_at)
        VALUES (%s, %s, %s, %s, LEAST(now() + interval '30 minutes', %s)) RETURNING id, invite_id
        """,
        (campaign_id, invite_id, business_id, invite["creator_id"], invite["expires_at"]),
    ).fetchone()
    connection.execute(
        """
        INSERT INTO terms_snapshots (
            booking_id, project_title, business_name, creator_name, locality, shoot_date, timezone,
            posting, deliverables, payout_paise, platform_fee_paise, revisions, usage_rights, review_days,
            cancellation_policy, release_condition, policy_version
        ) VALUES (%s, %s, %s, %s, %s, %s, 'Asia/Kolkata', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            booking["id"], campaign["goal"], profile["business_name"], invite["display_name"],
            campaign["locality"], campaign["shoot_date"], invite["posting"], invite["deliverables"],
            invite["payout_paise"], PLATFORM_FEE_PAISE if prior else 0, invite["revisions"],
            invite["usage_rights"], invite["review_days"], CANCELLATION_POLICY, RELEASE_CONDITION, POLICY_VERSION,
        ),
    )
    return booking


def list_bookings(connection, user_id):
    return connection.execute(
        """
        SELECT b.id, b.status, t.project_title, t.business_name, t.creator_name, t.shoot_date, t.posting, t.payout_paise,
               p.status AS payout_state, c.avatar_url,
               EXISTS (
                   SELECT 1 FROM deliverables d WHERE d.booking_id = b.id AND d.kind = 'file'
               ) AS final_file_shared
        FROM bookings b JOIN terms_snapshots t ON t.booking_id = b.id
        LEFT JOIN creator_profiles c ON c.user_id = b.creator_id
        LEFT JOIN payouts p ON p.booking_id = b.id
        WHERE b.business_id = %(user)s OR (b.creator_id = %(user)s AND b.confirmed_at IS NOT NULL)
        ORDER BY b.created_at DESC LIMIT 100
        """,
        {"user": user_id},
    ).fetchall()


def room(connection, booking_id, user_id, *, lock=False):
    query = """
        SELECT b.*, t.*, p.demo_art, c.avatar_url, now() >= b.slot_expires_at AS checkout_expired FROM bookings b
        JOIN terms_snapshots t ON t.booking_id = b.id
        JOIN business_profiles p ON p.user_id = b.business_id
        JOIN creator_profiles c ON c.user_id = b.creator_id
        WHERE b.id = %(booking)s AND
            (b.business_id = %(user)s OR (b.creator_id = %(user)s AND b.confirmed_at IS NOT NULL))
    """
    if lock:
        query += " FOR UPDATE OF b"
    return connection.execute(query, {"booking": booking_id, "user": user_id}).fetchone()


def list_messages(connection, booking_id):
    return list(reversed(connection.execute(
        "SELECT id, author_id, body, sent_at FROM messages WHERE booking_id = %s ORDER BY id DESC LIMIT 100",
        (booking_id,),
    ).fetchall()))


def messages_after(connection, booking_id, after, limit):
    return connection.execute(
        """SELECT id, author_id, body, sent_at FROM messages
           WHERE booking_id = %s AND id > %s ORDER BY id LIMIT %s""",
        (booking_id, after, limit),
    ).fetchall()


def add_message(connection, booking_id, user_id, body, request_id=None):
    return connection.execute(
        """
        INSERT INTO messages (booking_id, author_id, body, request_id) VALUES (%s, %s, %s, %s)
        ON CONFLICT (booking_id, author_id, request_id) DO NOTHING RETURNING id
        """,
        (booking_id, user_id, body, request_id),
    ).fetchone()


def list_deliverables(connection, booking_id):
    return connection.execute(
        """
        SELECT id, kind, version, live_url, review, review_note, created_at, review_due_at
        FROM deliverables WHERE booking_id = %s ORDER BY created_at, version
        """,
        (booking_id,),
    ).fetchall()


def current_draft(connection, booking_id):
    return connection.execute(
        "SELECT id, version FROM deliverables WHERE booking_id = %s AND kind = 'draft' ORDER BY version DESC LIMIT 1",
        (booking_id,),
    ).fetchone()


def add_draft(connection, booking, version, content):
    connection.execute(
        """
        INSERT INTO deliverables (booking_id, kind, version, asset, review_due_at)
        VALUES (%s, 'draft', %s, %s, now() + %s * interval '1 day')
        """,
        (booking["id"], version, content, booking["review_days"]),
    )


def record_review(connection, draft_id, decision, note):
    connection.execute("UPDATE deliverables SET review = %s, review_note = %s WHERE id = %s", (decision, note, draft_id))


def add_delivery(connection, booking_id, kind, content=None, live_url=None):
    return connection.execute(
        """INSERT INTO deliverables (booking_id, kind, version, asset, live_url) VALUES (%s, %s, 1, %s, %s)
        ON CONFLICT (booking_id, kind, version) DO NOTHING RETURNING id""",
        (booking_id, kind, content, live_url),
    ).fetchone()


def accept_file(connection, booking_id):
    return connection.execute(
        "UPDATE deliverables SET review = 'accepted' WHERE booking_id = %s AND kind = 'file' AND review = 'pending' RETURNING id",
        (booking_id,),
    ).fetchone()


def update_status(connection, booking_id, status):
    connection.execute("UPDATE bookings SET status = %s, last_activity_at = now() WHERE id = %s", (status, booking_id))


def load_content(connection, booking_id, asset_id):
    return connection.execute("SELECT asset FROM deliverables WHERE id = %s AND booking_id = %s", (asset_id, booking_id)).fetchone()


def create_dispute(connection, booking, user_id, kind, text):
    connection.execute(
        "INSERT INTO disputes (booking_id, opened_by, kind, description, previous_booking_status) VALUES (%s, %s, %s, %s, %s)",
        (booking["id"], user_id, kind, text, booking["status"]),
    )


def load_dispute(connection, booking_id):
    return connection.execute(
        "SELECT kind, description, status FROM disputes WHERE booking_id = %s ORDER BY opened_at DESC LIMIT 1",
        (booking_id,),
    ).fetchone()


def save_review(connection, booking_id, rating, body):
    connection.execute("INSERT INTO reviews VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (booking_id, rating, body))


def load_review(connection, booking_id):
    return connection.execute(
        "SELECT rating, body FROM reviews WHERE booking_id = %s", (booking_id,)
    ).fetchone()
