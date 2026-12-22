import base64
import gzip
import hashlib
import json
import time
from contextvars import ContextVar
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.db.client import normalize_numbers, table
from app.db.keys import (
    audit_key,
    axis_key,
    complexity_key,
    conditioner_key,
    content_gsi,
    content_version_key,
    country_key,
    ideology_association_key,
    ideology_axis_definition_key,
    ideology_conditioner_definition_key,
    ideology_key,
    new_uuid,
    region_key,
    religion_key,
    section_key,
    tag_key,
)
from app.services.content_cache import Content, get_content, invalidate_content
from app.services.profile_index import replace_profile

RULE_PARTITION = "CONTENT#RULE"
RULE_GSI = "CONTENT#RULE"

_ENTITY_TYPE_BY_LEGACY_TYPE = {
    "doctrina": "pensamiento",
    "escuela": "pensamiento",
    "corriente": "pensamiento",
    "partido": "organizacion",
    "movimiento": "movimiento",
    "figura": "figura",
    "régimen": "regimen",
}


def _entity_type(value: Any) -> str:
    return _ENTITY_TYPE_BY_LEGACY_TYPE.get(str(value or "doctrina"), "pensamiento")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def bump_version(*, profiles: bool = True) -> str:
    """Announce a change of content to every instance.

    The index of profiles is expensive to build and has its own version. Pass
    `profiles=False` only when no profile item has changed.
    """
    version = time.strftime("%Y%m%d%H%M%S", time.gmtime()) + new_uuid()[:6]
    current = profiles_version()
    table().put(
        {
            **content_version_key(),
            "version": version,
            "profiles_version": version if profiles else current or version,
        }
    )
    invalidate_content()
    return version


def profiles_version() -> str:
    current = table().get(**content_version_key()) or {}
    return str(current.get("profiles_version") or current.get("version") or "")


# Items written while an administration request runs, to be able to undo it.
_tracked: ContextVar[list[dict[str, Any]] | None] = ContextVar("tracked", default=None)
POINTER_FIELDS = ("profile_uuids", "published_profile_uuids")
VOLATILE_FIELDS = {"modified", "axis_definition_count", *POINTER_FIELDS}
CHANGE_TTL_SECONDS = 365 * 86400


def track_changes() -> None:
    _tracked.set([])


def _digest(item: dict[str, Any] | None) -> str:
    """Fingerprint of a stored item, to notice whether something changed it later."""
    if item is None:
        return ""
    stable = {
        key: value for key, value in normalize_numbers(item).items() if key not in VOLATILE_FIELDS
    }
    return hashlib.sha256(json.dumps(stable, sort_keys=True).encode("utf-8")).hexdigest()


def _track(
    key: dict[str, str], before: dict[str, Any] | None, after: dict[str, Any] | None
) -> None:
    changes = _tracked.get()
    if changes is not None:
        changes.append({**key, "before": before, "after": _digest(after)})


def write_item(item: dict[str, Any]) -> dict[str, Any]:
    key = {"pk": item["pk"], "sk": item["sk"]}
    _track(key, table().get(**key), item)
    return table().put(item)


def remove_item(pk: str, sk: str) -> None:
    before = table().get(pk, sk)
    if before is not None:
        _track({"pk": pk, "sk": sk}, before, None)
        table().delete(pk, sk)


def record_audit(actor: str | None, action: str, entity: str, entity_uuid: str) -> dict[str, Any]:
    # Down to the microsecond: the key gives the order of the history.
    timestamp = datetime.now(UTC).isoformat(timespec="microseconds")
    key = audit_key(timestamp, entity, f"{entity_uuid}#{new_uuid()[:8]}")
    changes = _tracked.get() or []
    expiry = int(time.time()) + CHANGE_TTL_SECONDS
    for number, change in enumerate(changes):
        # Compressed: a profile alone is close to the size limit of an item.
        before = json.dumps(change["before"], ensure_ascii=False).encode("utf-8")
        table().put(
            {
                "pk": f"AUDIT#CHANGE#{key['sk']}",
                "sk": f"{number:05d}",
                "target_pk": change["pk"],
                "target_sk": change["sk"],
                "before": gzip.compress(before),
                "after": change["after"],
                "ttl": expiry,
            }
        )
    entry = {
        **key,
        "timestamp": timestamp,
        "actor": actor,
        "action": action,
        "entity": entity,
        "entity_uuid": entity_uuid,
        "changes": len(changes),
        "revertible_until": expiry if changes else 0,
    }
    table().put(entry)
    if changes:
        track_changes()
    return _shown_entry(entry)


def _shown_entry(entry: dict[str, Any]) -> dict[str, Any]:
    until = int(entry.get("revertible_until") or 0)
    return {**entry, "id": audit_id(entry), "revertible": until > int(time.time())}


class NotRevertibleError(Exception):
    """The entry keeps no previous state."""


class ChangedLaterError(Exception):
    """Something else edited the same content after the entry."""


def audit_id(entry: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(entry["sk"].encode("utf-8")).decode("ascii").rstrip("=")


def revert_audit(actor: str | None, identifier: str) -> dict[str, Any] | None:
    """Put back what an entry replaced. The undo is itself an entry that can be undone."""
    try:
        padding = "=" * (-len(identifier) % 4)
        sort_key = base64.urlsafe_b64decode(identifier + padding).decode("utf-8")
    except ValueError:
        return None
    entry = table().get(pk="AUDIT#LOG", sk=sort_key) if sort_key else None
    if entry is None:
        return None
    changes = table().query_all(pk=f"AUDIT#CHANGE#{sort_key}")
    if not changes or len(changes) != entry.get("changes"):
        raise NotRevertibleError
    for change in changes:
        if _digest(table().get(change["target_pk"], change["target_sk"])) != change["after"]:
            raise ChangedLaterError

    track_changes()
    previous_profiles = profiles_version()
    edited_profile = None
    ideologies: set[str] = set()
    touches_profiles = False
    for change in reversed(changes):
        pk, sk = change["target_pk"], change["target_sk"]
        before = json.loads(gzip.decompress(bytes(change["before"])), parse_float=Decimal)
        if before is None:
            remove_item(pk, sk)
        else:
            if pk.startswith("ENTITY#"):
                # The stages may have changed since: they are not part of this edit.
                current = table().get(pk, sk) or {}
                before.update({key: current[key] for key in POINTER_FIELDS if key in current})
            write_item(before)
        if pk.startswith("IDEOLOGY#") and (before or sk != "META"):
            ideologies.add(pk.removeprefix("IDEOLOGY#"))
        if pk.startswith("PROFILE#"):
            touches_profiles = True
            edited_profile = before or {"uuid": pk.removeprefix("PROFILE#")}
            sync_profile_pointers(edited_profile)
    for ideology_uuid in ideologies:
        if table().get(**ideology_key(ideology_uuid)):
            _refresh_definition_count(ideology_uuid)
    undone = record_audit(actor, "revert", entry["entity"], entry["entity_uuid"])
    version = bump_version(profiles=touches_profiles)
    if edited_profile:
        replace_profile(previous_profiles, version, edited_profile)
    return undone


def sync_profile_pointers(profile: dict[str, Any]) -> None:
    """Keep the list of stages that each entity carries in step with an edited profile."""
    uuid = profile["uuid"]
    for entity in get_content().entities.values():
        listed = entity.get("profile_uuids")
        if not isinstance(listed, list):
            continue
        owns = entity["uuid"] == profile.get("entity_uuid")
        if not owns and uuid not in listed:
            continue
        published = set(entity.get("published_profile_uuids") or []) - {uuid}
        if owns and profile.get("status") == "published":
            published.add(uuid)
        table().update(
            pk=f"ENTITY#{entity['uuid']}",
            sk="META",
            values={
                "profile_uuids": sorted((set(listed) - {uuid}) | ({uuid} if owns else set())),
                "published_profile_uuids": sorted(published),
            },
        )


def _put_with_version(item: dict[str, Any]) -> dict[str, Any]:
    write_item(item)
    bump_version(profiles=False)
    return item


def _merged(
    key: dict[str, str], payload: dict[str, Any], identifier: Any
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Stored item, and the payload completed with whatever it does not mention."""
    existing = (table().get(**key) or {}) if identifier else {}
    return existing, {**existing, **payload}


def put_complexity(payload: dict[str, Any], complexity_uuid: str | None = None) -> dict[str, Any]:
    identifier = complexity_uuid or new_uuid()
    existing, payload = _merged(complexity_key(identifier), payload, complexity_uuid)
    now = _now()
    score = int(payload["complexity"])
    item = {
        **existing,
        **complexity_key(identifier),
        **content_gsi("COMPLEXITY", f"{score:05d}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "complexity": score,
        "visible": bool(payload.get("visible", True)),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_section(payload: dict[str, Any], section_uuid: str | None = None) -> dict[str, Any]:
    identifier = section_uuid or new_uuid()
    existing, payload = _merged(section_key(identifier), payload, section_uuid)
    now = _now()
    item = {
        **existing,
        **section_key(identifier),
        **content_gsi("SECTION", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "icon": payload.get("icon"),
        "complexity_uuid": payload.get("abstraction_complexity_uuid") or payload["complexity_uuid"],
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_axis(payload: dict[str, Any], axis_uuid: str | None = None) -> dict[str, Any]:
    identifier = axis_uuid or new_uuid()
    existing, payload = _merged(axis_key(identifier), payload, axis_uuid)
    now = _now()
    item = {
        **existing,
        **axis_key(identifier),
        **content_gsi("AXIS", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "left_label_es": payload.get("left_label_es"),
        "left_label_en": payload.get("left_label_en") or payload.get("left_label_es"),
        "right_label_es": payload.get("right_label_es"),
        "right_label_en": payload.get("right_label_en") or payload.get("right_label_es"),
        "section_uuid": payload["section_uuid"],
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def _accepted_values(
    payload: dict[str, Any], existing: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Values in both languages from the single list that the panel edits.

    The panel shows and sends one language. A value already known in either of
    them keeps its translation; a new one is stored as written in both.
    """
    if payload.get("type") == "axis_range":
        return ["true", "false"], ["true", "false"]
    stored_es = list(existing.get("accepted_values_es") or [])
    stored_en = list(existing.get("accepted_values_en") or [])
    if payload.get("accepted_values") is None:
        return stored_es, stored_en or stored_es
    pairs: dict[str, tuple[str, str]] = {}
    for es, en in zip(stored_es, stored_en, strict=False):
        pairs.setdefault(en, (es, en))
    for es, en in zip(stored_es, stored_en, strict=False):
        pairs[es] = (es, en)
    chosen = [pairs.get(value, (value, value)) for value in payload["accepted_values"]]
    return [es for es, _ in chosen], [en for _, en in chosen]


def put_conditioner(payload: dict[str, Any], conditioner_uuid: str | None = None) -> dict[str, Any]:
    identifier = conditioner_uuid or new_uuid()
    existing, payload = _merged(conditioner_key(identifier), payload, conditioner_uuid)
    now = _now()
    values_es, values_en = _accepted_values(payload, existing)

    item = {
        **existing,
        **conditioner_key(identifier),
        **content_gsi("CONDITIONER", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "accepted_values_es": values_es,
        "accepted_values_en": values_en,
        "type": payload.get("type", "categorical"),
        "source_axis_uuid": payload.get("source_axis_uuid"),
        "axis_min_value": payload.get("axis_min_value"),
        "axis_max_value": payload.get("axis_max_value"),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_rule(
    kind: str,
    owner_uuid: str,
    conditioner_uuid: str,
    payload: dict[str, Any],
    rule_uuid: str | None = None,
) -> dict[str, Any]:
    identifier = rule_uuid or new_uuid()
    existing = table().get(pk=RULE_PARTITION, sk=f"{kind}#{identifier}")
    now = _now()
    item = {
        "pk": RULE_PARTITION,
        "sk": f"{kind}#{identifier}",
        "gsi1pk": RULE_GSI,
        "gsi1sk": f"{kind}#{identifier}",
        "uuid": identifier,
        "kind": kind,
        "owner_uuid": owner_uuid,
        "conditioner_uuid": conditioner_uuid,
        "name_es": payload.get("name"),
        "name_en": payload.get("name_en") or payload.get("name"),
        "description_es": payload.get("description"),
        "description_en": payload.get("description_en"),
        "condition_values_es": list(payload.get("condition_values") or []),
        "condition_values_en": list(
            payload.get("condition_values_en") or payload.get("condition_values") or []
        ),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def delete_rule(kind: str, rule_uuid: str) -> None:
    remove_item(pk=RULE_PARTITION, sk=f"{kind}#{rule_uuid}")
    bump_version(profiles=False)


def put_ideology(payload: dict[str, Any], ideology_uuid: str | None = None) -> dict[str, Any]:
    identifier = ideology_uuid or new_uuid()
    existing, payload = _merged(ideology_key(identifier), payload, ideology_uuid)
    now = _now()
    item = {
        **existing,
        **ideology_key(identifier),
        **content_gsi("IDEOLOGY", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_supporter_es": payload.get("description_supporter_es"),
        "description_supporter_en": payload.get("description_supporter_en"),
        "description_detractor_es": payload.get("description_detractor_es"),
        "description_detractor_en": payload.get("description_detractor_en"),
        "description_neutral_es": payload.get("description_neutral_es"),
        "description_neutral_en": payload.get("description_neutral_en"),
        "color": payload.get("color"),
        "flag": payload.get("flag"),
        "background": payload.get("background"),
        "visible": bool(payload.get("visible", True)),
        "tipo": payload.get("tipo") or "doctrina",
        "entity_type": payload.get("entity_type") or _entity_type(payload.get("tipo")),
        "stage_label_es": payload.get("stage_label_es") or payload.get("epoca"),
        "stage_label_en": payload.get("stage_label_en") or payload.get("epoca"),
        "period_start": payload.get("period_start"),
        "period_end": payload.get("period_end"),
        "profile_status": payload.get("profile_status") or "borrador",
        "wikidata_id": payload.get("wikidata_id"),
        "wikipedia_urls": dict(payload.get("wikipedia_urls") or {}),
        "image_alt_es": payload.get("image_alt_es") or payload.get("name_es"),
        "image_alt_en": (
            payload.get("image_alt_en") or payload.get("name_en") or payload.get("name_es")
        ),
        "image_source": payload.get("image_source"),
        "image_credit": payload.get("image_credit"),
        "image_license": payload.get("image_license"),
        "image_is_editorial": bool(payload.get("image_is_editorial", True)),
        "alcance": payload.get("alcance") or "universal",
        "epoca": payload.get("epoca") or "moderna",
        "estado": payload.get("estado") or "vigente",
        "parent_uuid": (
            str(payload["parent_uuid"]).replace("-", "") if payload.get("parent_uuid") else None
        ),
        "tag_uuids": list(payload.get("tag_uuids") or []),
        "country_ids": [int(value) for value in payload.get("country_ids") or []],
        "region_ids": [int(value) for value in payload.get("region_ids") or []],
        "religion_uuids": list(payload.get("religion_uuids") or []),
        "axis_definition_count": existing.get("axis_definition_count", 0),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def delete_ideology(ideology_uuid: str) -> None:
    items = table().query_all(pk=f"IDEOLOGY#{ideology_uuid}")
    for item in items:
        _track({"pk": item["pk"], "sk": item["sk"]}, item, None)
    table().batch_delete([{"pk": item["pk"], "sk": item["sk"]} for item in items])
    bump_version(profiles=False)


def put_tag(payload: dict[str, Any], identifier: str | None = None) -> dict[str, Any]:
    return _put_named_entity(tag_key, "TAG", payload, identifier)


def put_religion(payload: dict[str, Any], identifier: str | None = None) -> dict[str, Any]:
    return _put_named_entity(religion_key, "RELIGION", payload, identifier)


def put_country(payload: dict[str, Any], country_id: int | None = None) -> dict[str, Any]:
    identifier = country_id or int(payload.get("id") or 0)
    if not identifier:
        identifier = _next_numeric_id("COUNTRY")
    existing, payload = _merged(country_key(identifier), payload, country_id)
    now = _now()
    item = {
        **existing,
        **country_key(identifier),
        **content_gsi("COUNTRY", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "id": identifier,
        "uuid": existing.get("uuid", new_uuid()),
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "code2": payload.get("code2"),
        "flag": payload.get("flag"),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_region(payload: dict[str, Any], region_id: int | None = None) -> dict[str, Any]:
    identifier = region_id or int(payload.get("id") or 0)
    if not identifier:
        identifier = _next_numeric_id("REGION")
    existing, payload = _merged(region_key(identifier), payload, region_id)
    now = _now()
    item = {
        **existing,
        **region_key(identifier),
        **content_gsi("REGION", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "id": identifier,
        "uuid": existing.get("uuid", new_uuid()),
        "country_id": int(payload["country_id"]),
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "flag": payload.get("flag"),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def _put_named_entity(
    key_builder: Any, entity: str, payload: dict[str, Any], identifier: str | None
) -> dict[str, Any]:
    entity_uuid = identifier or new_uuid()
    existing, payload = _merged(key_builder(entity_uuid), payload, identifier)
    now = _now()
    item = {
        **existing,
        **key_builder(entity_uuid),
        **content_gsi(entity, f"{(payload.get('name_es') or '').lower()}#{entity_uuid}"),
        "uuid": entity_uuid,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "created": existing.get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def delete_entity(key_builder: Any, identifier: str | int) -> None:
    remove_item(**key_builder(identifier))
    bump_version(profiles=False)


def put_axis_definition(
    ideology_uuid: str, axis_uuid: str, payload: dict[str, Any]
) -> dict[str, Any]:
    key = ideology_axis_definition_key(ideology_uuid, axis_uuid)
    existing = table().get(**key)
    now = _now()

    if payload.get("is_indifferent"):
        value = None
        margin_left = None
        margin_right = None
    else:
        value = payload.get("value")
        margin_left = payload.get("margin_left")
        margin_right = payload.get("margin_right")

    item = {
        **key,
        "uuid": existing["uuid"] if existing else new_uuid(),
        "ideology_uuid": ideology_uuid,
        "axis_uuid": axis_uuid,
        "value": value,
        "margin_left": margin_left,
        "margin_right": margin_right,
        "is_indifferent": bool(payload.get("is_indifferent", False)),
        "justification_es": (existing or {}).get("justification_es"),
        "justification_en": (existing or {}).get("justification_en"),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    write_item(item)
    _refresh_definition_count(ideology_uuid)
    bump_version(profiles=False)
    return item


def delete_axis_definition(ideology_uuid: str, axis_uuid: str) -> None:
    remove_item(**ideology_axis_definition_key(ideology_uuid, axis_uuid))
    _refresh_definition_count(ideology_uuid)
    bump_version(profiles=False)


def put_conditioner_definition(
    ideology_uuid: str, conditioner_uuid: str, answer: str
) -> dict[str, Any]:
    key = ideology_conditioner_definition_key(ideology_uuid, conditioner_uuid)
    existing = table().get(**key)
    now = _now()
    item = {
        **key,
        "uuid": existing["uuid"] if existing else new_uuid(),
        "ideology_uuid": ideology_uuid,
        "conditioner_uuid": conditioner_uuid,
        "answer": answer,
        "justification_es": (existing or {}).get("justification_es"),
        "justification_en": (existing or {}).get("justification_en"),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    write_item(item)
    bump_version(profiles=False)
    return item


def delete_conditioner_definition(ideology_uuid: str, conditioner_uuid: str) -> None:
    remove_item(**ideology_conditioner_definition_key(ideology_uuid, conditioner_uuid))
    bump_version(profiles=False)


def put_association(ideology_uuid: str, payload: dict[str, Any]) -> dict[str, Any]:
    association_uuid = payload.get("uuid") or new_uuid()
    key = ideology_association_key(ideology_uuid, association_uuid)
    now = _now()
    item = {
        **key,
        "uuid": association_uuid,
        "ideology_uuid": ideology_uuid,
        "country_id": payload.get("country_id"),
        "region_id": payload.get("region_id"),
        "religion_uuid": payload.get("religion_uuid"),
        "created": now,
        "modified": now,
    }
    write_item(item)
    bump_version(profiles=False)
    return item


def list_axis_definitions(ideology_uuid: str) -> list[dict[str, Any]]:
    return table().query_all(pk=f"IDEOLOGY#{ideology_uuid}", sk_prefix="AXISDEF#")


def list_conditioner_definitions(ideology_uuid: str) -> list[dict[str, Any]]:
    return table().query_all(pk=f"IDEOLOGY#{ideology_uuid}", sk_prefix="CONDDEF#")


def map_ideology_for_calculation(ideology_uuid: str, content: Content) -> dict[str, Any]:
    # The cache belongs to the immutable content version; no personal data enters it.
    with content.prepared_lock:
        cached = content.prepared_ideologies.get(ideology_uuid)
        if cached is not None:
            content.prepared_ideologies.move_to_end(ideology_uuid)
            return cached
        mapped = _map_ideology_for_calculation(ideology_uuid, content)
        content.prepared_ideologies[ideology_uuid] = mapped
        if len(content.prepared_ideologies) > 128:
            content.prepared_ideologies.popitem(last=False)
        return mapped


def _map_ideology_for_calculation(ideology_uuid: str, content: Content) -> dict[str, Any]:
    from app.services.calculation import format_mapped_item

    mapped: dict[str, Any] = {}

    for definition in list_axis_definitions(ideology_uuid):
        axis_uuid = definition["axis_uuid"]
        section_uuid, complexity_uuid = content.axis_definition_complexity(axis_uuid)
        if not section_uuid or not complexity_uuid:
            continue

        mapped[axis_uuid] = format_mapped_item(
            item_type="axis",
            value=definition.get("value"),
            complexity_uuid=complexity_uuid,
            is_indifferent=bool(definition.get("is_indifferent", False)),
            section_uuid=section_uuid,
            margin_left=definition.get("margin_left") or 0,
            margin_right=definition.get("margin_right") or 0,
        )

    for definition in list_conditioner_definitions(ideology_uuid):
        conditioner_uuid = definition["conditioner_uuid"]
        answer = definition.get("answer")
        mapped[conditioner_uuid] = format_mapped_item(
            item_type="conditioner",
            value=content.canonical_answer(conditioner_uuid, answer),
            complexity_uuid=content.conditioner_inferred_complexity(conditioner_uuid),
            is_indifferent=is_indifferent_answer(answer),
        )

    return mapped


def is_indifferent_answer(answer: str | None) -> bool:
    terms = {"indifferent", "indiferente", "indifférent"}
    if not answer:
        return False
    return answer.strip().lower() in terms


def _refresh_definition_count(ideology_uuid: str) -> None:
    count = len(list_axis_definitions(ideology_uuid))
    table().update(**ideology_key(ideology_uuid), values={"axis_definition_count": count})


def _next_numeric_id(entity: str) -> int:
    items = table().query_all(pk=f"CONTENT#{entity}", index_name="GSI1")
    if not items:
        return 1
    return max(int(item.get("id", 0)) for item in items) + 1


def list_audit(entity: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    """Latest entries, with the identifier that undoes each one."""
    found: list[dict[str, Any]] = []
    start_key = None
    while True:
        response = table().query(
            pk="AUDIT#LOG", scan_forward=False, limit=200, exclusive_start_key=start_key
        )
        for item in response.get("Items", []):
            if entity and item.get("entity") != entity:
                continue
            found.append(_shown_entry(item))
            if len(found) == limit:
                return found
        start_key = response.get("LastEvaluatedKey")
        if not start_key:
            return found
