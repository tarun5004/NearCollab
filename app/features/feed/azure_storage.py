"""Private Blob Storage media when NearCollab runs on Azure."""

import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from threading import Lock

key_lock = Lock()
delegation_key = None
delegation_expires_at = datetime.min.replace(tzinfo=timezone.utc)


@lru_cache(maxsize=1)
def client():
    from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
    from azure.storage.blob import BlobServiceClient

    identity_id = os.getenv("AZURE_CLIENT_ID")
    credential = ManagedIdentityCredential(client_id=identity_id) if identity_id else DefaultAzureCredential()
    return BlobServiceClient(
        os.environ["FEED_BLOB_ACCOUNT_URL"], credential=credential,
        connection_timeout=3, read_timeout=8, retry_total=0,
    )


def blob(key):
    return client().get_blob_client(os.environ["FEED_BLOB_CONTAINER"], key)


def url(key, *, write, minutes):
    from azure.storage.blob import BlobSasPermissions, generate_blob_sas

    global delegation_key, delegation_expires_at
    connection = client()
    now = datetime.now(timezone.utc)
    with key_lock:
        if now + timedelta(minutes=minutes + 1) >= delegation_expires_at:
            expires = now + timedelta(hours=1)
            delegation_key = connection.get_user_delegation_key(now - timedelta(minutes=5), expires)
            delegation_expires_at = expires
    asset = blob(key)
    sas = generate_blob_sas(
        account_name=connection.account_name, container_name=asset.container_name, blob_name=key,
        user_delegation_key=delegation_key, expiry=now + timedelta(minutes=minutes),
        permission=BlobSasPermissions(create=write, read=not write), protocol="https",
    )
    return f"{asset.url}?{sas}"


def pending_size(key):
    from azure.core.exceptions import ResourceNotFoundError

    try:
        return blob(key).get_blob_properties().size
    except ResourceNotFoundError:
        return None


def read_pending(key, expected):
    from azure.core.exceptions import ResourceNotFoundError

    try:
        asset = blob(key)
        properties = asset.get_blob_properties()
        if properties.size != expected:
            return b""
        # Quarantine is create-only. Match the exact version seen by the size check.
        from azure.core import MatchConditions
        return asset.download_blob(
            length=expected, etag=properties.etag, match_condition=MatchConditions.IfNotModified,
        ).readall()
    except ResourceNotFoundError:
        return None


def write_published(key, content, media_type):
    from azure.storage.blob import ContentSettings

    blob(key).upload_blob(
        content, overwrite=True, content_settings=ContentSettings(
            content_type=media_type, cache_control="private, no-store",
        ),
    )
