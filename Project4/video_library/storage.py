import logging
import os
import re

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from dotenv import dotenv_values

logger = logging.getLogger(__name__)


class VideoStorageError(Exception):
    pass


def r2_connection():
    local_values = dotenv_values(settings.BASE_DIR / ".env", interpolate=False)
    names = ("R2_ACCOUNT_ID", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")
    values = {name: os.environ.get(name) or local_values.get(name) for name in names}

    if not all(values.values()):
        raise VideoStorageError("Video storage is not configured yet.")

    account_id = values["R2_ACCOUNT_ID"]
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account_id):
        raise VideoStorageError("Check the Cloudflare account ID in the R2 configuration.")

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        region_name="auto",
        aws_access_key_id=values["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=values["R2_SECRET_ACCESS_KEY"],
        config=Config(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=60,
            retries={"mode": "standard", "total_max_attempts": 3},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
    return client, values["R2_BUCKET"]


def upload_video(object_key, uploaded_file):
    try:
        client, bucket = r2_connection()
        client.put_object(
            Bucket=bucket,
            Key=object_key,
            Body=uploaded_file.file,
            ContentLength=uploaded_file.size,
            ContentType="video/mp4",
        )
    except (BotoCoreError, ClientError):
        logger.exception("R2 upload failed for object %s", object_key)
        raise VideoStorageError(
            "Cloud storage could not confirm the upload. Check the R2 connection and try again."
        ) from None


def discard_video(object_key):
    try:
        client, bucket = r2_connection()
        client.delete_object(Bucket=bucket, Key=object_key)
    except (VideoStorageError, BotoCoreError, ClientError):
        logger.exception("Could not clean up R2 object %s", object_key)
