import unittest
from itertools import pairwise

from app.services.affinity import ROUNDED_AFFINITIES, AffinityCalculator
from app.services.calculation import CalculationItem

COMPLEXITY = "comp1"
SECTION = "sec1"


def axis_item(value=None, margin_left=0, margin_right=0, is_indifferent=False):
    return CalculationItem(
        type="axis",
        value=value,
        is_indifferent=is_indifferent,
        complexity_uuid=COMPLEXITY,
        section_uuid=SECTION,
        margin_left=margin_left,
        margin_right=margin_right,
    )


class AffinityCalculatorTestCase(unittest.TestCase):
    def test_the_table_of_the_rankings_matches_the_formula(self) -> None:
        for distance in range(201):
            for tolerance in range(0, 401, 7):
                exact = AffinityCalculator.numeric_affinity(
                    (-100, 0, tolerance), (distance - 100, 0, 0)
                )
                accepted = min(distance, tolerance)
                self.assertEqual(ROUNDED_AFFINITIES[2 * distance - accepted], round(exact, 2))

    def test_unmatched_axes_return_null(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(50)}, {"axis_2": axis_item(50)}
        ).calculate_detailed()

        self.assertIsNone(result["total"])
        self.assertIsNone(result["complexities"][0]["affinity"])

    def test_partial_overlap_union(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(10), "axis_2": axis_item(10)},
            {"axis_1": axis_item(10)},
        ).calculate_detailed()

        self.assertEqual(result["total"], 100.0)

    def test_empty_users(self) -> None:
        self.assertIsNone(AffinityCalculator({}, {}).calculate_detailed()["total"])

    def test_mutual_indifference(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(is_indifferent=True)},
            {"axis_1": axis_item(is_indifferent=True)},
        ).calculate_detailed()

        self.assertEqual(result["total"], 100.0)

    def test_one_sided_indifference(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(50)}, {"axis_1": axis_item(is_indifferent=True)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 51.0)

    def test_strict_comparison_excludes_indifferent_axes(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(50)}, {"axis_1": axis_item(is_indifferent=True)}
        ).calculate_detailed(strict_comparison=True)

        self.assertIsNone(result["total"])

    def test_strict_comparison_does_not_apply_conditioner_modifiers(self) -> None:
        data_a = {
            "axis": axis_item(50),
            "context": CalculationItem(type="conditioner", value="yes", complexity_uuid=COMPLEXITY),
        }
        data_b = {
            "axis": axis_item(50),
            "context": CalculationItem(type="conditioner", value="yes", complexity_uuid=COMPLEXITY),
        }

        result = AffinityCalculator(data_a, data_b).calculate_detailed(strict_comparison=True)

        self.assertEqual(result["total"], 100.0)
        self.assertEqual(result["complexities"][0]["conditioner_modifier"], 0.0)

    def test_gap_logic_min2_greater_max1(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(10)}, {"axis_1": axis_item(40)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 66.61)

    def test_gap_logic_min1_greater_max2(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(40)}, {"axis_1": axis_item(10)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 66.61)

    def test_contact_distance_v1_less_than_v2(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(10, 5, 5)}, {"axis_1": axis_item(14, 5, 5)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 97.52)

    def test_contact_distance_v1_greater_than_v2(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(20, 5, 5)}, {"axis_1": axis_item(15, 5, 5)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 96.9)

    def test_perfect_match(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(50)}, {"axis_1": axis_item(50)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 100.0)

    def test_large_gap_zero_score(self) -> None:
        result = AffinityCalculator(
            {"axis_1": axis_item(-100)}, {"axis_1": axis_item(100)}
        ).calculate_detailed()

        self.assertEqual(result["total"], 0.0)

    def test_close_answers_without_margins_stay_close_to_a_perfect_match(self) -> None:
        def score(distance: int) -> float:
            return AffinityCalculator.numeric_affinity((-100, 0, 0), (distance - 100, 0, 0))

        scores = [score(distance) for distance in range(201)]

        self.assertGreater(score(1), 98.0)
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertLess(max(a - b for a, b in pairwise(scores)), 1.5)

    def test_wider_margins_never_lower_the_affinity(self) -> None:
        scores = [
            AffinityCalculator.numeric_affinity((0, 0, margin), (60, 0, 0))
            for margin in range(0, 101, 10)
        ]

        self.assertEqual(scores, sorted(scores))

    def test_missing_complexity_is_ignored(self) -> None:
        result = AffinityCalculator(
            {"bad_key": None},
            {"no_complexity": CalculationItem(type="axis", value=50, complexity_uuid=None)},
        ).calculate_detailed()

        self.assertIsNone(result["total"])

    def test_orphaned_axis_without_section(self) -> None:
        data = {
            "axis_no_section": CalculationItem(
                type="axis", value=50, complexity_uuid=COMPLEXITY, section_uuid=None
            )
        }
        result = AffinityCalculator(data, {}).calculate_detailed()

        self.assertEqual(len(result["complexities"][0]["sections"]), 0)

    def test_conditioner_modifier_mechanics(self) -> None:
        data_a = {
            "base_axis": CalculationItem(
                type="axis",
                value=50,
                is_indifferent=True,
                complexity_uuid=COMPLEXITY,
                section_uuid=SECTION,
            ),
            "cond_match": CalculationItem(
                type="conditioner", value="yes", complexity_uuid=COMPLEXITY
            ),
            "cond_mismatch": CalculationItem(
                type="conditioner", value="yes", complexity_uuid=COMPLEXITY
            ),
            "cond_indiff": CalculationItem(
                type="conditioner",
                value="yes",
                is_indifferent=True,
                complexity_uuid=COMPLEXITY,
            ),
            "cond_missing_in_b": CalculationItem(
                type="conditioner", value="yes", complexity_uuid=COMPLEXITY
            ),
        }
        data_b = {
            "base_axis": CalculationItem(
                type="axis", value=50, complexity_uuid=COMPLEXITY, section_uuid=SECTION
            ),
            "cond_match": CalculationItem(
                type="conditioner", value="yes", complexity_uuid=COMPLEXITY
            ),
            "cond_mismatch": CalculationItem(
                type="conditioner", value="no", complexity_uuid=COMPLEXITY
            ),
            "cond_indiff": CalculationItem(
                type="conditioner", value="yes", complexity_uuid=COMPLEXITY
            ),
        }

        result = AffinityCalculator(data_a, data_b).calculate_detailed()
        complexity = result["complexities"][0]

        self.assertEqual(complexity["base_affinity"], 51.0)
        self.assertEqual(complexity["conditioner_modifier"], 5.0)
        self.assertEqual(result["total"], 56.0)

    def test_indifference_to_a_context_question_is_not_a_disagreement(self) -> None:
        self.assertEqual(AffinityCalculator.context_modifier([("indiferente", "true", True)]), 0.0)
        self.assertEqual(AffinityCalculator.context_modifier([("false", "true", False)]), -2.5)
        both = [("indiferente", "indiferente", True)]
        self.assertEqual(AffinityCalculator.context_modifier(both), 2.5)

    def test_several_options_agree_in_the_share_they_have_in_common(self) -> None:
        modifier = AffinityCalculator.context_modifier
        self.assertEqual(modifier([("inglés|francés", "inglés", False)]), 2.5)
        self.assertEqual(modifier([("inglés|francés", "francés|inglés", False)]), 5.0)
        self.assertEqual(modifier([("inglés|francés", "chino", False)]), -2.5)

    def test_conditioner_caps(self) -> None:
        data_a = {
            "base": axis_item(50),
            **{
                f"cond_{index}": CalculationItem(
                    type="conditioner", value="yes", complexity_uuid=COMPLEXITY
                )
                for index in range(10)
            },
        }
        data_b = {
            "base": axis_item(50),
            **{
                f"cond_{index}": CalculationItem(
                    type="conditioner", value="no", complexity_uuid=COMPLEXITY
                )
                for index in range(10)
            },
        }

        result = AffinityCalculator(data_a, data_b).calculate_detailed()

        self.assertEqual(result["complexities"][0]["conditioner_modifier"], -20.0)
        self.assertEqual(result["total"], 80.0)

    def test_multiple_complexities_average(self) -> None:
        data_a = {
            "axis_a": CalculationItem(
                type="axis", value=0, complexity_uuid="low", section_uuid="s1"
            ),
            "axis_b": CalculationItem(
                type="axis", value=100, complexity_uuid="high", section_uuid="s2"
            ),
        }
        data_b = {
            "axis_a": CalculationItem(
                type="axis", value=0, complexity_uuid="low", section_uuid="s1"
            ),
            "axis_b": CalculationItem(
                type="axis", value=0, complexity_uuid="high", section_uuid="s2"
            ),
        }

        result = AffinityCalculator(data_a, data_b).calculate_detailed()

        self.assertIsInstance(result["total"], float)
        self.assertEqual(len(result["complexities"]), 2)


if __name__ == "__main__":
    unittest.main()
