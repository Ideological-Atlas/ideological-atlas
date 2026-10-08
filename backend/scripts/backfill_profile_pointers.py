"""Store the profile pointer on every entity of an existing local database.

The linked catalogue keeps entities and profiles in separate items. The detail
view and the single-profile comparison read the profile directly, which needs a
pointer on the entity. New imports write it; this script backfills a database
that was imported before the pointer existed.

It stores both the full pointer list (``profile_uuids``) and the published one
(``published_profile_uuids``), which is what the encyclopedia cards read to
decide between opening a single stage or showing the stage picker.

Run it once against the local table:

    uv run --directory backend python scripts/backfill_profile_pointers.py
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.db.client import table  # noqa: E402


def main() -> int:
    profiles = table().query_all(pk="CONTENT#PROFILE", index_name="GSI1")
    print(f"profiles read: {len(profiles)}", flush=True)
    by_entity: dict[str, list[str]] = defaultdict(list)
    published_by_entity: dict[str, list[str]] = defaultdict(list)
    for profile in profiles:
        entity_uuid = profile.get("entity_uuid")
        uuid = profile.get("uuid")
        if entity_uuid and uuid:
            by_entity[entity_uuid].append(uuid)
            if profile.get("status") == "published":
                published_by_entity[entity_uuid].append(uuid)

    entities = table().query_all(pk="CONTENT#ENTITY", index_name="GSI1")
    print(f"entities read: {len(entities)}", flush=True)
    updated = 0
    for index, entity in enumerate(entities, start=1):
        pointers = sorted(by_entity.get(entity["uuid"], []))
        published_pointers = sorted(published_by_entity.get(entity["uuid"], []))
        if (
            entity.get("profile_uuids") == pointers
            and entity.get("published_profile_uuids") == published_pointers
        ):
            continue
        table().update(
            pk=f"ENTITY#{entity['uuid']}",
            sk="META",
            values={
                "profile_uuids": pointers,
                "published_profile_uuids": published_pointers,
            },
        )
        updated += 1
        if index % 100 == 0:
            print(f"  {index}/{len(entities)} entities, {updated} updated", flush=True)
    print(f"done: {updated} entities updated with their profile pointers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
