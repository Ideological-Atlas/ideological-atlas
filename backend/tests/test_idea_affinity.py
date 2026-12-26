import unittest

from app.services.affinity import AffinityCalculator
from app.services.idea_affinity import (
    NEUTRAL_DISTANCE,
    context_adjustment,
    idea_affinity,
    idea_score,
    idea_weight,
)


def affinity(mine: list[int], theirs: list[int], margin: int = 0) -> float:
    return idea_affinity(
        (idea_score((one, margin, margin), (two, margin, margin)), idea_weight(two))
        for one, two in zip(mine, theirs, strict=True)
    )


class IdeaAffinityTestCase(unittest.TestCase):
    def test_a_clash_takes_away_what_an_agreement_gives(self) -> None:
        self.assertEqual(idea_score((40, 0, 0), (40, 0, 0)), 100)
        self.assertEqual(idea_score((0, 0, 0), (NEUTRAL_DISTANCE, 0, 0)), 0)
        self.assertEqual(idea_score((-70, 0, 0), (70, 0, 0)), -100)
        self.assertEqual(idea_score((-100, 0, 0), (100, 0, 0)), -100)

    def test_the_score_is_symmetric_and_margins_soften_it(self) -> None:
        for one, two in ((-80, 10), (30, 35), (100, -100)):
            exact = idea_score((one, 5, 10), (two, 20, 15))
            self.assertEqual(exact, idea_score((two, 20, 15), (one, 5, 10)))
            self.assertGreaterEqual(exact, idea_score((one, 0, 0), (two, 0, 0)))

    def test_an_accepted_point_counts_half_as_between_two_people(self) -> None:
        # 60 points away, 40 of them accepted: 20 + 40 / 2.
        self.assertAlmostEqual(idea_score((0, 0, 30), (60, 10, 0)), 100 * (1 - 40 / 70))

    def test_opposite_ideas_never_reach_the_middle(self) -> None:
        """Agreeing on half of the questions does not hide clashing on the firm stances."""
        theirs = [90, 90, 90, 90, 10, 10, 10, 10]
        mine = [-60, -60, -60, -60, 10, 10, 10, 10]
        answers = {str(n): (value, 0, 0) for n, value in enumerate(mine)}
        between_people = sum(
            AffinityCalculator.numeric_affinity(answers[str(n)], (value, 0, 0))
            for n, value in enumerate(theirs)
        ) / len(theirs)
        self.assertGreater(between_people, 50)
        self.assertEqual(affinity(mine, theirs), 0)

    def test_close_ideas_keep_a_high_affinity(self) -> None:
        self.assertGreater(affinity([70, -50, 30, 0], [80, -60, 20, 10], margin=10), 90)

    def test_context_moves_the_result_ten_points_at_most(self) -> None:
        match, clash, indifferent = ("a", "a", False), ("a", "b", False), ("a", "b", True)
        self.assertEqual(context_adjustment([match] * 30), 10)
        self.assertEqual(context_adjustment([clash] * 30), -10)
        self.assertEqual(context_adjustment([match, clash] * 5), 0)
        self.assertEqual(context_adjustment([match]), 2)
        self.assertEqual(context_adjustment([indifferent]), 0)
        self.assertEqual(idea_affinity([(100, 50)], 10), 100)
        self.assertEqual(idea_affinity([(-100, 50)], 10), 0)
