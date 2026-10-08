from typing import Any

from app.core.errors import NotFoundError
from app.schemas.connected import Profile
from app.services.affinity import AffinityCalculator
from app.services.applicability import active_axes
from app.services.calculation import CalculationItem
from app.services.content_cache import Content, ensure_profiles, localized
from app.services.media import media_url
from app.services.serializers import serialize_conditioner

CATEGORIES = ("pensamiento", "movimiento", "organizacion", "figura", "regimen")
CONTEXT_COMPARISON_COMPLEXITY = 4

# Internal method references are documented in the repository, but they are not
# documentary sources and never reach the public interface.
INTERNAL_SOURCE_IDS = {
    "legacy-fixture-positions",
    "legacy-fixture-context",
    "editorial-blend-positions",
}


def includes_context_comparison(level: dict[str, Any] | None) -> bool:
    """Context answers belong to the final, Política Compleja level only."""
    return bool(level and level.get("complexity") == CONTEXT_COMPARISON_COMPLEXITY)


def context_conditioners(content: Content) -> list[dict[str, Any]]:
    """Return every real, non-derived context question for editorial review.

    Visibility controls the normal questionnaire. It must not hide a context
    question from the connected-catalogue editorial workflow, where legacy
    visibility is precisely what we are reviewing.
    """
    return sorted(
        (
            item
            for item in content.conditioners.values()
            if item.get("type") != "axis_range"
            and not str(item.get("name_es", "")).startswith("[TEST")
        ),
        key=lambda item: (item.get("created", ""), item["uuid"]),
    )


def profile_context_items(content: Content, profile: Profile) -> dict[str, CalculationItem]:
    """Map only answered editorial context assessments to calculation items.

    ``context_answers`` is a compatibility bridge for catalogue snapshots
    generated before structured assessments existed. New assessments always
    take precedence and unresolved statuses never affect affinity.
    """
    items: dict[str, CalculationItem] = {}
    for uuid, assessment in profile.context_assessments.items():
        if assessment.status != "answered" or not assessment.answer:
            continue
        items[uuid] = CalculationItem(
            type="conditioner",
            value=assessment.answer,
            complexity_uuid=content.conditioner_inferred_complexity(uuid),
        )
    for uuid, answer in profile.context_answers.items():
        if (
            uuid in items
            or uuid in profile.context_assessments
            or not answer
            or uuid not in content.conditioners
        ):
            continue
        items[uuid] = CalculationItem(
            type="conditioner",
            value=answer,
            complexity_uuid=content.conditioner_inferred_complexity(uuid),
        )
    return items


def context_comparison_rows(
    content: Content,
    source: dict[str, CalculationItem],
    profile: Profile,
    language: str,
) -> list[dict[str, Any]]:
    """Expose only target questions with a decided answer.

    Unresolved editorial records remain in the catalogue and generator
    checkpoints, but do not appear as public comparison rows.
    """
    target = profile_context_items(content, profile)
    assessments = profile.context_assessments
    rows = []
    for conditioner in context_conditioners(content):
        uuid = conditioner["uuid"]
        item = target.get(uuid)
        if not item:
            continue
        assessment = assessments.get(uuid)
        source_ids = (
            list(assessment.source_ids)
            if assessment and assessment.status == "answered"
            else ["legacy-fixture-context"]
        )
        target_answer = str(item.value)
        mine = source.get(uuid)
        my_answer = str(mine.value) if mine and mine.value is not None else None
        match = (
            my_answer.strip().lower() == target_answer.strip().lower()
            if my_answer is not None
            else None
        )
        justification = ""
        if assessment:
            justification = getattr(assessment, f"justification_{language}")
        rows.append(
            {
                "conditioner": serialize_conditioner(conditioner, language, content),
                "target_answer": target_answer,
                "target_status": assessment.status if assessment else "answered",
                "target_source_ids": [
                    source_id for source_id in source_ids if source_id not in INTERNAL_SOURCE_IDS
                ],
                "target_justification": justification,
                "my_answer": my_answer,
                "match": match,
                "affinity": 100.0 if match else 0.0 if match is False else None,
            }
        )
    return rows


def public_position(position) -> dict:
    """Position payload without internal method references."""
    payload = position.model_dump() if hasattr(position, "model_dump") else dict(position)
    payload["source_ids"] = [
        source_id
        for source_id in payload.get("source_ids", [])
        if source_id not in INTERNAL_SOURCE_IDS
    ]
    return payload


def level_axes(content: Content, level_uuid: str) -> set[str]:
    return {
        uuid
        for uuid, axis in content.axes.items()
        if axis.get("visible", True) and content.axis_definition_complexity(uuid)[1] == level_uuid
    }


def entity_view(entity: dict, language: str, profile: Profile | None = None) -> dict:
    media = profile.media.model_dump() if profile and profile.media else entity.get("media")
    if media and media.get("source_url", "").startswith("Connected/"):
        media = {**media, "source_url": media_url(media["source_url"])}
    published_pointers = entity.get("published_profile_uuids")
    return {
        **{
            key: value
            for key, value in entity.items()
            if key not in {"pk", "sk", "gsi1pk", "gsi1sk"}
        },
        "name": localized(entity, "name", language),
        "media": media,
        "description": localized(entity, "description", language),
        "image_url": media_url(media["path"]) if media else None,
        "image_alt": localized(media, "alt", language) if media else None,
        "published_profile_uuids": (
            list(published_pointers) if isinstance(published_pointers, list) else None
        ),
    }


def level_summaries(content: Content, source: dict[str, CalculationItem]) -> list[dict]:
    active = active_axes(content, source)
    levels = []
    for level in content.visible_complexities():
        axes = {
            uuid for uuid in active if content.axis_definition_complexity(uuid)[1] == level["uuid"]
        }
        answered = sum(is_numeric(source.get(uuid)) for uuid in axes)
        minimum = min(3, len(level_axes(content, level["uuid"])))
        levels.append(
            {
                **level,
                "active_axes": len(axes),
                "answered_axes": answered,
                "minimum_axes": minimum,
                "eligible": minimum > 0 and answered >= minimum,
            }
        )
    return levels


def is_numeric(answer: CalculationItem | None) -> bool:
    return bool(
        answer
        and not answer.is_indifferent
        and isinstance(answer.value, (int, float))
        and not isinstance(answer.value, bool)
    )


def localized_levels(levels: list[dict], language: str) -> list[dict]:
    fields = ("uuid", "complexity", "active_axes", "answered_axes", "minimum_axes", "eligible")
    return [
        {**{key: item[key] for key in fields}, "name": localized(item, "name", language)}
        for item in levels
    ]


def comparison_rows(
    content: Content,
    source: dict[str, CalculationItem],
    profile: Profile,
    level: dict,
    comparison: dict,
    language: str,
) -> list[dict]:
    """Display every public axis in order, independently of aggregate eligibility."""
    active = active_axes(content, source)
    positions = {position.axis_uuid: position for position in profile.positions}
    scores = {row["axis_uuid"]: row["affinity"] for row in comparison["axes"]}
    rows = []
    for section in content.sections_of(level["uuid"]):
        for axis in content.axes_of(section["uuid"]):
            uuid = axis["uuid"]
            position, mine = positions.get(uuid), source.get(uuid)
            if uuid not in active:
                reason = "inactive"
            elif profile.scope == "thematic" and uuid not in profile.scope_axis_uuids:
                reason = "outside_scope"
            elif mine and mine.is_indifferent:
                reason = "indifferent"
            elif not is_numeric(mine):
                reason = "unanswered"
            elif position is None:
                reason = "no_evidence"
            elif position.status != "numeric":
                reason = position.status
            else:
                reason = None
            rows.append(
                {
                    "axis_uuid": uuid,
                    "name": localized(axis, "name", language) or "",
                    "description": localized(axis, "description", language) or "",
                    "left_label": localized(axis, "left_label", language) or "",
                    "right_label": localized(axis, "right_label", language) or "",
                    "section_uuid": section["uuid"],
                    "section_name": localized(section, "name", language) or "",
                    "section_description": localized(section, "description", language) or "",
                    "complexity_uuid": level["uuid"],
                    "position": public_position(position) if position else None,
                    "justification": getattr(position, f"justification_{language}")
                    if position
                    else "",
                    "my_answer": {
                        "value": mine.value if is_numeric(mine) else None,
                        "margin_left": mine.margin_left,
                        "margin_right": mine.margin_right,
                        "is_indifferent": mine.is_indifferent,
                    }
                    if mine
                    else None,
                    "affinity": scores.get(uuid),
                    "reason": reason,
                }
            )
    return rows


def compare_profile(
    content: Content,
    source: dict[str, CalculationItem],
    profile: Profile,
    level: dict,
    language: str,
) -> dict:
    active = active_axes(content, source)
    in_level = {
        uuid for uuid in active if content.axis_definition_complexity(uuid)[1] == level["uuid"]
    }
    minimum = min(3, len(level_axes(content, level["uuid"])))
    if profile.scope == "thematic":
        in_level &= set(profile.scope_axis_uuids)
    user_axes = {uuid for uuid in in_level if is_numeric(source.get(uuid))}
    target_context = profile_context_items(content, profile)
    positions = {position.axis_uuid: position for position in profile.positions}
    compared, excluded = [], []
    for uuid in sorted(in_level):
        position = positions.get(uuid)
        reason = (
            "unanswered"
            if not is_numeric(source.get(uuid))
            else position.status
            if position and position.status != "numeric"
            else "no_evidence"
            if position is None
            else None
        )
        axis = content.axes[uuid]
        detail = {
            "axis_uuid": uuid,
            "name": localized(axis, "name", language),
            "left_label": localized(axis, "left_label", language),
            "right_label": localized(axis, "right_label", language),
        }
        if reason:
            excluded.append({**detail, "reason": reason})
            continue
        if position is None:
            raise RuntimeError("A comparable axis requires a profile position")
        mine = source[uuid]
        theirs = CalculationItem(
            type="axis",
            value=position.value,
            margin_left=position.margin_left,
            margin_right=position.margin_right,
        )
        score = AffinityCalculator({uuid: mine}, {uuid: theirs})._calculate_axis_score(uuid, True)
        if score is None:
            raise RuntimeError("A comparable axis requires a numeric affinity score")
        compared.append(
            {
                **detail,
                "affinity": round(score, 2),
                "my_answer": mine.model_dump(),
                "position": public_position(position),
                "justification": getattr(position, f"justification_{language}"),
            }
        )
    coverage = len(compared) / len(user_axes) if user_axes else 0
    eligible = minimum > 0 and len(compared) >= minimum and coverage >= 0.7
    unavailable_reason = (
        None
        if eligible
        else "insufficient_answers"
        if len(user_axes) < minimum
        else "insufficient_coverage"
    )
    base_score = sum(row["affinity"] for row in compared) / len(compared) if eligible else None
    context_modifier = (
        AffinityCalculator(source, target_context).conditioner_modifier(
            set(source) & set(target_context)
        )
        if base_score is not None
        else 0.0
    )
    score = (
        round(
            max(
                AffinityCalculator.MIN_AFFINITY,
                min(AffinityCalculator.MAX_AFFINITY, base_score + context_modifier),
            ),
            2,
        )
        if base_score is not None
        else None
    )
    entity = entity_view(content.entities[profile.entity_uuid], language, profile)
    return {
        "profile_uuid": profile.uuid,
        "entity": entity,
        "stage_label": getattr(profile, f"name_{language}"),
        "period_start": profile.period_start,
        "period_end": profile.period_end,
        "editorial_version": profile.editorial_version,
        "scope": profile.scope,
        "scope_label": getattr(profile, f"scope_label_{language}"),
        "affinity": score,
        "context_modifier": round(context_modifier, 2),
        "coverage": round(coverage, 4),
        "comparable_axes": len(compared),
        "user_axes": len(user_axes),
        "minimum_axes": minimum,
        "eligible": eligible,
        "reason": unavailable_reason,
        "axes": sorted(compared, key=lambda row: -row["affinity"]),
        "exclusions": excluded,
    }


def discover(
    content: Content,
    source: dict[str, CalculationItem],
    language: str,
    complexity_uuid: str | None = None,
) -> dict[str, Any]:
    levels = level_summaries(content, source)
    level = next((item for item in levels if item["uuid"] == complexity_uuid), None)
    if complexity_uuid and level is None:
        raise NotFoundError("Public level not found")
    if not complexity_uuid:
        level = next((item for item in reversed(levels) if item["eligible"]), None)
    categories: dict[str, list] = {category: [] for category in CATEGORIES}
    thematic: dict[str, list] = {category: [] for category in CATEGORIES}
    errors: dict[str, str] = {}
    published_counts = dict.fromkeys(CATEGORIES, 0)
    thematic_counts = dict.fromkeys(CATEGORIES, 0)
    for data in ensure_profiles(content).values():
        entity = content.entities.get(data.get("entity_uuid", ""))
        if data.get("status") != "published" or not entity or entity.get("status") != "published":
            continue
        category = entity["entity_type"]
        if category not in categories:
            continue
        if data.get("scope", "general") == "general":
            published_counts[category] += 1
        else:
            thematic_counts[category] += 1
        if not level:
            continue
        try:
            profile = Profile.model_validate(data)
            result = compare_profile(content, source, profile, level, language)
            if result["eligible"]:
                result.pop("axes")
                result.pop("exclusions")
                (thematic if profile.scope == "thematic" else categories)[category].append(result)
        except (ValueError, KeyError, TypeError):
            errors[data["uuid"]] = "invalid_profile"
    for group in (categories, thematic):
        for items in group.values():
            items.sort(
                key=lambda item: (-item["affinity"], item["entity"]["name"], item["profile_uuid"])
            )
            for item in items:
                # Only identical thematic scopes form a ranking. A high score on voting
                # rights must not outrank a profile about an unrelated environmental scope.
                peers = items
                if group is thematic:
                    scope = set(content.profiles[item["profile_uuid"]]["scope_axis_uuids"])
                    peers = [
                        other
                        for other in items
                        if set(content.profiles[other["profile_uuid"]]["scope_axis_uuids"]) == scope
                    ]
                item["rank"] = next(
                    i + 1 for i, other in enumerate(peers) if other["affinity"] == item["affinity"]
                )
                item["tied"] = sum(other["affinity"] == item["affinity"] for other in peers) > 1
    states = {
        category: "available"
        if categories[category]
        else "no_published_profiles"
        if not published_counts[category]
        else "insufficient_answers"
        if not level or not level["eligible"]
        else "insufficient_coverage"
        for category in CATEGORIES
    }
    local_levels = localized_levels(levels, language)
    selected = next(
        (item for item in local_levels if level and item["uuid"] == level["uuid"]), None
    )
    return {
        "version": content.version,
        "complexity": selected,
        "levels": local_levels,
        "categories": categories,
        "thematic": thematic,
        "category_states": states,
        "category_availability": {
            category: {
                "published_general_profiles": published_counts[category],
                "eligible_general_profiles": len(categories[category]),
                "eligible_general_entities": len(
                    {row["entity"]["uuid"] for row in categories[category]}
                ),
                "published_thematic_profiles": thematic_counts[category],
                "eligible_thematic_profiles": len(thematic[category]),
            }
            for category in CATEGORIES
        },
        "errors": errors,
    }
