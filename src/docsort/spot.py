"""Spot-checks: a second, thorough look at a fixed share of the labels the run accepts.

The second look is the pilot's treatment: the next pages and the LLM on a long
passage. Where it names another type, the file goes to a person. The share of
disagreements also tells the run when its accepted labels are going wrong, so
that it can tighten its cut-off from then on.

The design prices 0.5% of accepted files. The prototype checks 10%, so that the
mechanism has something to show on a few thousand files; the projected bill
scales the cost back to 0.5%."""
import hashlib
from dataclasses import replace

from docsort.results import FileResult
from docsort.taxonomy import KYC_FAMILY, DocType


class SpotChecks:
    def __init__(self, share: float, seed: int) -> None:
        self.share = share
        self.seed = seed
        self.checked = 0          # second looks that gave a label to compare with
        self.suspected = 0        # of those, how many named another type

    def chosen(self, key: str) -> bool:
        """Whether this file is one of the fixed share that gets a second look. The choice depends
        on the key and the seed alone, so it is the same in every run and in any order."""
        drawn = int(hashlib.sha256(f"{self.seed}:{key}".encode("utf-8")).hexdigest()[:12], 16) / 16 ** 12
        return drawn < self.share

    def check(self, result: FileResult, thorough_label: DocType | None, act: bool = True) -> FileResult:
        """The result after its second look. Agreement keeps the label. Disagreement sends the file
        to a person with reason `spot_check`, recording both labels. A second look that gave no
        label says nothing and is not counted. Identity and address are one type here.

        `act=False` is for a checker that did not itself meet the accept target in the pilot: its
        disagreement is counted, so that drift still shows, but it does not unseat the label. On
        development files such a checker disagreed with 29 labels, and all 29 were right."""
        if thorough_label is None or result.label is None:
            return result
        self.checked += 1
        both_ids = thorough_label in KYC_FAMILY and result.label in KYC_FAMILY
        if thorough_label == result.label or both_ids:
            return result
        self.suspected += 1
        if not act:
            return result
        return replace(result, label=None, outcome="review", reason="spot_check", decided_by=None,
                       detail=(str(int(result.label)), str(int(thorough_label))))

    def should_tighten(self, target: float, min_checks: int = 20, checker_error: float = 0.0) -> bool:
        """Whether accepted labels are going wrong more often than `target` allows.

        `checker_error` is how often the second look is itself wrong, as the pilot measured it:
        that much disagreement is expected even when every label is right, and is allowed for."""
        if self.checked < min_checks:
            return False
        return self.suspected / self.checked > (1 - target) + checker_error
