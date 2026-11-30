"""The pilot: a random sample of the bucket, treated thoroughly before the run.

Every pilot file is read past page one and labelled by the LLM on a long passage.
A person labels a random share of the files too. From that the pilot gives the
small model its training set, measures how far the LLM's labels can be trusted,
and computes every cut-off the run uses (`cutoffs.py` holds the rules).

The LLM is asked first about the files a person labelled. Only if its labels there
meet the accept target is it asked about the rest, and only then does the small
model learn from its labels; otherwise the model learns from the person's labels
alone. Measured on development files, a small model taught by a weak LLM copied
its mistakes: the two then agreed on wrong labels a third of the time.

A person's label always replaces the LLM's. Cut-offs are computed against
person-given labels only, with the small model's confidence for each file taken
from a model that did not learn from it, so a mistake of the LLM cannot certify
itself."""
import random
import time
from dataclasses import dataclass, field
from typing import Mapping, Sequence

from docsort import cutoffs as rules
from docsort.bucket import Bucket, InventoryRow
from docsort.decide import Cutoffs, cheap_agrees, cheap_decision
from docsort.evidence import EvidenceStore
from docsort.fixes import looks_like_a_wrapper, next_pages
from docsort.idrole import defaults_from_pilot
from docsort.llm import LLM, LLMAnswer, ask
from docsort.meter import CostMeter
from docsort.metrics import wilson_interval
from docsort.model import SmallModel
from docsort.opener import Lane
from docsort.reader import CachedReader
from docsort.runner import Evidence, SecondsCache, gather_evidence
from docsort.signs import SignHit, find_signs, id_kinds, sign_verdict
from docsort.taxonomy import CRITICAL, KYC_FAMILY, DocType

TARGETS = (0.95, 0.97, 0.98, 0.99)     # the accept targets the budget dial's levels use
DEFAULT_TARGET = 0.97                  # the default level's target for an ordinary type
THOROUGH_TOKENS = 1200                 # the long passage a pilot file, or a spot-checked file, sends
THOROUGH_PAGES = 2                     # pages read after the first
LIMITS = (300, 600, THOROUGH_TOKENS)   # text limits the LLM is measured at
DEFAULT_LIMIT = 600                    # the default level's text limit
FOLDS = 5


@dataclass(frozen=True)
class PilotResult:
    model: SmallModel | None
    cutoffs: dict[float, Cutoffs]                 # by accept target; `NEVER` where the pilot cannot certify the target
    reread_below: int                             # a picture with fewer words than this is read again
    llm_limit: int                                # the smallest text limit at which the LLM was as good as at the largest
    llm_right: int                                # the LLM's long-passage label against a person's, files a person labelled
    llm_asked: int
    id_defaults: dict[str, DocType]               # the usual role of each ID kind that can be either proof
    page_one_disagreement: float                  # share of longer files the LLM labels differently from page one alone
    trained_on: frozenset[str]
    labels: dict[str, DocType]                    # the label each pilot file was given: a person's, else the LLM's
    person_keys: frozenset[str] = frozenset()     # files a person labelled
    accuracy_by_limit: dict[int, tuple[int, int]] = field(default_factory=dict)
    #   ^ on person-labelled files the cheap step could not settle: text limit -> (LLM right, LLM asked)
    agree_right: int = 0                          # of those, where the LLM and a cheap check named the same type
    agree_asked: int = 0
    scored: int = 0                               # person-labelled files where signs and model agreed: the cut-offs' basis
    critical_missed: int = 0                      # of those, critical files the cheap step called something else
    files: int = 0                                # pilot files in all
    llm_labels_used: bool = False                 # whether the LLM met the target, so that its labels were learned from

    def cutoffs_for(self, target: float) -> tuple[float, Cutoffs]:
        """(target used, cut-offs). A target the pilot could not certify borrows the highest it could."""
        used, accept = rules.nearest_certified({t: c.accept for t, c in self.cutoffs.items()}, target)
        hint = next(iter(self.cutoffs.values())).critical_hint if self.cutoffs else rules.NEVER
        return used, Cutoffs(accept, hint)

    def llm_meets(self, target: float, limit: int) -> bool:
        """Whether the LLM alone met `target` on files like the ones it is asked about in the run,
        at the largest measured text limit that is not above `limit`. Judged at the cautious end
        of the measurement's range."""
        measured = [at for at in self.accuracy_by_limit if at <= limit]
        if not measured:
            return False
        right, asked = self.accuracy_by_limit[max(measured)]
        return asked > 0 and wilson_interval(right, asked)[0] >= target


def _usable(found: Evidence) -> bool:
    """Whether a file's first look gives text that stands for the whole file."""
    several = found.container == "eml" and found.parts > 1      # read from one attachment, labelled by all
    return found.reason is None and bool(found.text.strip()) and not several


def _same(answer: DocType | None, truth: DocType) -> bool:
    """Identity and address count as one family: the role of an ID is decided by its own rule."""
    return answer is not None and (answer == truth or (answer in KYC_FAMILY and truth in KYC_FAMILY))


def thorough_text(row: InventoryRow, found: Evidence, bucket: Bucket, reader: CachedReader, meter: CostMeter,
                  step_prefix: str, timings: SecondsCache | None = None) -> str:
    """Page one and the next pages of a file that has been read once already."""
    if found.reason is not None:
        return ""
    text = found.text
    if (found.page_count or 1) > 1:
        try:
            more = next_pages(bucket.held(row.key), row.checksum, reader, meter, row.key, THOROUGH_PAGES,
                              timings, step=step_prefix + "fix:pages")
        except Exception:                    # no OCR for a later page, or a page that will not open
            more = ""
        if more.strip():
            text = f"{text}\n\n{more}"
    return text


def _thorough(row: InventoryRow, found: Evidence, bucket: Bucket, reader: CachedReader, llm: LLM,
              meter: CostMeter, step_prefix: str, timings: SecondsCache | None) -> tuple[LLMAnswer | None, str]:
    text = thorough_text(row, found, bucket, reader, meter, step_prefix, timings)
    if not text.strip():
        return None, text
    return ask(llm, text, THOROUGH_TOKENS, meter, row.key, step=step_prefix + "llm"), text


def thorough_label(row: InventoryRow, found: Evidence, bucket: Bucket, reader: CachedReader, llm: LLM,
                   meter: CostMeter, step_prefix: str,
                   timings: SecondsCache | None = None) -> tuple[DocType | None, str]:
    """(the LLM's label on a long passage, the passage). The label is None when the LLM was unsure,
    could not be asked, or the file gave no text. Used by the pilot and by spot-checks."""
    answer, text = _thorough(row, found, bucket, reader, llm, meter, step_prefix, timings)
    label = None if answer is None or answer.failed or answer.unsure else answer.label
    return label, text


def _agreed(hits: Sequence[SignHit], probs: Mapping[DocType, float]) -> tuple[DocType | None, float]:
    """(type, confidence) when the signs and the small model name the same type; (None, 0) otherwise."""
    sign_type, conflict = sign_verdict(hits)
    if sign_type is None or conflict or not probs:
        return None, 0.0
    top, confidence = max(probs.items(), key=lambda item: item[1])
    return (top, confidence) if top == sign_type else (None, 0.0)


def _cross_validated(keys: Sequence[str], texts: Mapping[str, str], labels: Mapping[str, DocType],
                     seed: int) -> dict[str, dict[DocType, float]]:
    """The small model's confidences for each file, from a model trained on the other folds."""
    order = sorted(keys)
    random.Random(seed).shuffle(order)
    out: dict[str, dict[DocType, float]] = {}
    for fold in range(FOLDS):
        held_out = order[fold::FOLDS]
        rest = [key for key in order if key not in set(held_out)]
        if not held_out or len({labels[key] for key in rest}) < 2:
            continue
        model = SmallModel(seed=seed).fit([texts[key] for key in rest], [labels[key] for key in rest])
        out.update(zip(held_out, model.predict_proba_many([texts[key] for key in held_out])))
    return out


def run_pilot(bucket: Bucket, rows: Sequence[InventoryRow], reader: CachedReader, llm: LLM,
              person: Mapping[str, DocType], meter: CostMeter, store: EvidenceStore | None = None,
              seed: int = 7, person_share: float = 0.5, exclude: frozenset[str] = frozenset(),
              timings: SecondsCache | None = None) -> PilotResult:
    """Treats every pilot file thoroughly and works out what the run needs to know.

    `person` stands in for a person: it holds true labels, and only a random `person_share`
    of the pilot files is ever looked up in it. `exclude` is a test device: files whose
    layout must stay unseen are read but neither labelled nor learned from."""
    rows = sorted(rows, key=lambda row: row.key)
    person_keys = frozenset(random.Random(seed).sample([row.key for row in rows], round(person_share * len(rows))))

    evidence: dict[str, Evidence] = {}
    passage: dict[str, str] = {}                  # page one and the next pages
    long_answer: dict[str, LLMAnswer] = {}        # the LLM on the long passage

    def ask_about(keys: Sequence[str]) -> None:
        for key in keys:
            if passage[key].strip():
                answer = ask(llm, passage[key], THOROUGH_TOKENS, meter, key, step="pilot:llm")
                if not answer.failed:
                    long_answer[key] = answer

    for row in rows:
        found = gather_evidence(bucket, row, reader, meter, "pilot:", timings, store)
        evidence[row.key] = found
        if row.key not in exclude and _usable(found):
            passage[row.key] = thorough_text(row, found, bucket, reader, meter, "pilot:", timings)
    # The LLM is checked against the person first. Its labels for the other files are wanted only
    # if they can be trusted as much as an accepted label must be.
    with_a_person = [key for key in sorted(passage) if key in person_keys]
    ask_about(with_a_person)
    llm_asked = sum(1 for key in with_a_person if key in long_answer)
    llm_right = sum(1 for key in with_a_person if key in long_answer
                    and _same(None if long_answer[key].unsure else long_answer[key].label, person[key]))
    llm_labels_used = llm_asked > 0 and wilson_interval(llm_right, llm_asked)[0] >= DEFAULT_TARGET
    if llm_labels_used:
        ask_about([key for key in sorted(passage) if key not in person_keys])

    labels: dict[str, DocType] = {}
    for key in passage:
        if key in person_keys:
            labels[key] = person[key]
        elif key in long_answer and not long_answer[key].unsure and long_answer[key].label is not None:
            labels[key] = long_answer[key].label
    # What the small model learns from is what it will be asked about: page one, or page one with
    # the pages behind it where page one looks like a wrapper.
    learn_text = {key: passage[key] if looks_like_a_wrapper(evidence[key]) else evidence[key].text for key in labels}
    trained_on = frozenset(labels)
    looked_at = [key for key in sorted(labels) if key in person_keys]     # files with a person's label and text

    start = time.perf_counter()
    confidences = _cross_validated(sorted(labels), learn_text, labels, seed)
    signs = {key: find_signs(learn_text[key]) for key in labels}
    scored: list[tuple[float, bool]] = []
    missed: list[float] = []
    for key in looked_at:
        if key not in confidences:
            continue
        agreed, confidence = _agreed(signs[key], confidences[key])
        if agreed is None:
            continue
        scored.append((confidence, agreed == person[key]))
        if person[key] in CRITICAL and agreed not in CRITICAL:
            missed.append(max((p for t, p in confidences[key].items() if t in CRITICAL), default=0.0))
    hint = rules.hint_cutoff(missed)
    by_target = {target: Cutoffs(rules.accept_cutoff(scored, target), hint) for target in TARGETS}
    words_on_settled_pictures = [len(evidence[key].text.split()) for key in sorted(labels)
                                 if evidence[key].lane is Lane.PICTURE and key in confidences
                                 and _agreed(signs[key], confidences[key])[0] is not None]
    meter.cpu("pilot:cutoffs", time.perf_counter() - start)

    # The LLM is asked, in the run, about files the cheap step cannot settle. Its accuracy is
    # measured on pilot files of that kind, at each text limit, against the person's label.
    _, default_cutoffs = PilotResult(None, by_target, 0, 0, 0, 0, {}, 0.0, frozenset(), {}).cutoffs_for(DEFAULT_TARGET)
    unsettled = []
    for key in looked_at:
        decision = cheap_decision(signs[key], confidences.get(key, {}), default_cutoffs)
        if not decision.accepted and decision.reasons != ("id_document",):
            unsettled.append(key)
    by_limit: dict[int, tuple[int, int]] = {}
    answer_at: dict[tuple[str, int], LLMAnswer] = {}
    for limit in LIMITS:
        right = asked = 0
        for key in unsettled:
            answer = long_answer.get(key) if limit == THOROUGH_TOKENS else \
                ask(llm, passage[key], limit, meter, key, step="pilot:llm")
            if answer is None or answer.failed:
                continue
            answer_at[(key, limit)] = answer
            asked += 1
            right += _same(None if answer.unsure else answer.label, person[key])
        if asked:
            by_limit[limit] = (right, asked)
    llm_limit = rules.llm_text_limit({at: r / n for at, (r, n) in by_limit.items()}) if by_limit else THOROUGH_TOKENS

    # How often the LLM and one cheap check, naming the same type, were right.
    agree_right = agree_asked = 0
    for key in unsettled:
        answer = answer_at.get((key, DEFAULT_LIMIT))
        if answer is None or answer.unsure or answer.label is None:
            continue
        if cheap_agrees(answer.label, signs[key], confidences.get(key, {})):
            agree_asked += 1
            agree_right += _same(answer.label, person[key])

    # The page-one rule, checked: does a longer file get the same label from its first page alone?
    longer = [key for key in looked_at if key in long_answer and passage[key] != evidence[key].text]
    differ = 0
    for key in longer:
        first = ask(llm, evidence[key].text, THOROUGH_TOKENS, meter, key, step="pilot:llm")
        differ += (first.unsure, first.label) != (long_answer[key].unsure, long_answer[key].label)

    id_pairs = [(id_kinds(signs[key])[0], person[key]) for key in looked_at
                if person[key] in KYC_FAMILY and id_kinds(signs[key])]

    model = None
    if len(set(labels.values())) >= 2:
        start = time.perf_counter()
        keys = sorted(labels)
        model = SmallModel(seed=seed).fit([learn_text[key] for key in keys], [labels[key] for key in keys])
        meter.cpu("pilot:train", time.perf_counter() - start)

    return PilotResult(
        model=model, cutoffs=by_target, reread_below=rules.reread_below(words_on_settled_pictures),
        llm_limit=llm_limit, llm_right=llm_right, llm_asked=llm_asked,
        id_defaults=defaults_from_pilot(id_pairs),
        page_one_disagreement=differ / len(longer) if longer else 0.0,
        trained_on=trained_on if model is not None else frozenset(), labels=labels,
        person_keys=person_keys, accuracy_by_limit=by_limit, agree_right=agree_right, agree_asked=agree_asked,
        scored=len(scored), critical_missed=len(missed), files=len(rows), llm_labels_used=llm_labels_used)
