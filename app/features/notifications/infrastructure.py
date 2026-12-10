def add_notification(connection, recipient_id, message: str, href: str, category: str = "offers") -> None:
    notification = connection.execute(
        "INSERT INTO notifications (recipient_id, message, href, category) VALUES (%s, %s, %s, %s) RETURNING id",
        (recipient_id, message, href, category),
    ).fetchone()
    connection.execute("INSERT INTO outbox_events (notification_id) VALUES (%s)", (notification["id"],))


def inbox(connection, user_id, category):
    return connection.execute(
        """
        SELECT id, message, href, created_at, read_at, category FROM notifications
        WHERE recipient_id = %s AND (%s = 'all' OR category = %s)
        ORDER BY created_at DESC, id DESC LIMIT 100
        """,
        (user_id, category, category),
    ).fetchall()


def open_notification(connection, user_id, notification_id):
    return connection.execute(
        """
        UPDATE notifications SET read_at = coalesce(read_at, now())
        WHERE id = %s AND recipient_id = %s RETURNING href
        """,
        (notification_id, user_id),
    ).fetchone()


def preferences(connection, user_id):
    return connection.execute(
        "SELECT email_categories, locality FROM notification_preferences WHERE user_id = %s",
        (user_id,),
    ).fetchone()


def save_preferences(connection, user_id, categories, locality):
    connection.execute(
        """
        INSERT INTO notification_preferences VALUES (%s, %s, %s)
        ON CONFLICT (user_id) DO UPDATE SET email_categories = excluded.email_categories, locality = excluded.locality
        """,
        (user_id, categories, locality),
    )


def next_delivery(connection):
    return connection.execute(
        """
        SELECT e.id, e.attempts, n.message, n.category, n.href, u.email, p.email_categories
        FROM outbox_events e JOIN notifications n ON n.id = e.notification_id
        JOIN users u ON u.id = n.recipient_id
        LEFT JOIN notification_preferences p ON p.user_id = u.id
        WHERE e.sent_at IS NULL AND e.discarded_at IS NULL AND e.next_attempt_at <= now()
        ORDER BY e.next_attempt_at, e.id LIMIT 1 FOR UPDATE OF e SKIP LOCKED
        """
    ).fetchone()


def mark_delivered(connection, event_id):
    connection.execute("UPDATE outbox_events SET sent_at = now() WHERE id = %s", (event_id,))


def discard(connection, event_id):
    connection.execute("UPDATE outbox_events SET discarded_at = now() WHERE id = %s", (event_id,))


def retry(connection, event_id, attempts):
    connection.execute(
        """
        UPDATE outbox_events SET attempts = %s, next_attempt_at = now() + %s * interval '1 minute',
            discarded_at = CASE WHEN %s >= 8 THEN now() ELSE NULL END WHERE id = %s
        """,
        (attempts, min(2 ** attempts, 120), attempts, event_id),
    )
