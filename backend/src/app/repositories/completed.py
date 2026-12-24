import hashlib
import json
import time
from typing import Any

from app.core.config import settings
from app.db.client import table
from app.db.keys import (
    answer_hash_lookup_key,
    completed_answer_key,
    gsi1,
    new_uuid,
    normalize_uuid,
)
from app.repositories import answers as answers_repo
from app.services.calculation import (
    CalculationItem,
    format_mapped_item,
    is_indifferent_answer,
)
from app.services.content_cache import Content, get_content


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def _calculate_hash(data: dict[str, Any], owner: str | None) -> str:
    # The owner is part of the hash: two people with the same answers have two
    # results, and deleting one account must not touch anybody else's.
    json_string = json.dumps({"owner": owner, "answers": data}, sort_keys=True, default=str)
    return hashlib.sha256(json_string.encode("utf-8")).hexdigest()


def _axis_entry(uuid: str, source: dict[str, Any]) -> dict[str, Any]:
    is_indifferent = bool(source.get("is_indifferent"))
    return {
        "uuid": uuid,
        "value": None if is_indifferent else source.get("value"),
        "margin_left": 0 if is_indifferent else source.get("margin_left") or 0,
        "margin_right": 0 if is_indifferent else source.get("margin_right") or 0,
        "is_indifferent": is_indifferent,
    }


def _build_from_user(user_uuid: str) -> dict[str, list[dict[str, Any]]]:
    return {
        "conditioners": [
            {"uuid": item["conditioner_uuid"], "value": item.get("answer")}
            for item in answers_repo.list_conditioner_answers(user_uuid)
        ],
        "axis": [
            _axis_entry(item["axis_uuid"], item)
            for item in answers_repo.list_axis_answers(user_uuid)
        ],
    }


def _build_from_input(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Keep the answered questions of the current catalogue, once each and in a stable order."""
    content = get_content()
    axes: dict[str, dict[str, Any]] = {}
    conditioners: dict[str, dict[str, Any]] = {}
    for entry in data.get("axis", []):
        uuid = normalize_uuid(entry.get("uuid")) or ""
        answered = entry.get("value") is not None or entry.get("is_indifferent")
        if uuid in content.axes and answered:
            axes[uuid] = _axis_entry(uuid, entry)
    for entry in data.get("conditioners", []):
        uuid = normalize_uuid(entry.get("uuid")) or ""
        value = str(entry.get("value") or "").strip()
        if uuid in content.conditioners and value:
            conditioners[uuid] = {"uuid": uuid, "value": value}
    return {
        "conditioners": [conditioners[uuid] for uuid in sorted(conditioners)],
        "axis": [axes[uuid] for uuid in sorted(axes)],
    }


def generate_snapshot(
    user_uuid: str | None, input_data: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """Store a shareable result. None when there is no usable answer in it.

    Results without an owner expire after a year, counted from the last time the
    same answers were shared.
    """
    final_data = _build_from_user(user_uuid) if user_uuid else _build_from_input(input_data or {})
    if not user_uuid and not final_data["axis"] and not final_data["conditioners"]:
        return None

    expiry = (
        {} if user_uuid else {"ttl": int(time.time()) + settings.anonymous_answer_ttl_days * 86400}
    )
    data_hash = _calculate_hash(final_data, user_uuid)
    hash_key = answer_hash_lookup_key(data_hash)
    lookup = table().get(**hash_key)
    if lookup:
        existing = get_by_uuid(lookup["answer_uuid"])
        if existing:
            if expiry:
                table().update(**completed_answer_key(existing["uuid"]), values=expiry)
                table().update(**hash_key, values=expiry)
            return existing

    answer_uuid = new_uuid()
    created = _now()
    index_partition = f"USER#{user_uuid}#ANSWERS" if user_uuid else "ANON#ANSWERS"
    item = {
        **completed_answer_key(answer_uuid),
        **gsi1(index_partition, f"{created}#{answer_uuid}"),
        "uuid": answer_uuid,
        "completed_by": user_uuid,
        "answers": final_data,
        "answer_hash": data_hash,
        "created": created,
        "modified": created,
        **expiry,
    }
    table().put(item)
    table().put({**hash_key, "answer_uuid": answer_uuid, "completed_by": user_uuid, **expiry})

    return item


def get_by_uuid(answer_uuid: str) -> dict[str, Any] | None:
    item = table().get(**completed_answer_key(answer_uuid))
    # DynamoDB can take days to remove an expired item.
    if item and item.get("ttl") and int(item["ttl"]) < int(time.time()):
        return None
    return item


def list_for_user(user_uuid: str) -> list[dict[str, Any]]:
    return table().query_all(pk=f"USER#{user_uuid}#ANSWERS", index_name="GSI1", scan_forward=False)


def latest_for_user(user_uuid: str) -> dict[str, Any] | None:
    response = table().query(
        pk=f"USER#{user_uuid}#ANSWERS",
        index_name="GSI1",
        scan_forward=False,
        limit=1,
    )
    items = response.get("Items", [])
    return items[0] if items else None


def map_answers_for_calculation(
    item: dict[str, Any], content: Content | None = None
) -> dict[str, CalculationItem]:
    content = content or get_content()
    mapped: dict[str, CalculationItem] = {}
    payload = item.get("answers") or {}

    for entry in payload.get("axis", []):
        axis_uuid = entry.get("uuid")
        if not axis_uuid:
            continue

        section_uuid, complexity_uuid = content.axis_definition_complexity(axis_uuid)
        if not complexity_uuid:
            continue

        margins_present = entry.get("margin_left") is not None
        mapped[axis_uuid] = format_mapped_item(
            item_type="axis",
            value=entry.get("value"),
            complexity_uuid=complexity_uuid,
            is_indifferent=bool(entry.get("is_indifferent", False)),
            section_uuid=section_uuid,
            margin_left=entry.get("margin_left") if margins_present else 0,
            margin_right=entry.get("margin_right") if margins_present else 0,
        )

    for entry in payload.get("conditioners", []):
        conditioner_uuid = entry.get("uuid")
        if not conditioner_uuid:
            continue

        value = str(entry.get("value") or "").strip()
        mapped[conditioner_uuid] = format_mapped_item(
            item_type="conditioner",
            value=content.canonical_answer(conditioner_uuid, value),
            complexity_uuid=content.conditioner_inferred_complexity(conditioner_uuid),
            is_indifferent=is_indifferent_answer(value),
        )

    return mapped


def map_input_for_calculation(data: dict[str, Any]) -> dict[str, CalculationItem]:
    """Answers sent with a request, ready to compare without storing them."""
    return map_answers_for_calculation({"answers": _build_from_input(data)})


def copy_to_user(answer_uuid: str, user_uuid: str) -> dict[str, Any] | None:
    item = get_by_uuid(answer_uuid)
    if not item:
        return None

    answers_repo.save_many(user_uuid, item.get("answers") or {}, get_content(), overwrite=True)
    return item


def serialize(item: dict[str, Any], language: str | None = None) -> dict[str, Any]:
    answers = dict(item.get("answers") or {})
    if language:
        content = get_content()
        answers["conditioners"] = [
            {**entry, "value": content.answer_in(entry["uuid"], entry.get("value"), language)}
            for entry in answers.get("conditioners", [])
        ]
    return {
        "uuid": item["uuid"],
        "created": item.get("created"),
        "answers": answers,
        "completed_by": item.get("completed_by"),
    }
