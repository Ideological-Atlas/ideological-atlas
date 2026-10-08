"""Conservative coverage gate, independent of user answers and ranking scores."""

from app.schemas.connected import Profile
from app.services.content_cache import Content, ensure_profiles, localized
from app.services.discovery import CATEGORIES, level_axes


def coverage_matrix(content: Content, language: str = "es") -> dict:
    """Require two distinct entities per cell, against every public question.

    This deliberately uses the full public level as a conservative denominator:
    it cannot pass by selecting a favourable user or hiding conditional questions.
    Actual discovery still uses active answers and the unchanged affinity formula.
    Passing this gate is necessary, not a claim of universal context coverage.
    """
    profiles = []
    errors = {}
    for data in ensure_profiles(content).values():
        entity = content.entities.get(data.get("entity_uuid", ""), {})
        if data.get("status") != "published" or entity.get("status") != "published":
            continue
        try:
            profile = Profile.model_validate(data)
        except ValueError:
            errors[data["uuid"]] = "invalid_profile"
            continue
        if profile.scope == "general":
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
                covered = {
                    p.axis_uuid
                    for p in profile.positions
                    if p.status == "numeric" and p.axis_uuid in axes
                }
                coverage = len(covered) / len(axes) if axes else 0
                candidates.append(
                    {
                        "profile_uuid": profile.uuid,
                        "entity_uuid": profile.entity_uuid,
                        "name": localized(entity, "name", language),
                        "stage": getattr(profile, f"name_{language}"),
                        "numeric_axes": len(covered),
                        "coverage": round(coverage, 4),
                        "eligible": minimum > 0 and len(covered) >= minimum and coverage >= 0.7,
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
        "passed": len(cells) == 20 and all(cell["passed"] for cell in cells) and not errors,
        "errors": errors,
    }
