"""Every cut-off the run uses, as a rule applied to what the pilot measured.

No value here is picked by hand. Each function takes measurements and returns the
cut-off they imply, set at the cautious end of the measurement's error range."""
from math import ceil
from typing import Mapping, Sequence

from docsort.metrics import wilson_interval

NEVER = 1.01        # a confidence no file reaches: the cut-off when the pilot cannot certify a target


def accept_cutoff(scored: Sequence[tuple[float, bool]], target: float) -> float:
    """The lowest confidence at which accepted pilot files still met `target`.

    `scored` holds (confidence, was the label right) for pilot files where the signs and the
    small model agreed. A confidence qualifies when, among the files at or above it, the lower
    end of the range for the share right is at least `target`. `NEVER` when none qualifies."""
    best = NEVER
    right = total = 0
    ordered = sorted(scored, key=lambda item: -item[0])
    for position, (confidence, was_right) in enumerate(ordered):
        right += was_right
        total += 1
        last_at_this_confidence = position + 1 == len(ordered) or ordered[position + 1][0] != confidence
        if last_at_this_confidence and wilson_interval(right, total)[0] >= target:
            best = confidence
    return best


def nearest_certified(by_target: Mapping[float, float], target: float) -> tuple[float, float]:
    """(target used, its cut-off). A target the pilot could not certify borrows the highest
    certified target below it; with none, the target keeps its own cut-off of `NEVER`."""
    certified = [t for t, cutoff in by_target.items() if cutoff < NEVER and t <= target]
    if not certified:
        return target, by_target.get(target, NEVER)
    used = max(certified)
    return used, by_target[used]


def hint_cutoff(critical_missed: Sequence[float], catch: float = 0.98) -> float:
    """The highest confidence for a critical type that still flags `catch` of the pilot's
    critical files the cheap step got wrong, given each such file's critical confidence.

    With no such file there is nothing to catch, and the confidence hint is off (`NEVER`);
    a sign of a critical type still blocks a non-critical label."""
    if not critical_missed:
        return NEVER
    ordered = sorted(critical_missed, reverse=True)
    return ordered[ceil(catch * len(ordered)) - 1]


def reread_below(words_of_accepted_pictures: Sequence[int]) -> int:
    """The tenth percentile of the words read on pilot pictures the cheap step settled: a picture
    with fewer words than nine in ten settled ones has probably not been read well."""
    if not words_of_accepted_pictures:
        return 0
    ordered = sorted(words_of_accepted_pictures)
    return ordered[ceil(0.10 * len(ordered)) - 1]


def llm_text_limit(accuracy_by_limit: Mapping[int, float], tolerance: float = 0.01) -> int:
    """The smallest text limit whose accuracy is within `tolerance` of the best one measured."""
    if not accuracy_by_limit:
        raise ValueError("no text limit was measured")
    best = max(accuracy_by_limit.values())
    return min(limit for limit, accuracy in accuracy_by_limit.items() if best - accuracy <= tolerance + 1e-9)
