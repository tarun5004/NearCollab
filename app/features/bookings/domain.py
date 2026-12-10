from urllib.parse import urlsplit

PLATFORM_FEE_PAISE = 19_900
POLICY_VERSION = "pilot-v1"
CANCELLATION_POLICY = "Contact support to request a cancellation. Refund eligibility is reviewed before a refund is issued."
RELEASE_CONDITION = "Payout starts after draft approval and the required live post or accepted file delivery."
MAX_UPLOAD_BYTES = 4 * 1024 * 1024
UPLOAD_SIZE_LABEL = "4 MiB"

STATUS_LABELS = {
    "awaiting_payment": "Awaiting payment",
    "confirmed": "Payment confirmed",
    "draft_review": "Draft ready for review",
    "revision_requested": "Revision requested",
    "approved": "Draft approved",
    "delivered": "Work delivered",
    "completed": "Work delivered. Creator payout settled.",
    "cancelled": "Booking cancelled",
    "disputed": "Support request open",
}


class BookingError(ValueError):
    pass


def check_text(value: str, minimum: int, maximum: int, label: str) -> str:
    text = value.strip()
    if not minimum <= len(text) <= maximum:
        raise BookingError(f"{label} must contain {minimum} to {maximum} characters.")
    return text


def validate_video(content: bytes) -> None:
    if len(content) > MAX_UPLOAD_BYTES:
        raise BookingError(f"Choose an MP4 file up to {UPLOAD_SIZE_LABEL}.")
    if len(content) < 24 or content[4:8] != b"ftyp":
        raise BookingError("Choose a valid MP4 file.")
    offset = 0
    seen = set()
    while offset + 8 <= len(content):
        size = int.from_bytes(content[offset:offset + 4], "big")
        tag = content[offset + 4:offset + 8]
        header_size = 8
        if size == 0:
            size = len(content) - offset
        if size == 1:
            size = int.from_bytes(content[offset + 8:offset + 16], "big")
            header_size = 16
        if size < header_size or offset + size > len(content):
            raise BookingError("Choose a valid MP4 file.")
        seen.add(tag)
        offset += size
    if offset != len(content) or not {b"ftyp", b"moov", b"mdat"}.issubset(seen):
        raise BookingError("Choose a valid MP4 file.")


def validate_post_url(value: str) -> str:
    value = value.strip()
    try:
        url = urlsplit(value)
    except ValueError as error:
        raise BookingError("Enter an HTTPS link to the published post.") from error
    if not (
        url.scheme == "https" and url.hostname and not url.username and not url.password
        and len(value) <= 1024 and not any(char.isspace() for char in value)
    ):
        raise BookingError("Enter an HTTPS link to the published post.")
    return value
