"""Scores: macro-F1 over the 15 types, critical recall, review counts.

A file sent to a person (review or set aside) carries no label. It is scored
two ways: as not classified, or left out of the automatic score. "None of the 15"
is a label: an off-list file given it is settled, and a file of the 15 given it
is a miss for its type."""
from collections import Counter
from dataclasses import dataclass
from math import sqrt
from typing import Literal, Mapping, Sequence

from docsort.results import TO_A_PERSON, FileResult
from docsort.taxonomy import CRITICAL, KYC_FAMILY, THE_15, DocType


@dataclass(frozen=True)
class TypeScore:
    precision: float
    recall: float
    f1: float
    support: int
    precision_range: tuple[float, float]
    recall_range: tuple[float, float]


@dataclass(frozen=True)
class ScoreCard:
    macro_f1: float
    types_scored: tuple[DocType, ...]
    per_type: dict[DocType, TypeScore]
    critical_recall: dict[DocType, float]          # a file sent to review is not missed
    critical_recall_pooled: float | None
    critical_recall_strict: dict[DocType, float]   # a file sent to review is missed
    critical_recall_strict_pooled: float | None
    kyc_family_recall: float | None
    review_count: int
    review_by_reason: dict[str, int]
    off_list_total: int
    off_list_sent_to_review: int
    kyc_family_recall_strict: float | None = None            # a KYC file sent to review counts as missed
    off_list_wrongly_labelled: dict[DocType, int] | None = None   # one of the 15 given to files that are none of them
    off_list_labelled: int = 0                               # off-list files labelled "none of the 15"
    missed_as_off_list: dict[DocType, int] | None = None     # files of the 15 labelled "none of the 15", by true type
    # The same strict count with identity and address as one family: either proof given to a file
    # that is one of them counts as right. Keys are the other critical types and `KYC_NAME`.
    critical_recall_strict_family: dict | None = None
    critical_recall_strict_family_pooled: float | None = None
    macro_f1_kyc_family: float | None = None                 # macro-F1 over 14 types, identity and address as one


KYC_NAME = "Identity or address proof"


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Error range for a share of `successes` out of `n`."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _type_score(doc_type: DocType, pairs: Sequence[tuple[DocType, DocType | None]]) -> TypeScore | None:
    support = sum(1 for true, _ in pairs if true == doc_type)
    predicted = sum(1 for _, label in pairs if label == doc_type)
    if support == 0 and predicted == 0:
        return None
    tp = sum(1 for true, label in pairs if true == doc_type and label == doc_type)
    precision = tp / predicted if predicted else 0.0
    recall = tp / support if support else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return TypeScore(precision, recall, f1, support,
                     wilson_interval(tp, predicted), wilson_interval(tp, support))


def score(truth: Mapping[str, DocType], results: Sequence[FileResult],
          review_counts_as: Literal["not_classified", "left_out"] = "not_classified") -> ScoreCard:
    if review_counts_as not in ("not_classified", "left_out"):
        raise ValueError(f"unknown review convention {review_counts_as!r}")
    rows = [(truth[r.key], r) for r in results]          # KeyError for a result with no truth

    to_person = [(true, r) for true, r in rows if r.outcome in TO_A_PERSON]
    review_by_reason = dict(Counter(r.reason or "unspecified" for _, r in to_person))
    off_list_total = sum(1 for true, _ in rows if true == DocType.NONE)
    off_list_sent_to_review = sum(1 for true, _ in to_person if true == DocType.NONE)

    scored = rows if review_counts_as == "not_classified" else \
        [(true, r) for true, r in rows if r.outcome not in TO_A_PERSON]
    pairs = [(true, r.label) for true, r in scored]
    per_type: dict[DocType, TypeScore] = {}
    for doc_type in THE_15:
        type_score = _type_score(doc_type, pairs)
        if type_score is not None:
            per_type[doc_type] = type_score
    types_scored = tuple(t for t in THE_15 if t in per_type and per_type[t].support > 0)
    macro_f1 = sum(per_type[t].f1 for t in types_scored) / len(types_scored) if types_scored else 0.0

    # Critical recall is defined over every file, whatever the review convention.
    critical_recall: dict[DocType, float] = {}
    critical_strict: dict[DocType, float] = {}
    found_or_reviewed = correct_total = critical_total = 0
    for doc_type in sorted(CRITICAL):
        of_type = [r for true, r in rows if true == doc_type]
        if not of_type:
            continue
        correct = sum(1 for r in of_type if r.label == doc_type)
        reviewed = sum(1 for r in of_type if r.outcome in TO_A_PERSON)
        critical_recall[doc_type] = (correct + reviewed) / len(of_type)
        critical_strict[doc_type] = correct / len(of_type)
        found_or_reviewed += correct + reviewed
        correct_total += correct
        critical_total += len(of_type)

    kyc = [r for true, r in rows if true in KYC_FAMILY]
    kyc_found = sum(1 for r in kyc if r.label in KYC_FAMILY or r.outcome in TO_A_PERSON)

    # Strictly, with identity and address as one family: the brief lists Aadhaar, driving licence and
    # passport under both, so the document itself cannot say which proof it was handed in as.
    family_right: dict = {}
    family_total: dict = {}
    for true, r in rows:
        if true not in CRITICAL:
            continue
        group = KYC_NAME if true in KYC_FAMILY else true
        family_total[group] = family_total.get(group, 0) + 1
        family_right[group] = family_right.get(group, 0) + (
            r.label == true or (true in KYC_FAMILY and r.label in KYC_FAMILY))

    def as_one(doc_type: DocType | None) -> DocType | None:
        return DocType.PROOF_OF_IDENTITY if doc_type in KYC_FAMILY else doc_type

    merged = [(as_one(true), as_one(label)) for true, label in pairs]
    merged_f1 = [found.f1 for found in (_type_score(t, merged) for t in THE_15 if t is not DocType.PROOF_OF_ADDRESS)
                 if found is not None and found.support > 0]

    return ScoreCard(
        macro_f1=macro_f1,
        types_scored=types_scored,
        per_type=per_type,
        critical_recall=critical_recall,
        critical_recall_pooled=found_or_reviewed / critical_total if critical_total else None,
        critical_recall_strict=critical_strict,
        critical_recall_strict_pooled=correct_total / critical_total if critical_total else None,
        kyc_family_recall=kyc_found / len(kyc) if kyc else None,
        review_count=len(to_person),
        review_by_reason=review_by_reason,
        off_list_total=off_list_total,
        off_list_sent_to_review=off_list_sent_to_review,
        kyc_family_recall_strict=sum(1 for r in kyc if r.label in KYC_FAMILY) / len(kyc) if kyc else None,
        off_list_wrongly_labelled=dict(Counter(r.label for true, r in rows
                                               if true == DocType.NONE and r.label not in (None, DocType.NONE))),
        off_list_labelled=sum(1 for true, r in rows if true == DocType.NONE and r.label == DocType.NONE),
        # A file of the 15 labelled "none of the 15" is a miss for its type: it counts against that
        # type's recall in every score above, since its label is not the type.
        missed_as_off_list=dict(Counter(true for true, r in rows
                                        if true != DocType.NONE and r.label == DocType.NONE)),
        critical_recall_strict_family={group: family_right[group] / total for group, total in family_total.items()},
        critical_recall_strict_family_pooled=(sum(family_right.values()) / sum(family_total.values())
                                              if family_total else None),
        macro_f1_kyc_family=sum(merged_f1) / len(merged_f1) if merged_f1 else None,
    )
