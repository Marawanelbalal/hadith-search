"""Retrieval metrics over graded qrels (pure Python).

- Gain of a grade g is 2**g - 1; the discount is the standard 1 / log2(rank + 1).
- The ideal ranking for nDCG uses every judged item of the query (pool-relative ideal).
- Unjudged retrieved items count as non-relevant; `judged_at_k` reports how much that matters.
- Confidence intervals come from bootstrap resampling of queries.
"""
import math
import random
from statistics import fmean
from typing import Mapping, Sequence

Qrels = Mapping[int, int]          # hadith_id -> grade, for one query
Ranking = Sequence[int]            # hadith ids in rank order, for one query


def gain(grade: int) -> float:
    return 2 ** grade - 1


def dcg(gains: Sequence[float]) -> float:
    return sum(g / math.log2(rank + 1) for rank, g in enumerate(gains, start=1))


def ndcg_at_k(ranking: Ranking, qrels: Qrels, k: int) -> float:
    ideal = dcg(sorted((gain(g) for g in qrels.values()), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    return dcg([gain(qrels.get(h, 0)) for h in ranking[:k]]) / ideal


def recall_at_k(ranking: Ranking, qrels: Qrels, k: int, min_grade: int = 1) -> float | None:
    relevant = {h for h, g in qrels.items() if g >= min_grade}
    if not relevant:
        return None
    return len(relevant.intersection(ranking[:k])) / len(relevant)


def precision_at_k(ranking: Ranking, qrels: Qrels, k: int) -> float:
    top = ranking[:k]
    return sum(1 for h in top if qrels.get(h, 0) >= 1) / k if k else 0.0


def judged_at_k(ranking: Ranking, qrels: Qrels, k: int) -> float:
    top = ranking[:k]
    return sum(1 for h in top if h in qrels) / len(top) if top else 0.0


def reciprocal_rank(ranking: Ranking, qrels: Qrels) -> float:
    for rank, h in enumerate(ranking, start=1):
        if qrels.get(h, 0) >= 1:
            return 1 / rank
    return 0.0


def per_query(ranking: Ranking, qrels: Qrels, depths: Sequence[int]) -> dict[str, float | None]:
    row: dict[str, float | None] = {'rr': reciprocal_rank(ranking, qrels)}
    for k in depths:
        row[f'ndcg@{k}'] = ndcg_at_k(ranking, qrels, k)
        row[f'recall@{k}'] = recall_at_k(ranking, qrels, k)
        row[f'precision@{k}'] = precision_at_k(ranking, qrels, k)
        row[f'judged@{k}'] = judged_at_k(ranking, qrels, k)
    return row


def bootstrap_ci(values: Sequence[float], resamples: int = 2000, seed: int = 0,
                 level: float = 0.95) -> tuple[float, float] | None:
    """Percentile interval for the mean, resampling queries with replacement."""
    if len(values) < 2 or resamples < 1:
        return None
    rng = random.Random(seed)
    n = len(values)
    means = sorted(fmean(values[rng.randrange(n)] for _ in range(n)) for _ in range(resamples))
    tail = (1 - level) / 2
    return means[int(tail * (resamples - 1))], means[int((1 - tail) * (resamples - 1))]


def paired_comparison(a: Sequence[float], b: Sequence[float], resamples: int = 2000, seed: int = 0) -> dict:
    """Per-query differences a - b: mean, bootstrap CI, share of resamples above 0, wins and losses."""
    if len(a) != len(b):
        raise ValueError('paired values need the same queries')
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    if not diffs:
        return {'n': 0, 'mean_difference': None, 'ci': None, 'p_greater': None, 'wins': 0, 'losses': 0, 'ties': 0}
    rng = random.Random(seed)
    n = len(diffs)
    boot = [fmean(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(resamples)]
    return {
        'n': n,
        'mean_difference': fmean(diffs),
        'ci': bootstrap_ci(diffs, resamples, seed),
        'p_greater': sum(1 for m in boot if m > 0) / resamples,
        'wins': sum(1 for d in diffs if d > 1e-12),
        'losses': sum(1 for d in diffs if d < -1e-12),
        'ties': sum(1 for d in diffs if abs(d) <= 1e-12),
    }


def kendall_tau(order_a: Sequence[str], order_b: Sequence[str]) -> float | None:
    """Rank agreement of two system orderings (same systems), from -1 to 1."""
    common = [s for s in order_a if s in set(order_b)]
    if len(common) < 2:
        return None
    position = {s: i for i, s in enumerate(order_b)}
    concordant = discordant = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            if position[common[i]] < position[common[j]]:
                concordant += 1
            else:
                discordant += 1
    return (concordant - discordant) / (concordant + discordant)
