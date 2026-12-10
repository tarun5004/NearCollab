def add_notification(connection, recipient_id, message: str, href: str) -> None:
    notification = connection.execute(
        "INSERT INTO notifications (recipient_id, message, href) VALUES (%s, %s, %s) RETURNING id",
        (recipient_id, message, href),
    ).fetchone()
    connection.execute("INSERT INTO outbox_events (notification_id) VALUES (%s)", (notification["id"],))
