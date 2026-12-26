"""Conservative coverage gate, independent of user answers and ranking scores."""

from app.services.content_cache import Content, localized
from app.services.discovery import CATEGORIES, level_axes, minimum_coverage
from app.services.profile_index import profile_index

# Levels of the questionnaire that must be on show for the gate to pass.
LEVELS = 4


def coverage_matrix(content: Content, language: str = "es") -> dict:
    """Require two distinct entities per cell, against every public question.

    This deliberately uses the full public level as a conservative denominator:
    it cannot pass by selecting a favourable user or hiding conditional questions.
    Actual discovery still uses active answers and the unchanged affinity formula.
    Passing this gate is necessary, not a claim of universal context coverage.
    """
    profiles = []
    errors = {}
    for profile in profile_index(content).values():
        if content.entities.get(profile.entity_uuid, {}).get("status") != "published":
            continue
        if not profile.valid:
            errors[profile.uuid] = "invalid_profile"
        elif not profile.is_thematic:
            profiles.append(profile)
    cells = []
    for level in content.visible_complexities():
        axes = level_axes(content, level["uuid"])
        minimum = min(3, len(axes))
        for category in CATEGORIES:
            candidates = []
            for profile in profiles:
                entity = content.entities[profile.entity_uuid]
                if entity["entity_type"] != category:
                    continue
                covered = axes & profile.positions.keys()
                coverage = len(covered) / len(axes) if axes else 0
                candidates.append(
                    {
                        "profile_uuid": profile.uuid,
                        "entity_uuid": profile.entity_uuid,
                        "name": localized(entity, "name", language),
                        "stage": profile.data[f"name_{language}"],
                        "numeric_axes": len(covered),
                        "coverage": round(coverage, 4),
                        "eligible": minimum > 0
                        and len(covered) >= minimum
                        and coverage >= minimum_coverage(level, category),
                    }
                )
            eligible_entities = {p["entity_uuid"] for p in candidates if p["eligible"]}
            cells.append(
                {
                    "level_uuid": level["uuid"],
                    "level": localized(level, "name", language),
                    "category": category,
                    "public_axes": len(axes),
                    "minimum_axes": minimum,
                    "eligible_entities": len(eligible_entities),
                    "required_entities": 2,
                    "passed": len(eligible_entities) >= 2,
                    "profiles": candidates,
                }
            )
    return {
        "denominator": "all_public_level_axes_including_conditional",
        "cells": cells,
        "passed_cells": sum(cell["passed"] for cell in cells),
        "total_cells": len(cells),
        "passed": len(cells) == LEVELS * len(CATEGORIES)
        and all(cell["passed"] for cell in cells)
        and not errors,
        "errors": errors,
    }
