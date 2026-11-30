"""The accept rule: when a cheap label is good enough to keep.

A label is accepted only when all four hold:
1. the signs and the small model name the same type;
2. the model's confidence is above the cut-off;
3. no strong sign points to a different type;
4. if the label is not a critical type, there is no hint of a critical type.

A hint is any sign of a critical type, weak or strong, or a model confidence for
a critical type at or above the hint cut-off. "None of the 15" is a label too: a
file is accepted as off the list on the same four conditions. One outcome has a
reason of its own: an Aadhaar, driving licence or passport with no type sign
(`id_document`), whose role a later rule decides."""
from dataclasses import dataclass
from typing import Mapping, Sequence

from docsort.signs import SignHit, id_kinds, sign_verdict
from docsort.taxonomy import CRITICAL, KYC_FAMILY, THE_15, DocType


@dataclass(frozen=True)
class Cutoffs:
    accept: float = 0.90          # provisional; a later plan computes it from the pilot
    critical_hint: float = 0.10   # provisional


@dataclass(frozen=True)
class Decision:
    accepted: bool
    doc_type: DocType | None      # set only when accepted; DocType.NONE for a file that is off the list
    reasons: tuple[str, ...]
    id_kind: str | None = None    # set with reason "id_document"


def cheap_decision(hits: Sequence[SignHit], probs: Mapping[DocType, float],
                   cutoffs: Cutoffs = Cutoffs()) -> Decision:
    sign_type, conflict = sign_verdict(hits)
    kinds = id_kinds(hits)
    if sign_type is None and not conflict and kinds:
        # An ID sign counts only when the small model also sees an identity or address proof;
        # a form that happens to carry an Aadhaar number is not an Aadhaar card.
        top_type = max(probs.items(), key=lambda item: item[1], default=(None, 0.0))[0]
        if top_type in KYC_FAMILY:
            return Decision(False, None, ("id_document",), kinds[0])
        return Decision(False, None, ("disagree",))

    reasons: list[str] = []
    if conflict:
        reasons.append("conflicting_sign")
    elif sign_type is None:
        reasons.append("no_sign")

    agreed: DocType | None = None
    if sign_type is not None:
        top_type, top_confidence = max(probs.items(), key=lambda item: item[1], default=(None, 0.0))
        if top_type != sign_type:
            reasons.append("disagree")
        else:
            agreed = sign_type
            if top_confidence < cutoffs.accept:
                reasons.append("below_cutoff")

    # "None of the 15" is a label like any other that is not critical: the same hint rule guards it,
    # so a critical file is not waved through as off the list.
    if agreed is not None and agreed not in CRITICAL:
        critical_sign = any(hit.doc_type in CRITICAL for hit in hits)
        critical_confidence = max((p for t, p in probs.items() if t in CRITICAL), default=0.0)
        if critical_sign or critical_confidence >= cutoffs.critical_hint:
            reasons.append("critical_hint")

    if not reasons and agreed is not None:
        return Decision(True, agreed, ("agree",))
    return Decision(False, None, tuple(reasons))


def most_critical(types: Sequence[DocType]) -> DocType:
    """The label of a file that holds several documents, from the types found inside it, in order.

    The one critical type inside names the file. With no critical type, or with two of them,
    the first document does: PAN and Aadhaar on one sheet is a Proof of Identity."""
    critical = {doc_type for doc_type in types if doc_type in CRITICAL}
    return next(iter(critical)) if len(critical) == 1 else types[0]


def critical_hint(hits: Sequence[SignHit], probs: Mapping[DocType, float], hint_cutoff: float) -> bool:
    """Whether anything points to a critical type: a sign of one, weak or strong, an ID sign, or the
    small model's confidence for one at or above the hint cut-off."""
    if any(hit.doc_type in CRITICAL or hit.id_kind for hit in hits):
        return True
    return max((p for t, p in probs.items() if t in CRITICAL), default=0.0) >= hint_cutoff


def cheap_agrees(label: DocType, hits: Sequence[SignHit], probs: Mapping[DocType, float]) -> bool:
    """Whether one of the two cheap checks names the same type as `label`.

    The small model agrees when `label` is its first choice. The signs agree when their verdict
    is `label`, or when no strong sign names another type and some sign, weak or strong, is of
    that type. Identity and address count as one type here: an ID's role is decided separately."""
    def same(other: DocType | None) -> bool:
        return other is not None and (other == label or (other in KYC_FAMILY and label in KYC_FAMILY))

    if probs and same(max(probs, key=probs.get)):
        return True
    sign_type, conflict = sign_verdict(hits)
    if same(sign_type):
        return True
    if sign_type is not None or conflict:
        return False                       # the signs name another type, or contradict each other
    is_an_id = label in KYC_FAMILY and any(hit.id_kind for hit in hits)
    return is_an_id or any(same(hit.doc_type) for hit in hits)
