"""The full run: the pilot, then every file through the doubt router, watched as it goes.

    inventory        exact copies grouped, tiny files set aside, the order shuffled; nothing is billed
    pilot            a random share of the files, treated thoroughly (pilot.py)
    the run          each file gets its first look and is settled or sent on (doubt.py)
      spot-checks    a fixed share of accepted files gets a thorough second look (spot.py)
      the dial       at each checkpoint the forecast bill moves the dial at most one level (dial.py)
    ID documents     last, each Aadhaar, licence and passport gets its role (idrole.py)

The dial steers the bill as the projection prices it: spot-checks at the share the
design prices, and with the projection's buffer and the pilot's fixed cost held out
of the money the run may plan with. So a run that stays inside its dial budget
projects inside the brief's cap."""
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Mapping, Sequence

from docsort.bucket import Bucket, InventoryRow
from docsort.dial import Dial, Level
from docsort.doubt import _llm_estimate, settle
from docsort.evidence import EvidenceStore
from docsort.idrole import resolve_roles
from docsort.llm import LLM
from docsort.meter import CostMeter
from docsort.pilot import TARGETS, PilotResult, run_pilot, thorough_label
from docsort.rates import BUDGET_PER_FILE, N_FILES, PILOT_FILES_AT_FULL_SCALE, PRICED_SPOT_SHARE, PROJECTION_BUFFER
from docsort.reader import CachedReader
from docsort.results import FileResult
from docsort.runner import Evidence, SecondsCache, Stage0, _with_copies, gather_evidence, plan_run, stage0
from docsort.spot import SpotChecks
from docsort.taxonomy import SHORT_NAMES, DocType

RUN_LLM_STEPS = ("llm", "llm:deeper", "llm:second_look")


@dataclass(frozen=True)
class FullOutput:
    results: tuple[FileResult, ...]        # one per scored file; never a pilot file or a copy of one
    pilot_keys: frozenset[str]             # pilot files and their exact copies
    pilot: PilotResult
    plan: Stage0
    dial_path: list[tuple[int, float, int]]    # at each checkpoint: files done, forecast, level after it
    spot_checked: int
    spot_suspected: int
    llm_calls: int                         # calls made for run files; the pilot's and the spot-checks' are apart
    fixes: dict[str, int]                  # how many files got each kind of second look
    budget: float = 0.0                    # the money the dial had for the run's files
    levels: dict[int, int] = field(default_factory=dict)     # files settled at each level
    tightened_at: int | None = None        # files done when spot-checks made the run stricter
    could_not_afford_from: int | None = None   # files done when only the cheapest path was left
    evidence: Mapping[str, Evidence] = field(default_factory=dict)


def _stricter(level: Level) -> Level:
    """The same level with each accept target raised one step."""
    def up(target: float) -> float:
        higher = [t for t in TARGETS if t > target]
        return min(higher) if higher else target
    return replace(level, accept_target=up(level.accept_target), critical_target=up(level.critical_target))


def _run(bucket: Bucket, reader: CachedReader, llm: LLM, pilot: PilotResult, plan: Stage0,
         run_rows: Sequence[InventoryRow], pilot_keys: frozenset[str], meter: CostMeter,
         store: EvidenceStore | None, timings: SecondsCache | None, seed: int, budget_per_file: float,
         spot_share: float, checkpoint_every: float, fixed_cost: float,
         strong: CachedReader | None = None) -> FullOutput:
    n = len(run_rows)
    # What the run may plan with, per file: the budget less the projection's buffer and the pilot's fixed cost.
    per_file = max(0.0, budget_per_file / (1 + PROJECTION_BUFFER) - fixed_cost / N_FILES)
    dial = Dial(per_file * n, n)
    spot = SpotChecks(spot_share, seed)
    spot_priced_at = PRICED_SPOT_SHARE / spot_share if spot_share > 0 else 0.0
    checker_error = 1 - pilot.llm_right / pilot.llm_asked if pilot.llm_asked else 1.0
    every = max(1, round(checkpoint_every * n))

    judged: dict[str, FileResult] = {}
    evidence: dict[str, Evidence] = {}
    pending: dict[str, tuple[str, str]] = {}      # ID documents waiting for their role: key -> (kind, text)
    levels: Counter = Counter()
    priced = 0.0             # what the run has cost so far, as the projection prices it
    first_looks = 0.0        # of that, the first look every file must have
    stricter = False
    tightened_at = could_not_afford_from = None
    for done, row in enumerate(run_rows):
        if done and done % every == 0:
            dial.checkpoint(done, priced)
            if not stricter and spot.should_tighten(dial.level.accept_target, checker_error=checker_error):
                stricter, tightened_at = True, done
        level = _stricter(dial.level) if stricter else dial.level
        mark, before = meter.mark(), meter.total()
        found = gather_evidence(bucket, row, reader, meter, timings=timings, store=store)
        evidence[row.key] = found
        first_look = meter.total() - before
        first_looks += first_look
        # More may be spent on this file only if every file left can still have its first look.
        spend_more = dial.can_afford(done + 1, priced + first_look + _llm_estimate(level.llm_limit, meter),
                                     first_looks / (done + 1))
        if not spend_more and could_not_afford_from is None:
            could_not_afford_from = done
        result = settle(row, found, bucket, reader, llm, pilot, level, meter, timings, spend_more, strong)
        spot_cost = 0.0
        if spend_more and result.outcome == "accepted" and result.decided_by != "attachments" and spot.chosen(row.key):
            spot_mark = meter.total()
            second_label, _ = thorough_label(row, found, bucket, reader, llm, meter, "spot:", timings)
            spot_cost = meter.total() - spot_mark
            # A second look is acted on only when the LLM giving it met the accept target in the pilot.
            result = spot.check(result, second_label, act=pilot.llm_labels_used)
        priced += meter.total() - before - spot_cost * (1 - spot_priced_at)
        judged[row.key] = replace(result, cost=meter.spent_on(row.key), steps=meter.steps_since(mark))
        levels[level.number] += 1
        if result.reason == "id_document":
            pending[row.key] = (result.detail[0], found.text)
    if n:
        dial.checkpoint(n, priced)               # the last entry of the path is the bill as it ended

    # Every ID document gets its role last, when the label of every other file is known. An exact
    # copy of one is decided from where the copy itself sits.
    copies_of_ids = {copy: original for copy, original in plan.copies.items() if original in pending}
    for copy, original in copies_of_ids.items():
        pending[copy] = pending[original]
    labels: dict[str, DocType | None] = dict(pilot.labels)
    labels.update({key: result.label for key, result in judged.items() if result.label is not None})
    roles = resolve_roles(pending, labels, pilot.id_defaults)
    for key, (role, how) in roles.items():
        if key in judged:
            judged[key] = replace(judged[key], label=role, outcome="accepted", reason=None, decided_by=how)
    results = {result.key: result for result in _with_copies(plan, judged, set(pilot_keys))}
    for copy, original in copies_of_ids.items():
        role, how = roles[copy]
        results[copy] = replace(judged[original], key=copy, label=role, outcome="copied", decided_by=how,
                                cost=0.0, steps=(), fixes=())

    run_charges = [c for c in meter.charges if c.kind == "llm_in" and c.step in RUN_LLM_STEPS]
    return FullOutput(
        results=tuple(results.values()), pilot_keys=pilot_keys, pilot=pilot, plan=plan, dial_path=list(dial.path),
        spot_checked=spot.checked, spot_suspected=spot.suspected, llm_calls=len(run_charges),
        fixes=dict(Counter(fix for result in results.values() for fix in result.fixes)),
        budget=dial.budget, levels=dict(levels), tightened_at=tightened_at,
        could_not_afford_from=could_not_afford_from, evidence=evidence)


def run_full(bucket: Bucket, reader: CachedReader, llm: LLM, person: Mapping[str, DocType], meter: CostMeter,
             store: EvidenceStore | None = None, seed: int = 7, pilot_share: float = 0.25,
             budget_per_file: float = BUDGET_PER_FILE, exclude: frozenset[str] = frozenset(),
             spot_share: float = 0.10, checkpoint_every: float = 0.02,
             timings: SecondsCache | None = None, strong: CachedReader | None = None) -> FullOutput:
    """Runs the whole pipeline once on a bucket. `person` stands in for a person: only pilot files a
    person is asked about are ever looked up in it. `strong` is the slower, stronger reader for
    pictures the everyday one cannot settle; without one that stage is skipped."""
    plan, pilot_rows, run_rows = plan_run(bucket.inventory(), pilot_share, seed)
    pilot = run_pilot(bucket, pilot_rows, reader, llm, person, meter, store, seed, exclude=exclude, timings=timings)
    # The pilot is a fixed number of files whatever the bucket's size, so its cost is a fixed cost.
    fixed_cost = meter.total() / len(pilot_rows) * PILOT_FILES_AT_FULL_SCALE if pilot_rows else 0.0
    in_pilot = {row.key for row in pilot_rows}
    pilot_keys = frozenset(in_pilot | {copy for copy, original in plan.copies.items() if original in in_pilot})
    out = _run(bucket, reader, llm, pilot, plan, run_rows, pilot_keys, meter, store, timings, seed,
               budget_per_file, spot_share, checkpoint_every, fixed_cost, strong)
    _save(store, timings)
    return out


def run_full_with_pilot(bucket: Bucket, reader: CachedReader, llm: LLM, pilot: PilotResult, meter: CostMeter,
                        store: EvidenceStore | None = None, seed: int = 7,
                        budget_per_file: float = BUDGET_PER_FILE, spot_share: float = 0.10,
                        checkpoint_every: float = 0.02, timings: SecondsCache | None = None,
                        strong: CachedReader | None = None) -> FullOutput:
    """Judges every file of a bucket with a pilot made elsewhere. The stress set is run this way, with
    the stream's pilot: it tests the pipeline as the bank's bucket trained it."""
    plan = stage0(bucket.inventory(), seed)
    out = _run(bucket, reader, llm, pilot, plan, plan.order, frozenset(), meter, store, timings, seed,
               budget_per_file, spot_share, checkpoint_every, 0.0, strong)
    _save(store, timings)
    return out


def _save(store: EvidenceStore | None, timings: SecondsCache | None) -> None:
    if store is not None:
        store.save()
    if timings is not None:
        timings.save()


def summary(out: FullOutput, llm_name: str, spot_share: float, budget_per_file: float,
            own_pilot: bool = True) -> dict:
    """The run's own account of itself, ready to be written into the report.

    `own_pilot=False` says the pilot was made on another bucket: no person labelled a file of this one."""
    pilot = out.pilot
    files = sum(out.levels.values())
    return {
        "pipeline": "full", "llm": llm_name, "spot_share": spot_share, "budget_per_file": budget_per_file,
        "dial": {"budget": out.budget, "per_file": out.budget / files if files else 0.0,
                 "path": [list(step) for step in out.dial_path],
                 "levels": {str(level): count for level, count in sorted(out.levels.items())},
                 "tightened_at": out.tightened_at, "could_not_afford_from": out.could_not_afford_from},
        "pilot": {"from": "this bucket" if own_pilot else "another bucket",
                  "files": pilot.files, "person_labelled": len(pilot.person_keys) if own_pilot else 0,
                  "llm_right": pilot.llm_right, "llm_asked": pilot.llm_asked,
                  "llm_labels_used": pilot.llm_labels_used,
                  "scored": pilot.scored, "critical_missed": pilot.critical_missed,
                  "cutoffs": {f"{target:.2f}": {"accept": cut.accept, "hint": cut.critical_hint}
                              for target, cut in sorted(pilot.cutoffs.items())},
                  "reread_below": pilot.reread_below, "llm_limit": pilot.llm_limit,
                  "accuracy_by_limit": {str(limit): [right, asked]
                                        for limit, (right, asked) in sorted(pilot.accuracy_by_limit.items())},
                  "agree": [pilot.agree_right, pilot.agree_asked],
                  "page_one_disagreement": pilot.page_one_disagreement,
                  "id_defaults": {kind: SHORT_NAMES[role] for kind, role in pilot.id_defaults.items()}},
        "spot": {"checked": out.spot_checked, "suspected": out.spot_suspected,
                 "acted_on": pilot.llm_labels_used},
    }
