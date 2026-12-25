"""Precomputed catalogue in a private S3 bucket.

Reading the catalogue from DynamoDB takes seconds and thousands of read units on
every cold start. These two objects hold the same data already prepared: the
content without the profiles, and the compact index of published positions. Each
one carries the version it was built from, so a missing, broken or outdated object
only means going back to DynamoDB.

The content includes drafts: the bucket must never be the public media bucket.
"""

import gzip
import json
from functools import lru_cache
from typing import Any, Literal

import boto3
import pydantic_core
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.core.logging import logger

Kind = Literal["content", "profiles"]
# Bump it whenever the shape of the documents changes.
FORMAT = "2"


@lru_cache
def _client() -> Any:
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        config=Config(connect_timeout=2, read_timeout=5, retries={"max_attempts": 2}),
    )


def _key(kind: Kind) -> str:
    return f"catalogue/{kind}.json.gz"


def read(kind: Kind, version: str) -> dict[str, Any] | None:
    """Object of exactly that version."""
    stored = read_stored(kind, version)
    return stored[1] if stored else None


def read_stored(kind: Kind, version: str | None = None) -> tuple[str, dict[str, Any]] | None:
    """Stored object with its version. `version` discards any other one before downloading it."""
    if not settings.catalogue_bucket:
        return None
    try:
        response = _client().get_object(Bucket=settings.catalogue_bucket, Key=_key(kind))
        metadata = response.get("Metadata", {})
        stored = metadata.get("version")
        if (
            not stored
            or (version is not None and stored != version)
            or metadata.get("format") != FORMAT
        ):
            response["Body"].close()
            return None
        # Twice as fast as the standard library over these megabytes, with the same result.
        payload = pydantic_core.from_json(gzip.decompress(response["Body"].read()))
        return (stored, payload) if isinstance(payload, dict) else None
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"NoSuchKey", "404"}:
            logger.warning("Catalogue snapshot %s could not be read: %s", kind, exc)
    except (BotoCoreError, OSError, ValueError, EOFError) as exc:
        logger.warning("Catalogue snapshot %s could not be read: %s", kind, exc)
    return None


def write(kind: Kind, version: str, payload: dict[str, Any]) -> None:
    if not settings.catalogue_bucket:
        return
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
    try:
        _client().put_object(
            Bucket=settings.catalogue_bucket,
            Key=_key(kind),
            Body=gzip.compress(body.encode("utf-8"), compresslevel=6, mtime=0),
            ContentType="application/json",
            ContentEncoding="gzip",
            Metadata={"version": version, "format": FORMAT},
        )
    except (BotoCoreError, ClientError) as exc:
        logger.warning("Catalogue snapshot %s could not be written: %s", kind, exc)
