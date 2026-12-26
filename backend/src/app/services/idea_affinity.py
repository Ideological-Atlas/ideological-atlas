"""Affinity with the ideas of the catalogue: movements, parties, public figures or regimes.

Between two people, `AffinityCalculator` looks for common ground and falls gradually. Used against
the catalogue it was too kind: two profiles picked at random shared 60 % on average, because nearly
everybody agrees on many everyday matters, and that hid the clashes on what defines an ideology.
Here a clash takes away what an agreement of the same size gives, and the firm stances of the
profile count more than the ones where it hardly takes a side.
"""

from collections.abc import Iterable

from app.services.affinity import AffinityCalculator

# Distance at which a question neither adds nor takes away. Twice as far, it takes away the most.
NEUTRAL_DISTANCE = 70
FULL_SCORE = 100.0
# A stance at one end of the axis counts three times as much as one in the middle.
BASE_WEIGHT = 50

CONTEXT_LIMIT = 10.0
# With fewer shared context questions than this, their adjustment is proportionally smaller.
CONTEXT_FULL_QUESTIONS = 5

Answer = tuple[int, int, int]

# Values and margins are whole numbers and an accepted point counts half, so there are only 401
# possible distances. A ranking looks up some 200,000 of them.
IDEA_SCORES = tuple(
    max(-FULL_SCORE, FULL_SCORE * (1 - half_points / 2 / NEUTRAL_DISTANCE))
    for half_points in range(int(2 * AffinityCalculator.MAX_DISTANCE) + 1)
)


def half_points(one: Answer, two: Answer) -> int:
    """Twice the distance between two answers, where what their margins accept counts half."""
    (value, left, right), (other, other_left, other_right) = one, two
    if value < other:
        distance, tolerance = other - value, right + other_left
    else:
        distance, tolerance = value - other, other_right + left
    return 2 * distance - min(distance, tolerance)


def idea_score(one: Answer, two: Answer) -> float:
    """From 100, the same answer, to -100, opposite ones."""
    return IDEA_SCORES[half_points(one, two)]


def idea_weight(value: float) -> float:
    return BASE_WEIGHT + abs(value)


def context_adjustment(pairs: Iterable[tuple[str, str, bool]]) -> float:
    """Up to 10 points more when every shared context answer matches, or 10 less when none does.

    Whoever is indifferent has not taken a side, so that question is left out.
    """
    agreements = [
        2 * AffinityCalculator.answer_agreement(one, two) - 1
        for one, two, is_indifferent in pairs
        if not is_indifferent
    ]
    if not agreements:
        return 0.0
    return CONTEXT_LIMIT * sum(agreements) / max(len(agreements), CONTEXT_FULL_QUESTIONS)


def idea_affinity(scores: Iterable[tuple[float, float]], adjustment: float = 0.0) -> float:
    """Percentage for pairs of score and weight. More clashes than agreements stay at 0."""
    total = weights = 0.0
    for score, weight in scores:
        total += score * weight
        weights += weight
    return round(max(0.0, min(FULL_SCORE, total / weights + adjustment)), 2)
