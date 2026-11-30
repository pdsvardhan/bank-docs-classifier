from docsort.factsheet import render_factsheet
from test_report import sample


def test_factsheet_is_plain_and_traceable():
    text = render_factsheet(sample())
    lines = text.splitlines()
    assert lines[0] == "Draft from the five-type slice. These numbers will change."
    assert lines[1] == "Scores are from the development data."
    assert "3 files were run: 2 accepted, 0 copied, 1 sent to review, 0 set aside. [files]" in text
    assert "Sent to review because unsure: 1. [review_by_reason]" in text
    assert "This is the cheap-checks-only design, kept for comparison: a file the signs and the small model cannot settle goes straight to a person. [notes]" in text
    assert "Bank Statement" in text and "BANK_STATEMENT" not in text
    bullets = [l for l in lines if l.startswith("- ")]
    assert bullets and all(l.rstrip().endswith("]") for l in bullets)


def test_factsheet_says_when_scores_come_from_sealed_data():
    assert render_factsheet(sample("sealed")).splitlines()[1] == "Scores are from the sealed test data."


def test_factsheet_explains_why_files_were_unsure():
    assert "Unsure because no strong sign was found: 1. [unsure_by_cause]" in render_factsheet(sample())


def test_factsheet_has_a_line_for_each_new_section():
    from test_report import wider
    text = render_factsheet(wider())
    assert text.splitlines()[0].startswith("Draft from the bucket-like stream")
    for field in ("[critical.kyc_family]", "[off_list]", "[by_layout_seen.held_out]", "[by_language.hi+en]",
                  "[by_source.public]"):
        assert field in text, field


def test_factsheet_appends_the_stress_sets_hard_cases():
    from test_report import wider
    stress = wider()
    text = render_factsheet(wider(), stress=stress)
    assert "## Hard cases, from the stress set" in text
    assert "[stress.by_tag_group.id_role]" in text and "[stress.files]" in text
    assert "## Hard cases" not in render_factsheet(wider())


def test_factsheet_compares_reading_time_on_real_and_generated_pages():
    from test_report import by_source_report
    text = render_factsheet(by_source_report())
    assert ("- Reading a page took a mean of 6.00 seconds on real public documents (1 pages) and 1.50 on "
            "generated ones (2 pages). [ocr.by_source]") in text
    assert "[ocr.by_source]" not in render_factsheet(sample())          # nothing to compare without public pages


def test_factsheet_says_how_real_public_documents_were_labelled():
    # Sealed files are never opened, so their labels cannot be checked by reading them.
    assert ("- Real public documents are labelled from their publishers' titles. The development ones were also "
            "read, and one label was corrected; the sealed ones are never opened. [notes]") in render_factsheet(sample())


def test_factsheet_gives_the_bill_if_pictures_read_like_real_pages():
    from docsort.meter import CostMeter
    from docsort.report import build_report
    from docsort.results import FileResult
    from docsort.taxonomy import DocType as T
    from docsort.truth import TruthRow
    truth = {"g.jpg": TruthRow("g.jpg", T.BANK_STATEMENT, "bank_a", "generated", ()),
             "p.jpg": TruthRow("p.jpg", T.LOAN_APPLICATION, "public:bank", "public", ())}
    meter = CostMeter()
    meter.cpu("ocr", 2.0, "g.jpg")
    meter.cpu("ocr", 5.0, "p.jpg")
    results = [FileResult(k, None, "review", "unsure", lane="picture", real_format="jpg", cost=meter.by_file()[k])
               for k in truth]
    text = render_factsheet(build_report(results, truth, meter, settings={"set": "stream"}))
    line = next(l for l in text.splitlines() if "[projection.if_pictures_read_like_public]" in l)
    assert line.startswith("- If every picture took as long to read as the real public pages did (2.5 times as long")
    assert "[projection.if_pictures_read_like_public]" not in render_factsheet(sample())


def test_factsheet_sizes_the_review_pile_in_hours_of_a_persons_time():
    # A pile nobody has time to read is not a result: one of three files here, scaled to the bucket.
    text = render_factsheet(sample())
    assert ("- 33% of files went to review. On 5,000,000 files that is about 1,666,667 files, or 13,889 hours of a "
            "person's time at 30 seconds a file (the 30 seconds is an assumption). [files]") in text


def test_factsheet_names_files_of_the_15_that_were_labelled_none_of_the_15():
    from test_report import off_list_report
    text = render_factsheet(off_list_report())
    assert ("1 files of the 15 were labelled none of the 15, which is a miss: "
            "Property & Collateral Documents 1. [off_list.missed_as_off_list]") in text
    assert "1 were labelled none of the 15" in text


def test_factsheet_has_a_traceable_line_for_each_part_of_the_full_run():
    from test_report import full
    text = render_factsheet(full())
    for field in ("[critical.pooled_strict_family]", "[scores.not_classified.macro_f1]", "[llm.run]", "[llm.model]",
                  "[fixes]", "[decided_by]", "[dial]", "[spot_checks]", "[pilot]", "[pilot.cutoffs]", "[human]",
                  "[cost.priced_per_run_file]"):
        assert field in text, field
    assert "The LLM was asked about 3 of 8 run files (38%)" in text
    assert "3 of 8 run files (38%) went to a person" in text
    assert "is not billed" in text and "plan 2" not in text.splitlines()[0]
    bullets = [line for line in text.splitlines() if line.startswith("- ")]
    assert all(line.rstrip().endswith("]") for line in bullets)
