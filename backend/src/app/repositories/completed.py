import hashlib
import json
import time
from typing import Any

from app.db.client import table
from app.db.keys import (
    answer_hash_lookup_key,
    completed_answer_key,
    gsi1,
    new_uuid,
)
from app.repositories import answers as answers_repo
from app.services.calculation import CalculationItem, format_mapped_item
from app.services.content_cache import Content, get_content


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def _calculate_hash(data: dict[str, Any]) -> str:
    json_string = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(json_string.encode("utf-8")).hexdigest()


def _build_from_user(user_uuid: str) -> dict[str, list[dict[str, Any]]]:
    axis_answers = answers_repo.list_axis_answers(user_uuid)
    conditioner_answers = answers_repo.list_conditioner_answers(user_uuid)

    return {
        "conditioners": [
            {
                "uuid": item["conditioner_uuid"],
                "value": item.get("answer"),
            }
            for item in conditioner_answers
        ],
        "axis": [
            {
                "uuid": item["axis_uuid"],
                "value": item.get("value"),
                "margin_left": item.get("margin_left"),
                "margin_right": item.get("margin_right"),
            }
            for item in axis_answers
        ],
    }


def _normalize(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {
        "conditioners": sorted(data.get("conditioners", []), key=lambda item: item.get("uuid", "")),
        "axis": sorted(data.get("axis", []), key=lambda item: item.get("uuid", "")),
    }


def generate_snapshot(
    user_uuid: str | None, input_data: dict[str, Any] | None = None
) -> dict[str, Any]:
    if user_uuid:
        final_data = _build_from_user(user_uuid)
    else:
        normalized_input = {
            "axis": [
                {
                    "uuid": entry["uuid"],
                    "value": entry.get("value"),
                    "margin_left": entry.get("margin_left", 0),
                    "margin_right": entry.get("margin_right", 0),
                }
                for entry in (input_data or {}).get("axis", [])
            ],
            "conditioners": [
                {"uuid": entry["uuid"], "value": entry.get("value")}
                for entry in (input_data or {}).get("conditioners", [])
            ],
        }
        final_data = _normalize(normalized_input)

    data_hash = _calculate_hash(final_data)
    lookup = table().get(**answer_hash_lookup_key(data_hash))

    if lookup:
        existing = get_by_uuid(lookup["answer_uuid"])
        if existing and (existing.get("completed_by") or None) == (user_uuid or None):
            return existing

    answer_uuid = new_uuid()
    created = _now()
    key = completed_answer_key(answer_uuid)
    index_partition = f"USER#{user_uuid}#ANSWERS" if user_uuid else "ANON#ANSWERS"
    item = {
        **key,
        **gsi1(index_partition, f"{created}#{answer_uuid}"),
        "uuid": answer_uuid,
        "completed_by": user_uuid,
        "answers": final_data,
        "answer_hash": data_hash,
        "created": created,
        "modified": created,
    }
    table().put(item)

    hash_key = answer_hash_lookup_key(data_hash)
    table().put({**hash_key, "answer_uuid": answer_uuid, "completed_by": user_uuid})

    return item


def get_by_uuid(answer_uuid: str) -> dict[str, Any] | None:
    return table().get(**completed_answer_key(answer_uuid))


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
            value=value,
            complexity_uuid=content.conditioner_inferred_complexity(conditioner_uuid),
            is_indifferent=answers_repo.is_indifferent_answer(value),
        )

    return mapped


def copy_to_user(answer_uuid: str, user_uuid: str) -> dict[str, Any] | None:
    item = get_by_uuid(answer_uuid)
    if not item:
        return None

    content = get_content()
    payload = item.get("answers") or {}

    for entry in payload.get("axis", []):
        axis_uuid = entry.get("uuid")
        section_uuid, complexity_uuid = content.axis_definition_complexity(axis_uuid or "")
        if not axis_uuid or not section_uuid or not complexity_uuid:
            continue
        answers_repo.upsert_axis_answer(
            user_uuid,
            axis_uuid,
            section_uuid,
            complexity_uuid,
            {
                "value": entry.get("value"),
                "margin_left": entry.get("margin_left"),
                "margin_right": entry.get("margin_right"),
                "is_indifferent": entry.get("is_indifferent", False),
            },
        )

    for entry in payload.get("conditioners", []):
        conditioner_uuid = entry.get("uuid")
        if not conditioner_uuid or conditioner_uuid not in content.conditioners:
            continue
        answers_repo.upsert_conditioner_answer(
            user_uuid, conditioner_uuid, entry.get("value") or ""
        )

    return item


def serialize(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "created": item.get("created"),
        "answers": item.get("answers") or {},
        "completed_by": item.get("completed_by"),
    }
