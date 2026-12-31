"""File storage on Cloudflare R2, which speaks the same protocol as Amazon S3.

boto3 blocks while it waits for the network, so those calls run in a thread.
"""

import asyncio
from functools import lru_cache
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from backend.core.config import get_settings

UPLOAD_URL_SECONDS = 300


class StorageError(Exception):
    pass


@lru_cache
def _get_client():
    settings = get_settings()
    if not (settings.r2_account_id and settings.r2_bucket and settings.r2_access_key_id):
        raise StorageError("The R2_* settings are missing")
    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            connect_timeout=10,
            read_timeout=60,
            retries={"mode": "standard", "max_attempts": 3},
        ),
    )


def create_upload_url(key: str, content_type: str, size: int) -> str:
    """Let a browser upload one file directly to storage, without knowing our keys.

    Type and size are part of the signature, so the URL accepts only a file that matches them.
    """
    params = {
        "Bucket": get_settings().r2_bucket,
        "Key": key,
        "ContentType": content_type,
        "ContentLength": size,
    }
    # Signing is a local calculation. Nothing is sent over the network.
    return _get_client().generate_presigned_url("put_object", params, UPLOAD_URL_SECONDS)


async def get_size(key: str) -> int | None:
    """Return the size of a stored file in bytes, or None if it does not exist."""

    def head() -> int | None:
        try:
            response = _get_client().head_object(Bucket=get_settings().r2_bucket, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return None
            raise
        return response["ContentLength"]

    return await _run(head)


async def download(key: str, path: Path) -> None:
    await _run(lambda: _get_client().download_file(get_settings().r2_bucket, key, str(path)))


async def delete_folder(prefix: str) -> None:
    """Delete every file whose key starts with the prefix."""
    if not prefix.endswith("/"):
        raise ValueError("A prefix must end with '/', or it could match other files too")

    def delete() -> None:
        client, bucket = _get_client(), get_settings().r2_bucket
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get("Contents", []):
                client.delete_object(Bucket=bucket, Key=item["Key"])

    await _run(delete)


async def _run(function):
    try:
        return await asyncio.to_thread(function)
    except (BotoCoreError, ClientError) as exc:
        raise StorageError(str(exc)) from exc
