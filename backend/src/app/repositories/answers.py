import time
from typing import Any

from app.db.client import table
from app.db.keys import (
    axis_answer_key,
    conditioner_answer_key,
    new_uuid,
    normalize_uuid,
)
from app.services.calculation import CalculationItem, format_mapped_item
from app.services.content_cache import Content, get_content

INDIFFERENT_TERMS = {"indifferent", "indiferente", "indifférent"}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def serialize_axis_answer(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "axis_uuid": item["axis_uuid"],
        "value": item.get("value"),
        "margin_left": item.get("margin_left"),
        "margin_right": item.get("margin_right"),
        "is_indifferent": bool(item.get("is_indifferent", False)),
    }


def serialize_conditioner_answer(
    item: dict[str, Any], language: str | None = None
) -> dict[str, Any]:
    """With a language, the answer comes as the interface lists it in that language."""
    answer = item.get("answer", "")
    if language:
        answer = get_content().answer_in(item["conditioner_uuid"], answer, language)
    return {
        "uuid": item["uuid"],
        "conditioner_uuid": item["conditioner_uuid"],
        "answer": answer,
    }


def _axis_item(
    user_uuid: str,
    axis_uuid: str,
    section_uuid: str,
    complexity_uuid: str,
    values: dict[str, Any],
    existing: dict[str, Any] | None,
) -> dict[str, Any]:
    is_indifferent = bool(values.get("is_indifferent"))
    now = _now()
    return {
        **axis_answer_key(user_uuid, axis_uuid),
        "gsi1pk": f"USER#{user_uuid}#SECTION#{section_uuid}",
        "gsi1sk": f"AXISANSWER#{axis_uuid}",
        "uuid": existing["uuid"] if existing else new_uuid(),
        "user_uuid": user_uuid,
        "axis_uuid": axis_uuid,
        "section_uuid": section_uuid,
        "complexity_uuid": complexity_uuid,
        "value": None if is_indifferent else values.get("value"),
        "margin_left": None if is_indifferent else values.get("margin_left"),
        "margin_right": None if is_indifferent else values.get("margin_right"),
        "is_indifferent": is_indifferent,
        "created": existing["created"] if existing else now,
        "modified": now,
    }


def upsert_axis_answer(
    user_uuid: str,
    axis_uuid: str,
    section_uuid: str,
    complexity_uuid: str,
    values: dict[str, Any],
) -> dict[str, Any]:
    existing = get_axis_answer(user_uuid, axis_uuid)
    return table().put(
        _axis_item(user_uuid, axis_uuid, section_uuid, complexity_uuid, values, existing)
    )


def save_many(
    user_uuid: str, answers: dict[str, Any], content: Content, overwrite: bool
) -> dict[str, int]:
    """Save a whole set of answers with one read and batched writes.

    Without `overwrite` the answers already stored win, so merging the answers
    given before signing in never replaces what the account already had. Entries
    without a value, or for questions no longer in the catalogue, are skipped.
    """
    axes = {item["axis_uuid"]: item for item in list_axis_answers(user_uuid)}
    conditioners = {item["conditioner_uuid"]: item for item in list_conditioner_answers(user_uuid)}
    items: dict[tuple[str, str], dict[str, Any]] = {}
    received = [*answers.get("axis", []), *answers.get("conditioners", [])]

    for entry in answers.get("axis", []):
        uuid = normalize_uuid(entry.get("uuid")) or ""
        section_uuid, complexity_uuid = content.axis_definition_complexity(uuid)
        answered = entry.get("value") is not None or entry.get("is_indifferent")
        if not section_uuid or not complexity_uuid or not answered:
            continue
        if overwrite or uuid not in axes:
            items["axis", uuid] = _axis_item(
                user_uuid, uuid, section_uuid, complexity_uuid, entry, axes.get(uuid)
            )

    for entry in answers.get("conditioners", []):
        uuid = normalize_uuid(entry.get("uuid")) or ""
        value = str(entry.get("value") or "").strip()
        if uuid not in content.conditioners or not value:
            continue
        if overwrite or uuid not in conditioners:
            items["conditioner", uuid] = _conditioner_item(
                user_uuid, uuid, value, conditioners.get(uuid)
            )

    table().batch_put(list(items.values()))
    saved_axes = sum(kind == "axis" for kind, _ in items)
    return {
        "saved_axes": saved_axes,
        "saved_conditioners": len(items) - saved_axes,
        "skipped": len(received) - len(items),
    }


def delete_axis_answer(user_uuid: str, axis_uuid: str) -> None:
    key = axis_answer_key(user_uuid, axis_uuid)
    table().delete(**key)


def get_axis_answer(user_uuid: str, axis_uuid: str) -> dict[str, Any] | None:
    return table().get(**axis_answer_key(user_uuid, axis_uuid))


def list_axis_answers_by_section(user_uuid: str, section_uuid: str) -> list[dict[str, Any]]:
    return table().query_all(
        pk=f"USER#{user_uuid}#SECTION#{section_uuid}",
        sk_prefix="AXISANSWER#",
        index_name="GSI1",
    )


def list_axis_answers(user_uuid: str) -> list[dict[str, Any]]:
    items = table().query_all(pk=f"USER#{user_uuid}", sk_prefix="AXISANSWER#")
    return sorted(items, key=lambda item: item.get("axis_uuid", ""))


def list_conditioner_answers(user_uuid: str) -> list[dict[str, Any]]:
    items = table().query_all(pk=f"USER#{user_uuid}", sk_prefix="CONDANSWER#")
    return sorted(items, key=lambda item: item.get("conditioner_uuid", ""))


def _conditioner_item(
    user_uuid: str, conditioner_uuid: str, answer: str, existing: dict[str, Any] | None
) -> dict[str, Any]:
    now = _now()
    return {
        **conditioner_answer_key(user_uuid, conditioner_uuid),
        "uuid": existing["uuid"] if existing else new_uuid(),
        "user_uuid": user_uuid,
        "conditioner_uuid": conditioner_uuid,
        "answer": answer,
        "created": existing["created"] if existing else now,
        "modified": now,
    }


def upsert_conditioner_answer(user_uuid: str, conditioner_uuid: str, answer: str) -> dict[str, Any]:
    existing = table().get(**conditioner_answer_key(user_uuid, conditioner_uuid))
    return table().put(_conditioner_item(user_uuid, conditioner_uuid, answer, existing))


def delete_conditioner_answer(user_uuid: str, conditioner_uuid: str) -> None:
    key = conditioner_answer_key(user_uuid, conditioner_uuid)
    table().delete(**key)


def is_indifferent_answer(answer: str | None) -> bool:
    if not answer:
        return False
    return answer.strip().lower() in INDIFFERENT_TERMS


def map_axis_answers_for_calculation(
    user_uuid: str, content: Content | None = None
) -> dict[str, CalculationItem]:
    content = content or get_content()
    mapped: dict[str, CalculationItem] = {}

    for item in list_axis_answers(user_uuid):
        if item.get("value") is None and not item.get("is_indifferent"):
            continue

        section_uuid = item.get("section_uuid")
        complexity_uuid = item.get("complexity_uuid")
        if not section_uuid or not complexity_uuid:
            section_uuid, complexity_uuid = content.axis_definition_complexity(item["axis_uuid"])
        if not complexity_uuid:
            continue

        mapped[item["axis_uuid"]] = format_mapped_item(
            item_type="axis",
            value=item.get("value"),
            complexity_uuid=complexity_uuid,
            is_indifferent=bool(item.get("is_indifferent", False)),
            section_uuid=section_uuid,
            margin_left=item.get("margin_left") or 0,
            margin_right=item.get("margin_right") or 0,
        )

    return mapped


def map_conditioner_answers_for_calculation(
    user_uuid: str, content: Content | None = None
) -> dict[str, CalculationItem]:
    content = content or get_content()
    mapped: dict[str, CalculationItem] = {}

    for item in list_conditioner_answers(user_uuid):
        answer = item.get("answer")
        mapped[item["conditioner_uuid"]] = format_mapped_item(
            item_type="conditioner",
            value=content.canonical_answer(item["conditioner_uuid"], answer),
            complexity_uuid=content.conditioner_inferred_complexity(item["conditioner_uuid"]),
            is_indifferent=is_indifferent_answer(answer),
        )

    return mapped


def map_answers_for_calculation(
    user_uuid: str, content: Content | None = None
) -> dict[str, CalculationItem]:
    content = content or get_content()
    return {
        **map_axis_answers_for_calculation(user_uuid, content),
        **map_conditioner_answers_for_calculation(user_uuid, content),
    }
