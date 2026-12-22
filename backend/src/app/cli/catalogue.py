"""Maintenance of data derived from the table: the catalogue snapshot and the user listing."""

import time

from app.core.config import settings
from app.core.logging import logger
from app.db.client import table
from app.db.keys import user_gsi
from app.services.content_cache import SETTLE_SECONDS, get_content, invalidate_content
from app.services.profile_index import clear_profile_index, profile_index


def build(argv: list[str] | None = None) -> int:
    """Store the catalogue ready to use, so that no visitor waits for the first reading.

    It does nothing when the stored snapshot already belongs to the current version.
    """
    if not settings.catalogue_bucket:
        logger.info("No catalogue bucket configured, skipping the snapshot")
        return 0
    invalidate_content()
    clear_profile_index()
    if not get_content().settled:
        logger.info("Waiting %s seconds for the last edit to reach the index", SETTLE_SECONDS)
        time.sleep(SETTLE_SECONDS + 1)
    content = get_content(force_reload=True)
    profiles = profile_index(content)
    logger.info(
        "Catalogue %s ready: %s entities and %s published profiles",
        content.version,
        len(content.entities),
        len(profiles),
    )
    return 0


def index_users(argv: list[str] | None = None) -> int:
    """Add to the panel listing the accounts created before that listing existed.

    It reads the whole table once. Accounts also join the listing when they sign in.
    """
    indexed = 0
    start_key = None
    while True:
        arguments = {
            "FilterExpression": "begins_with(pk, :user) AND sk = :meta "
            "AND attribute_not_exists(gsi1pk)",
            "ProjectionExpression": "pk, sk, #uuid, created",
            "ExpressionAttributeNames": {"#uuid": "uuid"},
            "ExpressionAttributeValues": {":user": "USER#", ":meta": "META"},
            **({"ExclusiveStartKey": start_key} if start_key else {}),
        }
        response = table().table.scan(**arguments)
        for item in response.get("Items", []):
            table().update(
                pk=item["pk"], sk=item["sk"], values=user_gsi(item.get("created", ""), item["uuid"])
            )
            indexed += 1
        start_key = response.get("LastEvaluatedKey")
        if not start_key:
            break
    logger.info("Accounts added to the listing: %s", indexed)
    return 0
