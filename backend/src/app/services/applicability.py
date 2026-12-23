"""Visibility rules shared by discovery and profile comparisons."""

from app.services.calculation import ANSWER_SEPARATOR, CalculationItem
from app.services.content_cache import Content

AXIS_START = -100


def active_axes(content: Content, answers: dict[str, CalculationItem]) -> set[str]:
    context = {
        key: content.canonical_answer(key, item.value)
        for key, item in answers.items()
        if item.type == "conditioner"
    }
    for uuid, conditioner in content.conditioners.items():
        if conditioner.get("type") != "axis_range":
            continue
        answer = answers.get(conditioner.get("source_axis_uuid", ""))
        minimum = conditioner.get("axis_min_value")
        maximum = conditioner.get("axis_max_value")
        enabled = bool(
            answer
            and answer.value is not None
            and not answer.is_indifferent
            # A range that starts at the end of the axis includes that end.
            and (minimum is None or minimum <= AXIS_START or answer.value > minimum)
            and (maximum is None or answer.value <= maximum)
        )
        context[uuid] = str(enabled).lower()

    def matches(rules: list[dict], seen: frozenset[str] = frozenset()) -> bool:
        for rule in rules:
            uuid = rule["conditioner_uuid"]
            if uuid in seen:
                return False
            if not matches(content.conditioner_target_rules.get(uuid, []), seen | {uuid}):
                return False
            conditioner = content.conditioners.get(uuid, {})
            if conditioner.get("type") == "axis_range":
                source_uuid = conditioner.get("source_axis_uuid", "")
                source_axis = content.axes.get(source_uuid, {})
                if not source_axis.get("visible", True):
                    return False
                if not matches(content.axis_rules.get(source_uuid, []), seen | {uuid}):
                    return False
                if not matches(
                    content.section_rules.get(source_axis.get("section_uuid", ""), []),
                    seen | {uuid},
                ):
                    return False
            values = {
                option
                for field in ("condition_values", "condition_values_es", "condition_values_en")
                for value in (rule.get(field) or [])
                for option in content.canonical_answer(uuid, str(value)).split(ANSWER_SEPARATOR)
            }
            if not values and content.conditioners.get(uuid, {}).get("type") == "axis_range":
                values = {"true"}
            if values.isdisjoint((context.get(uuid) or "").split(ANSWER_SEPARATOR)):
                return False
        return True

    visible_levels = {level["uuid"] for level in content.visible_complexities()}
    visible_sections = {
        uuid
        for uuid, section in content.sections.items()
        if section.get("complexity_uuid") in visible_levels
        and matches(content.section_rules.get(uuid, []))
    }
    return {
        uuid
        for uuid, axis in content.axes.items()
        if axis.get("section_uuid") in visible_sections
        and axis.get("visible", True)
        and matches(content.axis_rules.get(uuid, []))
    }
