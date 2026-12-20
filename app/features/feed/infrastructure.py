import os
from functools import lru_cache

from app.features.feed import azure_storage
from app.features.feed.domain import PAGE_SIZE

AZURE_STORAGE = "azure://"


def reserve(connection, post_id, author_id, caption, media_type, size, purpose):
    # Serialize each author's reservations to bound outstanding uploads even across workers.
    connection.execute("SELECT id FROM users WHERE id = %s FOR NO KEY UPDATE", (author_id,))
    connection.execute(
        "DELETE FROM feed_posts WHERE author_id = %s AND published_at IS NULL AND expires_at <= now() AND processing_at IS NULL",
        (author_id,),
    )
    return connection.execute(
        """
        INSERT INTO feed_posts (id, author_id, caption, media_type, media_size, purpose)
        SELECT %s, %s, %s, %s, %s, %s WHERE (
            SELECT count(*) FROM feed_posts WHERE author_id = %s AND published_at IS NULL AND processing_error IS NULL
        ) < 12
        RETURNING id, media_type, media_size
        """,
        (post_id, author_id, caption, media_type, size, purpose, author_id),
    ).fetchone()


def owned_post(connection, post_id, author_id, *, lock=False):
    return connection.execute(
        """
        SELECT * FROM feed_posts
        WHERE id = %s AND author_id = %s AND (published_at IS NOT NULL OR expires_at > now() OR processing_at IS NOT NULL)
        """ + (" FOR UPDATE" if lock else ""),
        (post_id, author_id),
    ).fetchone()


def list_posts(connection, before):
    cursor_filter = "AND (p.published_at, p.id) < (%s, %s)" if before else ""
    return connection.execute(
        """
        SELECT p.id, p.caption, p.media_type, p.published_at, p.author_id, u.role, c.published AS author_public,
               coalesce(c.display_name, b.business_name, CASE u.role
                   WHEN 'creator' THEN 'NearCollab creator' ELSE 'NearCollab business' END) AS author,
               c.avatar_url, pv.user_id IS NOT NULL AS demo
        FROM feed_posts p JOIN users u ON u.id = p.author_id
        LEFT JOIN creator_profiles c ON c.user_id = u.id
        LEFT JOIN business_profiles b ON b.user_id = u.id
        LEFT JOIN preview_accounts pv ON pv.user_id = u.id
        WHERE p.published_at IS NOT NULL AND p.purpose = 'post'
        """ + cursor_filter + " ORDER BY p.published_at DESC, p.id DESC LIMIT %s",
        (*(before or ()), PAGE_SIZE + 1),
    ).fetchall()


def media_info(connection, post_id, avatar=False):
    if avatar:
        return connection.execute(
            """SELECT p.media_type, p.author_id, c.published FROM feed_posts p
               JOIN creator_profiles c ON c.user_id = p.author_id
               WHERE p.id = %s AND p.published_at IS NOT NULL AND p.purpose = 'avatar'
                 AND c.avatar_url = '/creator/avatar/' || p.id""",
            (post_id,),
        ).fetchone()
    return connection.execute(
        "SELECT media_type FROM feed_posts WHERE id = %s AND published_at IS NOT NULL AND purpose = 'post'",
        (post_id,),
    ).fetchone()


def mark_published(connection, post, media_type):
    connection.execute(
        "UPDATE feed_posts SET published_at = clock_timestamp(), media_type = %s WHERE id = %s",
        (media_type, post["id"]),
    )
    if post["purpose"] == "avatar":
        connection.execute(
            "UPDATE creator_profiles SET avatar_url = %s WHERE user_id = %s",
            (f"/creator/avatar/{post['id']}", post["author_id"]),
        )


def queue_video(connection, post_id):
    connection.execute("UPDATE feed_posts SET processing_at = now() WHERE id = %s", (post_id,))


def claim_video(connection, token):
    return connection.execute(
        """
        UPDATE feed_posts SET lease_token = %s, lease_until = now() + interval '5 minutes'
        WHERE id = (
            SELECT id FROM feed_posts
            WHERE processing_at IS NOT NULL AND published_at IS NULL AND processing_error IS NULL
              AND (lease_until IS NULL OR lease_until <= now())
            ORDER BY processing_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
        ) RETURNING *
        """,
        (token,),
    ).fetchone()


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
    return os.getenv("FEED_MEDIA_BUCKET", "") or (AZURE_STORAGE if os.getenv("FEED_BLOB_ACCOUNT_URL") else "")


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
    bucket = media_bucket()
    if not bucket:
        return {"url": f"/feed/uploads/{post_id}/bytes", "fields": None}
    if bucket == AZURE_STORAGE:
        return {"url": azure_storage.url(f"pending/{post_id}", write=True, minutes=10), "fields": None,
                "headers": {"x-ms-blob-type": "BlockBlob", "If-None-Match": "*", "Content-Type": post["media_type"]}}
    size, media_type = post["media_size"], post["media_type"]
    return s3_client().generate_presigned_post(
        Bucket=bucket, Key=f"pending/{post_id}",
        Fields={"Content-Type": media_type},
        Conditions=[{"Content-Type": media_type}, ["content-length-range", size, size]],
        ExpiresIn=600,
    )


def pending_size(connection, post_id, bucket):
    key = f"pending/{post_id}"
    if not bucket:
        row = connection.execute(
            "SELECT octet_length(content) AS size FROM feed_local_media WHERE post_id = %s", (post_id,),
        ).fetchone()
        return row["size"] if row else None
    if bucket == AZURE_STORAGE:
        return azure_storage.pending_size(key)
    from botocore.exceptions import ClientError

    try:
        return s3_client().head_object(Bucket=bucket, Key=key)["ContentLength"]
    except ClientError as error:
        if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise


def read_pending(connection, post, bucket):
    if not bucket:
        return read_local(connection, post["id"])
    if bucket == AZURE_STORAGE:
        return azure_storage.read_pending(f"pending/{post['id']}", post["media_size"])
    from botocore.exceptions import ClientError

    try:
        response = s3_client().get_object(Bucket=bucket, Key=f"pending/{post['id']}")
    except ClientError as error:
        if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise
    with response["Body"] as body:
        return body.read(post["media_size"] + 1)


def write_published(connection, post, content, media_type, bucket):
    if not bucket:
        write_local(connection, post["id"], content)
    elif bucket == AZURE_STORAGE:
        azure_storage.write_published(f"posts/{post['id']}", content, media_type)
    else:
        s3_client().put_object(
            Bucket=bucket, Key=f"posts/{post['id']}", Body=content,
            ContentType=media_type, CacheControl="private, no-store",
        )


def signed_media(post_id, bucket):
    if bucket == AZURE_STORAGE:
        return azure_storage.url(f"posts/{post_id}", write=False, minutes=15)
    return s3_client().generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": f"posts/{post_id}"}, ExpiresIn=900,
    )
