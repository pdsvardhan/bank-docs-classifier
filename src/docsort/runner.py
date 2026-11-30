"""Stage 0 and the slice run: inventory, pilot, then every file through the cheap decision.

In this plan a file the cheap decision cannot settle goes to review. The fixes
and the LLM that rescue such files arrive in a later plan."""
import json
import random
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping, Sequence

from docsort.bucket import Bucket, InventoryRow
from docsort.decide import Cutoffs, cheap_decision
from docsort.evidence import EvidenceStore
from docsort.meter import CostMeter
from docsort.model import SmallModel
from docsort.opener import Lane, open_file
from docsort.reader import CachedReader, ReaderUnavailable
from docsort.results import FileResult
from docsort.signs import find_signs
from docsort.taxonomy import DocType

TINY_BYTES = 1024      # files smaller than this are set aside without being opened
PREP_VERSION = "3"     # bump when the picture handed to OCR changes; older saved readings are then ignored


@dataclass(frozen=True)
class Stage0:
    order: tuple[InventoryRow, ...]    # one row per distinct checksum, shuffled
    copies: dict[str, str]             # key of a copy -> key of the row that represents it
    set_aside: tuple[str, ...]         # keys under 1,024 bytes


@dataclass(frozen=True)
class Evidence:
    key: str
    lane: Lane
    real_format: str
    text: str                          # extracted or OCR text; "" when there is none
    quality: float | None              # OCR quality; None in the text lane
    reason: str | None                 # why there is no text: a cannot-open reason, "reader_unavailable" or "error"
    page_count: int | None = None
    parts: int = 1                     # attachments of an email, pages of a PDF, pictures in an Office file
    script: str | None = None          # what OCR detected; None in the text lane
    langs: str | None = None           # the OCR languages used
    container: str | None = None       # "eml" when the evidence came from inside an email


@dataclass(frozen=True)
class RunOutput:
    results: tuple[FileResult, ...]    # one per scored file; never a pilot file or a copy of one
    pilot_keys: frozenset[str]         # pilot files and their exact copies
    model: SmallModel | None           # None when the pilot could not train one
    plan: Stage0
    evidence: Mapping[str, Evidence]   # by key of each distinct file, pilot and run alike
    trained_on: frozenset[str] = frozenset()      # pilot files the small model learned from
    excluded: frozenset[str] = frozenset()        # pilot files kept out of training (held-out layouts)


class SecondsCache:
    """Remembers measured seconds, so a later run bills the same time for the same file."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._seconds: dict[str, float] = {}
        if self.path.exists():
            self._seconds = json.loads(self.path.read_text(encoding="utf-8"))

    def remember(self, key: str, seconds: float) -> float:
        """The seconds first measured for `key`; `seconds` itself when this is the first time."""
        return self._seconds.setdefault(key, seconds)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._seconds), encoding="utf-8")


def split_pilot(rows: Sequence[InventoryRow], share: float = 0.25,
                seed: int = 7) -> tuple[list[InventoryRow], list[InventoryRow]]:
    """(pilot, run): a seeded random `share` of the rows, and the rest."""
    ordered = sorted(rows, key=lambda row: row.key)
    picked = set(random.Random(seed).sample(range(len(ordered)), round(share * len(ordered))))
    pilot = [row for i, row in enumerate(ordered) if i in picked]
    rest = [row for i, row in enumerate(ordered) if i not in picked]
    return pilot, rest


def stage0(rows: Sequence[InventoryRow], seed: int = 7) -> Stage0:
    """Works from the inventory alone: no file is read, so nothing is billed."""
    set_aside = tuple(row.key for row in rows if row.size < TINY_BYTES)
    first_with: dict[str, InventoryRow] = {}
    copies: dict[str, str] = {}
    for row in sorted((r for r in rows if r.size >= TINY_BYTES), key=lambda r: r.key):
        if row.checksum in first_with:
            copies[row.key] = first_with[row.checksum].key
        else:
            first_with[row.checksum] = row
    order = list(first_with.values())
    random.Random(seed).shuffle(order)
    return Stage0(tuple(order), copies, set_aside)


def plan_run(rows: Sequence[InventoryRow], share: float = 0.25,
             seed: int = 7) -> tuple[Stage0, list[InventoryRow], list[InventoryRow]]:
    """(plan, pilot, run). Exact copies are grouped first, then the pilot is drawn
    among distinct files, so no scored file is a copy of a file the model learned from."""
    plan = stage0(rows, seed)
    pilot, _ = split_pilot(plan.order, share, seed)
    pilot_keys = {row.key for row in pilot}
    run = [row for row in plan.order if row.key not in pilot_keys]     # keeps the shuffled order
    return plan, pilot, run


def ocr_cache_key(checksum: str) -> str:
    """The OCR cache key for page one of a file; shared with the warm-up."""
    return f"{checksum}:p0:prep{PREP_VERSION}"


def gather_evidence(bucket: Bucket, row: InventoryRow, reader: CachedReader, meter: CostMeter,
                    step_prefix: str = "", timings: SecondsCache | None = None,
                    store: EvidenceStore | None = None) -> Evidence:
    """Reads the file once, opens it, and reads page one of a picture with OCR.

    Whatever goes wrong with one file becomes a reason on that file; it never stops the run.
    With a `store`, a file whose evidence an earlier run kept is not opened: its read and
    the seconds first measured for it are billed again, so the rerun costs the same."""
    if store is not None:
        kept = store.get(row.checksum)
        if kept is not None:
            bucket.bill_read(row.key, step=step_prefix + "read")
            meter.cpu(step_prefix + "open", kept.open_seconds, row.key)
            if kept.ocr_seconds is not None:
                meter.cpu(step_prefix + "ocr", kept.ocr_seconds, row.key)
            return replace(kept.found, key=row.key)
    found, open_seconds, ocr_seconds = _gather(bucket, row, reader, meter, step_prefix, timings)
    # A missing OCR program or a crash is not a fact about the file, so it is not kept.
    if store is not None and found.reason not in ("reader_unavailable", "error"):
        store.put(row.checksum, found, open_seconds, ocr_seconds)
    return found


def _gather(bucket: Bucket, row: InventoryRow, reader: CachedReader, meter: CostMeter, step_prefix: str,
            timings: SecondsCache | None) -> tuple[Evidence, float, float | None]:
    """(evidence, seconds billed for opening, seconds billed for OCR or None)."""
    data = bucket.read(row.key, step=step_prefix + "read")
    start = time.perf_counter()
    try:
        opened = open_file(data)
    except Exception:
        seconds = time.perf_counter() - start
        meter.cpu(step_prefix + "open", seconds, row.key)
        return Evidence(row.key, Lane.CANNOT_OPEN, "unknown", "", None, "error"), seconds, None
    seconds = time.perf_counter() - start
    if timings is not None:
        seconds = timings.remember(f"open:{row.checksum}:{PREP_VERSION}", seconds)
    meter.cpu(step_prefix + "open", seconds, row.key)

    shape = dict(page_count=opened.page_count, parts=opened.parts, container=opened.container)
    if opened.lane is Lane.CANNOT_OPEN:
        return Evidence(row.key, opened.lane, opened.real_format, "", None, opened.reason, **shape), seconds, None
    if opened.lane is Lane.TEXT:
        return Evidence(row.key, opened.lane, opened.real_format, opened.text, None, None, **shape), seconds, None
    try:
        read = reader.read(opened.first_page_png, langs="auto", cache_key=ocr_cache_key(row.checksum))
    except ReaderUnavailable:
        return (Evidence(row.key, opened.lane, opened.real_format, "", None, "reader_unavailable", **shape),
                seconds, None)
    except Exception:
        return Evidence(row.key, opened.lane, opened.real_format, "", None, "error", **shape), seconds, None
    meter.cpu(step_prefix + "ocr", read.seconds, row.key)      # a replay costs what the first run cost
    return (Evidence(row.key, opened.lane, opened.real_format, read.text, read.quality, None,
                     script=read.script, langs=read.langs, **shape), seconds, read.seconds)


def _train(pilot: Sequence[InventoryRow], evidence: Mapping[str, Evidence],
           truth: Mapping[str, DocType], seed: int,
           excluded: frozenset[str] = frozenset()) -> tuple[SmallModel | None, frozenset[str]]:
    # An email with several attachments is labelled by all of them but read from the first,
    # so its text would teach the model the wrong type; it is left out.
    with_text = [row.key for row in pilot if evidence[row.key].text.strip() and row.key not in excluded
                 and not (evidence[row.key].container == "eml" and evidence[row.key].parts > 1)]
    labels = [truth[key] for key in with_text]
    if len(set(labels)) < 2:
        return None, frozenset()
    return SmallModel(seed=seed).fit([evidence[key].text for key in with_text], labels), frozenset(with_text)


def _judge(evidence: Evidence, model: SmallModel | None, cutoffs: Cutoffs,
           hits=None, probs=None) -> tuple[DocType | None, str, str | None, tuple[str, ...]]:
    """(label, outcome, reason, detail) for one file, from its evidence alone.

    `hits` and `probs` may be passed when the signs or the model's confidences were
    already worked out for this file."""
    if evidence.reason is not None:
        return None, "review", evidence.reason, ()
    if evidence.container == "eml" and evidence.parts > 1:
        # Only the first usable attachment was read. The file's type is the most critical one
        # among all its attachments, so it is not accepted on the first alone.
        return None, "review", "several_parts", ()
    if model is None:
        return None, "review", "no_model", ()
    hits = find_signs(evidence.text) if hits is None else hits
    probs = model.predict_proba(evidence.text) if probs is None else probs
    decision = cheap_decision(hits, probs, cutoffs)
    if decision.accepted:
        return decision.doc_type, "accepted", None, ()
    if decision.reasons == ("id_document",):
        return None, "review", "id_document", (decision.id_kind or "",)
    return None, "review", "unsure", decision.reasons


def _with_copies(plan: Stage0, judged: Mapping[str, FileResult],
                 pilot_keys: set[str]) -> tuple[FileResult, ...]:
    """Adds set-aside files and the copies of judged files. Copies of pilot files are left out."""
    results = dict(judged)
    for key in plan.set_aside:
        results[key] = FileResult(key, None, "set_aside", "empty")
    for copy_key, original_key in plan.copies.items():
        if original_key in pilot_keys:
            continue
        original = results[original_key]
        if original.outcome == "accepted":
            results[copy_key] = FileResult(copy_key, original.label, "copied", None,
                                           original.lane, original.real_format)
        else:
            results[copy_key] = FileResult(copy_key, None, "review", original.reason,
                                           original.lane, original.real_format, detail=original.detail)
    return tuple(results.values())


def _judge_rows(bucket: Bucket, reader: CachedReader, meter: CostMeter, rows: Sequence[InventoryRow],
                model: SmallModel | None, cutoffs: Cutoffs, timings: SecondsCache | None,
                evidence: dict[str, Evidence], store: EvidenceStore | None = None) -> dict[str, FileResult]:
    """Reads and judges each file in turn, billing each step to the file."""
    judged: dict[str, FileResult] = {}
    for row in rows:
        first_charge = len(meter.charges)
        found = gather_evidence(bucket, row, reader, meter, timings=timings, store=store)
        evidence[row.key] = found
        if found.reason is None and model is not None:
            with meter.timed_cpu("decide", row.key):
                label, outcome, reason, detail = _judge(found, model, cutoffs)
        else:
            label, outcome, reason, detail = _judge(found, model, cutoffs)
        charges = meter.charges[first_charge:]
        judged[row.key] = FileResult(row.key, label, outcome, reason, found.lane.value,
                                     found.real_format, sum(c.rupees for c in charges),
                                     tuple(c.step for c in charges), detail)
    return judged


def run_with_model(bucket: Bucket, reader: CachedReader, model: SmallModel | None, meter: CostMeter,
                   cutoffs: Cutoffs = Cutoffs(), seed: int = 7,
                   timings: SecondsCache | None = None, store: EvidenceStore | None = None) -> RunOutput:
    """Judges every file with a small model trained elsewhere; no pilot is drawn from this bucket.

    The stress set is run this way, with the model from the stream's pilot: it tests the
    pipeline as the bank's bucket trained it, not a model fitted to the hard cases themselves."""
    plan = stage0(bucket.inventory(), seed)
    evidence: dict[str, Evidence] = {}
    judged = _judge_rows(bucket, reader, meter, plan.order, model, cutoffs, timings, evidence, store)
    if timings is not None:
        timings.save()
    if store is not None:
        store.save()
    return RunOutput(_with_copies(plan, judged, set()), frozenset(), model, plan, evidence)


def run_slice(bucket: Bucket, reader: CachedReader, pilot_truth: Mapping[str, DocType],
              meter: CostMeter, cutoffs: Cutoffs = Cutoffs(), seed: int = 7,
              pilot_share: float = 0.25, timings: SecondsCache | None = None,
              exclude_from_training: frozenset[str] = frozenset(),
              store: EvidenceStore | None = None) -> RunOutput:
    """Runs the pipeline once. Only the pilot files' labels are ever read from `pilot_truth`.

    `exclude_from_training` is a test device: pilot files whose layout must stay unseen
    (held-out layouts) are neither trained on nor scored."""
    plan, pilot, run_rows = plan_run(bucket.inventory(), pilot_share, seed)
    evidence: dict[str, Evidence] = {}
    for row in pilot:
        evidence[row.key] = gather_evidence(bucket, row, reader, meter, "pilot:", timings, store)

    start = time.perf_counter()
    model, trained_on = _train(pilot, evidence, pilot_truth, seed, exclude_from_training)
    if model is not None:
        meter.cpu("pilot:train", time.perf_counter() - start)

    judged = _judge_rows(bucket, reader, meter, run_rows, model, cutoffs, timings, evidence, store)
    if timings is not None:
        timings.save()
    if store is not None:
        store.save()
    pilot_keys = {row.key for row in pilot}
    with_copies = pilot_keys | {copy for copy, original in plan.copies.items() if original in pilot_keys}
    return RunOutput(_with_copies(plan, judged, pilot_keys), frozenset(with_copies), model, plan, evidence,
                     trained_on, frozenset(exclude_from_training))


def score_other_draws(output: RunOutput, truth: Mapping[str, DocType], seeds: Sequence[int],
                      cutoffs: Cutoffs = Cutoffs(), pilot_share: float = 0.25) -> list[tuple[FileResult, ...]]:
    """The same files judged again with the pilot drawn differently each time.

    This shows how much the scores depend on which files happened to be in the
    pilot. It reuses the evidence already gathered, so nothing is read or billed."""
    draws: list[tuple[FileResult, ...]] = []
    # Signs do not depend on the pilot, so they are found once for all the draws.
    signs = {key: find_signs(found.text) for key, found in output.evidence.items() if found.reason is None}
    for seed in seeds:
        pilot, _ = split_pilot(output.plan.order, pilot_share, seed)
        pilot_keys = {row.key for row in pilot}
        model, _ = _train(pilot, output.evidence, truth, seed, output.excluded)
        readable = [row.key for row in output.plan.order if row.key not in pilot_keys and row.key in signs]
        confidences = {}
        if model is not None:
            confidences = dict(zip(readable, model.predict_proba_many([output.evidence[k].text for k in readable])))
        judged: dict[str, FileResult] = {}
        for row in output.plan.order:
            if row.key in pilot_keys:
                continue
            found = output.evidence[row.key]
            label, outcome, reason, detail = _judge(found, model, cutoffs, signs.get(row.key),
                                                    confidences.get(row.key))
            judged[row.key] = FileResult(row.key, label, outcome, reason, found.lane.value,
                                         found.real_format, detail=detail)
        draws.append(_with_copies(output.plan, judged, pilot_keys))
    return draws
