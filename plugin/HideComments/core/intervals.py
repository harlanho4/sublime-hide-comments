"""Pure interval operations; independent of the Sublime plugin host."""

from bisect import bisect_right
from typing import Iterable, List, Tuple

Span = Tuple[int, int]


def normalize(spans: Iterable[Span], merge_touching: bool = False) -> List[Span]:
    """Return sorted, nonempty, non-overlapping half-open intervals."""
    result: List[Span] = []
    for start, end in sorted(spans):
        if start >= end:
            continue
        if result and (start < result[-1][1] or (merge_touching and start == result[-1][1])):
            a, b = result[-1]
            result[-1] = (a, max(b, end))
        else:
            result.append((start, end))
    return result


def without_overlap(spans: Iterable[Span], blockers: Iterable[Span]) -> List[Span]:
    """Discard whole spans intersecting blockers, retaining touching spans."""
    blocked = normalize(blockers, merge_touching=True)
    ends = [b for _, b in blocked]
    result = []
    for a, b in normalize(spans):
        i = bisect_right(ends, a)
        if i == len(blocked) or blocked[i][0] >= b:
            result.append((a, b))
    return result


def reconcile(current: Iterable[Span], tracked: Iterable[Span], desired: Iterable[Span]):
    """Compute folds to remove/keep/add, protecting every unowned current fold.

    A merged or otherwise changed fold is conservatively treated as unowned.
    """
    current_set = set(current)
    owned = current_set.intersection(tracked)
    foreign = current_set - owned
    target = set(without_overlap(desired, foreign))
    keep = owned & target
    remove = owned - keep
    add = target - keep
    # A foreign overlapping fold must never be unfolded, even on odd host behavior.
    remove = set(without_overlap(remove, foreign))
    return sorted(remove), sorted(keep), sorted(add)
