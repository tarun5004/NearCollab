import os
from functools import lru_cache

from app.features.feed.domain import PAGE_SIZE


def reserve(connection, post_id, author_id, caption, media_type, size):
    # Serialize each author's reservations to bound outstanding uploads even across workers.
    connection.execute("SELECT id FROM users WHERE id = %s FOR NO KEY UPDATE", (author_id,))
    connection.execute(
        "DELETE FROM feed_posts WHERE author_id = %s AND published_at IS NULL AND expires_at <= now()",
        (author_id,),
    )
    return connection.execute(
        """
        INSERT INTO feed_posts (id, author_id, caption, media_type, media_size)
        SELECT %s, %s, %s, %s, %s WHERE (
            SELECT count(*) FROM feed_posts WHERE author_id = %s AND published_at IS NULL
        ) < 12
        RETURNING id, media_type, media_size
        """,
        (post_id, author_id, caption, media_type, size, author_id),
    ).fetchone()


def owned_post(connection, post_id, author_id, *, lock=False):
    return connection.execute(
        """
        SELECT id, media_type, media_size, published_at FROM feed_posts
        WHERE id = %s AND author_id = %s AND (published_at IS NOT NULL OR expires_at > now())
        """ + (" FOR UPDATE" if lock else ""),
        (post_id, author_id),
    ).fetchone()


def list_posts(connection, before):
    cursor_filter = "AND (p.published_at, p.id) < (%s, %s)" if before else ""
    return connection.execute(
        """
        SELECT p.id, p.caption, p.media_type, p.published_at, u.role,
               coalesce(c.display_name, b.business_name, CASE u.role
                   WHEN 'creator' THEN 'NearCollab creator' ELSE 'NearCollab business' END) AS author,
               c.avatar_url, pv.user_id IS NOT NULL AS demo
        FROM feed_posts p JOIN users u ON u.id = p.author_id
        LEFT JOIN creator_profiles c ON c.user_id = u.id
        LEFT JOIN business_profiles b ON b.user_id = u.id
        LEFT JOIN preview_accounts pv ON pv.user_id = u.id
        WHERE p.published_at IS NOT NULL
        """ + cursor_filter + " ORDER BY p.published_at DESC, p.id DESC LIMIT %s",
        (*(before or ()), PAGE_SIZE + 1),
    ).fetchall()


def media_info(connection, post_id):
    return connection.execute(
        "SELECT media_type FROM feed_posts WHERE id = %s AND published_at IS NOT NULL", (post_id,),
    ).fetchone()


def mark_published(connection, post_id):
    connection.execute("UPDATE feed_posts SET published_at = clock_timestamp() WHERE id = %s", (post_id,))


def write_local(connection, post_id, content):
    connection.execute(
        """INSERT INTO feed_local_media (post_id, content) VALUES (%s, %s)
           ON CONFLICT (post_id) DO UPDATE SET content = excluded.content""",
        (post_id, content),
    )


def read_local(connection, post_id):
    row = connection.execute("SELECT content FROM feed_local_media WHERE post_id = %s", (post_id,)).fetchone()
    return row["content"] if row else None


def media_bucket():
    return os.getenv("FEED_MEDIA_BUCKET", "")


@lru_cache(maxsize=1)
def s3_client():
    import boto3
    from botocore.config import Config

    return boto3.client("s3", config=Config(
        signature_version="s3v4", s3={"addressing_style": "virtual"},
        connect_timeout=3, read_timeout=8, retries={"total_max_attempts": 1},
    ))


def upload_target(post):
    post_id = post["id"]
    if not media_bucket():
        return {"url": f"/feed/uploads/{post_id}/bytes", "fields": None}
    size, media_type = post["media_size"], post["media_type"]
    return s3_client().generate_presigned_post(
        Bucket=media_bucket(), Key=f"pending/{post_id}",
        Fields={"Content-Type": media_type},
        Conditions=[{"Content-Type": media_type}, ["content-length-range", size, size]],
        ExpiresIn=600,
    )


def read_pending(connection, post, bucket):
    if not bucket:
        return read_local(connection, post["id"])
    from botocore.exceptions import ClientError

    try:
        response = s3_client().get_object(Bucket=bucket, Key=f"pending/{post['id']}")
    except ClientError as error:
        if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise
    with response["Body"] as body:
        return body.read(post["media_size"] + 1)


def write_published(post, content, bucket):
    if bucket:
        s3_client().put_object(
            Bucket=bucket, Key=f"posts/{post['id']}", Body=content,
            ContentType=post["media_type"], CacheControl="private, no-store",
        )


def signed_media(post_id, bucket):
    return s3_client().generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": f"posts/{post_id}"}, ExpiresIn=900,
    )
