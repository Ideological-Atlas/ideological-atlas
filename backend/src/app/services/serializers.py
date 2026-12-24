from typing import Any

from app.services.content_cache import Content, localized
from app.services.media import media_url

MAX_RULE_DEPTH = 1


def serialize_country(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "id": int(item["id"]),
        "name": localized(item, "name", language),
        "code2": item.get("code2"),
    }


def serialize_region(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "id": int(item["id"]),
        "name": localized(item, "name", language),
        "country": int(item["country_id"]),
    }


def serialize_complexity(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description": localized(item, "description", language),
        "complexity": int(item.get("complexity", 0)),
    }


def serialize_simple_complexity(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "complexity": int(item.get("complexity", 0)),
    }


def serialize_simple_section(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "icon": media_url(item.get("icon")),
    }


def serialize_simple_axis(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "left_label": localized(item, "left_label", language),
        "right_label": localized(item, "right_label", language),
    }


def serialize_conditioner(
    item: dict[str, Any], language: str, content: Content, depth: int = 0
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description": localized(item, "description", language),
        "type": item.get("type"),
        "condition_rules": [],
        "source_axis_uuid": item.get("source_axis_uuid"),
        "axis_min_value": item.get("axis_min_value"),
        "axis_max_value": item.get("axis_max_value"),
    }

    if item.get("type") != "axis_range":
        payload["accepted_values"] = localized(item, "accepted_values", language) or []
        other = localized(item, "accepted_values", "en" if language == "es" else "es") or []
        if depth == 0 and other != payload["accepted_values"]:
            payload["accepted_values_translated"] = other
        if item.get("multiple"):
            payload["multiple"] = True
            payload["option_groups"] = {
                content.answer_in(item["uuid"], name, language): [
                    content.answer_in(item["uuid"], member, language) for member in members
                ]
                for name, members in (item.get("option_groups") or {}).items()
            }

    if depth < MAX_RULE_DEPTH:
        payload["condition_rules"] = [
            serialize_rule(rule, language, content, depth + 1)
            for rule in content.conditioner_target_rules.get(item["uuid"], [])
        ]

    return payload


def rule_values(rule: dict[str, Any], language: str, content: Content) -> list[Any]:
    """Accepted values written as the visitor sees them.

    Most rules only store the Spanish ones, and the client compares them with the answer.
    """
    values = localized(rule, "condition_values", language) or []
    uuid = rule.get("conditioner_uuid", "")
    return [content.answer_in(uuid, value, language) for value in values]


def serialize_rule(
    rule: dict[str, Any], language: str, content: Content, depth: int = 0
) -> dict[str, Any]:
    conditioner = content.conditioners.get(rule.get("conditioner_uuid", ""))
    payload: dict[str, Any] = {
        "uuid": rule["uuid"],
        "name": localized(rule, "name", language),
        "description": localized(rule, "description", language),
        "conditioner": (
            serialize_conditioner(conditioner, language, content, MAX_RULE_DEPTH)
            if conditioner
            else None
        ),
    }

    # Derived contexts still have an explicit truth value. The client computes
    # that value from the source axis and must compare it with the rule instead
    # of treating an omitted value as an unconditional dependency.
    payload["condition_values"] = rule_values(rule, language, content)

    return payload


def _rule_owner_name(
    kind: str | None, owner_uuid: str | None, language: str, content: Content
) -> tuple[str | None, str | None]:
    """Returns the localized owner name and its place in the catalog."""
    if kind == "axis":
        axis = content.axes.get(owner_uuid or "")
        if not axis:
            return None, None
        section = content.sections.get(axis.get("section_uuid") or "")
        complexity = content.complexities.get((section or {}).get("complexity_uuid") or "")
        context = " · ".join(
            part
            for part in (
                localized(complexity, "name", language),
                localized(section, "name", language),
            )
            if part
        )
        return localized(axis, "name", language), context or None

    if kind == "section":
        section = content.sections.get(owner_uuid or "")
        complexity = content.complexities.get((section or {}).get("complexity_uuid") or "")
        return localized(section, "name", language), localized(complexity, "name", language)

    if kind == "conditioner":
        conditioner = content.conditioners.get(owner_uuid or "")
        return localized(conditioner, "name", language), None

    return None, None


def serialize_rule_row(rule: dict[str, Any], language: str, content: Content) -> dict[str, Any]:
    """Flat representation of a rule for the admin panel."""
    kind = rule.get("kind")
    owner_name, owner_context = _rule_owner_name(kind, rule.get("owner_uuid"), language, content)
    conditioner = content.conditioners.get(rule.get("conditioner_uuid") or "")

    return {
        "uuid": rule["uuid"],
        "kind": kind,
        "owner_uuid": rule.get("owner_uuid"),
        "owner_name": owner_name,
        "owner_context": owner_context,
        "conditioner_uuid": rule.get("conditioner_uuid"),
        "conditioner_name": localized(conditioner, "name", language),
        "condition_values": rule_values(rule, language, content),
        "created": rule.get("created"),
        "modified": rule.get("modified"),
    }


def serialize_section(
    item: dict[str, Any], language: str, content: Content, depth: int = 0
) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description": localized(item, "description", language),
        "icon": media_url(item.get("icon")),
        "condition_rules": [
            serialize_rule(rule, language, content, depth)
            for rule in content.section_rules.get(item["uuid"], [])
        ],
    }


def serialize_midpoints(item: dict[str, Any], language: str) -> list[dict[str, Any]]:
    return [
        {"value": int(point["value"]), "label": localized(point, "label", language)}
        for point in item.get("midpoints") or []
    ]


def serialize_axis(
    item: dict[str, Any], language: str, content: Content, depth: int = 0
) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description": localized(item, "description", language),
        "left_label": localized(item, "left_label", language),
        "right_label": localized(item, "right_label", language),
        "midpoints": serialize_midpoints(item, language),
        "condition_rules": [
            serialize_rule(rule, language, content, depth)
            for rule in content.axis_rules.get(item["uuid"], [])
        ],
    }


def serialize_tag(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description": localized(item, "description", language),
    }


def serialize_religion(item: dict[str, Any], language: str) -> dict[str, Any]:
    return serialize_tag(item, language)


def serialize_target_ideology(item: dict[str, Any], language: str) -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "name": localized(item, "name", language),
        "description_supporter": localized(item, "description_supporter", language),
        "description_detractor": localized(item, "description_detractor", language),
        "description_neutral": localized(item, "description_neutral", language),
        "flag": media_url(item.get("flag")),
        "background": media_url(item.get("background")),
        "color": item.get("color"),
        "entity_type": item.get("entity_type") or "pensamiento",
        "stage_label": localized(item, "stage_label", language),
        "period_start": item.get("period_start"),
        "period_end": item.get("period_end"),
        "profile_status": item.get("profile_status") or "borrador",
        "wikidata_id": item.get("wikidata_id"),
        "wikipedia_urls": dict(item.get("wikipedia_urls") or {}),
        "image_alt": localized(item, "image_alt", language) or localized(item, "name", language),
        "image_source": item.get("image_source"),
        "image_credit": item.get("image_credit"),
        "image_license": item.get("image_license"),
        "image_is_editorial": bool(item.get("image_is_editorial", True)),
    }


def serialize_ideology_list(
    item: dict[str, Any], language: str, content: Content
) -> dict[str, Any]:
    payload = serialize_target_ideology(item, language)
    parent_uuid = item.get("parent_uuid")
    parent = content.ideologies.get(parent_uuid or "")
    payload.update(
        {
            "tipo": item.get("tipo") or "doctrina",
            "alcance": item.get("alcance") or "universal",
            "epoca": item.get("epoca") or "moderna",
            "estado": item.get("estado") or "vigente",
            "parent_uuid": parent_uuid,
            "parent_name": localized(parent, "name", language) if parent else None,
            "tags": [
                serialize_tag(content.tags[uuid], language)
                for uuid in item.get("tag_uuids", [])
                if uuid in content.tags
            ],
            "associated_countries": [
                serialize_country(content.countries[country_id], language)
                for country_id in item.get("country_ids", [])
                if country_id in content.countries
            ],
            "associated_regions": [
                serialize_region(content.regions[region_id], language)
                for region_id in item.get("region_ids", [])
                if region_id in content.regions
            ],
            "associated_religions": [
                serialize_religion(content.religions[uuid], language)
                for uuid in item.get("religion_uuids", [])
                if uuid in content.religions
            ],
        }
    )
    return payload


def serialize_axis_definition(item: dict[str, Any], language: str = "es") -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "axis_uuid": item["axis_uuid"],
        "value": item.get("value"),
        "margin_left": item.get("margin_left"),
        "margin_right": item.get("margin_right"),
        "is_indifferent": bool(item.get("is_indifferent", False)),
        "justification": localized(item, "justification", language),
    }


def serialize_conditioner_definition(item: dict[str, Any], language: str = "es") -> dict[str, Any]:
    return {
        "uuid": item["uuid"],
        "conditioner_uuid": item["conditioner_uuid"],
        "answer": item.get("answer", ""),
        "justification": localized(item, "justification", language),
    }


def serialize_ideology_detail(
    item: dict[str, Any],
    language: str,
    content: Content,
    axis_definitions: list[dict[str, Any]],
    conditioner_definitions: list[dict[str, Any]],
) -> dict[str, Any]:
    payload = serialize_ideology_list(item, language, content)
    payload["axis_definitions"] = [
        serialize_axis_definition(entry, language) for entry in axis_definitions
    ]
    payload["conditioner_definitions"] = [
        serialize_conditioner_definition(entry, language) for entry in conditioner_definitions
    ]
    return payload
