import json

import pytest
from corpusgen.build import TruthRow
from docsort.meter import CostMeter
from docsort.metrics import wilson_interval
from docsort.report import build_report, render_markdown
from docsort.results import FileResult
from docsort.taxonomy import DocType as T


def sample(split="dev"):
    truth = {
        "a.pdf": TruthRow("a.pdf", T.BANK_STATEMENT, "bank_a", "generated", ("form:typed_pdf",)),
        "b.jpg": TruthRow("b.jpg", T.BANK_STATEMENT, "bank_b", "generated", ("form:jpg", "poor")),
        "c.pdf": TruthRow("c.pdf", T.ITR, "ready:itr", "readymade", ("source:readymade",)),
    }
    meter = CostMeter()
    meter.cpu("pilot:ocr", 1.0, "p.jpg"); meter.read("a.pdf"); meter.cpu("ocr", 2.0, "b.jpg")
    results = [
        FileResult("a.pdf", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf", cost=0.000033, steps=("read",)),
        FileResult("b.jpg", None, "review", "unsure", lane="picture", real_format="jpg", cost=meter.by_file()["b.jpg"], steps=("ocr",), detail=("no_sign",)),
        FileResult("c.pdf", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf"),
    ]
    return build_report(results, truth, meter, split=split)


def test_report_content():
    report = sample()
    json.dumps(report)                                             # must be JSON-ready
    assert report["split"] == "dev"
    assert report["files"] == {"run": 3, "accepted": 2, "copied": 0, "review": 1, "set_aside": 0}
    assert report["review_by_reason"] == {"unsure": 1}
    assert report["unsure_by_cause"] == {"no_sign": 1}
    assert report["scores"]["not_classified"]["per_type"]["Bank Statement"]["support"] == 2
    assert report["by_tag"]["poor"] == {"files": 1, "correct": 0, "wrong": 0, "review": 1}
    assert report["by_source"]["readymade"] == {"files": 1, "correct": 0, "wrong": 1, "review": 0}
    assert set(report["cost"]["by_format"]) == {"pdf", "jpg"} and report["cost"]["pilot"] > 0
    assert set(report["cost"]["by_lane"]) == {"text", "picture"}
    assert report["ocr"]["pages"] == 1 and report["projection"]["total"] > 0
    assert "This is the cheap-checks-only design, kept for comparison: a file the signs and the small model cannot settle goes straight to a person." in report["notes"]


def test_ocr_seconds_are_the_measured_ones_not_the_billed_ones():
    assert sample()["ocr"]["mean_seconds"] == 2.0                  # billed as 4.0 after the laptop factor


def test_markdown_uses_the_briefs_names_and_shows_ranges():
    text = render_markdown(sample())
    assert text.splitlines()[0] == "# Five-type slice report: development data"
    assert render_markdown(sample("sealed")).splitlines()[0] == "# Five-type slice report: sealed test data"
    assert "Bank Statement" in text and "ITR" in text and "BANK_STATEMENT" not in text
    assert " to " in text and "This is the cheap-checks-only design, kept for comparison: a file the signs and the small model cannot settle goes straight to a person." in text


def all_correct(n=20):
    truth = {f"f{i}.pdf": TruthRow(f"f{i}.pdf", T.ITR if i % 2 else T.BANK_STATEMENT, "x", "generated", ())
             for i in range(n)}
    return truth, [FileResult(k, row.doc_type, "accepted", real_format="pdf") for k, row in truth.items()]


def test_macro_f1_range_is_never_zero_width():
    truth, results = all_correct()
    card = build_report(results, truth, CostMeter())["scores"]["left_out"]
    low, high = card["macro_f1_range"]
    assert card["macro_f1"] == 1.0 and high == 1.0
    assert low == pytest.approx(wilson_interval(20, 20)[0]) and low < 1.0


def test_macro_f1_range_spans_other_pilot_draws():
    truth, results = all_correct()
    everything_itr = [FileResult(k, T.ITR, "accepted", real_format="pdf") for k in truth]
    card = build_report(results, truth, CostMeter(),
                        other_draws=[everything_itr, everything_itr, results])["scores"]["left_out"]
    assert card["draws"] == 4 and card["macro_f1_range"][0] < 0.5 and card["macro_f1_range"][1] == 1.0


def test_notes_say_which_costs_are_measured_live():
    assert any("measured live" in note for note in sample()["notes"])


def test_a_run_with_nothing_accepted_still_reports():
    truth = {"a.pdf": TruthRow("a.pdf", T.ITR, "itrv_a", "generated", ())}
    meter = CostMeter(); meter.read("a.pdf")
    report = build_report([FileResult("a.pdf", None, "review", "unsure", real_format="pdf", cost=0.000033)], truth, meter)
    assert report["scores"]["not_classified"]["macro_f1"] == 0.0 and render_markdown(report)


def test_an_empty_run_still_reports():
    report = build_report([], {}, CostMeter())
    assert report["files"]["run"] == 0 and report["projection"] is None and render_markdown(report)


# ---- plan 2: seen/unseen, language, settings, strict KYC, off-list, ranges ----
def wider():
    truth = {
        "a.pdf": TruthRow("a.pdf", T.BANK_STATEMENT, "bank_a", "generated", ("form:typed_pdf",)),
        "e.pdf": TruthRow("e.pdf", T.BANK_STATEMENT, "bank_e", "generated", ("form:typed_pdf", "lang:hi"),
                          language="hi+en", held_out=True),
        "p.jpg": TruthRow("p.jpg", T.PROOF_OF_IDENTITY, "pan_a", "generated", ("form:jpg", "id:context")),
        "q.jpg": TruthRow("q.jpg", T.PROOF_OF_ADDRESS, "aadhaar_back", "generated", ("form:jpg",)),
        "f.pdf": TruthRow("f.pdf", T.NONE, "form16", "public", ("form:typed_pdf", "off:form16", "source:public")),
        "x.xlsx": TruthRow("x.xlsx", T.BANK_STATEMENT, "bank_c", "generated", ("form:xlsx",)),
    }
    results = [
        FileResult("a.pdf", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf", cost=0.0001),
        FileResult("e.pdf", None, "review", "unsure", lane="text", real_format="pdf", cost=0.0001),
        FileResult("p.jpg", T.PROOF_OF_IDENTITY, "accepted", lane="picture", real_format="jpg", cost=0.003),
        FileResult("q.jpg", None, "review", "id_document", lane="picture", real_format="jpg", cost=0.003),
        FileResult("f.pdf", T.ITR, "accepted", lane="text", real_format="pdf", cost=0.0001),
        FileResult("x.xlsx", T.BANK_STATEMENT, "accepted", lane="text", real_format="xlsx", cost=0.0001),
    ]
    settings = {"set": "stream", "seed": 7, "pilot_files": 10, "laptop_factor": 2.0, "reader": "routed[x|y]"}
    return build_report(results, truth, CostMeter(), split="dev", other_draws=[results, results], settings=settings)


def test_seen_and_held_out_layouts_are_counted_apart():
    report = wider()
    assert report["by_layout_seen"]["held_out"] == {"files": 1, "correct": 0, "wrong": 0, "review": 1}
    assert report["by_layout_seen"]["seen"]["files"] == 5
    assert report["by_language"]["hi+en"]["files"] == 1 and "public" in report["by_source"]
    assert report["by_tag_group"]["id_role"]["files"] == 1
    assert report["by_brief_format"]["xlsx"]["files"] == 1


def test_settings_appear_in_the_markdown():
    text = render_markdown(wider())
    assert "Run settings" in text and "routed[x|y]" in text and "Stream report" in text


def test_strict_kyc_counts_review_as_a_miss_and_off_list_mislabels_are_named():
    report = wider()
    assert report["critical"]["kyc_family"] == 1.0 and report["critical"]["kyc_family_strict"] == 0.5
    assert report["off_list"] == {"total": 1, "to_review": 0, "labelled": 0, "wrongly_labelled": {"ITR": 1},
                                  "missed_as_off_list": {}}
    assert report["review_by_reason"]["id_document"] == 1


def test_per_type_f1_ranges_contain_the_value():
    report = wider()
    for cell in report["scores"]["not_classified"]["per_type"].values():
        low, high = cell["f1_range"]
        assert low <= cell["f1"] <= high


def test_projection_maps_real_formats_to_the_brief():
    report = wider()
    assert "xlsx" not in report["projection"]["assumed_formats"]
    assert "pdf" not in report["projection"]["assumed_formats"]


def test_a_stress_report_carries_no_bill_and_no_draw_ranges():
    report = wider()
    stress = build_report([], {}, CostMeter(), split="dev", settings={"set": "stress"})
    assert stress["projection"] is None and "not priced" in render_markdown(stress)
    truth = {"a.pdf": TruthRow("a.pdf", T.BANK_STATEMENT, "bank_a", "generated", ("form:typed_pdf",))}
    results = [FileResult("a.pdf", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf", cost=0.0001)]
    one = build_report(results, truth, CostMeter(), split="dev", settings={"set": "stress", "model": "stream pilot"})
    text = render_markdown(one)
    assert "1.00 (1.00 to 1.00)" not in text.split("### Per type")[1]      # no zero-width F1 range without draws
    assert report["projection"] is not None


def test_tag_groups_count_hard_cases_only():
    report = wider()
    groups = report["by_tag_group"]
    assert "formats" not in groups and "source" not in groups      # every file has a format and a source
    assert "misleading" not in groups                               # an ordinary file name is not a hard case
    truth = {"m.pdf": TruthRow("m.pdf", T.BANK_STATEMENT, "bank_a", "generated",
                               ("form:typed_pdf", "name:misleading", "source:generated")),
             "u.pdf": TruthRow("u.pdf", T.BANK_STATEMENT, "bank_a", "generated",
                               ("form:typed_pdf", "name:uninformative", "wrong_extension"))}
    results = [FileResult("m.pdf", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf"),
               FileResult("u.pdf", None, "review", "unsure", lane="text", real_format="pdf")]
    groups = build_report(results, truth, CostMeter(), settings={"set": "stream"})["by_tag_group"]
    assert groups == {"misleading": {"files": 2, "correct": 1, "wrong": 0, "review": 1}}


def by_source_report():
    truth = {
        "g1.jpg": TruthRow("g1.jpg", T.BANK_STATEMENT, "bank_a", "generated", ()),
        "g2.jpg": TruthRow("g2.jpg", T.BANK_STATEMENT, "bank_a", "generated", ()),
        "p1.pdf": TruthRow("p1.pdf", T.LOAN_APPLICATION, "public:bank", "public", ()),
    }
    meter = CostMeter()
    meter.cpu("ocr", 1.0, "g1.jpg"); meter.cpu("ocr", 2.0, "g2.jpg"); meter.cpu("ocr", 6.0, "p1.pdf")
    meter.cpu("pilot:ocr", 9.0, "g1.jpg")                          # a pilot reading is not a run page
    results = [FileResult(k, None, "review", "unsure", lane="picture", real_format="jpg") for k in truth]
    return build_report(results, truth, meter)


def test_ocr_seconds_are_shown_by_where_the_page_came_from():
    # Generated pages carry less print than real ones, so the bill leans on how long real pages take.
    report = by_source_report()
    assert report["ocr"]["by_source"] == {"generated": {"pages": 2, "mean_seconds": 1.5},
                                          "public": {"pages": 1, "mean_seconds": 6.0}}
    assert "| public | 1 | 6.00 |" in render_markdown(report)
    assert sample()["ocr"]["by_source"] == {"generated": {"pages": 1, "mean_seconds": 2.0}}


def test_without_pilot_draws_an_imperfect_macro_f1_carries_no_borrowed_range():
    # The fallback bound counts files that were right, which is not macro-F1 once files go to review.
    truth = {f"f{i}.pdf": TruthRow(f"f{i}.pdf", T.ITR if i % 2 else T.BANK_STATEMENT, "x", "generated", ())
             for i in range(20)}
    results = [FileResult(k, row.doc_type, "accepted", real_format="pdf") if i < 8
               else FileResult(k, None, "review", "unsure", real_format="pdf")
               for i, (k, row) in enumerate(truth.items())]
    report = build_report(results, truth, CostMeter(), settings={"set": "stress"})
    strict, left = report["scores"]["not_classified"], report["scores"]["left_out"]
    assert strict["macro_f1"] == pytest.approx(4 / 7)
    assert strict["macro_f1_range"] == [strict["macro_f1"], strict["macro_f1"]]
    assert left["macro_f1"] == 1.0 and left["macro_f1_range"][0] == pytest.approx(wilson_interval(8, 8)[0])
    rows = [line for line in render_markdown(report).splitlines() if line.startswith("| A file sent to a person")]
    assert rows[0] == "| A file sent to a person counts as not classified | 0.57 |"
    assert rows[1].startswith("| A file sent to a person is left out | 1.00 (0.")


def test_the_bill_is_also_projected_as_if_every_picture_read_like_a_real_page():
    truth = {"g1.jpg": TruthRow("g1.jpg", T.BANK_STATEMENT, "bank_a", "generated", ()),
             "g2.jpg": TruthRow("g2.jpg", T.BANK_STATEMENT, "bank_a", "generated", ()),
             "p1.jpg": TruthRow("p1.jpg", T.LOAN_APPLICATION, "public:bank", "public", ())}
    meter = CostMeter()
    for key, seconds in (("g1.jpg", 1.0), ("g2.jpg", 2.0), ("p1.jpg", 6.0)):
        meter.read(key)
        meter.cpu("ocr", seconds, key)
    results = [FileResult(k, None, "review", "unsure", lane="picture", real_format="jpg", cost=meter.by_file()[k])
               for k in truth]
    report = build_report(results, truth, meter, settings={"set": "stream"})
    what_if = report["projection"]["if_pictures_read_like_public"]
    assert what_if["ratio"] == pytest.approx(4.0) and what_if["public_pages"] == 1
    # Every OCR second becomes four; the reads stay as they were. One format measured, so it prices them all.
    reads = sum(c.rupees for c in meter.charges if c.kind == "read")
    ocr = sum(c.rupees for c in meter.charges if c.step == "ocr")
    assert what_if["total"] == pytest.approx(1.15 * 5_000_000 * (reads + 4.0 * ocr) / 3)
    assert what_if["total"] > report["projection"]["total"]
    assert "If every picture took as long to read as the real public pages" in render_markdown(report)
    assert "if_pictures_read_like_public" not in sample()["projection"]       # no public pages, no such line


# ---- plan 3: "none of the 15" is a label ----
def off_list_report():
    truth = {"a": TruthRow("a", T.NONE, "form16", "generated", ()),
             "b": TruthRow("b", T.PROPERTY_COLLATERAL, "sale_deed_en", "generated", ()),
             "c": TruthRow("c", T.BANK_STATEMENT, "bank_a", "generated", ())}
    results = [FileResult("a", T.NONE, "accepted", lane="text", real_format="pdf"),
               FileResult("b", T.NONE, "accepted", lane="text", real_format="pdf"),
               FileResult("c", T.BANK_STATEMENT, "accepted", lane="text", real_format="pdf")]
    return build_report(results, truth, CostMeter(), split="dev")


def test_the_report_counts_off_list_labels_and_files_of_the_15_lost_to_them():
    report = off_list_report()
    assert report["off_list"]["labelled"] == 1 and report["off_list"]["to_review"] == 0
    assert report["off_list"]["missed_as_off_list"] == {"Property & Collateral Documents (sale deed, title, valuation report)": 1}
    assert report["files"]["accepted"] == 3
    text = render_markdown(report)
    assert "1 labelled none of the 15" in text
    assert "Files of the 15 labelled none of the 15, which is a miss: Property & Collateral Documents" in text


# ---- plan 3: the full pipeline's report ----
def full(split="dev"):
    row = lambda key, kind, layout="x": TruthRow(key, kind, layout, "generated", ("form:typed_pdf",))   # noqa: E731
    truth = {
        "applications/A1/pan.jpg": row("applications/A1/pan.jpg", T.PROOF_OF_IDENTITY),
        "applications/A1/aadhaar.jpg": row("applications/A1/aadhaar.jpg", T.PROOF_OF_ADDRESS),
        "s.pdf": row("s.pdf", T.BANK_STATEMENT), "d.pdf": row("d.pdf", T.PROPERTY_COLLATERAL),
        "l.pdf": row("l.pdf", T.LEGAL_CONTRACT), "n.pdf": row("n.pdf", T.SALARY_SLIP),
        "u.jpg": row("u.jpg", T.ITR), "w.pdf": row("w.pdf", T.GST),
    }
    meter = CostMeter()
    meter.read("p1.pdf", step="pilot:read"); meter.tokens("pilot:llm", 1200, 8, "p1.pdf")
    meter.read("p2.pdf", step="pilot:read")
    for key in truth:
        meter.read(key); meter.cpu("open", 0.1, key)
    meter.cpu("fix:pages", 0.5, "d.pdf"); meter.tokens("llm", 700, 6, "d.pdf")
    meter.tokens("llm", 650, 6, "l.pdf")
    meter.cpu("fix:reread", 2.0, "u.jpg"); meter.tokens("llm", 300, 6, "u.jpg"); meter.tokens("llm:deeper", 900, 6, "u.jpg")
    meter.tokens("spot:llm", 1200, 8, "s.pdf"); meter.tokens("spot:llm", 1200, 8, "n.pdf")
    done = lambda key, label, outcome, **more: FileResult(                                              # noqa: E731
        key, label, outcome, lane="text", real_format=key.rsplit(".", 1)[-1], cost=meter.spent_on(key), **more)
    results = [
        done("applications/A1/pan.jpg", T.PROOF_OF_IDENTITY, "accepted", decided_by="cheap"),
        done("applications/A1/aadhaar.jpg", T.PROOF_OF_IDENTITY, "accepted", decided_by="side", detail=("aadhaar",)),
        done("s.pdf", T.BANK_STATEMENT, "accepted", decided_by="cheap"),
        done("d.pdf", T.PROPERTY_COLLATERAL, "accepted", decided_by="llm+check", fixes=("pages", "llm")),
        done("l.pdf", None, "review", reason="unsure", fixes=("llm",), detail=("no_sign",)),
        done("n.pdf", None, "review", reason="spot_check", detail=("6", "1")),      # was called a salary slip, rightly
        done("u.jpg", T.ITR, "accepted", decided_by="llm+check", fixes=("reread", "llm", "deeper")),
        done("w.pdf", None, "review", reason="budget", detail=("no_sign",)),
    ]
    cut = lambda accept: {"accept": accept, "hint": 1.01}                                               # noqa: E731
    run = {
        "pipeline": "full", "llm": "ollama:qwen3:4b:seed7", "spot_share": 0.10, "budget_per_file": 0.02,
        "dial": {"budget": 0.14, "per_file": 0.0174, "path": [[4, 0.12, 1], [8, 0.13, 2]], "levels": {"1": 4, "2": 4},
                 "tightened_at": None, "could_not_afford_from": None},
        "pilot": {"files": 2, "person_labelled": 1, "llm_right": 9, "llm_asked": 10, "scored": 120, "critical_missed": 0,
                  "llm_labels_used": False,
                  "cutoffs": {"0.95": cut(0.62), "0.97": cut(0.80), "0.98": cut(1.01), "0.99": cut(1.01)},
                  "reread_below": 41, "llm_limit": 600, "accuracy_by_limit": {"300": [7, 10], "600": [8, 10], "1200": [8, 10]},
                  "agree": [6, 6], "page_one_disagreement": 0.1,
                  "id_defaults": {"aadhaar": "Proof of Address", "passport": "Proof of Identity",
                                  "driving_licence": "Proof of Address"}},
        "spot": {"checked": 3, "suspected": 1, "acted_on": True},
    }
    settings = {"set": "stream", "seed": 7, "pilot_files": 2, "laptop_factor": 2.0, "reader": "routed[x|y]"}
    return build_report(results, truth, meter, split=split, settings=settings, run=run)


def test_the_full_report_counts_the_llms_work_for_run_files_apart_from_the_pilots_and_the_spot_checks():
    llm = full()["llm"]
    assert llm["model"] == "ollama:qwen3:4b:seed7"
    assert llm["run"] == {"calls": 4, "files": 3, "tokens_in": 2550, "tokens_out": 24,
                          "rupees": pytest.approx(2550 * 22e-6 + 24 * 88e-6)}
    assert llm["share_of_files"] == pytest.approx(3 / 8) and llm["rupees_per_call"] == pytest.approx(llm["run"]["rupees"] / 4)
    assert (llm["pilot"]["calls"], llm["spot"]["calls"]) == (1, 2)


def test_the_full_report_says_what_each_second_look_and_each_way_of_deciding_came_to():
    report = full()
    assert report["pipeline"] == "full"
    assert report["fixes"] == {"deeper": {"files": 1, "labelled": 1}, "llm": {"files": 3, "labelled": 2},
                               "pages": {"files": 1, "labelled": 1}, "reread": {"files": 1, "labelled": 1}}
    assert report["decided_by"] == {"cheap": {"files": 2, "correct": 2, "wrong": 0},
                                    "llm+check": {"files": 2, "correct": 2, "wrong": 0},
                                    "side": {"files": 1, "correct": 0, "wrong": 1}}


def test_the_full_report_scores_identity_and_address_both_as_two_types_and_as_one_family():
    report = full()
    assert report["critical"]["pooled_strict"] == pytest.approx(2 / 4)             # the wrong role is a miss
    assert report["critical"]["pooled_strict_family"] == pytest.approx(3 / 4)      # as one family it is not
    assert report["critical"]["per_family_strict"]["Identity or address proof"] == 1.0
    scores = report["scores"]["not_classified"]
    assert scores["macro_f1_kyc_family"] > scores["macro_f1"]


def test_the_full_report_carries_the_dial_the_pilot_the_spot_checks_and_the_people():
    report = full()
    assert report["dial"]["path"] == [[4, 0.12, 1], [8, 0.13, 2]] and report["dial"]["budget"] == 0.14
    assert report["pilot"]["cutoffs"]["0.97"] == {"accept": 0.80, "hint": 1.01} and report["pilot"]["reread_below"] == 41
    # One spot-checked file went to a person. Its label had been right, so the second look was the one mistaken.
    assert report["spot_checks"] == {"share": 0.10, "priced_share": 0.005, "checked": 3, "suspected": 1,
                                     "truly_wrong": 0, "acted_on": True}
    human = report["human"]
    assert (human["review_files"], human["run_files"], human["pilot_person_labelled"]) == (3, 8, 1)
    assert human["review_share"] == pytest.approx(3 / 8)
    assert human["review_files_at_full_scale"] == round(3 / 8 * 5_000_000)


def test_the_bill_prices_spot_checks_at_the_designs_share_not_the_prototypes():
    report = full()
    cost = report["cost"]
    one_check = 1200 * 22e-6 + 8 * 88e-6
    assert cost["per_run_file"] - cost["priced_per_run_file"] == pytest.approx(2 * one_check * 0.95 / 8)
    by_step = cost["projected_by_step"]
    assert by_step["spot:llm"] == pytest.approx(2 * one_check * 0.05 / 8 * 5_000_000)
    assert by_step["llm"] == pytest.approx((1650 * 22e-6 + 18 * 88e-6) / 8 * 5_000_000)
    assert by_step["pilot (fixed)"] == pytest.approx(cost["pilot"] / 2 * 5000)
    assert report["projection"]["before_buffer"] < 5_000_000 * cost["per_run_file"] + by_step["pilot (fixed)"]


def test_the_full_reports_notes_say_the_llm_is_a_stand_in_whose_time_is_not_billed():
    report = full()
    notes = " ".join(report["notes"])
    assert "stands in for the brief's LLM API" in notes and "not billed" in notes
    assert "plan 3" not in notes and "provisional" not in notes


def test_the_full_report_reads_strict_recall_first_and_has_a_section_for_each_new_part():
    text = render_markdown(full())
    assert "## The brief's bars" in text and text.index("## The brief's bars") < text.index("## Files")
    for heading in ("## The LLM", "## Second looks", "## How labels were decided", "## Budget dial",
                    "## Spot-checks", "## Pilot and cut-offs", "## People"):
        assert heading in text, heading
    assert "Recall, a file sent to a person counted as missed" in text
    assert text.index("counted as missed") < text.index("not counted as missed")
    assert "| 0.97 | 0.80 |" in text and "cannot be certified" in text          # a cut-off, and a target with none
    assert "the small model learned from the person's labels only" in text
    assert "The laptop's time for the stand-in is not billed" in text


def test_the_cheap_pipelines_report_is_unchanged_in_kind():
    report = wider()
    assert report["pipeline"] == "cheap" and "llm" not in report and "dial" not in report
    assert "## The LLM" not in render_markdown(report)
