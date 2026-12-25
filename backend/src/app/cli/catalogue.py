"""Maintenance of data derived from the table: the catalogue snapshot and the user listing."""

import argparse
import json
import time
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.db.client import table
from app.db.keys import user_gsi
from app.schemas.connected import ConnectedCatalogue
from app.services.content_cache import SETTLE_SECONDS, get_content, invalidate_content
from app.services.editorial_export import EDITORIAL, exported_records, in_original_form
from app.services.profile_index import build_profile_index, clear_profile_index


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
    profiles = build_profile_index(content)
    logger.info(
        "Catalogue %s ready: %s entities and %s published profiles",
        content.version,
        len(content.entities),
        len(profiles),
    )
    return 0


def export(argv: list[str] | None = None) -> int:
    """Write the stored catalogue over its fixture, so that panel edits reach the repository."""
    parser = argparse.ArgumentParser(prog="export-content")
    parser.add_argument("--output", type=Path, required=True)
    path = parser.parse_args(argv).output

    previous: dict[str, Any] = json.loads(path.read_text("utf-8")) if path.exists() else {}
    catalogue: dict[str, Any] = {}
    for resource in EDITORIAL:
        records = {record["uuid"]: record for record in exported_records(resource)}
        originals = {record["uuid"]: record for record in previous.get(resource, [])}
        order = [uuid for uuid in originals if uuid in records]
        order += [uuid for uuid in records if uuid not in originals]
        catalogue[resource] = [
            in_original_form(resource, records[uuid], originals.get(uuid)) for uuid in order
        ]
        logger.info("Exported %s %s", len(order), resource)
    if not catalogue["entities"]:
        logger.error("The table has no entities: nothing was written")
        return 1
    # An inconsistent catalogue must not replace a good fixture.
    ConnectedCatalogue.model_validate(catalogue)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", "utf-8")
    temporary.replace(path)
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
