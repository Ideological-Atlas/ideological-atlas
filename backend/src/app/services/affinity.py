import math
from collections.abc import Iterable
from typing import Any

from app.services.calculation import ANSWER_SEPARATOR, CalculationItem


class AffinityCalculator:
    MAX_AFFINITY = 100.0
    MIN_AFFINITY = 0.0
    PARTIAL_INDIFFERENCE_SCORE = 51.0
    MAX_DISTANCE = 200.0
    # Distance that the margins of either side accept counts this much of the rest.
    ACCEPTED_DISTANCE_WEIGHT = 0.5
    DISTANCE_EXPONENT = 2.5

    COND_MATCH_BONUS = 5.0
    COND_INDIFFERENT_BONUS = 2.5
    COND_MISMATCH_PENALTY = 2.5

    MAX_COND_POSITIVE_CAP = 15.0
    MAX_COND_NEGATIVE_CAP = 20.0

    def __init__(
        self,
        data_a: dict[str, CalculationItem],
        data_b: dict[str, CalculationItem],
    ) -> None:
        self.data_a = data_a
        self.data_b = data_b

    def calculate_detailed(
        self, *, include_axes: bool = True, strict_comparison: bool = False
    ) -> dict[str, Any]:
        all_keys = set(self.data_a.keys()) | set(self.data_b.keys())

        hierarchy: dict[str, dict[str, Any]] = {}

        for key in all_keys:
            item = self.data_a.get(key) or self.data_b.get(key)
            if not item:
                continue

            complexity_uuid = item.complexity_uuid
            if not complexity_uuid:
                continue

            if complexity_uuid not in hierarchy:
                hierarchy[complexity_uuid] = {
                    "axes": [],
                    "conditioners": [],
                    "sections": {},
                }

            if item.type == "conditioner":
                hierarchy[complexity_uuid]["conditioners"].append(key)
            else:
                hierarchy[complexity_uuid]["axes"].append(key)
                section_uuid = item.section_uuid
                if section_uuid:
                    hierarchy[complexity_uuid]["sections"].setdefault(section_uuid, [])
                    hierarchy[complexity_uuid]["sections"][section_uuid].append(key)

        final_level_scores: list[float] = []
        formatted_complexities: list[dict[str, Any]] = []

        for complexity_uuid, data in hierarchy.items():
            section_results: list[dict[str, Any]] = []
            complexity_axis_sum = 0.0
            complexity_axis_count = 0

            for section_uuid, axis_keys in data["sections"].items():
                sec_sum = 0.0
                sec_count = 0
                formatted_axes: list[dict[str, Any]] = []

                for axis_key in axis_keys:
                    score = self._calculate_axis_score(axis_key, strict_comparison)
                    if score is not None:
                        sec_sum += score
                        sec_count += 1
                        complexity_axis_sum += score
                        complexity_axis_count += 1

                    user_a_dump = self.data_a.get(axis_key)
                    user_b_dump = self.data_b.get(axis_key)

                    if include_axes:
                        formatted_axes.append(
                            {
                                "axis_uuid": axis_key,
                                "affinity": round(score, 2) if score is not None else None,
                                "user_a": user_a_dump.model_dump() if user_a_dump else None,
                                "user_b": user_b_dump.model_dump() if user_b_dump else None,
                            }
                        )

                sec_avg = (sec_sum / sec_count) if sec_count > 0 else None
                section_results.append(
                    {
                        "section_uuid": section_uuid,
                        "affinity": round(sec_avg, 2) if sec_avg is not None else None,
                        "axes": formatted_axes,
                    }
                )

            base_affinity = (
                (complexity_axis_sum / complexity_axis_count) if complexity_axis_count > 0 else None
            )

            modifier = 0.0
            if base_affinity is not None:
                modifier = (
                    0.0
                    if strict_comparison
                    else self._calculate_conditioner_modifier(data["conditioners"])
                )

            final_score = None
            if base_affinity is not None:
                final_score = base_affinity + modifier
                final_score = max(self.MIN_AFFINITY, min(self.MAX_AFFINITY, final_score))
                final_level_scores.append(final_score)

            formatted_complexities.append(
                {
                    "complexity_uuid": complexity_uuid,
                    "base_affinity": (
                        round(base_affinity, 2) if base_affinity is not None else None
                    ),
                    "conditioner_modifier": round(modifier, 2),
                    "affinity": (round(final_score, 2) if final_score is not None else None),
                    "sections": section_results,
                }
            )

        total_affinity = None
        if final_level_scores:
            total_affinity = sum(final_level_scores) / len(final_level_scores)
            total_affinity = round(total_affinity, 2)

        return {"total": total_affinity, "complexities": formatted_complexities}

    def _calculate_conditioner_modifier(self, conditioner_keys: list[str]) -> float:
        pairs = []
        for key in conditioner_keys:
            item_a = self.data_a.get(key)
            item_b = self.data_b.get(key)
            if not item_a or not item_b:
                continue
            pairs.append(
                (
                    str(item_a.value or "").strip().lower(),
                    str(item_b.value or "").strip().lower(),
                    item_a.is_indifferent or item_b.is_indifferent,
                )
            )
        return self.context_modifier(pairs)

    @staticmethod
    def answer_agreement(answer_a: str, answer_b: str) -> float:
        """Share of the chosen options that both have: 1 when equal, 0 when none is common."""
        chosen_a, chosen_b = (
            set(answer.split(ANSWER_SEPARATOR)) for answer in (answer_a, answer_b)
        )
        return len(chosen_a & chosen_b) / len(chosen_a | chosen_b)

    @classmethod
    def context_modifier(cls, pairs: Iterable[tuple[str, str, bool]]) -> float:
        """Bounded modifier for pairs of comparable answers and whether one is indifferent.

        Whoever is indifferent has not taken a side, so there is nothing to disagree with.
        """
        bonus = 0.0
        penalty = 0.0
        for answer_a, answer_b, is_indifferent in pairs:
            shared = cls.answer_agreement(answer_a, answer_b)
            if not shared:
                penalty += 0.0 if is_indifferent else cls.COND_MISMATCH_PENALTY
            elif is_indifferent:
                bonus += cls.COND_INDIFFERENT_BONUS * shared
            else:
                bonus += cls.COND_MATCH_BONUS * shared
        return min(bonus, cls.MAX_COND_POSITIVE_CAP) - min(penalty, cls.MAX_COND_NEGATIVE_CAP)

    def conditioner_modifier(self, conditioner_keys: set[str] | list[str]) -> float:
        """Return the bounded context modifier for an explicit set of questions."""
        return self._calculate_conditioner_modifier(list(conditioner_keys))

    def _calculate_axis_score(self, key: str, strict_comparison: bool = False) -> float | None:
        item_a = self.data_a.get(key)
        item_b = self.data_b.get(key)

        if not item_a or not item_b:
            return None

        indifferent_a = item_a.is_indifferent or item_a.value is None
        indifferent_b = item_b.is_indifferent or item_b.value is None

        if strict_comparison and (indifferent_a or indifferent_b):
            return None
        if indifferent_a and indifferent_b:
            return self.MAX_AFFINITY
        if indifferent_a or indifferent_b:
            return self.PARTIAL_INDIFFERENCE_SCORE

        return self._compute_numeric_affinity(item_a, item_b)

    def _compute_numeric_affinity(self, data_a: CalculationItem, data_b: CalculationItem) -> float:
        return self.numeric_affinity(
            (data_a.value, data_a.margin_left, data_a.margin_right),
            (data_b.value, data_b.margin_left, data_b.margin_right),
        )

    @classmethod
    def numeric_affinity(
        cls, answer_a: tuple[float, float, float], answer_b: tuple[float, float, float]
    ) -> float:
        """Affinity between two values with their left and right margins.

        It falls gradually with the distance, so close answers stay close to 100.
        """
        value_1, margin_left_1, margin_right_1 = map(float, answer_a)
        value_2, margin_left_2, margin_right_2 = map(float, answer_b)

        distance = abs(value_1 - value_2)
        tolerance = (
            margin_right_1 + margin_left_2 if value_1 < value_2 else margin_right_2 + margin_left_1
        )
        accepted = min(distance, tolerance)
        effective = distance - accepted + accepted * cls.ACCEPTED_DISTANCE_WEIGHT
        ratio = min(effective / cls.MAX_DISTANCE, 1.0)
        return cls.MAX_AFFINITY * math.pow(1.0 - ratio, cls.DISTANCE_EXPONENT)


def _affinity_at(half_points: int) -> float:
    distance = (half_points + 1) // 2
    return AffinityCalculator.numeric_affinity((0, 0, 2 * distance - half_points), (distance, 0, 0))


# Values and margins are whole numbers and an accepted point counts half, so there are only 401
# possible effective distances. A ranking looks them up instead of raising to a power each time:
# the index is twice the distance minus the part of it that the margins accept.
ROUNDED_AFFINITIES = tuple(
    round(_affinity_at(half_points), 2)
    for half_points in range(int(2 * AffinityCalculator.MAX_DISTANCE) + 1)
)
