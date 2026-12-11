"""Run in a separate container. Claim one video per process and publish after compression."""

import logging
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.db.connection import connect
from app.features.feed import infrastructure as store
from app.features.feed.application import finish
from app.features.feed.domain import FeedError, MAX_BYTES, validate_content

logger = logging.getLogger(__name__)


def transcode(content):
    with TemporaryDirectory(prefix="nc-video-") as directory:
        source = Path(directory) / "source"
        output = Path(directory) / "video.mp4"
        source.write_bytes(content)
        duration = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(source)],
            capture_output=True, timeout=8, check=True, text=True,
        )
        if not 0 < float(duration.stdout) <= 120:
            raise FeedError("Choose a video no longer than two minutes.")
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-threads", "1",
             "-max_pixels", "16777216", "-i", str(source), "-map", "0:v:0", "-map", "0:a?",
             "-filter_threads", "1", "-vf",
             "scale=w='min(1280,iw)':h='min(1280,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "26",
             "-threads", "1", "-fpsmax", "30", "-maxrate", "1450k", "-bufsize", "2900k", "-c:a", "aac", "-b:a", "96k", "-map_metadata", "-1", "-movflags", "+faststart",
             str(output)],
            capture_output=True, timeout=100, check=True,
        )
        if output.stat().st_size > MAX_BYTES:
            raise FeedError("The processed video is too large. Use a shorter clip.")
        result = output.read_bytes()
        validate_content(result, "video/mp4", len(result))
        # Publish a browser-compatible H.264/AAC MP4 regardless of the source codec.
        return result, "video/mp4"


def process_one():
    token = uuid4()
    with connect() as connection:
        post = store.claim_video(connection, token)
    if post is None:
        return False
    bucket = store.media_bucket()
    try:
        with connect() as connection:
            source = store.read_pending(connection, post, bucket)
        if not source:
            raise FeedError("The upload expired. Choose the video and try again.")
        validate_content(source, post["media_type"], post["media_size"])
        content, media_type = transcode(source)
    except (FeedError, subprocess.SubprocessError, ValueError) as error:
        message = str(error) if isinstance(error, FeedError) else "This video could not be converted. Try a different clip."
        with connect() as connection:
            connection.execute(
                "UPDATE feed_posts SET processing_error = %s WHERE id = %s AND lease_token = %s",
                (message, post["id"], token),
            )
        return True
    with connect() as connection:
        owned = store.owned_post(connection, post["id"], post["author_id"], lock=True)
        if owned and owned["lease_token"] == token and not owned["published_at"]:
            finish(connection, owned, content, media_type, bucket)
    return True


def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            if process_one():
                continue
        except Exception:
            logger.exception("Video worker could not complete its processing cycle.")
        time.sleep(2)


if __name__ == "__main__":
    main()
