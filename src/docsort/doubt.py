"""The doubt router: what happens to a file the cheap checks cannot settle.

The file is first judged from its first look. While it is unsure, the router works
out why and gives it the matching second look, then judges it again:

    several_parts   an email with more than one attachment: each attachment is judged
    cant_read       a picture that gave few words and no sign: page one is read again, sharper
    wrapper         page one looks like a sheet in front of the document: the next pages are read
    id_document     an Aadhaar, licence or passport: the identity-or-address rule decides, later
    other           the LLM is asked, on trimmed text with long numbers blanked

A file gets at most three second looks and stops once it has cost Rs. 0.10. What
is still unsure then goes to a person, with the reason.

An LLM answer is not taken on trust. `llm_verdict` holds the rule: unless the LLM
met the accept target in the pilot, one of the cheap checks must name the same type."""
import time
from dataclasses import replace
from typing import Mapping, Sequence

from docsort.bucket import Bucket, InventoryRow
from docsort.cutoffs import NEVER
from docsort.decide import (Cutoffs, Decision, cheap_agrees, cheap_decision, critical_hint, most_critical)
from docsort.dial import Level
from docsort.fixes import (looks_like_a_wrapper, needs_reread, next_pages, open_attachments, sharper_reread,
                           strong_reread)
from docsort.idrole import FIXED_ROLE, folder_of, resolve_roles
from docsort.llm import ANSWER_TOKENS, LLM, LLMAnswer, ask, mask_numbers, trim_to_tokens
from docsort.meter import CostMeter
from docsort.opener import Lane
from docsort.pilot import THOROUGH_PAGES, THOROUGH_TOKENS, PilotResult
from docsort.reader import CachedReader
from docsort.results import FileResult
from docsort.runner import PREP_VERSION, Evidence, SecondsCache
from docsort.signs import SignHit, find_signs, id_kinds, sign_verdict
from docsort.taxonomy import CRITICAL, KYC_FAMILY, DocType

MAX_FIXES = 3            # second looks one file may get (design section 5)
SPEND_CAP = 0.10         # rupees one file may cost before it goes to a person
_QUESTION_TOKENS = 400   # the question around the text, for estimating what a call will cost; the bill uses the real count


def diagnose(found: Evidence, decision: Decision, hits: Sequence[SignHit], reread_below: int,
             tried: frozenset[str] | set[str] = frozenset()) -> str:
    """Why the file is unsure: the first of several_parts, id_document, cant_read, wrapper, other
    that applies and has not been tried."""
    if found.container == "eml" and found.parts > 1 and "several_parts" not in tried:
        return "several_parts"
    if decision.reasons == ("id_document",):
        return "id_document"                       # a recognised ID needs no better read
    if "cant_read" not in tried and needs_reread(found, hits, reread_below):
        return "cant_read"
    if "wrapper" not in tried and looks_like_a_wrapper(found):
        return "wrapper"
    return "other"


def llm_verdict(answer: LLMAnswer, hits: Sequence[SignHit], probs: Mapping[DocType, float],
                llm_meets_target: bool, hint_cutoff: float = NEVER,
                deeper_done: bool = False) -> tuple[DocType | None, str]:
    """(label, outcome) for one LLM answer. The outcome is "accepted", "llm_failed", "unsure",
    "deeper" (the LLM was unsure: a deeper call may help) or "deeper_hint" (it named a
    non-critical type against a hint of a critical one: a deeper call must confirm it).

    `llm_meets_target` says whether the LLM alone met the accept target in the pilot.
    `deeper_done` says the deeper call has been made, or cannot be: no further call is asked for."""
    if answer.failed:
        return None, "llm_failed"                                              # rule 1
    if answer.unsure or answer.label is None:
        return (None, "unsure") if deeper_done else (None, "deeper")           # rule 2
    label = answer.label
    if label not in KYC_FAMILY and any(hit.validated and hit.id_kind for hit in hits):
        return None, "unsure"                      # rule 3: a number with a right check digit says it is an ID
    agrees = cheap_agrees(label, hits, probs)
    if label not in CRITICAL and critical_hint(hits, probs, hint_cutoff):      # rule 4
        if not deeper_done:
            return label, "deeper_hint"
        # The same answer after the deeper call stands only with a cheap check behind it, and
        # "none of the 15" never stands against a hint of a critical type (rule 6).
        return (label, "accepted") if agrees and label is not DocType.NONE else (None, "unsure")
    if label is DocType.NONE:
        # Rule 6. "None of the 15" stands only on a sign of an off-list document. The small model
        # saying "none" too is not evidence: both say it of any page too poorly read to tell.
        return (label, "accepted") if sign_verdict(hits)[0] is DocType.NONE else (None, "unsure")
    return (label, "accepted") if llm_meets_target or agrees else (None, "unsure")     # rule 5


def _llm_estimate(limit: int, meter: CostMeter) -> float:
    """About what one call at `limit` tokens of text will cost."""
    return (limit + _QUESTION_TOKENS) * meter.rates.token_in + ANSWER_TOKENS * meter.rates.token_out


class _File:
    """One file on its way through the router: the text in hand and what has been tried."""

    def __init__(self, row: InventoryRow, found: Evidence, bucket: Bucket, reader: CachedReader, llm: LLM,
                 pilot: PilotResult, level: Level, meter: CostMeter, timings: SecondsCache | None,
                 strong: CachedReader | None = None) -> None:
        self.row, self.found, self.bucket, self.reader, self.llm = row, found, bucket, reader, llm
        self.pilot, self.level, self.meter, self.timings, self.strong = pilot, level, meter, timings, strong
        self.text = found.text
        self.fixes: list[str] = []         # what was done, for the report
        self.used = 0                      # second looks used, of the three a file may have
        self.tried: set[str] = set()
        self.pages_read = False
        _, self.ordinary = pilot.cutoffs_for(level.accept_target)
        _, self.critical = pilot.cutoffs_for(level.critical_target)
        self.limit = min(level.llm_limit, pilot.llm_limit) if pilot.llm_limit else level.llm_limit

    # ---- bookkeeping
    def spent(self) -> float:
        return self.meter.spent_on(self.row.key)

    def may_fix(self, expected_cost: float = 0.0) -> bool:
        return self.used < MAX_FIXES and self.spent() + expected_cost < SPEND_CAP

    def looked(self, name: str) -> None:
        self.fixes.append(name)
        self.used += 1

    def result(self, label: DocType | None, outcome: str, reason: str | None = None,
               detail: tuple[str, ...] = (), decided_by: str | None = None) -> FileResult:
        return FileResult(self.row.key, label, outcome, reason, self.found.lane.value, self.found.real_format,
                          self.spent(), (), detail, decided_by, tuple(self.fixes))

    def review(self, reason: str, detail: tuple[str, ...] = ()) -> FileResult:
        return self.result(None, "review", reason, detail)

    def waits_for_its_role(self, kind: str) -> FileResult:
        return self.result(None, "review", "id_document", (kind,))

    # ---- the cheap decision, with the level's cut-offs
    def decide(self, text: str) -> tuple[Decision, list[SignHit], dict[DocType, float]]:
        with self.meter.timed_cpu("decide", self.row.key):
            hits = find_signs(text)
            probs = self.pilot.model.predict_proba(text) if self.pilot.model is not None else {}
            decision = cheap_decision(hits, probs, self.ordinary)
            if decision.accepted and decision.doc_type in CRITICAL \
                    and max(probs.values(), default=0.0) < self.critical.accept:
                decision = Decision(False, None, ("below_cutoff",))      # a critical label has its own, stricter target
        return decision, hits, probs

    # ---- second looks
    def reread(self, hits: Sequence[SignHit]) -> None:
        self.tried.add("cant_read")
        self.looked("reread")
        self._take(lambda data: sharper_reread(data, self.row.checksum, self.reader, self.meter, self.row.key,
                                               self.timings))
        # Second stage, when the dial is open and there is still no sign to go on: the stronger,
        # slower reader. Both stages are one second look.
        if self.strong is not None and self.level.reread_any and self.spent() < SPEND_CAP \
                and not any(hit.strong for hit in find_signs(self.text)):
            self.fixes.append("strong")
            self._take(lambda data: strong_reread(data, self.row.checksum, self.strong, self.meter, self.row.key,
                                                  self.timings))

    def _take(self, read_again) -> None:
        """Reads page one again and keeps the new reading if it shows a sign or more words."""
        try:
            again = read_again(self.bucket.held(self.row.key))
        except Exception:
            return                                   # no OCR to be had: the reading in hand stands
        if again is None:
            return
        found_a_sign = any(hit.strong for hit in find_signs(again.text))
        if found_a_sign or len(again.text.split()) > len(self.text.split()):
            self.text = again.text

    def read_on(self) -> None:
        self.tried.add("wrapper")
        self.looked("pages")
        self.text = self.with_next_pages()

    def with_next_pages(self) -> str:
        """The text in hand, with the next pages added if they have not been read yet."""
        if self.pages_read or (self.found.page_count or 1) < 2:
            return self.text
        self.pages_read = True
        try:
            more = next_pages(self.bucket.held(self.row.key), self.row.checksum, self.reader, self.meter,
                              self.row.key, THOROUGH_PAGES, self.timings)
        except Exception:
            more = ""
        return f"{self.text}\n\n{more}" if more.strip() else self.text

    # ---- the LLM
    def llm_allowed(self, hits: Sequence[SignHit], probs: Mapping[DocType, float]) -> bool:
        return self.level.llm_for_all or critical_hint(hits, probs, self.ordinary.critical_hint)

    def ask_llm(self, text: str, decision: Decision, hits: Sequence[SignHit],
                probs: dict[DocType, float]) -> FileResult | tuple[DocType, str]:
        """Asks the LLM and applies the accept rule. Returns the label and how it was decided,
        or the result that sends the file to a person."""
        candidates = _candidates(decision, hits, probs)
        self.looked("llm")
        answer = ask(self.llm, text, self.limit, self.meter, self.row.key, "llm", candidates)
        meets = self.pilot.llm_meets(self._target(answer.label), self.limit)
        label, outcome = llm_verdict(answer, hits, probs, meets, self.ordinary.critical_hint)
        if outcome in ("deeper", "deeper_hint"):
            deeper_text = None
            wanted_more = self.level.deeper_call
            if wanted_more and self.may_fix(_llm_estimate(THOROUGH_TOKENS, self.meter)):
                longer = self.with_next_pages()
                shown = trim_to_tokens(mask_numbers(text), self.limit)
                if trim_to_tokens(mask_numbers(longer), THOROUGH_TOKENS) != shown:
                    deeper_text = longer                     # there is more to show than the first call saw
                wanted_more = deeper_text is not None
            elif wanted_more:
                return self.review("spend_cap", decision.reasons)     # a deeper call was due and could not be had
            if deeper_text is not None:
                if outcome == "deeper_hint":
                    hinted = [hit.doc_type for hit in hits if hit.doc_type in CRITICAL]
                    candidates = tuple(dict.fromkeys([answer.label, *hinted, *candidates]))
                self.looked("deeper")
                hits, probs = find_signs(deeper_text), self._probs(deeper_text)
                answer = ask(self.llm, deeper_text, THOROUGH_TOKENS, self.meter, self.row.key, "llm:deeper", candidates)
                meets = self.pilot.llm_meets(self._target(answer.label), THOROUGH_TOKENS)
            label, outcome = llm_verdict(answer, hits, probs, meets, self.ordinary.critical_hint, deeper_done=True)
        if outcome != "accepted" or label is None:
            return self.review(outcome, decision.reasons)
        if label in KYC_FAMILY:
            named_by_signs = sign_verdict(hits)[0]
            if named_by_signs in KYC_FAMILY:
                # A PAN's or a voter ID's own wording names its role; the LLM confirmed it is an ID.
                return named_by_signs, "llm" if meets else "llm+check"
            kinds = id_kinds(hits)
            return self.waits_for_its_role(kinds[0] if kinds else (answer.id_kind or "unknown"))
        return label, "llm" if meets else "llm+check"

    def _target(self, label: DocType | None) -> float:
        return self.level.critical_target if label in CRITICAL else self.level.accept_target

    def _probs(self, text: str) -> dict[DocType, float]:
        return self.pilot.model.predict_proba(text) if self.pilot.model is not None else {}


def _candidates(decision: Decision, hits: Sequence[SignHit], probs: Mapping[DocType, float]) -> tuple[DocType, ...]:
    """The types to name to the LLM when the signs and the small model name different ones."""
    if "disagree" not in decision.reasons and "conflicting_sign" not in decision.reasons:
        return ()
    named = [hit.doc_type for hit in hits if hit.strong and hit.doc_type is not None]
    if probs:
        named.append(max(probs, key=probs.get))
    return tuple(dict.fromkeys(named))


def _judge_attachments(file: _File) -> FileResult:
    """An email with several attachments: each is judged, and the most critical type names the file."""
    file.tried.add("several_parts")
    file.looked("attachments")
    start = time.perf_counter()
    try:
        parts = open_attachments(file.bucket.held(file.row.key))
    except Exception:
        parts = []
    opening = time.perf_counter() - start
    if file.timings is not None:
        opening = file.timings.remember(f"attachments:{file.row.checksum}:{PREP_VERSION}", opening)
    file.meter.cpu("fix:attachments", opening, file.row.key)       # opening each attachment is work, and is billed
    if not parts:
        return file.review("several_parts")
    types: list[DocType] = []
    for position, (name, _, opened) in enumerate(parts):
        if file.spent() >= SPEND_CAP:
            return file.review("spend_cap")
        if position == 0:
            text = file.found.text                   # the first look read this one already
        elif opened.lane is Lane.TEXT:
            text = opened.text
        else:
            try:
                read = file.reader.read(opened.first_page_png, langs="auto",
                                        cache_key=f"{file.row.checksum}:a{position}:p0:prep{PREP_VERSION}")
            except Exception:
                return file.review("several_parts")
            file.meter.cpu("fix:attachments", read.seconds, file.row.key)
            text = read.text
        decision, hits, probs = file.decide(text)
        if decision.accepted:
            types.append(decision.doc_type)
            continue
        kind = decision.id_kind if decision.reasons == ("id_document",) else None
        if kind is None:
            if not (file.llm_allowed(hits, probs) and file.spent() + _llm_estimate(file.limit, file.meter) < SPEND_CAP):
                return file.review("several_parts")
            answer = ask(file.llm, text, file.limit, file.meter, file.row.key, "llm", _candidates(decision, hits, probs))
            meets = file.pilot.llm_meets(file._target(answer.label), file.limit)
            label, outcome = llm_verdict(answer, hits, probs, meets, file.ordinary.critical_hint, deeper_done=True)
            if outcome != "accepted" or label is None:
                return file.review("several_parts")
            if label not in KYC_FAMILY:
                types.append(label)
                continue
            kind = (id_kinds(hits) or (answer.id_kind or "unknown",))[0]
        # An ID among the attachments: its role comes from the attachment's name, its side, then the default.
        place = f"{folder_of(file.row.key) or 'mail'}/{name}"
        types.append(resolve_roles({place: (kind, text)}, {}, file.pilot.id_defaults)[place][0])
    return file.result(most_critical(types), "accepted", None, tuple(str(int(t)) for t in types), "attachments")


def settle(row: InventoryRow, found: Evidence, bucket: Bucket, reader: CachedReader, llm: LLM,
           pilot: PilotResult, level: Level, meter: CostMeter, timings: SecondsCache | None = None,
           spend_more: bool = True, strong: CachedReader | None = None) -> FileResult:
    """Settles one file that has had its first look, or sends it to a person with the reason.

    `spend_more=False` is for when the money left covers only the cheapest path: what the cheap
    checks cannot settle then goes to a person with reason "budget"."""
    file = _File(row, found, bucket, reader, llm, pilot, level, meter, timings, strong)
    if found.reason is not None:
        return file.review(found.reason)
    if pilot.model is None:
        return file.review("no_model")
    while True:
        decision, hits, probs = file.decide(file.text)
        current = replace(found, text=file.text)
        # With the dial at its two open levels any unsettled picture is read again; tighter, only
        # one with fewer words than the pilot found on pictures the cheap checks settled.
        reread_below = 10 ** 9 if level.reread_any else pilot.reread_below
        why = diagnose(current, decision, hits, reread_below, file.tried)
        if decision.accepted and why != "several_parts":
            if level.second_looks and pilot.llm_meets(file._target(decision.doc_type), file.limit) \
                    and spend_more and file.may_fix(_llm_estimate(file.limit, meter)):
                # Well under budget, and the LLM is at least as good as the label it checks.
                file.looked("second_look")
                second = ask(llm, file.text, file.limit, meter, row.key, "llm:second_look")
                if not second.failed and not second.unsure and second.label != decision.doc_type:
                    return file.review("second_look")
            return file.result(decision.doc_type, "accepted", decided_by="cheap")
        if why == "id_document":
            return file.waits_for_its_role(decision.id_kind or "unknown")
        if not spend_more:
            return file.review("budget", decision.reasons)
        if file.spent() >= SPEND_CAP or file.used >= MAX_FIXES:
            return file.review("spend_cap", decision.reasons)
        if why == "several_parts":
            return _judge_attachments(file)
        if why == "cant_read":
            file.reread(hits)
            continue
        if why == "wrapper":
            file.read_on()
            continue
        if not file.llm_allowed(hits, probs):
            return file.review("budget", decision.reasons)
        if not file.may_fix(_llm_estimate(file.limit, meter)):
            return file.review("spend_cap", decision.reasons)
        answered = file.ask_llm(file.text, decision, hits, probs)
        if isinstance(answered, FileResult):
            return answered
        label, decided_by = answered
        return file.result(label, "accepted", decided_by=decided_by)
