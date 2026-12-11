import os
from uuid import uuid4

from app.db.connection import connect
from app.features.feed import infrastructure as store
from app.features.feed.domain import FeedError, PAGE_SIZE, optimize_image, validate_content, validate_selection


def feed_page(before):
    with connect() as connection:
        rows = store.list_posts(connection, before)
    return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE


def reserve_upload(author_id, caption, media_type, size, purpose="post"):
    caption = caption.strip()
    validate_selection(caption, media_type, size)
    if purpose == "avatar" and not media_type.startswith("image/"):
        raise FeedError("Choose a photo for your profile.")
    with connect() as connection:
        if purpose == "avatar" and not connection.execute(
            "SELECT 1 FROM creator_profiles WHERE user_id = %s", (author_id,),
        ).fetchone():
            raise FeedError("Save your creator profile before adding a photo.")
        post = store.reserve(connection, uuid4(), author_id, caption, media_type, size, purpose)
        if not post:
            raise FeedError("You have too many unfinished posts. Try again later.")
        return {"id": post["id"], **store.upload_target(post)}


def pending_local_size(post_id, author_id):
    if store.media_bucket():
        raise LookupError
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id)
        if not post or post["published_at"] or post["processing_at"]:
            raise LookupError
        return post["media_size"]


def stage_local(post_id, author_id, content):
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id, lock=True)
        if not post or post["published_at"] or post["processing_at"]:
            raise LookupError
        if len(content) != post["media_size"]:
            raise FeedError("The upload is incomplete. Choose the file again.")
        store.write_local(connection, post_id, content)


def finish(connection, post, content, media_type, bucket):
    store.write_published(connection, post, content, media_type, bucket)
    store.mark_published(connection, post, media_type)


def upload_status(post_id, author_id):
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id)
        if not post:
            raise LookupError
        if post["published_at"]:
            return {"state": "published"}
        if post["processing_error"]:
            return {"state": "failed", "detail": post["processing_error"]}
        return {"state": "processing" if post["processing_at"] else "pending"}


def publish(post_id, author_id):
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id, lock=True)
        if not post:
            raise LookupError
        if post["published_at"]:
            return True
        if post["processing_error"]:
            raise FeedError(post["processing_error"])
        if post["processing_at"]:
            return False
        bucket = store.media_bucket()
        media_type = post["media_type"]
        if media_type.startswith("video/") and os.getenv("FEED_VIDEO_WORKER") == "1":
            if store.pending_size(connection, post["id"], bucket) != post["media_size"]:
                raise FeedError("The upload is incomplete. Choose the file again.")
            store.queue_video(connection, post_id)
            return False
        content = store.read_pending(connection, post, bucket)
        if content is None:
            raise FeedError("Your file has not arrived yet. Try posting again.")
        if len(content) != post["media_size"]:
            raise FeedError("The upload is incomplete. Choose the file again.")
        if media_type.startswith("image/"):
            content, media_type = optimize_image(content, media_type, post["purpose"] == "avatar")
        else:
            validate_content(content, media_type, post["media_size"])
        finish(connection, post, content, media_type, bucket)
        return True


def display_media(post_id, avatar_viewer=None, *, avatar=False):
    with connect() as connection:
        info = store.media_info(connection, post_id, avatar)
        if not info or avatar and not info["published"] and info["author_id"] != avatar_viewer:
            raise LookupError
        bucket = store.media_bucket()
        if bucket:
            return info["media_type"], store.signed_media(post_id, bucket)
        content = store.read_local(connection, post_id)
        if content is None:
            raise LookupError
        return info["media_type"], content
