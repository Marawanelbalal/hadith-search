"""Distribute round items over annotators (pure function, deterministic for a seed).

- Overlap items go to ``overlap_k`` different annotators; other items to one annotator.
- Items are dealt stratum by stratum to the least-loaded annotator, so every annotator gets a
  similar number of items and a similar mix of strata.
- Each annotator's queue is grouped by query (the rubric stays the same for a stretch of work),
  with the order of queries and of items within a query shuffled by the seed.
"""
import random
from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    id: int
    query_id: str
    stratum: str
    is_overlap: bool


def distribute(items: list[Item], annotators: list[int], overlap_k: int = 2, seed: int = 0):
    """Return ``(assignments, matrix)``: (item_id, annotator_id, position) triples and annotator x stratum counts."""
    if not annotators:
        raise ValueError('at least one annotator is needed')
    if len(set(annotators)) != len(annotators):
        raise ValueError('annotators must be distinct')
    if any(item.is_overlap for item in items) and not 2 <= overlap_k <= len(annotators):
        raise ValueError(f'overlap items need 2 <= overlap_k <= number of annotators ({len(annotators)})')
    rng = random.Random(seed)
    order = list(annotators)
    rng.shuffle(order)  # tie-break order, so no annotator is always first
    rank = {a: i for i, a in enumerate(order)}
    load: Counter = Counter({a: 0 for a in annotators})
    queues: dict[int, list[Item]] = defaultdict(list)
    matrix: dict[int, Counter] = {a: Counter() for a in annotators}

    def least_loaded(count: int, exclude=()) -> list[int]:
        candidates = sorted((a for a in annotators if a not in exclude), key=lambda a: (load[a], rank[a]))
        return candidates[:count]

    by_stratum: dict[str, list[Item]] = defaultdict(list)
    for item in sorted(items, key=lambda i: i.id):
        by_stratum[item.stratum].append(item)
    # Overlap items first (they are the most constrained), then each stratum in turn.
    overlap = [i for s in sorted(by_stratum) for i in by_stratum[s] if i.is_overlap]
    rng.shuffle(overlap)
    for item in overlap:
        for annotator in least_loaded(overlap_k):
            queues[annotator].append(item)
            load[annotator] += 1
            matrix[annotator][item.stratum] += 1
    for stratum in sorted(by_stratum):
        single = [i for i in by_stratum[stratum] if not i.is_overlap]
        rng.shuffle(single)
        for item in single:
            annotator = least_loaded(1)[0]
            queues[annotator].append(item)
            load[annotator] += 1
            matrix[annotator][item.stratum] += 1

    assignments = []
    for annotator in annotators:
        by_query: dict[str, list[Item]] = defaultdict(list)
        for item in queues[annotator]:
            by_query[item.query_id].append(item)
        query_order = sorted(by_query)
        rng.shuffle(query_order)
        position = 0
        for query_id in query_order:
            group = sorted(by_query[query_id], key=lambda i: i.id)
            rng.shuffle(group)
            for item in group:
                assignments.append((item.id, annotator, position))
                position += 1
    return assignments, {a: dict(c) for a, c in matrix.items()}
