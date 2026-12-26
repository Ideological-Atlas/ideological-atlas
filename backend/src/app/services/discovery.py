from typing import Any

from app.core.errors import NotFoundError
from app.schemas.connected import Profile
from app.services.affinity import ROUNDED_AFFINITIES, AffinityCalculator
from app.services.applicability import active_axes
from app.services.calculation import CalculationItem
from app.services.catalogue import LANGUAGES, entity_card, entity_slugs
from app.services.content_cache import Content, localized
from app.services.media import media_url
from app.services.profile_index import (
    IndexedProfile,
    context_answers,
    profile_index,
    takes_sides,
)
from app.services.serializers import serialize_conditioner, serialize_midpoints

# "opinion" is for people known for giving opinions, not for holding office. They are ranked apart
# from "figura" so that a columnist never competes with a politician.
CATEGORIES = ("pensamiento", "movimiento", "organizacion", "figura", "opinion", "regimen")
CONTEXT_COMPARISON_COMPLEXITY = 4
MINIMUM_COVERAGE = 0.7
# The last level asks about hundreds of concrete matters and nobody has a known stance on most of
# them. Asking for 70 % there only rewarded profiles filled in with guesses.
DETAILED_LEVEL_COMPLEXITY = 4
DETAILED_LEVEL_COVERAGE = 0.3
# Opinion makers are only credited with what they have said in public, never with the programme of
# a party, so they answer fewer of those matters. Their ranking is apart: nobody else is affected.
OPINION_DETAILED_LEVEL_COVERAGE = 0.2

# Internal method references are documented in the repository, but they are not
# documentary sources and never reach the public interface.
INTERNAL_SOURCE_IDS = {
    "legacy-fixture-positions",
    "legacy-fixture-context",
    "editorial-blend-positions",
}


def minimum_coverage(level: dict[str, Any], category: str) -> float:
    """Share of the visitor's answers that a profile must also answer to get an affinity."""
    if level.get("complexity") != DETAILED_LEVEL_COMPLEXITY:
        return MINIMUM_COVERAGE
    return OPINION_DETAILED_LEVEL_COVERAGE if category == "opinion" else DETAILED_LEVEL_COVERAGE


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
    return {
        uuid: CalculationItem(
            type="conditioner",
            value=content.canonical_answer(uuid, answer),
            complexity_uuid=content.conditioner_inferred_complexity(uuid),
        )
        for uuid, answer in context_answers(profile).items()
        if uuid in content.conditioners or uuid in profile.context_assessments
    }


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
    written = context_answers(profile)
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
        target_answer = content.canonical_answer(uuid, item.value)
        mine = source.get(uuid)
        my_answer = (
            content.canonical_answer(uuid, mine.value) if mine and mine.value is not None else None
        )
        agreement = (
            None
            if my_answer is None
            else AffinityCalculator.answer_agreement(my_answer, target_answer)
        )
        if not agreement and mine and mine.is_indifferent:
            agreement = None
        justification = ""
        if assessment:
            justification = getattr(assessment, f"justification_{language}")
        rows.append(
            {
                "conditioner": serialize_conditioner(conditioner, language, content),
                "target_answer": str(content.answer_in(uuid, written[uuid], language)),
                "target_status": assessment.status if assessment else "answered",
                "target_source_ids": [
                    source_id for source_id in source_ids if source_id not in INTERNAL_SOURCE_IDS
                ],
                "target_justification": justification,
                "my_answer": (
                    None if my_answer is None else str(content.answer_in(uuid, my_answer, language))
                ),
                "match": None if agreement is None else agreement > 0,
                "affinity": None if agreement is None else round(agreement * 100, 2),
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


def entity_view(
    entity: dict,
    language: str,
    profile: Profile | None = None,
    content: Content | None = None,
) -> dict:
    """Whole entity, for its own page. Lists use the much lighter `entity_card`."""
    media = profile.media.model_dump() if profile and profile.media else entity.get("media")
    if media and media.get("source_url", "").startswith("Connected/"):
        media = {**media, "source_url": media_url(media["source_url"])}
    slugs = entity_slugs(content).get(entity["uuid"]) if content else None
    slugs = slugs or dict.fromkeys(LANGUAGES, entity["uuid"])
    published_pointers = entity.get("published_profile_uuids")
    return {
        **{
            key: value
            for key, value in entity.items()
            if key not in {"pk", "sk", "gsi1pk", "gsi1sk"}
        },
        "slug": slugs[language],
        "slugs": slugs,
        "name": localized(entity, "name", language),
        "media": media,
        "description": localized(entity, "description", language),
        "image_url": media_url(media["path"]) if media else None,
        "image_alt": localized(media, "alt", language) if media else None,
        "published_profile_uuids": (
            list(published_pointers) if isinstance(published_pointers, list) else None
        ),
    }


def level_summaries(
    content: Content, source: dict[str, CalculationItem], active: set[str] | None = None
) -> list[dict]:
    active = active_axes(content, source) if active is None else active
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
    active: set[str] | None = None,
) -> list[dict]:
    """Display every public axis in order, independently of aggregate eligibility."""
    active = active_axes(content, source) if active is None else active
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
                    "midpoints": serialize_midpoints(axis, language),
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
    active: set[str] | None = None,
) -> dict:
    active = active_axes(content, source) if active is None else active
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
    defined = takes_sides(
        position.value
        for position in profile.positions
        if position.status == "numeric" and position.value is not None
    )
    category = content.entities[profile.entity_uuid]["entity_type"]
    eligible = (
        defined
        and minimum > 0
        and len(compared) >= minimum
        and coverage >= minimum_coverage(level, category)
    )
    unavailable_reason = (
        None
        if eligible
        else "insufficient_answers"
        if len(user_axes) < minimum
        else "undefined_profile"
        if not defined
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
    media = profile.media.model_dump() if profile.media else None
    entity = entity_card(content, content.entities[profile.entity_uuid], language, media)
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


class LevelRanking:
    """Scores indexed profiles of one level against one set of answers.

    Everything that depends only on the answers is worked out once: the active
    questions and the answered ones.
    """

    def __init__(
        self,
        content: Content,
        source: dict[str, CalculationItem],
        level: dict,
        active: set[str],
        language: str,
    ) -> None:
        self.content = content
        self.language = language
        self.minimum = level["minimum_axes"]
        self.minimum_coverage = {
            category: minimum_coverage(level, category) for category in CATEGORIES
        }
        self.answers: list[tuple[str, int, int, int]] = []
        for uuid in sorted(active):
            mine = source.get(uuid)
            if (
                mine
                and is_numeric(mine)
                and content.axis_definition_complexity(uuid)[1] == level["uuid"]
            ):
                self.answers.append((uuid, mine.value, mine.margin_left, mine.margin_right))
        self.context = {
            uuid: (content.canonical_answer(uuid, item.value), item.is_indifferent)
            for uuid, item in source.items()
            if item.type == "conditioner"
        }

    def score(self, profile: IndexedProfile, entity: dict) -> dict[str, Any] | None:
        """Row of a profile with enough evidence, or None."""
        if not profile.comparable:
            return None
        data = profile.data
        scope = frozenset(data["scope_axis_uuids"] if profile.is_thematic else ())
        answers = [row for row in self.answers if row[0] in scope] if scope else self.answers
        if self.minimum < 1 or len(answers) < self.minimum:
            return None

        positions = profile.positions
        scores: list[float] = []
        # Same result as `AffinityCalculator.numeric_affinity`, for some 200,000 pairs per request.
        for uuid, value, left, right in answers:
            theirs = positions.get(uuid)
            if theirs is None:
                continue
            target, target_left, target_right = theirs
            if value < target:
                distance = target - value
                tolerance = right + target_left
            else:
                distance = value - target
                tolerance = target_right + left
            accepted = tolerance if tolerance < distance else distance
            scores.append(ROUNDED_AFFINITIES[2 * distance - accepted])
        coverage = len(scores) / len(answers)
        required = self.minimum_coverage[entity["entity_type"]]
        if len(scores) < self.minimum or coverage < required:
            return None

        modifier = AffinityCalculator.context_modifier(
            (answer, self.content.canonical_answer(uuid, other), is_indifferent)
            for uuid, (answer, is_indifferent) in self.context.items()
            if (other := profile.context.get(uuid))
        )
        total = sum(scores) / len(scores) + modifier
        return {
            "profile_uuid": profile.uuid,
            "entity": entity_card(self.content, entity, self.language, data.get("media")),
            "stage_label": data[f"name_{self.language}"],
            "period_start": data["period_start"],
            "period_end": data["period_end"],
            "editorial_version": data["editorial_version"],
            "scope": data["scope"],
            "scope_label": data[f"scope_label_{self.language}"],
            "affinity": round(
                max(
                    AffinityCalculator.MIN_AFFINITY,
                    min(AffinityCalculator.MAX_AFFINITY, total),
                ),
                2,
            ),
            "context_modifier": round(modifier, 2),
            "coverage": round(coverage, 4),
            "comparable_axes": len(scores),
            "user_axes": len(answers),
            "minimum_axes": self.minimum,
            "eligible": True,
            "reason": None,
            "scope_axes": scope,
        }


def discover(
    content: Content,
    source: dict[str, CalculationItem],
    language: str,
    complexity_uuid: str | None = None,
) -> dict[str, Any]:
    active = active_axes(content, source)
    levels = level_summaries(content, source, active)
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
    ranking = LevelRanking(content, source, level, active, language) if level else None
    for profile in profile_index(content).values():
        entity = content.entities.get(profile.entity_uuid)
        if not entity or entity.get("status") != "published":
            continue
        category = entity["entity_type"]
        if category not in categories:
            continue
        if profile.is_thematic:
            thematic_counts[category] += 1
        else:
            published_counts[category] += 1
        if not ranking:
            continue
        if not profile.valid:
            errors[profile.uuid] = "invalid_profile"
            continue
        result = ranking.score(profile, entity)
        if result:
            (thematic if profile.is_thematic else categories)[category].append(result)
    for group in (categories, thematic):
        for items in group.values():
            items.sort(
                key=lambda item: (-item["affinity"], item["entity"]["name"], item["profile_uuid"])
            )
            # Only identical thematic scopes form a ranking. A high score on voting
            # rights must not outrank a profile about an unrelated environmental scope.
            peers: dict[frozenset[str], list[float]] = {}
            for item in items:
                peers.setdefault(item["scope_axes"], []).append(item["affinity"])
            for item in items:
                scores = peers[item.pop("scope_axes")]
                item["rank"] = scores.index(item["affinity"]) + 1
                item["tied"] = scores.count(item["affinity"]) > 1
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
