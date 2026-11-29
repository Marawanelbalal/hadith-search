"""Agreement statistics for ordinal 0/1/2 relevance grades (pure Python, no numpy).

- quadratic-weighted Cohen's kappa, optionally with per-item design weights
- Krippendorff's alpha (ordinal), for any number of raters per item and missing ratings
- confusion matrices, per-grade precision/recall, and agreement on relevant (grade >= 1) vs not
"""
from collections import Counter
from itertools import combinations
from typing import Iterable, Sequence

GRADES = (0, 1, 2)


def _agreement_weight(a: int, b: int) -> float:
    """Quadratic agreement weight: 1 for equal grades, 0 for 0-vs-2."""
    return 1 - ((a - b) ** 2) / (len(GRADES) - 1) ** 2


def confusion(pairs: Iterable[tuple[int, int]], weights: Iterable[float] | None = None) -> list[list[float]]:
    """Rows: first rater (e.g. LLM), columns: second rater (e.g. human)."""
    matrix = [[0.0] * len(GRADES) for _ in GRADES]
    for (a, b), w in zip(pairs, weights if weights is not None else _ones(), strict=False):  # _ones() is endless
        matrix[a][b] += w
    return matrix


def _ones():
    while True:
        yield 1.0


def weighted_kappa(matrix: Sequence[Sequence[float]]) -> float | None:
    """Quadratic-weighted kappa from a (possibly design-weighted) confusion matrix."""
    total = sum(map(sum, matrix))
    if total <= 0:
        return None
    rows = [sum(r) / total for r in matrix]
    cols = [sum(matrix[i][j] for i in range(len(GRADES))) / total for j in range(len(GRADES))]
    observed = sum(_agreement_weight(i, j) * matrix[i][j] / total for i in GRADES for j in GRADES)
    expected = sum(_agreement_weight(i, j) * rows[i] * cols[j] for i in GRADES for j in GRADES)
    if expected >= 1:
        return None  # one grade only: kappa is undefined
    return (observed - expected) / (1 - expected)


def raw_agreement(matrix: Sequence[Sequence[float]]) -> float | None:
    total = sum(map(sum, matrix))
    return sum(matrix[g][g] for g in GRADES) / total if total else None


def binary_agreement(matrix: Sequence[Sequence[float]]) -> float | None:
    """Agreement on relevant (grade >= 1) versus not relevant."""
    total = sum(map(sum, matrix))
    if not total:
        return None
    same = matrix[0][0] + sum(matrix[i][j] for i in (1, 2) for j in (1, 2))
    return same / total


def per_grade(matrix: Sequence[Sequence[float]]) -> dict[int, dict[str, float | None]]:
    """Treat the column rater as reference: precision/recall of the row rater per grade."""
    result = {}
    for g in GRADES:
        predicted = sum(matrix[g])
        actual = sum(matrix[i][g] for i in GRADES)
        result[g] = {'precision': matrix[g][g] / predicted if predicted else None,
                     'recall': matrix[g][g] / actual if actual else None,
                     'support': actual}
    return result


def _ordinal_delta(counts: dict[int, float]):
    def delta(c: int, k: int) -> float:
        if c == k:
            return 0.0
        low, high = min(c, k), max(c, k)
        between = sum(counts.get(g, 0) for g in range(low, high + 1))
        return (between - (counts.get(low, 0) + counts.get(high, 0)) / 2) ** 2
    return delta


def krippendorff_alpha(units: Iterable[Sequence[int]]) -> float | None:
    """Ordinal alpha. Each unit is the list of grades the item received; units with < 2 are ignored."""
    coincidence: Counter = Counter()
    for ratings in units:
        m = len(ratings)
        if m < 2:
            continue
        for i, j in ((i, j) for i in range(m) for j in range(m) if i != j):
            coincidence[(ratings[i], ratings[j])] += 1 / (m - 1)
    n = sum(coincidence.values())
    if n <= 1:
        return None
    marginals: Counter = Counter()
    for (c, _), value in coincidence.items():
        marginals[c] += value
    delta = _ordinal_delta(marginals)
    observed = sum(value * delta(c, k) for (c, k), value in coincidence.items())
    expected = sum(marginals[c] * marginals[k] * delta(c, k) for c in marginals for k in marginals) / (n - 1)
    if expected == 0:
        return None
    return 1 - observed / expected


def summary(matrix: Sequence[Sequence[float]]) -> dict:
    return {
        'n': sum(map(sum, matrix)),
        'weighted_kappa': weighted_kappa(matrix),
        'raw_agreement': raw_agreement(matrix),
        'binary_agreement': binary_agreement(matrix),
        'confusion': [list(row) for row in matrix],
        'per_grade': per_grade(matrix),
    }


def between_raters(units: Iterable[Sequence[int]]) -> dict:
    """Human-human agreement on items with two or more grades: alpha plus symmetric pairwise statistics."""
    units = [list(u) for u in units if len(u) >= 2]
    pairs = []
    for ratings in units:
        for a, b in combinations(ratings, 2):
            pairs += [(a, b), (b, a)]  # symmetric, so neither rater is the reference
    matrix = confusion(pairs, [0.5] * len(pairs))
    return {'items': len(units), 'krippendorff_alpha': krippendorff_alpha(units), **summary(matrix)}
