"""Records of the connected catalogue as they travel in the fixtures."""

from collections.abc import Iterator
from typing import Any

from app.db.client import table
from app.schemas.connected import Entity, Profile, Relation, Source

# Explicit content-only allowlist: never export users, answers, sessions or audit actors.
EDITORIAL: dict[str, tuple[str, type[Entity] | type[Profile] | type[Relation] | type[Source]]] = {
    "entities": ("ENTITY", Entity),
    "profiles": ("PROFILE", Profile),
    "relations": ("ENTITYRELATION", Relation),
    "sources": ("SOURCE", Source),
}


def exported_records(resource: str) -> Iterator[dict[str, Any]]:
    kind, model = EDITORIAL[resource]
    for row in table().iterate(pk=f"CONTENT#{kind}", index_name="GSI1"):
        yield model.model_validate(row).model_dump(mode="json")


def in_original_form(
    resource: str, record: dict[str, Any], original: dict[str, Any] | None
) -> dict[str, Any]:
    """Same record with the key order of its previous export, to keep differences readable.

    A field that the previous export did not have only appears when it has a value.
    """
    if original is None:
        return record
    fields = EDITORIAL[resource][1].model_fields
    ordered = {key: record[key] for key in original if key in record}
    for key, value in record.items():
        if key not in ordered and value != fields[key].get_default(call_default_factory=True):
            ordered[key] = value
    return ordered
