import time
from typing import Any

from app.db.client import table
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
from app.services.content_cache import Content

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


def bump_version() -> str:
    version = time.strftime("%Y%m%d%H%M%S", time.gmtime()) + new_uuid()[:6]
    table().put({**content_version_key(), "version": version})
    from app.services.content_cache import invalidate_content

    invalidate_content()
    return version


def record_audit(actor: str | None, action: str, entity: str, entity_uuid: str) -> None:
    timestamp = _now()
    key = audit_key(timestamp, entity, entity_uuid)
    table().put(
        {
            **key,
            "timestamp": timestamp,
            "actor": actor,
            "action": action,
            "entity": entity,
            "entity_uuid": entity_uuid,
        }
    )


def _put_with_version(item: dict[str, Any]) -> dict[str, Any]:
    table().put(item)
    bump_version()
    return item


def put_complexity(payload: dict[str, Any], complexity_uuid: str | None = None) -> dict[str, Any]:
    identifier = complexity_uuid or new_uuid()
    existing = table().get(**complexity_key(identifier)) if complexity_uuid else None
    now = _now()
    score = int(payload["complexity"])
    item = {
        **complexity_key(identifier),
        **content_gsi("COMPLEXITY", f"{score:05d}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "complexity": score,
        "visible": bool(payload.get("visible", True)),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_section(payload: dict[str, Any], section_uuid: str | None = None) -> dict[str, Any]:
    identifier = section_uuid or new_uuid()
    existing = table().get(**section_key(identifier)) if section_uuid else None
    now = _now()
    item = {
        **section_key(identifier),
        **content_gsi("SECTION", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "icon": payload.get("icon"),
        "complexity_uuid": payload["abstraction_complexity_uuid"],
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_axis(payload: dict[str, Any], axis_uuid: str | None = None) -> dict[str, Any]:
    identifier = axis_uuid or new_uuid()
    existing = table().get(**axis_key(identifier)) if axis_uuid else None
    now = _now()
    item = {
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
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_conditioner(payload: dict[str, Any], conditioner_uuid: str | None = None) -> dict[str, Any]:
    identifier = conditioner_uuid or new_uuid()
    existing = table().get(**conditioner_key(identifier)) if conditioner_uuid else None
    now = _now()
    accepted_values = list(payload.get("accepted_values") or [])
    if payload.get("type") == "axis_range":
        accepted_values = ["true", "false"]

    item = {
        **conditioner_key(identifier),
        **content_gsi("CONDITIONER", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "uuid": identifier,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "accepted_values_es": accepted_values,
        "accepted_values_en": accepted_values,
        "type": payload.get("type", "categorical"),
        "source_axis_uuid": payload.get("source_axis_uuid"),
        "axis_min_value": payload.get("axis_min_value"),
        "axis_max_value": payload.get("axis_max_value"),
        "created": (existing or {}).get("created", now),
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
    table().delete(pk=RULE_PARTITION, sk=f"{kind}#{rule_uuid}")
    bump_version()


def put_ideology(payload: dict[str, Any], ideology_uuid: str | None = None) -> dict[str, Any]:
    identifier = ideology_uuid or new_uuid()
    existing = table().get(**ideology_key(identifier)) if ideology_uuid else None
    now = _now()
    item = {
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
        "axis_definition_count": (existing or {}).get("axis_definition_count", 0),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def delete_ideology(ideology_uuid: str) -> None:
    items = table().query_all(pk=f"IDEOLOGY#{ideology_uuid}")
    keys = [{"pk": item["pk"], "sk": item["sk"]} for item in items]
    if keys:
        table().batch_delete(keys)
    bump_version()


def put_tag(payload: dict[str, Any], identifier: str | None = None) -> dict[str, Any]:
    return _put_named_entity(tag_key, "TAG", payload, identifier)


def put_religion(payload: dict[str, Any], identifier: str | None = None) -> dict[str, Any]:
    return _put_named_entity(religion_key, "RELIGION", payload, identifier)


def put_country(payload: dict[str, Any], country_id: int | None = None) -> dict[str, Any]:
    identifier = country_id or int(payload.get("id") or 0)
    if not identifier:
        identifier = _next_numeric_id("COUNTRY")
    existing = table().get(**country_key(identifier)) if country_id else None
    now = _now()
    item = {
        **country_key(identifier),
        **content_gsi("COUNTRY", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "id": identifier,
        "uuid": (existing or {}).get("uuid", new_uuid()),
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "code2": payload.get("code2"),
        "flag": payload.get("flag"),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def put_region(payload: dict[str, Any], region_id: int | None = None) -> dict[str, Any]:
    identifier = region_id or int(payload.get("id") or 0)
    if not identifier:
        identifier = _next_numeric_id("REGION")
    existing = table().get(**region_key(identifier)) if region_id else None
    now = _now()
    item = {
        **region_key(identifier),
        **content_gsi("REGION", f"{(payload.get('name_es') or '').lower()}#{identifier}"),
        "id": identifier,
        "uuid": (existing or {}).get("uuid", new_uuid()),
        "country_id": int(payload["country_id"]),
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "flag": payload.get("flag"),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def _put_named_entity(
    key_builder: Any, entity: str, payload: dict[str, Any], identifier: str | None
) -> dict[str, Any]:
    entity_uuid = identifier or new_uuid()
    existing = table().get(**key_builder(entity_uuid)) if identifier else None
    now = _now()
    item = {
        **key_builder(entity_uuid),
        **content_gsi(entity, f"{(payload.get('name_es') or '').lower()}#{entity_uuid}"),
        "uuid": entity_uuid,
        "name_es": payload.get("name_es"),
        "name_en": payload.get("name_en") or payload.get("name_es"),
        "description_es": payload.get("description_es"),
        "description_en": payload.get("description_en"),
        "created": (existing or {}).get("created", now),
        "modified": now,
    }
    return _put_with_version(item)


def delete_entity(key_builder: Any, identifier: str | int) -> None:
    key = key_builder(identifier)
    table().delete(**key)
    bump_version()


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
    table().put(item)
    _refresh_definition_count(ideology_uuid)
    bump_version()
    return item


def delete_axis_definition(ideology_uuid: str, axis_uuid: str) -> None:
    table().delete(**ideology_axis_definition_key(ideology_uuid, axis_uuid))
    _refresh_definition_count(ideology_uuid)
    bump_version()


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
    table().put(item)
    bump_version()
    return item


def delete_conditioner_definition(ideology_uuid: str, conditioner_uuid: str) -> None:
    table().delete(**ideology_conditioner_definition_key(ideology_uuid, conditioner_uuid))
    bump_version()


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
    table().put(item)
    bump_version()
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
            value=answer,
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
    response = table().query(
        pk="AUDIT#LOG",
        scan_forward=False,
        limit=limit if not entity else min(limit * 3, 200),
    )
    items = [
        item for item in response.get("Items", []) if not entity or item.get("entity") == entity
    ]
    return items[:limit]
