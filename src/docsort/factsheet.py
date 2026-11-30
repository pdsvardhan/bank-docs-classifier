"""A plain-language fact sheet built from a report.

Every bullet ends with the report field it came from, in brackets, so each
number in the approach doc can be traced back to a measurement."""

from docsort.rates import N_FILES

REVIEW_SECONDS_A_FILE = 30     # an assumption: half a minute for a person to open one file and label it
_SPLIT_LINE = {"dev": "Scores are from the development data.",
               "sealed": "Scores are from the sealed test data."}
_CAUSES = {
    "no_sign": "no strong sign was found",
    "below_cutoff": "signs and model agreed but confidence was under the cut-off",
    "disagree": "signs and model named different types",
    "conflicting_sign": "strong signs pointed to two types",
    "critical_hint": "there was a hint of a critical type",
}
_DRAFT = {"stream": "Draft from the bucket-like stream (plan 2). These numbers will change.",
          "stress": "Draft from the stress set (plan 2): accuracy per hard case, never the headline.",
          "slice": "Draft from the five-type slice. These numbers will change."}
_FULL = {"stream": "From the bucket-like stream, run with the full pipeline: second looks, the LLM, spot-checks "
                   "and the budget dial.",
         "stress": "From the stress set, run with the full pipeline: accuracy per hard case, never the headline."}
_FIXES = {"reread": "page one read again, sharper", "strong": "page one read by the stronger reader",
          "pages": "the next pages read", "llm": "the LLM asked",
          "attachments": "each attachment of an email judged", "deeper": "the LLM asked again with more text",
          "second_look": "an accepted label checked by the LLM"}
_DECIDED = {"cheap": "signs and small model agreeing", "llm": "the LLM alone",
            "llm+check": "the LLM with a cheap check agreeing", "attachments": "an email's attachments",
            "kind": "an ID kind that has one role", "name": "an ID's file name", "context": "what else is in an ID's folder",
            "side": "the side of an ID that shows", "default": "the pilot's usual role for an ID kind"}


def _full_lines(report: dict) -> list[str]:
    """What only the full pipeline has to say: the LLM, second looks, the dial, spot-checks, the pilot, people."""
    llm, dial, pilot, spot, human = (report["llm"], report["dial"], report["pilot"], report["spot_checks"],
                                     report["human"])
    run = llm["run"]
    lines = ["", "## How the files were settled", "",
             f"- The LLM was asked about {run['files']} of {human['run_files']} run files "
             f"({llm['share_of_files']:.0%}), in {run['calls']} calls, reading {run['tokens_in']:,} tokens and "
             f"writing {run['tokens_out']:,}: ₹{run['rupees']:.4f}, or ₹{llm['rupees_per_call']:.4f} a call. [llm.run]",
             f"- The LLM is {llm['model']}, a free local model standing in for the brief's LLM API. Its calls are "
             "billed at the brief's token prices; the laptop's time for it is not billed. [llm.model]"]
    if report["fixes"]:
        lines.append("- Second looks: " + "; ".join(
            f"{_FIXES.get(fix, fix)} on {cell['files']} files, {cell['labelled']} of which ended with a label"
            for fix, cell in report["fixes"].items()) + ". [fixes]")
    if report["decided_by"]:
        lines.append("- How labels were decided: " + "; ".join(
            f"{_DECIDED.get(how, how)}: {cell['files']} labels, {cell['wrong']} wrong"
            for how, cell in report["decided_by"].items()) + ". [decided_by]")
    if dial:
        used = ", ".join(f"level {level}: {count}" for level, count in sorted(dial.get("levels", {}).items()))
        last = f"; the last forecast was ₹{dial['path'][-1][1]:.4f}" if dial.get("path") else ""
        lines.append(f"- Budget dial: ₹{dial.get('budget', 0):.4f} to plan with for the run's files; files settled "
                     f"at each level: {used or 'none'}{last}. [dial]")
    lines.append(f"- Spot-checks: {spot['checked']} accepted files got a thorough second look "
                 f"({spot['share']:.0%} in the prototype, {spot['priced_share']:.1%} in the bill); "
                 + (f"{spot['suspected']} went to a person, {spot['truly_wrong']} of them with a label that was "
                    "in fact wrong. [spot_checks]" if spot.get("acted_on", True) else
                    f"{spot['suspected']} disagreed, which was counted but did not unseat a label, because the "
                    "LLM giving the second look had not met the accept target in the pilot. [spot_checks]"))
    if pilot:
        lines.append(f"- Pilot: {pilot.get('files', 0)} files, {pilot.get('person_labelled', 0)} labelled by a "
                     f"person. The LLM's label on a long passage matched the person's on "
                     f"{pilot.get('llm_right', 0)} of {pilot.get('llm_asked', 0)}, so the small model learned from "
                     + ("the LLM's labels as well as the person's. [pilot]" if pilot.get("llm_labels_used")
                        else "the person's labels only. [pilot]"))
        cuts = "; ".join(f"target {target}: " + (f"{cut['accept']:.2f}" if cut["accept"] <= 1 else "cannot be certified")
                         for target, cut in sorted(pilot.get("cutoffs", {}).items()))
        lines.append(f"- Cut-offs computed from the pilot. Lowest confidence accepted, by target: {cuts}. A picture "
                     f"with fewer than {pilot.get('reread_below', 0)} words is read again. The LLM is sent at most "
                     f"{pilot.get('llm_limit', 0)} tokens of text beyond which it got no better. [pilot.cutoffs]")
    lines.append(f"- People: {human['review_files']} of {human['run_files']} run files "
                 f"({human['review_share']:.0%}) went to a person, about {human['review_files_at_full_scale']:,} of "
                 f"5,000,000 at that rate; the pilot needed {human['pilot_person_labelled']} files labelled by a "
                 "person, a number that does not grow with the bucket. [human]")
    return lines


def _with_range(value: float, bounds) -> str:
    if bounds[0] == bounds[1]:                       # nothing to draw a range from
        return f"{value:.2f}"
    return f"{value:.2f} ({bounds[0]:.2f} to {bounds[1]:.2f})"


def _tally(label: str, cell: dict, field: str) -> str:
    return (f"- {label}: {cell['files']} files, {cell['correct']} labelled correctly, "
            f"{cell['wrong']} wrongly, {cell['review']} sent to a person. [{field}]")


_GROUP_NAMES = {
    "cannot_open": "Files that cannot be opened", "text_traps": "Text traps (stamp-only text, old-font Hindi, bad text layer)",
    "misleading": "Misleading or uninformative names and extensions", "hard_to_read": "Hard-to-read pictures",
    "language": "Indian-language and bilingual files", "wrapper_first": "Wrapper first pages",
    "several": "Several documents in one file", "lookalike": "Look-alike types",
    "id_role": "Identity-or-address cases", "off_list": "Documents that are none of the 15",
    "duplicates": "Exact and re-saved copies", "size": "Thumbnails and very long files",
}


def _stress_lines(stress: dict) -> list[str]:
    files = stress["files"]
    where = " (development data)" if stress.get("split") == "dev" else ""
    lines = ["", f"## Hard cases, from the stress set{where}", "",
             f"- {files['run']} stress files were run: {files['accepted']} accepted, {files['copied']} copied, "
             f"{files['review']} sent to review, {files['set_aside']} set aside. The stress set over-represents "
             "every hard case; it is never used for the headline or the bill. [stress.files]"]
    for group, label in _GROUP_NAMES.items():
        if group in stress.get("by_tag_group", {}):
            lines.append(_tally(label, stress["by_tag_group"][group], f"stress.by_tag_group.{group}"))
    return lines


def render_factsheet(report: dict, stress: dict | None = None) -> str:
    files, scores, cost, ocr = report["files"], report["scores"], report["cost"], report["ocr"]
    which = report.get("settings", {}).get("set", "slice")
    full = report.get("pipeline") == "full"
    lines = [_FULL.get(which, _FULL["stream"]) if full else _DRAFT.get(which, _DRAFT["slice"]),
             _SPLIT_LINE.get(report.get("split", "dev"), f"Scores are from the {report.get('split')} data."),
             "", "## What happened to the files", ""]
    lines.append(f"- {files['run']} files were run: {files['accepted']} accepted, {files['copied']} copied, "
                 f"{files['review']} sent to review, {files['set_aside']} set aside. [files]")
    if files["run"]:
        share = files["review"] / files["run"]
        at_scale = share * N_FILES
        lines.append(f"- {share:.0%} of files went to review. On {N_FILES:,} files that is about {at_scale:,.0f} "
                     f"files, or {at_scale * REVIEW_SECONDS_A_FILE / 3600:,.0f} hours of a person's time at "
                     f"{REVIEW_SECONDS_A_FILE} seconds a file (the {REVIEW_SECONDS_A_FILE} seconds is an "
                     "assumption). [files]")
    for reason, count in report["review_by_reason"].items():
        lines.append(f"- Sent to review because {reason.replace('_', ' ')}: {count}. [review_by_reason]")
    for cause, count in report.get("unsure_by_cause", {}).items():
        lines.append(f"- Unsure because {_CAUSES.get(cause, cause)}: {count}. [unsure_by_cause]")

    lines += ["", "## Accuracy", ""]
    strict, lenient = scores["not_classified"], scores["left_out"]
    lines.append("- Macro-F1 when a file sent to a person counts as not classified: "
                 f"{_with_range(strict['macro_f1'], strict['macro_f1_range'])}. [scores.not_classified.macro_f1]")
    lines.append("- Macro-F1 when files sent to a person are left out: "
                 f"{_with_range(lenient['macro_f1'], lenient['macro_f1_range'])}. [scores.left_out.macro_f1]")
    if strict.get("macro_f1_kyc_family") is not None and full:
        lines.append("- The same strict macro-F1 with identity and address proofs as one type: "
                     f"{strict['macro_f1_kyc_family']:.2f}. [scores.not_classified.macro_f1_kyc_family]")
    weakest = sorted(((s["f1"], name) for name, s in strict["per_type"].items() if s["support"] > 0))[:3]
    if weakest:
        lines.append("- Weakest types by F1: " + ", ".join(f"{name} {f1:.2f}" for f1, name in weakest)
                     + ". [scores.not_classified.per_type]")
    critical = report.get("critical", {})
    if full and critical.get("pooled_strict_family") is not None:
        lines.append("- Recall on critical types, held against the brief's 0.90 with a file sent to a person "
                     f"counted as missed: {critical['pooled_strict_family']:.2f} with identity and address as one "
                     f"family, {critical['pooled_strict']:.2f} as two types. [critical.pooled_strict_family]")
    if critical.get("pooled") is not None:
        lines.append(f"- Critical types pooled: recall {critical['pooled']:.2f} when review is not a miss, "
                     f"{critical['pooled_strict']:.2f} when it is. [critical.pooled]")
    if critical.get("kyc_family") is not None:
        lines.append(f"- Identity and address as one KYC family: {critical['kyc_family']:.2f} "
                     f"(review not a miss), {critical.get('kyc_family_strict') or 0:.2f} (review a miss). "
                     "[critical.kyc_family]")
    off = report.get("off_list")
    if off and off["total"]:
        wrong = ", ".join(f"{k} {v}" for k, v in off["wrongly_labelled"].items()) or "none"
        lines.append(f"- Files that are none of the 15: {off['total']}, of which {off.get('labelled', 0)} were "
                     f"labelled none of the 15 and {off['to_review']} went to a person; "
                     f"wrongly labelled as: {wrong}. [off_list]")
    missed = (off or {}).get("missed_as_off_list") or {}
    if missed:
        named = ", ".join(f"{name.split(' (')[0]} {n}" for name, n in missed.items())
        lines.append(f"- {sum(missed.values())} files of the 15 were labelled none of the 15, which is a miss: "
                     f"{named}. [off_list.missed_as_off_list]")
    for group, label in (("seen", "Layouts seen in training"), ("held_out", "Layouts held out of training")):
        if group in report.get("by_layout_seen", {}):
            lines.append(_tally(label, report["by_layout_seen"][group], f"by_layout_seen.{group}"))
    for language, cell in report.get("by_language", {}).items():
        if language != "en":
            lines.append(_tally(f"Files in language {language}", cell, f"by_language.{language}"))
    for source, label in (("generated", "Generated files"), ("readymade", "Ready-made dataset files"),
                          ("public", "Real public documents")):
        if source in report["by_source"]:
            lines.append(_tally(label, report["by_source"][source], f"by_source.{source}"))
    for tag, label in (("poor", "Poor-quality pictures"), ("turned", "Sideways or upside-down pictures")):
        if tag in report["by_tag"]:
            lines.append(_tally(label, report["by_tag"][tag], f"by_tag.{tag}"))

    if full:
        lines += _full_lines(report)

    lines += ["", "## Cost", ""]
    lines.append(f"- OCR took a mean of {ocr['mean_seconds']:.2f} and a median of {ocr['median_seconds']:.2f} "
                 f"seconds a page on this laptop, over {ocr['pages']} pages. [ocr]")
    by_source = ocr.get("by_source", {})
    if "public" in by_source and "generated" in by_source:
        real, made = by_source["public"], by_source["generated"]
        lines.append(f"- Reading a page took a mean of {real['mean_seconds']:.2f} seconds on real public documents "
                     f"({real['pages']} pages) and {made['mean_seconds']:.2f} on generated ones "
                     f"({made['pages']} pages). [ocr.by_source]")
    lines.append(f"- Cost per run file: ₹{cost['per_run_file']:.6f}, against a budget of ₹0.02 a file. "
                 "[cost.per_run_file]")
    if full:
        lines.append("- Cost per run file as the bill prices it, with spot-checks at the design's share of "
                     f"accepted files: ₹{cost['priced_per_run_file']:.6f}. [cost.priced_per_run_file]")
    largest = sorted(cost["by_step"].items(), key=lambda item: item[1], reverse=True)[:3]
    if largest:
        lines.append("- Largest costs by step: " + ", ".join(f"{step} ₹{value:.4f}" for step, value in largest)
                     + ". [cost.by_step]")
    projection = report["projection"]
    if projection is None:
        lines.append("- No projected bill: nothing was measured in a format the brief lists. [projection]")
    else:
        assumed = ", ".join(projection["assumed_formats"]) or "none"
        verdict = "within" if projection["within_budget"] else "over"
        lines.append(f"- Projected bill for 5,000,000 files: ₹{projection['total']:,.0f}, {verdict} the ₹1,00,000 cap, "
                     f"including a 15% buffer of ₹{projection['buffer']:,.0f}. Formats not measured and priced at "
                     f"the measured average: {assumed}. [projection]")
        what_if = projection.get("if_pictures_read_like_public")
        if what_if:
            verdict = "within" if what_if["within_budget"] else "over"
            lines.append(f"- If every picture took as long to read as the real public pages did "
                         f"({what_if['ratio']:.1f} times as long as generated pages, measured on "
                         f"{what_if['public_pages']} pages), the projected bill would be ₹{what_if['total']:,.0f}, "
                         f"{verdict} the cap. [projection.if_pictures_read_like_public]")

    if stress is not None:
        lines += _stress_lines(stress)

    lines += ["", "## Read these numbers with care", ""]
    lines += [f"- {note} [notes]" for note in report["notes"]]
    return "\n".join(lines) + "\n"
