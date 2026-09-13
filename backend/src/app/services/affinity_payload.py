from typing import Any

from app.services.content_cache import Content
from app.services.serializers import (
    serialize_simple_axis,
    serialize_simple_complexity,
    serialize_simple_section,
)


def _answer_detail(item: dict[str, Any] | None) -> dict[str, Any] | None:
    if not item:
        return None
    return {
        "value": item.get("value"),
        "margin_left": item.get("margin_left") or 0,
        "margin_right": item.get("margin_right") or 0,
        "is_indifferent": bool(item.get("is_indifferent", False)),
    }


def build_affinity_payload(
    calculation: dict[str, Any],
    content: Content,
    language: str,
    target_key: str,
    target_value: Any,
) -> dict[str, Any]:
    complexities_payload: list[dict[str, Any]] = []
    ordered = sorted(
        calculation["complexities"],
        key=lambda entry: content.complexities.get(entry["complexity_uuid"], {}).get(
            "complexity", 0
        ),
    )

    for complexity_entry in ordered:
        complexity_uuid = complexity_entry["complexity_uuid"]
        complexity_item = content.complexities.get(complexity_uuid)

        sections_payload: list[dict[str, Any]] = []
        ordered_sections = sorted(
            complexity_entry["sections"],
            key=lambda entry: (
                content.sections.get(entry["section_uuid"], {}).get("name_es", "").lower()
            ),
        )

        for section_entry in ordered_sections:
            section_uuid = section_entry["section_uuid"]
            section_item = content.sections.get(section_uuid)

            axes_payload: list[dict[str, Any]] = []
            ordered_axes = sorted(
                section_entry["axes"],
                key=lambda entry: (
                    content.axes.get(entry["axis_uuid"], {}).get("name_es", "").lower()
                ),
            )

            for axis_entry in ordered_axes:
                axis_item = content.axes.get(axis_entry["axis_uuid"])
                axes_payload.append(
                    {
                        "axis": (serialize_simple_axis(axis_item, language) if axis_item else None),
                        "my_answer": _answer_detail(axis_entry.get("user_a")),
                        "their_answer": _answer_detail(axis_entry.get("user_b")),
                        "affinity": axis_entry.get("affinity"),
                    }
                )

            sections_payload.append(
                {
                    "section": (
                        serialize_simple_section(section_item, language) if section_item else None
                    ),
                    "affinity": section_entry.get("affinity"),
                    "axes": axes_payload,
                }
            )

        complexities_payload.append(
            {
                "complexity": (
                    serialize_simple_complexity(complexity_item, language)
                    if complexity_item
                    else None
                ),
                "affinity": complexity_entry.get("affinity"),
                "sections": sections_payload,
            }
        )

    return {
        target_key: target_value,
        "total_affinity": calculation.get("total"),
        "complexities": complexities_payload,
    }
