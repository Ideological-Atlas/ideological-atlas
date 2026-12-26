"""Public faces of the connected catalogue: slugs, cards, facets, comparisons and quick test."""

import re
import statistics
from collections.abc import Callable
from typing import Any

from app.services.affinity import AffinityCalculator
from app.services.content_cache import Content, localized
from app.services.facet_names import folded, place_label, place_value, topic_key, topic_label
from app.services.idea_affinity import (
    context_adjustment,
    idea_affinity,
    idea_score,
    idea_weight,
)
from app.services.media import media_url
from app.services.profile_index import IndexedProfile, ProfileIndex, profile_index
from app.services.serializers import serialize_midpoints

LANGUAGES = ("es", "en")
CARD_FIELDS = ("uuid", "entity_type", "color", "period_start", "period_end")
CARD_MEDIA_FIELDS = ("role", "style", "fit", "framing")
CARD_DESCRIPTION_LENGTH = 260
FACET_FIELDS = ("traditions", "topics", "places")

COMPARISON_ROWS = 8
AGREEMENT_AFFINITY = 75.0
DIFFERENCE_DISTANCE = 40

QUICK_TEST_AXES = 13
QUICK_TEST_MINIMUM = 12
QUICK_TEST_COVERAGE = 0.7
REDUNDANT_CORRELATION = 0.85


def is_published(entity: dict[str, Any] | None) -> bool:
    return bool(entity) and (entity or {}).get("status") == "published"


def published_entities(content: Content) -> list[dict[str, Any]]:
    entities: list[dict[str, Any]] = content.remember(
        "published", lambda: [item for item in content.entities.values() if is_published(item)]
    )
    return entities


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", folded(text)).strip("-")


def entity_slugs(content: Content) -> dict[str, dict[str, str]]:
    """Slug of every published entity per language.

    Both languages share one namespace, so a slug always leads to one entity. On
    a clash the later identifier takes its type, and then a piece of its uuid.
    """

    def build() -> dict[str, dict[str, str]]:
        owners: dict[str, str] = {}
        slugs: dict[str, dict[str, str]] = {}
        for entity in sorted(published_entities(content), key=lambda item: item["uuid"]):
            uuid = entity["uuid"]
            slugs[uuid] = {}
            for language in LANGUAGES:
                base = slugify(localized(entity, "name", language) or "") or uuid
                options = (base, f"{base}-{entity['entity_type']}", f"{base}-{uuid[:8]}")
                slug = next(option for option in options if owners.get(option, uuid) == uuid)
                owners[slug] = uuid
                slugs[uuid][language] = slug
        return slugs

    result: dict[str, dict[str, str]] = content.remember("slugs", build)
    return result


def entity_uuid_from_slug(content: Content, slug: str) -> str | None:
    def build() -> dict[str, str]:
        found = {
            former: entity["uuid"]
            for entity in published_entities(content)
            for former in entity.get("former_slugs") or []
        }
        for uuid, slugs in entity_slugs(content).items():
            found.update(dict.fromkeys(slugs.values(), uuid))
        return found

    uuids: dict[str, str] = content.remember("slug_owners", build)
    return uuids.get(slug.strip().lower())


def shorten(text: str, length: int = CARD_DESCRIPTION_LENGTH) -> str:
    if len(text) <= length:
        return text
    return text[:length].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def entity_card(
    content: Content, entity: dict[str, Any], language: str, media: dict[str, Any] | None = None
) -> dict[str, Any]:
    """What a card shows. A stage of the entity may bring its own image."""

    def build() -> dict[str, Any]:
        shown = media or entity.get("media")
        pointers = entity.get("published_profile_uuids")
        slugs = entity_slugs(content).get(entity["uuid"], {})
        return {
            **{field: entity.get(field) for field in CARD_FIELDS},
            "slug": slugs.get(language) or entity["uuid"],
            "name": localized(entity, "name", language) or "",
            "description": shorten(localized(entity, "description", language) or ""),
            "image_url": media_url(shown["path"]) if shown else None,
            "image_alt": localized(shown, "alt", language) if shown else None,
            "media": {field: shown.get(field) for field in CARD_MEDIA_FIELDS} if shown else None,
            "published_profile_uuids": pointers if isinstance(pointers, list) else None,
        }

    if media:
        return build()
    card: dict[str, Any] = content.remember(("card", entity["uuid"], language), build)
    return card


def facet_values(entity: dict[str, Any], field: str) -> set[str]:
    """Filter keys of an entity: the same for every way of writing a value."""
    values = entity.get(field) or []
    if field == "places":
        return {folded(place_value(value)) for value in values}
    if field == "topics":
        return {topic_key(value) for value in values}
    return {folded(value) for value in values}


def facet_key(field: str, value: str) -> str:
    return next(iter(facet_values({field: [value]}, field)))


def facets(content: Content) -> dict[str, list[str]]:
    names: dict[str, Callable[[str], str]] = {
        "traditions": str,
        "topics": lambda value: topic_label(value, "es"),
        "places": place_value,
    }

    def build() -> dict[str, list[str]]:
        result = {}
        for field in FACET_FIELDS:
            found = {
                facet_key(field, value): names[field](value)
                for entity in published_entities(content)
                for value in entity.get(field) or []
            }
            result[field] = sorted(found.values(), key=folded)
        return result

    values: dict[str, list[str]] = content.remember("facets", build)
    return values


def facet_labels(content: Content, language: str) -> dict[str, str]:
    """Label of every facet value, plus the entity names that filters may refer to."""

    def build() -> dict[str, str]:
        labels = {
            alias: localized(entity, "name", language) or alias
            for entity in published_entities(content)
            for alias in [entity["name_es"], entity["name_en"], *(entity.get("aliases") or [])]
        }
        known = facets(content)
        labels = {value: labels.get(value, value) for value in known["traditions"]}
        labels.update({value: topic_label(value, language) for value in known["topics"]})
        for entity in published_entities(content):
            for writing in entity.get("places") or []:
                labels[writing] = labels[place_value(writing)] = place_label(writing, language)
        return labels

    result: dict[str, str] = content.remember(("facet_labels", language), build)
    return result


def main_profile(content: Content, entity: dict[str, Any]) -> IndexedProfile | None:
    """General published stage with the most evidence."""
    index = profile_index(content)
    pointers = entity.get("published_profile_uuids")
    candidates = (
        [index[uuid] for uuid in pointers if uuid in index]
        if isinstance(pointers, list)
        else [item for item in index.values() if item.entity_uuid == entity["uuid"]]
    )
    general = [item for item in candidates if item.valid and not item.is_thematic]
    return max(general, key=lambda item: (len(item.positions), item.uuid), default=None)


def compare_entities(
    content: Content, first: dict[str, Any], second: dict[str, Any], language: str
) -> dict[str, Any]:
    """Affinity between two entities, over the deepest level documented for both.

    It is symmetric: swapping the entities gives the same score and the same rows.
    """
    result: dict[str, Any] = {
        "a": entity_card(content, first, language),
        "b": entity_card(content, second, language),
        "affinity": None,
        "agreements": [],
        "differences": [],
    }
    one, two = main_profile(content, first), main_profile(content, second)
    if one is None or two is None or not (one.comparable and two.comparable):
        return result

    levels: dict[str, dict[str, float]] = {}
    for uuid in sorted(one.positions.keys() & two.positions.keys()):
        axis = content.axes.get(uuid)
        level = content.axis_definition_complexity(uuid)[1]
        if axis and level and axis.get("visible", True):
            levels.setdefault(level, {})[uuid] = round(
                AffinityCalculator.numeric_affinity(one.positions[uuid], two.positions[uuid]), 2
            )
    scores = next(
        (
            levels[level["uuid"]]
            for level in reversed(content.visible_complexities())
            if len(levels.get(level["uuid"], ())) >= 3
        ),
        None,
    )
    if not scores:
        return result

    modifier = context_adjustment(
        (content.canonical_answer(uuid, answer), content.canonical_answer(uuid, other), False)
        for uuid, answer in one.context.items()
        if (other := two.context.get(uuid))
    )
    result["affinity"] = idea_affinity(
        (
            (
                idea_score(one.positions[uuid], two.positions[uuid]),
                (idea_weight(one.positions[uuid][0]) + idea_weight(two.positions[uuid][0])) / 2,
            )
            for uuid in scores
        ),
        modifier,
    )

    def value(profile: IndexedProfile, uuid: str) -> int:
        return profile.positions[uuid][0]

    def row(uuid: str) -> dict[str, Any]:
        axis = content.axes[uuid]
        return {
            "axis": {
                "uuid": uuid,
                **{
                    field: localized(axis, field, language) or ""
                    for field in ("name", "left_label", "right_label")
                },
            },
            "value_a": value(one, uuid),
            "value_b": value(two, uuid),
        }

    def strength(uuid: str) -> int:
        # Agreeing on a firm position says more than agreeing on an ambiguous one.
        return min(abs(value(one, uuid)), abs(value(two, uuid)))

    def distance(uuid: str) -> int:
        return abs(value(one, uuid) - value(two, uuid))

    agreements = [uuid for uuid, score in scores.items() if score >= AGREEMENT_AFFINITY]
    differences = [
        uuid
        for uuid, score in scores.items()
        if score < AGREEMENT_AFFINITY and distance(uuid) >= DIFFERENCE_DISTANCE
    ]
    agreements.sort(key=lambda uuid: (-strength(uuid), distance(uuid), uuid))
    differences.sort(key=lambda uuid: (-distance(uuid), uuid))
    result["agreements"] = [row(uuid) for uuid in agreements[:COMPARISON_ROWS]]
    result["differences"] = [row(uuid) for uuid in differences[:COMPARISON_ROWS]]
    return result


def quick_test(content: Content, language: str) -> dict[str, Any]:
    """Short questionnaire that separates the catalogue best.

    The axes come from the shallowest level with enough unconditional questions,
    so that the ranking works on them alone.
    """
    index = profile_index(content)

    def build() -> tuple[str | None, list[str]]:
        for level in content.visible_complexities():
            chosen = _discriminating_axes(content, index, level["uuid"])
            if len(chosen) >= QUICK_TEST_MINIMUM:
                return level["uuid"], chosen
        return None, []

    level_uuid, axes = content.remember("quick_test", build)
    return {
        "complexity_uuid": level_uuid,
        "axes": [
            {
                "uuid": uuid,
                "section_uuid": content.axes[uuid]["section_uuid"],
                **{
                    field: localized(content.axes[uuid], field, language) or ""
                    for field in ("name", "description", "left_label", "right_label")
                },
                "midpoints": serialize_midpoints(content.axes[uuid], language),
            }
            for uuid in axes
        ],
    }


def _discriminating_axes(content: Content, index: ProfileIndex, level_uuid: str) -> list[str]:
    """Pick axes by turns across sections: spread out, documented and not redundant."""
    profiles = [
        item
        for item in index.values()
        if item.valid
        and not item.is_thematic
        and is_published(content.entities.get(item.entity_uuid))
    ]
    if not profiles:
        return []

    values: dict[str, dict[int, int]] = {}
    spread: dict[str, float] = {}
    pending: dict[str, list[str]] = {}
    for section in content.sections_of(level_uuid):
        if content.section_rules.get(section["uuid"]):
            continue
        for axis in content.axes_of(section["uuid"]):
            uuid = axis["uuid"]
            known = {
                number: item.positions[uuid][0]
                for number, item in enumerate(profiles)
                if uuid in item.positions
            }
            if content.axis_rules.get(uuid) or len(known) < QUICK_TEST_COVERAGE * len(profiles):
                continue
            values[uuid] = known
            spread[uuid] = statistics.pstdev(known.values())
            pending.setdefault(section["uuid"], []).append(uuid)

    def correlation(uuid: str, other: str) -> float:
        shared = values[uuid].keys() & values[other].keys()
        left = [values[uuid][number] for number in shared]
        right = [values[other][number] for number in shared]
        if len(shared) < 3 or len(set(left)) == 1 or len(set(right)) == 1:
            return 0.0
        return abs(statistics.correlation(left, right))

    chosen: list[str] = []
    overlap = dict.fromkeys(values, 0.0)
    while pending and len(chosen) < QUICK_TEST_AXES:
        for section_uuid in list(pending):
            options = [
                uuid for uuid in pending[section_uuid] if overlap[uuid] < REDUNDANT_CORRELATION
            ]
            if not options or len(chosen) == QUICK_TEST_AXES:
                del pending[section_uuid]
                continue
            best = max(options, key=lambda uuid: (spread[uuid] * (1 - overlap[uuid]), uuid))
            chosen.append(best)
            options.remove(best)
            pending[section_uuid] = options
            for rows in pending.values():
                for uuid in rows:
                    overlap[uuid] = max(overlap[uuid], correlation(uuid, best))

    order = {
        axis["uuid"]: (number, position)
        for number, section in enumerate(content.sections_of(level_uuid))
        for position, axis in enumerate(content.axes_of(section["uuid"]))
    }
    return sorted(chosen, key=lambda uuid: order[uuid])
