from io import BytesIO

from PIL import Image, ImageOps

MEDIA_TYPES = {
    "image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP",
    "video/mp4": "MP4", "video/quicktime": "MOV",
}
MAX_BYTES = 25 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
PAGE_SIZE = 12


class FeedError(ValueError):
    pass


def validate_selection(caption, media_type, size):
    if len(caption) > 2200:
        raise FeedError("Keep your caption to 2,200 characters.")
    if media_type not in MEDIA_TYPES or not 0 < size <= MAX_BYTES:
        raise FeedError("Choose a JPG, PNG, WebP, MP4 or MOV file up to 25 MiB.")


def validate_content(content, media_type, size):
    if len(content) != size:
        raise FeedError("The upload is incomplete. Choose the file again.")
    try:
        if media_type.startswith("image/"):
            with Image.open(BytesIO(content)) as image:
                _check_photo(image, media_type)
            return
        with BytesIO(content) as video:
            boxes = _video_boxes(video, len(content))
            movie = boxes.get(b"moov")
            data = boxes.get(b"mdat")
            if b"ftyp" not in boxes or not data or data[0] >= data[1] or movie is None:
                raise ValueError
            video.seek(movie[0])
            tracks = _video_boxes(video, movie[1], collect=b"trak")
            for offset, end in tracks:
                video.seek(offset)
                media = _video_boxes(video, end).get(b"mdia")
                if media:
                    video.seek(media[0])
                    handler = _video_boxes(video, media[1]).get(b"hdlr")
                    if handler and handler[1] - handler[0] >= 12:
                        video.seek(handler[0] + 8)
                        if video.read(4) == b"vide":
                            return
            raise ValueError
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise FeedError("This file could not be verified as the selected photo or video.") from error


def _video_boxes(video, limit, collect=None):
    found = [] if collect else {}
    for _ in range(4096):
        if video.tell() == limit:
            return found
        start = video.tell()
        header = video.read(8)
        if len(header) != 8:
            raise ValueError
        size, name = int.from_bytes(header[:4], "big"), header[4:]
        if size == 1:
            size = int.from_bytes(video.read(8), "big")
        elif size == 0:
            size = limit - start
        body, end = video.tell(), start + size
        if end < body or end > limit:
            raise ValueError
        if name == collect:
            found.append((body, end))
        elif collect is None:
            found.setdefault(name, (body, end))
        video.seek(end)
    raise ValueError


def _check_photo(image, media_type):
    if image.format != MEDIA_TYPES[media_type] or image.width * image.height > MAX_IMAGE_PIXELS:
        raise ValueError
    image.load()


def optimize_image(content, media_type, avatar=False):
    edge = 640 if avatar else 1600
    try:
        with Image.open(BytesIO(content)) as original:
            _check_photo(original, media_type)
            if not avatar and len(content) < 180 * 1024:
                return content, media_type
            image = ImageOps.exif_transpose(original)
            image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGBA" if "transparency" in image.info else "RGB")
            result = BytesIO()
            image.save(result, "WEBP", quality=80 if avatar else 82, method=3)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise FeedError("This file could not be verified as the selected photo.") from error
    optimized = result.getvalue()
    return (optimized, "image/webp") if avatar or len(optimized) < len(content) else (content, media_type)
