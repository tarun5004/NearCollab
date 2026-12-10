from uuid import uuid4

from app.db.connection import connect
from app.features.feed import infrastructure as store
from app.features.feed.domain import FeedError, PAGE_SIZE, validate_content, validate_selection


def feed_page(before):
    with connect() as connection:
        rows = store.list_posts(connection, before)
    return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE


def reserve_upload(author_id, caption, media_type, size):
    caption = caption.strip()
    validate_selection(caption, media_type, size)
    with connect() as connection:
        post = store.reserve(connection, uuid4(), author_id, caption, media_type, size)
        if not post:
            raise FeedError("You have too many unfinished posts. Try again in 20 minutes.")
        return {"id": post["id"], **store.upload_target(post)}


def pending_local_size(post_id, author_id):
    if store.media_bucket():
        raise LookupError
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id)
        if not post or post["published_at"]:
            raise LookupError
        return post["media_size"]


def stage_local(post_id, author_id, content):
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id, lock=True)
        if not post or post["published_at"]:
            raise LookupError
        if len(content) != post["media_size"]:
            raise FeedError("The upload is incomplete. Choose the file again.")
        store.write_local(connection, post_id, content)


def publish(post_id, author_id):
    with connect() as connection:
        post = store.owned_post(connection, post_id, author_id, lock=True)
        if not post:
            raise LookupError
        if post["published_at"]:
            return
        bucket = store.media_bucket()
        content = store.read_pending(connection, post, bucket)
        if content is None:
            raise FeedError("Your file has not arrived yet. Try posting again.")
        validate_content(content, post["media_type"], post["media_size"])
        store.write_published(post, content, bucket)
        store.mark_published(connection, post_id)


def display_media(post_id):
    with connect() as connection:
        info = store.media_info(connection, post_id)
        if not info:
            raise LookupError
        bucket = store.media_bucket()
        if bucket:
            return info["media_type"], store.signed_media(post_id, bucket)
        content = store.read_local(connection, post_id)
        if content is None:
            raise LookupError
        return info["media_type"], content
