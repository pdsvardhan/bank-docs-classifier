"""Turns a run into report data and a readable markdown report."""
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict
from math import ceil
from typing import Mapping, Sequence

from docsort.truth import TruthRow, tag_group
from docsort.meter import CostMeter
from docsort.metrics import KYC_NAME, ScoreCard, score, wilson_interval
from docsort.project import project_bill, scaled_cost
from docsort.rates import (BRIEF_FORMAT_OF, BRIEF_FORMAT_SHARES, N_FILES, PILOT_FILES_AT_FULL_SCALE,
                           PRICED_SPOT_SHARE)
from docsort.results import LABELLED, TO_A_PERSON, FileResult
from docsort.taxonomy import BRIEF_NAMES, DocType

_SHARED_NOTES = (
    "Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training.",
    "Real public documents are labelled from their publishers' titles. The development ones were also "
    "read, and one label was corrected; the sealed ones are never opened.",
    "OCR seconds were measured while several pages were read in parallel, which can only raise the bill.",
)
# The cheap-checks-only design: what the pipeline was before the second looks and the LLM.
NOTES = (
    "This is the cheap-checks-only design, kept for comparison: a file the signs and the small model cannot "
    "settle goes straight to a person.",
    "Its small model is trained on the pilot's true labels, and its cut-offs are fixed at 0.90 and 0.10, "
    "not computed from the pilot.",
    "Aadhaar, driving licence and passport go to a person as 'id_document', and an email with more than one "
    "attachment as 'several_parts'; other files holding several documents are judged from page one.",
) + _SHARED_NOTES + (
    "Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed "
    "from the first run, while training and decision time are measured live.",
)
FULL_NOTES = (
    "The LLM is a free model on this laptop that stands in for the brief's LLM API. Every call is billed at "
    "the brief's token prices, from the model's own token counts. The laptop's time for it is not billed.",
    "The pilot's labels come from the LLM on a long passage; a person's label replaces it on half the pilot "
    "files, and the test data's true labels stand in for that person. Every cut-off is computed from those "
    "person-given labels.",
    "A critical file sent to a person counts as missed in the recall held against the brief's 0.90. Identity "
    "and address proofs are scored both as two types and as one family: the brief lists Aadhaar, driving "
    "licence and passport under both, so the document cannot say which it was handed in as.",
    "The prototype spot-checks one accepted file in ten so that the mechanism has something to show; the bill "
    "prices one in two hundred, as the design does.",
    "A scan that holds several documents is judged from its first pages; an email is judged from every attachment.",
) + _SHARED_NOTES + (
    "Costs repeat between runs to within about 1%: file-opening, OCR and LLM answers are replayed from the "
    "first run, while training and decision time are measured live.",
)
_SET_NAMES = {"slice": "Five-type slice", "stream": "Stream", "stress": "Stress set"}
_SPLIT_NAMES = {"dev": "development data", "sealed": "sealed test data"}
_CONVENTIONS = (("not_classified", "A file sent to a person counts as not classified"),
                ("left_out", "A file sent to a person is left out"))


def _nearest_rank(ordered: Sequence[float], share: float) -> float:
    return ordered[min(len(ordered) - 1, max(0, ceil(share * len(ordered)) - 1))]


def _macro_f1_range(truth: Mapping[str, TruthRow], results: Sequence[FileResult],
                    other_draws: Sequence[Sequence[FileResult]], convention: str) -> tuple[float, float, int]:
    """(low, high, draws) for macro-F1.

    The range is the middle 90% of the values got when the pilot is drawn in
    different ways from the same bucket. When every draw gives the same value
    because every counted file was right, the range falls back to a Wilson
    bound on that share of files, so a perfect score still shows how few files
    stand behind it. With no other draws and an imperfect score there is no
    range to give: the share of files that were right is not macro-F1."""
    def macro(draw: Sequence[FileResult]) -> float:
        return score({r.key: truth[r.key].doc_type for r in draw}, draw, convention).macro_f1

    reported = macro(results)
    values = sorted([reported] + [macro(draw) for draw in other_draws])
    low = min(_nearest_rank(values, 0.05), reported)
    high = max(_nearest_rank(values, 0.95), reported)
    if high - low < 1e-9:
        counted = [r for r in results if convention == "not_classified" or r.outcome not in TO_A_PERSON]
        right = sum(1 for r in counted if r.label == truth[r.key].doc_type)
        if right == len(counted):
            bound_low, bound_high = wilson_interval(right, len(counted))
            low, high = min(low, bound_low), max(high, bound_high)
    return low, high, len(values)


def _middle(values: Sequence[float], reported: float) -> list[float]:
    ordered = sorted(list(values) + [reported])
    return [min(_nearest_rank(ordered, 0.05), reported), max(_nearest_rank(ordered, 0.95), reported)]


def _per_type_ranges(truth: Mapping[str, TruthRow], results: Sequence[FileResult],
                     other_draws: Sequence[Sequence[FileResult]], convention: str):
    """Middle 90% of each type's F1 and each critical type's recall over the other pilot draws."""
    cards = [score({r.key: truth[r.key].doc_type for r in draw}, draw, convention) for draw in other_draws]
    main = score({r.key: truth[r.key].doc_type for r in results}, results, convention)
    f1 = {t: _middle([c.per_type[t].f1 for c in cards if t in c.per_type], s.f1) for t, s in main.per_type.items()}
    recall = {t: _middle([c.critical_recall_strict.get(t, v) for c in cards], v)
              for t, v in main.critical_recall_strict.items()}
    return f1, recall


def _card(card: ScoreCard, macro_range: tuple[float, float, int], f1_ranges=None) -> dict:
    f1_ranges = f1_ranges or {}
    return {
        "macro_f1": card.macro_f1,
        "macro_f1_range": [macro_range[0], macro_range[1]],
        "draws": macro_range[2],
        "types_scored": [BRIEF_NAMES[t] for t in card.types_scored],
        "per_type": {
            BRIEF_NAMES[t]: {"precision": s.precision, "recall": s.recall, "f1": s.f1,
                             "support": s.support, "precision_range": list(s.precision_range),
                             "recall_range": list(s.recall_range), "f1_range": f1_ranges.get(t, [s.f1, s.f1])}
            for t, s in card.per_type.items()
        },
    }


def _tally(results: Sequence[FileResult], truth: Mapping[str, TruthRow], groups_of) -> dict:
    table: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "correct": 0, "wrong": 0, "review": 0})
    for r in results:
        row = truth[r.key]
        for group in groups_of(row):
            cell = table[group]
            cell["files"] += 1
            if r.outcome in TO_A_PERSON:
                cell["review"] += 1
            elif r.label == row.doc_type:
                cell["correct"] += 1
            else:
                cell["wrong"] += 1
    return {group: table[group] for group in sorted(table)}


def _mean_cost(results: Sequence[FileResult], attribute: str) -> dict[str, float]:
    costs: dict[str, list[float]] = defaultdict(list)
    for r in results:
        value = getattr(r, attribute)
        if value is not None:
            costs[value].append(r.cost)
    return {value: sum(c) / len(c) for value, c in sorted(costs.items())}


def _tally_results(results: Sequence[FileResult], truth: Mapping[str, TruthRow], group_of_result) -> dict:
    table: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "correct": 0, "wrong": 0, "review": 0})
    for r in results:
        row = truth[r.key]
        cell = table[group_of_result(r)]
        cell["files"] += 1
        if r.outcome in TO_A_PERSON:
            cell["review"] += 1
        elif r.label == row.doc_type:
            cell["correct"] += 1
        else:
            cell["wrong"] += 1
    return {group: table[group] for group in sorted(table)}


_NOT_HARD_CASES = ("name:uninformative", "name:informative")      # ordinary names; `by_tag` still counts them
_NOT_HARD_GROUPS = {"", "formats", "source"}                       # every file has a format and a source


def _tag_groups(row: TruthRow) -> set[str]:
    """The hard-case groups a file belongs to."""
    return {tag_group(tag) for tag in row.tags if tag not in _NOT_HARD_CASES} - _NOT_HARD_GROUPS


_READING = ("ocr", "reread", "pages", "attachments", "strong")       # the steps that read a picture; the last part of the name


def _if_pictures_read_like_public(results: Sequence[FileResult], meter: CostMeter,
                                  seconds_by_source: Mapping[str, Sequence[float]], pilot_cost: float,
                                  pilot_files: set, priced: Mapping[str, float] | None = None,
                                  step_scale: Mapping[str, float] | None = None) -> dict | None:
    """The bill if every picture took as long to read as the real public pages in this run.

    Generated pages carry less print than real ones and read faster. Every second spent reading a
    picture, in the pilot and in the run, is scaled by the ratio of the two mean reading times;
    nothing else moves."""
    real, made = seconds_by_source.get("public"), seconds_by_source.get("generated")
    if not real or not made:
        return None
    ratio = statistics.mean(real) / statistics.mean(made)
    reading_of: dict[str, float] = defaultdict(float)
    pilot_ocr = 0.0
    for c in meter.charges:
        if c.kind != "cpu" or c.step.rsplit(":", 1)[-1] not in _READING:
            continue
        if c.step.startswith("pilot:"):
            pilot_ocr += c.rupees
        elif c.file_key:
            reading_of[c.file_key] += scaled_cost({c.step: c.rupees}, step_scale or {})
    costs: dict[str, list[float]] = defaultdict(list)
    for r in results:
        if r.real_format is not None:
            cost = priced[r.key] if priced is not None else r.cost
            costs[BRIEF_FORMAT_OF.get(r.real_format, "other")].append(cost + (ratio - 1) * reading_of.get(r.key, 0.0))
    fixed = ((pilot_cost + (ratio - 1) * pilot_ocr) / len(pilot_files) * PILOT_FILES_AT_FULL_SCALE
             if pilot_files else 0.0)
    try:
        scaled = project_bill({fmt: sum(c) / len(c) for fmt, c in costs.items()}, fixed_costs=fixed)
    except ValueError:
        return None
    return {"ratio": ratio, "public_pages": len(real), "public_seconds": statistics.mean(real),
            "generated_seconds": statistics.mean(made), "total": scaled.total,
            "within_budget": scaled.within_budget}


def _llm_use(meter: CostMeter, steps: Sequence[str]) -> dict:
    """Calls, files and tokens billed under `steps`, or under steps starting with one of them when it ends in ':'."""
    def wanted(step: str) -> bool:
        return any(step == s or (s.endswith(":") and step.startswith(s) and step.endswith("llm")) for s in steps)
    read = [c for c in meter.charges if c.kind == "llm_in" and wanted(c.step)]
    written = [c for c in meter.charges if c.kind == "llm_out" and wanted(c.step)]
    return {"calls": len(read), "files": len({c.file_key for c in read}),
            "tokens_in": int(sum(c.quantity for c in read)), "tokens_out": int(sum(c.quantity for c in written)),
            "rupees": sum(c.rupees for c in read) + sum(c.rupees for c in written)}


def _full_sections(results: Sequence[FileResult], truth: Mapping[str, TruthRow], meter: CostMeter, run: dict) -> dict:
    """What only the full pipeline has to report: the LLM, second looks, the dial, spot-checks, people."""
    llm_run = _llm_use(meter, ("llm", "llm:deeper", "llm:second_look"))
    fixes: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "labelled": 0})
    for r in results:
        for fix in dict.fromkeys(r.fixes):
            fixes[fix]["files"] += 1
            fixes[fix]["labelled"] += r.label is not None
    decided: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "correct": 0, "wrong": 0})
    for r in results:
        if r.label is not None and r.decided_by:
            cell = decided[r.decided_by]
            cell["files"] += 1
            cell["correct" if r.label == truth[r.key].doc_type else "wrong"] += 1
    spot = run.get("spot", {})
    # A spot-check sent the file to a person; its detail holds the label it had. Was that label wrong?
    truly_wrong = sum(1 for r in results if r.reason == "spot_check" and r.detail
                      and int(r.detail[0]) != int(truth[r.key].doc_type))
    review = sum(1 for r in results if r.outcome in TO_A_PERSON)
    share = review / len(results) if results else 0.0
    return {
        "llm": {"model": run.get("llm", ""), "run": llm_run,
                "share_of_files": llm_run["files"] / len(results) if results else 0.0,
                "rupees_per_call": llm_run["rupees"] / llm_run["calls"] if llm_run["calls"] else 0.0,
                "pilot": _llm_use(meter, ("pilot:",)), "spot": _llm_use(meter, ("spot:",))},
        "fixes": {fix: dict(fixes[fix]) for fix in sorted(fixes)},
        "decided_by": {how: dict(decided[how]) for how in sorted(decided)},
        "dial": run.get("dial", {}),
        "pilot": run.get("pilot", {}),
        "spot_checks": {"share": run.get("spot_share", 0.0), "priced_share": PRICED_SPOT_SHARE,
                        "checked": spot.get("checked", 0), "suspected": spot.get("suspected", 0),
                        "truly_wrong": truly_wrong, "acted_on": bool(spot.get("acted_on", True))},
        "human": {"review_files": review, "run_files": len(results), "review_share": share,
                  "review_files_at_full_scale": round(share * N_FILES),
                  "pilot_person_labelled": run.get("pilot", {}).get("person_labelled", 0)},
    }


def build_report(results: Sequence[FileResult], truth: Mapping[str, TruthRow], meter: CostMeter,
                 split: str = "dev", other_draws: Sequence[Sequence[FileResult]] = (),
                 settings: dict | None = None, run: dict | None = None) -> dict:
    """`other_draws` are the same files judged with the pilot drawn differently
    (see `runner.score_other_draws`); they set the range printed beside macro-F1.
    `run` is the full pipeline's own account of itself (`pipeline.summary`); without it the
    report is the cheap-checks-only one."""
    types = {r.key: truth[r.key].doc_type for r in results}
    cards = {name: score(types, results, name) for name, _ in _CONVENTIONS}
    main = cards["not_classified"]

    pilot_charges = [c for c in meter.charges if c.step.startswith("pilot:")]
    pilot_cost = sum(c.rupees for c in pilot_charges)
    pilot_files = {c.file_key for c in pilot_charges if c.file_key}
    run_cost = meter.total() - pilot_cost
    by_format = _mean_cost(results, "real_format")
    # The bill prices spot-checks at the design's share of accepted files, not at the prototype's.
    spot_share = (run or {}).get("spot_share") or 0.0
    step_scale = {"spot:": PRICED_SPOT_SHARE / spot_share} if spot_share else {}
    spot_of: dict[str, float] = defaultdict(float)
    run_steps: dict[str, float] = defaultdict(float)
    for c in meter.charges:
        if c.step.startswith("pilot:"):
            continue
        run_steps[c.step] += scaled_cost({c.step: c.rupees}, step_scale)
        if c.step.startswith("spot:") and c.file_key:
            spot_of[c.file_key] += c.rupees - scaled_cost({c.step: c.rupees}, step_scale)
    priced = {r.key: r.cost - spot_of.get(r.key, 0.0) for r in results}
    brief_costs: dict[str, list[float]] = defaultdict(list)
    for r in results:
        if r.real_format is not None:
            brief_costs[BRIEF_FORMAT_OF.get(r.real_format, "other")].append(priced[r.key])
    by_brief_format = {fmt: sum(c) / len(c) for fmt, c in sorted(brief_costs.items())}
    f1_ranges, recall_ranges = _per_type_ranges(truth, results, other_draws, "not_classified")
    f1_ranges_left, _ = _per_type_ranges(truth, results, other_draws, "left_out")

    ocr_seconds = [c.quantity / meter.laptop_factor for c in meter.charges if c.step == "ocr"]
    # Generated pages carry less print than real ones, so reading time is also shown by source.
    seconds_by_source: dict[str, list[float]] = defaultdict(list)
    for c in meter.charges:
        if c.step == "ocr" and c.file_key in truth:
            seconds_by_source[truth[c.file_key].source].append(c.quantity / meter.laptop_factor)
    fixed_costs = pilot_cost / len(pilot_files) * PILOT_FILES_AT_FULL_SCALE if pilot_files else 0.0
    projection_note = ""
    if (settings or {}).get("set") == "stress":
        projection = None
        projection_note = ("The stress set is not priced: every hard case is over-represented in it, "
                           "so it is not a picture of the real bucket.")
    else:
        try:
            projection = asdict(project_bill(by_brief_format, fixed_costs=fixed_costs))
            projection["assumed_formats"] = list(projection["assumed_formats"])
            projection["fixed_costs"] = fixed_costs
            what_if = _if_pictures_read_like_public(results, meter, seconds_by_source, pilot_cost, pilot_files,
                                                    priced, step_scale)
            if what_if is not None:
                projection["if_pictures_read_like_public"] = what_if
        except ValueError:
            projection = None                # nothing was measured in a format the brief lists
            projection_note = "No cost was measured in a format the brief lists, so nothing can be projected."

    off_wrong = main.off_list_wrongly_labelled or {}
    projected_by_step = {step: rupees / len(results) * N_FILES for step, rupees in sorted(run_steps.items())} \
        if results else {}
    projected_by_step["pilot (fixed)"] = fixed_costs
    report = {
        "split": split,
        "pipeline": "full" if run else "cheap",
        "settings": dict(settings or {}),
        "files": {
            "run": len(results),
            "accepted": sum(1 for r in results if r.outcome == "accepted"),
            "copied": sum(1 for r in results if r.outcome == "copied"),
            "review": sum(1 for r in results if r.outcome == "review"),
            "set_aside": sum(1 for r in results if r.outcome == "set_aside"),
        },
        "scores": {name: dict(_card(cards[name], _macro_f1_range(truth, results, other_draws, name),
                                    f1_ranges if name == "not_classified" else f1_ranges_left),
                              macro_f1_kyc_family=cards[name].macro_f1_kyc_family)
                   for name, _ in _CONVENTIONS},
        "critical": {
            "per_type": {BRIEF_NAMES[t]: {"recall": main.critical_recall[t],
                                          "recall_strict": main.critical_recall_strict[t],
                                          "recall_strict_range": recall_ranges.get(t, [0.0, 0.0])}
                         for t in main.critical_recall},
            "pooled": main.critical_recall_pooled,
            "pooled_strict": main.critical_recall_strict_pooled,
            "kyc_family": main.kyc_family_recall,
            "kyc_family_strict": main.kyc_family_recall_strict,
            # Strictly, with identity and address as one family: the number held against the brief's 0.90.
            "pooled_strict_family": main.critical_recall_strict_family_pooled,
            "per_family_strict": {(BRIEF_NAMES[group] if isinstance(group, DocType) else group): recall
                                  for group, recall in (main.critical_recall_strict_family or {}).items()},
        },
        "off_list": {"total": main.off_list_total, "to_review": main.off_list_sent_to_review,
                     "labelled": main.off_list_labelled,
                     "wrongly_labelled": {BRIEF_NAMES[t]: n for t, n in sorted(off_wrong.items())},
                     "missed_as_off_list": {BRIEF_NAMES[t]: n for t, n in
                                            sorted((main.missed_as_off_list or {}).items())}},
        "review_by_reason": dict(sorted(main.review_by_reason.items())),
        "unsure_by_cause": dict(sorted(Counter(
            cause for r in results if r.reason == "unsure" for cause in r.detail).items())),
        "cost": {
            "total": meter.total(),
            "pilot": pilot_cost,
            "run": run_cost,
            "per_run_file": run_cost / len(results) if results else 0.0,
            "priced_per_run_file": sum(priced.values()) / len(results) if results else 0.0,
            "by_step": dict(sorted(meter.by_step().items())),
            "projected_by_step": projected_by_step,
            "by_lane": _mean_cost(results, "lane"),
            "by_format": by_format,
            "by_brief_format": by_brief_format,
        },
        "ocr": {
            "pages": len(ocr_seconds),
            "mean_seconds": statistics.mean(ocr_seconds) if ocr_seconds else 0.0,
            "median_seconds": statistics.median(ocr_seconds) if ocr_seconds else 0.0,
            "by_source": {source: {"pages": len(seconds), "mean_seconds": statistics.mean(seconds)}
                          for source, seconds in sorted(seconds_by_source.items())},
        },
        "by_tag": _tally(results, truth, lambda row: row.tags),
        "by_source": _tally(results, truth, lambda row: (row.source,)),
        "by_layout": _tally(results, truth, lambda row: (row.layout,)),
        "by_layout_seen": _tally(results, truth, lambda row: ("held_out" if row.held_out else "seen",)),
        "by_language": _tally(results, truth, lambda row: (row.language,)),
        "by_tag_group": _tally(results, truth, _tag_groups),
        "by_brief_format": _tally_results(results, truth,
                                          lambda r: BRIEF_FORMAT_OF.get(r.real_format or "unknown", "other")),
        "projection": projection,
        "projection_note": projection_note,
        "notes": list(FULL_NOTES if run else NOTES),
    }
    if run:
        report.update(_full_sections(results, truth, meter, run))
    return report


def _with_range(value: float, bounds: Sequence[float]) -> str:
    if bounds[0] == bounds[1]:                       # nothing to draw a range from
        return f"{value:.2f}"
    return f"{value:.2f} ({bounds[0]:.2f} to {bounds[1]:.2f})"


def _table(header: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines + [""]


def _yes(met: bool) -> str:
    return "yes" if met else "no"


def _bars(report: dict) -> list[str]:
    """The brief's three bars and the count it asks for, each beside what this run measured."""
    strict, left_out = report["scores"]["not_classified"], report["scores"]["left_out"]
    critical, human, projection = report["critical"], report.get("human", {}), report.get("projection")
    rows = [["Macro-F1 over the 15 types, a file sent to a person counted as not classified", "at least 0.85",
             f"{strict['macro_f1']:.3f}", _yes(strict["macro_f1"] >= 0.85)]]
    if strict.get("macro_f1_kyc_family") is not None:
        rows.append(["The same, with identity and address proofs as one type", "",
                     f"{strict['macro_f1_kyc_family']:.3f}", ""])
    rows.append(["Macro-F1 over the files the system labelled itself", "", f"{left_out['macro_f1']:.3f}", ""])
    family = critical.get("pooled_strict_family")
    if family is not None:
        rows.append(["Recall on critical types, a file sent to a person counted as missed, identity and address "
                     "as one family", "at least 0.90", f"{family:.3f}", _yes(family >= 0.90)])
    if critical.get("pooled_strict") is not None:
        rows.append(["The same, with identity and address as two types", "",
                     f"{critical['pooled_strict']:.3f}", ""])
    if projection:
        rows.append(["Projected bill for 5,000,000 files", "at most ₹1,00,000",
                     f"₹{projection['total']:,.0f}", _yes(projection["within_budget"])])
    if human:
        rows.append(["Files sent to a person", "to be reported",
                     f"{human['review_files']} of {human['run_files']} ({human['review_share']:.0%})", ""])
    return ["## The brief's bars", ""] + _table(["Bar", "The brief asks", "This run", "Met"], rows)


_FIX_NAMES = {"reread": "Page one read again, sharper", "strong": "Page one read by the stronger reader",
              "pages": "The next pages read", "llm": "The LLM asked",
              "attachments": "Each attachment of an email judged", "deeper": "The LLM asked again, with more text",
              "second_look": "An accepted label checked by the LLM"}
_DECIDED_NAMES = {"cheap": "Signs and small model agreed", "llm": "The LLM alone",
                  "llm+check": "The LLM, with a cheap check agreeing", "attachments": "From an email's attachments",
                  "kind": "ID role: the kind has only one", "name": "ID role: from the file's name",
                  "context": "ID role: from what else is in the folder", "side": "ID role: from the side that shows",
                  "default": "ID role: the pilot's usual role for that kind"}


def _full_markdown(report: dict) -> list[str]:
    llm, dial, pilot, spot, human = (report["llm"], report["dial"], report["pilot"], report["spot_checks"],
                                     report["human"])
    files = report["files"]["run"]
    run = llm["run"]
    out = ["## The LLM", "",
           f"- Model: {llm['model']}, a free local model standing in for the brief's LLM API.",
           f"- Asked about {run['files']} of {files} run files ({llm['share_of_files']:.0%}), in {run['calls']} calls.",
           f"- Tokens read {run['tokens_in']:,}, written {run['tokens_out']:,}: ₹{run['rupees']:.4f} at the brief's "
           f"rates, ₹{llm['rupees_per_call']:.4f} a call.",
           f"- Calls made by the pilot: {llm['pilot']['calls']} (₹{llm['pilot']['rupees']:.4f}); by the spot-checks: "
           f"{llm['spot']['calls']} (₹{llm['spot']['rupees']:.4f}).",
           "- The laptop's time for the stand-in is not billed: it is not part of the design being priced.", ""]

    out += ["## Second looks", "", "What files the cheap checks could not settle were given, and how many of "
            "those files ended with a label.", ""]
    out += _table(["Second look", "Files", "Ended with a label"],
                  [[_FIX_NAMES.get(fix, fix), cell["files"], cell["labelled"]] for fix, cell in report["fixes"].items()])

    out += ["## How labels were decided", ""]
    out += _table(["Decided by", "Labels", "Right", "Wrong"],
                  [[_DECIDED_NAMES.get(how, how), cell["files"], cell["correct"], cell["wrong"]]
                   for how, cell in report["decided_by"].items()])

    out += ["## Budget dial", ""]
    if dial:
        used = ", ".join(f"level {level}: {count} files" for level, count in sorted(dial.get("levels", {}).items()))
        out += [f"- Money the run could plan with: ₹{dial.get('budget', 0):.4f} (₹{dial.get('per_file', 0):.6f} a file, "
                "after the projection's buffer and the pilot's fixed cost).",
                f"- Files settled at each level: {used or 'none'}."]
        if dial.get("tightened_at") is not None:
            out += [f"- After {dial['tightened_at']} files the spot-checks made the run stricter by one target."]
        if dial.get("could_not_afford_from") is not None:
            out += [f"- From file {dial['could_not_afford_from']} the money left covered only the cheapest path for "
                    "some files, which went to a person as 'budget'."]
        out += [""]
        moves, last = [], None
        for done, forecast, level in dial.get("path", []):
            if level != last:
                moves.append([done, f"₹{forecast:.4f}", level])
                last = level
        if dial.get("path"):
            done, forecast, level = dial["path"][-1]
            if not moves or moves[-1][0] != done:
                moves.append([done, f"₹{forecast:.4f}", level])
        out += _table(["Files done", "Forecast for the run", "Level from then"], moves)

    out += ["## Spot-checks", "",
            f"- {spot['checked']} accepted files got a thorough second look ({spot['share']:.0%} in the prototype; "
            f"the bill prices {spot['priced_share']:.1%}).",
            (f"- {spot['suspected']} disagreed and went to a person; {spot['truly_wrong']} of those labels were "
             "in fact wrong." if spot.get("acted_on", True) else
             f"- {spot['suspected']} disagreed. The LLM giving the second look had not met the accept target in "
             "the pilot, so its disagreement was counted but did not unseat a label."), ""]

    out += ["## Pilot and cut-offs", ""]
    if pilot:
        asked = pilot.get("llm_asked", 0)
        out += [f"- {pilot.get('files', 0)} pilot files, {pilot.get('person_labelled', 0)} labelled by a person.",
                f"- The LLM's label on a long passage matched the person's on {pilot.get('llm_right', 0)} of {asked}"
                + (f" ({pilot['llm_right'] / asked:.0%})." if asked else "."),
                ("- That met the accept target, so the small model also learned from the LLM's labels."
                 if pilot.get("llm_labels_used") else
                 "- That is under the accept target, so the small model learned from the person's labels only: "
                 "taught by a weaker LLM it copies the LLM's mistakes."),
                f"- Cut-offs rest on {pilot.get('scored', 0)} person-labelled files where signs and small model "
                f"agreed; {pilot.get('critical_missed', 0)} of them were critical files called something else."]
        agree = pilot.get("agree") or [0, 0]
        if agree[1]:
            out += [f"- Where the LLM and a cheap check named the same type, they were right on {agree[0]} of "
                    f"{agree[1]} pilot files the cheap checks could not settle."]
        limits = ", ".join(f"{limit} tokens: {right} of {of}" for limit, (right, of)
                           in sorted(pilot.get("accuracy_by_limit", {}).items(), key=lambda item: int(item[0])))
        out += [f"- The LLM alone on those files, by text limit: {limits or 'not measured'}. "
                f"Smallest limit as good as the best: {pilot.get('llm_limit', 0)} tokens.",
                f"- A picture with fewer than {pilot.get('reread_below', 0)} words is read again.",
                f"- Page one alone gave another label than the longer passage on "
                f"{pilot.get('page_one_disagreement', 0.0):.0%} of longer files.",
                "- Usual role of each ID kind: " + (", ".join(f"{kind} {role}" for kind, role
                                                               in pilot.get("id_defaults", {}).items()) or "none"), ""]
        rows = []
        for target, cut in sorted(pilot.get("cutoffs", {}).items()):
            accept = f"{cut['accept']:.2f}" if cut["accept"] <= 1 else "cannot be certified"
            hint = f"{cut['hint']:.2f}" if cut["hint"] <= 1 else "off: no critical file was missed"
            rows.append([target, accept, hint])
        out += _table(["Accept target", "Lowest confidence that meets it", "Critical-hint cut-off"], rows)

    out += ["## People", "",
            f"- {human['review_files']} of {human['run_files']} run files ({human['review_share']:.0%}) went to a "
            f"person. At that rate 5,000,000 files send about {human['review_files_at_full_scale']:,} to a person.",
            f"- {human['pilot_person_labelled']} pilot files were labelled by a person; that number is fixed and "
            "does not grow with the bucket.", ""]
    step_rows = [[step, f"₹{rupees:,.0f}"] for step, rupees in report["cost"].get("projected_by_step", {}).items()]
    if step_rows:
        out += ["## The bill by step, for 5,000,000 files", "",
                "At this stream's mix of formats and before the buffer; the projection further down weights "
                "formats as the brief does.", ""]
        out += _table(["Step", "Rupees"], step_rows)
    return out


def render_markdown(report: dict) -> str:
    files, cost = report["files"], report["cost"]
    settings = report.get("settings", {})
    title = _SET_NAMES.get(settings.get("set", "slice"), "Five-type slice")
    out = [f"# {title} report: {_SPLIT_NAMES.get(report['split'], report['split'])}", ""]
    out += [f"- {note}" for note in report["notes"]] + [""]
    if settings:
        out += ["## Run settings", ""]
        out += _table(["Setting", "Value"], [[k, v] for k, v in settings.items()])

    if report.get("pipeline") == "full":
        out += _bars(report)

    out += ["## Files", ""]
    out += _table(["Run", "Accepted", "Copied", "Sent to review", "Set aside"],
                  [[files["run"], files["accepted"], files["copied"], files["review"], files["set_aside"]]])

    draws = report["scores"]["not_classified"]["draws"]
    drawn = draws > 1
    if drawn:
        out += ["## Scores", "",
                f"Ranges are in brackets. For macro-F1 and each type's F1 the range is the middle 90% of the results "
                f"when the pilot is drawn {draws} different ways from this same bucket; when every draw agrees, "
                "macro-F1 carries a bound from the number of files counted. For precision and recall it is a "
                "Wilson interval.", ""]
    else:
        out += ["## Scores", "",
                "Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry "
                "no range, except that a perfect macro-F1 carries a bound from the number of files counted. "
                "For precision and recall the range is a Wilson interval.", ""]
    out += _table(["How review is counted", "Macro-F1"],
                  [[label, _with_range(report["scores"][name]["macro_f1"], report["scores"][name]["macro_f1_range"])]
                   for name, label in _CONVENTIONS])
    for name, label in _CONVENTIONS:
        out += [f"### Per type: {label.lower()}", ""]
        out += _table(["Type", "Files", "Precision", "Recall", "F1"],
                      [[doc_type, s["support"], _with_range(s["precision"], s["precision_range"]),
                        _with_range(s["recall"], s["recall_range"]),
                        _with_range(s["f1"], s.get("f1_range", [s["f1"], s["f1"]])) if drawn else f"{s['f1']:.2f}"]
                       for doc_type, s in report["scores"][name]["per_type"].items()])

    critical = report["critical"]
    if critical["per_type"]:
        out += ["## Critical types", "",
                "The first column is the one held against the brief's 0.90: a critical file that went to a "
                "person was not found by the system.", ""]
        out += _table(["Type", "Recall, a file sent to a person counted as missed",
                       "Recall, a file sent to a person not counted as missed"],
                      [[t, _with_range(v["recall_strict"], v.get("recall_strict_range", [v["recall_strict"]] * 2))
                        if drawn else f"{v['recall_strict']:.2f}", f"{v['recall']:.2f}"]
                       for t, v in critical["per_type"].items()])
        pooled = critical.get("pooled")
        if pooled is not None:
            out += [f"- All critical types together: {critical['pooled_strict']:.2f} counted as missed, "
                    f"{pooled:.2f} not counted as missed.",
                    f"- Identity and address as one family: {critical.get('kyc_family_strict') or 0:.2f} "
                    f"counted as missed, {critical['kyc_family'] or 0:.2f} not counted as missed."]
            if critical.get("pooled_strict_family") is not None:
                out += [f"- All critical types together, with identity and address as one family: "
                        f"{critical['pooled_strict_family']:.2f} counted as missed."]
            out += [""]
    off = report.get("off_list")
    if off:
        short = lambda name: name.split(" (")[0]            # noqa: E731
        out += ["## Files that are none of the 15", "",
                f"- {off['total']} files: {off.get('labelled', 0)} labelled none of the 15, "
                f"{off['to_review']} sent to a person.",
                "- Wrongly given one of the 15 as a label: "
                + (", ".join(f"{short(k)} {v}" for k, v in off["wrongly_labelled"].items()) or "none"),
                "- Files of the 15 labelled none of the 15, which is a miss: "
                + (", ".join(f"{short(k)} {v}" for k, v in off.get("missed_as_off_list", {}).items()) or "none"), ""]

    out += ["## Sent to a person, by reason", ""]
    out += _table(["Reason", "Files"], list(report["review_by_reason"].items()))
    if report["unsure_by_cause"]:
        out += ["### Why the cheap step was unsure", "",
                "A file can fail more than one condition, so these can add up to more than the unsure count.", ""]
        out += _table(["Condition that failed", "Files"], list(report["unsure_by_cause"].items()))

    if report.get("pipeline") == "full":
        out += _full_markdown(report)

    out += ["## Cost", "",
            f"- Total: ₹{cost['total']:.4f} (pilot ₹{cost['pilot']:.4f}, run ₹{cost['run']:.4f})",
            f"- Per run file: ₹{cost['per_run_file']:.6f}"]
    if abs(cost.get("priced_per_run_file", cost["per_run_file"]) - cost["per_run_file"]) > 1e-12:
        out += [f"- Per run file as the bill prices it, with spot-checks at the design's share: "
                f"₹{cost['priced_per_run_file']:.6f}"]
    out += [""]
    out += _table(["Step", "Rupees"], [[step, f"{value:.4f}"] for step, value in cost["by_step"].items()])
    out += _table(["Lane", "Rupees per file"], [[k, f"{v:.6f}"] for k, v in cost["by_lane"].items()])
    out += _table(["Format", "Rupees per file"], [[k, f"{v:.6f}"] for k, v in cost["by_format"].items()])

    ocr = report["ocr"]
    out += ["## OCR", "",
            f"- Pages read: {ocr['pages']}",
            f"- Seconds per page on this laptop: mean {ocr['mean_seconds']:.2f}, median {ocr['median_seconds']:.2f}", ""]
    if ocr.get("by_source"):
        out += _table(["Source of the page", "Pages", "Mean seconds a page"],
                      [[source, cell["pages"], f"{cell['mean_seconds']:.2f}"]
                       for source, cell in ocr["by_source"].items()])

    projection = report["projection"]
    out += ["## Projected bill for 5,000,000 files", ""]
    if projection is None:
        out += [report.get("projection_note") or
                "No cost was measured in a format the brief lists, so nothing can be projected.", ""]
    else:
        verdict = "within" if projection["within_budget"] else "over"
        out += [f"- Before buffer: ₹{projection['before_buffer']:,.0f}",
                f"- 15% buffer: ₹{projection['buffer']:,.0f}",
                f"- Total: ₹{projection['total']:,.0f}, {verdict} the ₹1,00,000 cap",
                "- Formats not measured, priced at the measured average: "
                + (", ".join(projection["assumed_formats"]) or "none")]
        what_if = projection.get("if_pictures_read_like_public")
        if what_if:
            verdict = "within" if what_if["within_budget"] else "over"
            out += [f"- If every picture took as long to read as the real public pages in this run "
                    f"({what_if['public_seconds']:.2f} seconds against {what_if['generated_seconds']:.2f} for "
                    f"generated pages, over {what_if['public_pages']} pages): ₹{what_if['total']:,.0f}, "
                    f"{verdict} the cap"]
        out += [""]

    for title, key in (("By tag group", "by_tag_group"), ("By tag", "by_tag"), ("By source", "by_source"),
                       ("Seen and held-out layouts", "by_layout_seen"), ("By language", "by_language"),
                       ("By format, as the brief counts them", "by_brief_format"), ("By layout", "by_layout")):
        if key not in report:
            continue
        out += [f"## {title}", ""]
        out += _table(["", "Files", "Correct", "Wrong", "Sent to a person"],
                      [[group, c["files"], c["correct"], c["wrong"], c["review"]]
                       for group, c in report[key].items()])
    return "\n".join(out)
