import random

import pytest
from corpusgen.build import build_slice, read_truth
from corpusgen.layouts import LAYOUTS, generate
from docsort.bucket import Bucket, write_inventory
from docsort.decide import Cutoffs
from docsort.meter import CostMeter
from docsort.reader import CachedReader, ReadResult
from docsort.runner import SecondsCache, plan_run, run_slice, score_other_draws, split_pilot, stage0
from docsort.taxonomy import DocType as T


class WordsEngine:
    """Stands in for OCR: returns fixed text so the test needs no OCR program."""
    name = "fake"

    def read(self, png, langs="eng"):
        return ReadResult("Statement of Account Opening Balance Closing Balance", 0.9, 0, 0.5, "fake", False)


@pytest.fixture(scope="module")
def slice_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("slice")
    build_slice(out, n_per_type=8, seed=7)
    return out


def run(slice_dir, tmp_path, engine=WordsEngine()):
    meter = CostMeter()
    bucket = Bucket(slice_dir / "bucket", meter)
    truth = {k: r.doc_type for k, r in read_truth(slice_dir / "truth.csv").items()}
    out = run_slice(bucket, CachedReader(tmp_path / "cache", engine), truth, meter)
    return out, meter, bucket, read_truth(slice_dir / "truth.csv")


def test_stage0_uses_the_inventory_only(slice_dir):
    meter = CostMeter()
    rows = Bucket(slice_dir / "bucket", meter).inventory()
    s0 = stage0(rows)
    assert meter.total() == 0
    assert all(r.size >= 1024 for r in s0.order) and all(k not in s0.copies for k in s0.set_aside)
    assert len({r.checksum for r in s0.order}) == len(s0.order)
    assert len(s0.order) + len(s0.copies) + len(s0.set_aside) == len(rows)
    assert [r.key for r in stage0(rows, seed=7).order] == [r.key for r in s0.order]
    assert [r.key for r in stage0(rows, seed=8).order] != [r.key for r in s0.order]


def test_split_pilot_is_seeded_and_complete(slice_dir):
    rows = Bucket(slice_dir / "bucket", CostMeter()).inventory()
    pilot, rest = split_pilot(rows)
    assert len(pilot) == round(0.25 * len(rows)) and len(pilot) + len(rest) == len(rows)
    assert {r.key for r in pilot}.isdisjoint({r.key for r in rest})
    assert [r.key for r in split_pilot(rows)[0]] == [r.key for r in pilot]


def test_every_run_file_gets_exactly_one_result(slice_dir, tmp_path):
    out, meter, bucket, truth = run(slice_dir, tmp_path)
    keys = [r.key for r in out.results]
    assert len(keys) == len(set(keys)) and set(keys) | out.pilot_keys == set(truth)
    assert set(keys).isdisjoint(out.pilot_keys)
    assert {r.outcome for r in out.results} <= {"accepted", "copied", "review", "set_aside"}
    assert all((r.label is not None) == (r.outcome in {"accepted", "copied"}) for r in out.results)


def test_special_files_get_the_right_outcome(slice_dir, tmp_path):
    out, _, _, truth = run(slice_dir, tmp_path)
    by_key = {r.key: r for r in out.results}
    for key, row in truth.items():
        if key not in by_key or row.copy_of:
            continue
        if "empty" in row.tags:
            assert (by_key[key].outcome, by_key[key].reason, by_key[key].cost) == ("set_aside", "empty", 0.0)
        if "locked" in row.tags:
            assert (by_key[key].outcome, by_key[key].reason) == ("review", "locked")
        if "damaged" in row.tags:
            assert (by_key[key].outcome, by_key[key].reason) == ("review", "damaged")


def test_unsure_files_say_which_conditions_failed(slice_dir, tmp_path):
    out, _, _, _ = run(slice_dir, tmp_path)
    unsure = [r for r in out.results if r.reason == "unsure" and r.outcome == "review" and r.cost > 0]
    allowed = {"no_sign", "conflicting_sign", "disagree", "below_cutoff", "critical_hint"}
    assert unsure and all(r.detail and set(r.detail) <= allowed for r in unsure)
    assert all(r.detail == () for r in out.results if r.outcome == "accepted")


def test_copies_cost_nothing_and_follow_their_original(slice_dir, tmp_path):
    out, meter, _, truth = run(slice_dir, tmp_path)
    reads = {c.file_key for c in meter.charges if c.kind == "read"}
    read_counts = [c.file_key for c in meter.charges if c.kind == "read"]
    assert len(read_counts) == len(reads)                      # no file is read twice
    sums = {row.key: row.checksum for row in Bucket(slice_dir / "bucket", CostMeter()).inventory()}
    for r in out.results:
        if r.outcome == "copied":
            assert r.cost == 0.0 and r.key not in reads
            originals = [x for x in out.results if sums[x.key] == sums[r.key] and x.outcome == "accepted"]
            assert len(originals) == 1 and originals[0].label == r.label


def test_the_ledger_adds_up(slice_dir, tmp_path):
    out, meter, _, _ = run(slice_dir, tmp_path)
    pilot_cost = sum(c.rupees for c in meter.charges if c.step.startswith("pilot:"))
    assert meter.total() == pytest.approx(pilot_cost + sum(r.cost for r in out.results))
    assert "pilot:train" in meter.by_step() and "decide" in meter.by_step()


def test_same_seed_same_results(slice_dir, tmp_path):
    a = run(slice_dir, tmp_path / "a")[0]
    b = run(slice_dir, tmp_path / "b")[0]
    assert [(r.key, r.label, r.outcome, r.reason) for r in a.results] == \
           [(r.key, r.label, r.outcome, r.reason) for r in b.results]


def test_without_an_ocr_program_pictures_go_to_review_and_the_run_finishes(slice_dir, tmp_path):
    out, _, _, _ = run(slice_dir, tmp_path, engine=None)
    pictures = [r for r in out.results if r.lane == "picture"]
    assert pictures and {r.reason for r in pictures} == {"reader_unavailable"}
    assert all(r.outcome == "review" for r in pictures)


class BrokenEngine:
    name = "broken"

    def read(self, png, langs="eng"):
        raise RuntimeError("the OCR program crashed")


def test_a_crashing_ocr_program_sends_pictures_to_review_and_the_run_finishes(slice_dir, tmp_path):
    out, _, _, _ = run(slice_dir, tmp_path, engine=BrokenEngine())
    pictures = [r for r in out.results if r.lane == "picture" and r.cost > 0]
    assert pictures and {r.reason for r in pictures} == {"error"}


def test_no_scored_file_is_a_copy_of_a_pilot_file(slice_dir, tmp_path):
    out, _, bucket, _ = run(slice_dir, tmp_path)
    sums = {row.key: row.checksum for row in bucket.inventory()}
    pilot_sums = {sums[key] for key in out.pilot_keys}
    assert pilot_sums and not any(sums[r.key] in pilot_sums for r in out.results)


def test_run_slice_needs_labels_for_pilot_files_only(slice_dir, tmp_path):
    meter = CostMeter()
    bucket = Bucket(slice_dir / "bucket", meter)
    truth = {k: r.doc_type for k, r in read_truth(slice_dir / "truth.csv").items()}
    _, pilot, _ = plan_run(bucket.inventory())
    only_pilot = {row.key: truth[row.key] for row in pilot}
    out = run_slice(bucket, CachedReader(tmp_path / "cache", WordsEngine()), only_pilot, meter)
    assert out.model is not None and {row.key for row in pilot} <= out.pilot_keys


def typed_bucket(folder):
    """Typed PDFs only, so no OCR is needed and the cheap step is able to accept."""
    rng = random.Random(7)
    truth = {}
    for doc_type in (T.BANK_STATEMENT, T.SALARY_SLIP, T.ITR):
        for i in range(12):
            key = f"docs/{doc_type.name.lower()}_{i:02d}.pdf"
            path = folder / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(generate(doc_type, LAYOUTS[doc_type][0], rng).pdf)
            truth[key] = doc_type
    (folder / "extra").mkdir()
    for n, key in enumerate(sorted(truth)[::6]):                   # six exact copies
        copy_key = f"extra/again_{n}.pdf"
        (folder / copy_key).write_bytes((folder / key).read_bytes())
        truth[copy_key] = truth[key]
    write_inventory(folder)
    return truth


def test_typed_files_are_accepted_and_their_copies_follow(tmp_path):
    truth = typed_bucket(tmp_path / "bucket")
    meter = CostMeter()
    bucket = Bucket(tmp_path / "bucket", meter)
    out = run_slice(bucket, CachedReader(tmp_path / "cache", None), truth, meter, cutoffs=Cutoffs(accept=0.5))
    accepted = [r for r in out.results if r.outcome == "accepted"]
    copied = [r for r in out.results if r.outcome == "copied"]
    assert accepted and copied
    assert all(r.label == truth[r.key] for r in accepted + copied)
    assert all(r.cost > 0 and "decide" in r.steps for r in accepted)
    assert all(r.cost == 0.0 and r.steps == () for r in copied)


def test_other_pilot_draws_reuse_the_evidence_and_bill_nothing(slice_dir, tmp_path):
    out, meter, _, truth = run(slice_dir, tmp_path)
    before = meter.total()
    types = {k: r.doc_type for k, r in truth.items()}
    draws = score_other_draws(out, types, seeds=[101, 102, 103])
    assert len(draws) == 3 and meter.total() == before
    for results in draws:
        keys = [r.key for r in results]
        assert len(keys) == len(set(keys)) and set(keys) < set(types)
    assert len({tuple(sorted(r.key for r in results)) for results in draws}) > 1     # the draws differ


def test_a_second_run_bills_the_same_seconds_for_opening(slice_dir, tmp_path):
    def once():
        meter = CostMeter()
        bucket = Bucket(slice_dir / "bucket", meter)
        truth = {k: r.doc_type for k, r in read_truth(slice_dir / "truth.csv").items()}
        run_slice(bucket, CachedReader(tmp_path / "cache", WordsEngine()), truth, meter,
                  timings=SecondsCache(tmp_path / "seconds.json"))
        return meter.by_step()
    first, second = once(), once()
    assert first["open"] == second["open"] and first["pilot:open"] == second["pilot:open"]


def test_a_pilot_too_small_to_train_sends_files_to_review(slice_dir, tmp_path):
    meter = CostMeter()
    bucket = Bucket(slice_dir / "bucket", meter)
    out = run_slice(bucket, CachedReader(tmp_path / "cache", WordsEngine()), {}, meter, pilot_share=0.0)
    assert out.model is None and out.pilot_keys == frozenset()
    decided = [r for r in out.results if r.outcome == "review" and r.reason == "no_model"]
    assert decided and not any(r.outcome == "accepted" for r in out.results)


def test_an_empty_bucket_runs_to_an_empty_result(tmp_path):
    (tmp_path / "bucket").mkdir()
    write_inventory(tmp_path / "bucket")
    meter = CostMeter()
    out = run_slice(Bucket(tmp_path / "bucket", meter), CachedReader(tmp_path / "cache", None), {}, meter)
    assert out.results == () and meter.total() == 0


# ---- plan 2: review reasons from the new decision outcomes ----
from docsort.opener import Lane
from docsort.runner import Evidence, _judge


class _Model:
    def __init__(self, probs):
        self.probs = probs

    def predict_proba(self, text):
        return self.probs


def test_an_off_list_file_is_labelled_and_an_id_document_gets_its_own_review_reason():
    form16 = Evidence("k", Lane.TEXT, "pdf", "FORM NO. 16 Certificate under section 203 " * 3, None, None)
    assert _judge(form16, _Model({T.NONE: 0.97, T.ITR: 0.03}), Cutoffs())[:3] == (T.NONE, "accepted", None)
    # An Aadhaar sign needs the card's wording and a number whose check digit is right.
    from docsort.validators import verhoeff_check_digit
    body = "49837261054"
    number = f"{body[:4]} {body[4:8]} {body[8:]}{verhoeff_check_digit(body)}"
    card = Evidence("k", Lane.TEXT, "pdf", f"Unique Identification Authority of India Address {number} " * 3,
                    None, None)
    label, outcome, reason, detail = _judge(card, _Model({T.PROOF_OF_ADDRESS: 0.7, T.PROOF_OF_IDENTITY: 0.3}),
                                            Cutoffs())
    assert (outcome, reason, detail) == ("review", "id_document", ("aadhaar",))


# ---- plan 2: held-out layouts, evidence fields, routing reader ----
def test_held_out_pilot_files_are_neither_trained_on_nor_scored(slice_dir, tmp_path):
    meter = CostMeter()
    bucket = Bucket(slice_dir / "bucket", meter)
    truth = {k: r.doc_type for k, r in read_truth(slice_dir / "truth.csv").items()}
    plan, pilot, _ = plan_run(bucket.inventory())
    excluded = frozenset(row.key for row in pilot[:3])
    out = run_slice(bucket, CachedReader(tmp_path / "cache", WordsEngine()), truth, meter,
                    exclude_from_training=excluded)
    scored = {r.key for r in out.results}
    assert excluded.isdisjoint(scored) and excluded <= out.pilot_keys
    assert out.trained_on.isdisjoint(excluded)


def test_evidence_keeps_page_count_parts_and_script(slice_dir, tmp_path):
    out, *_ = run(slice_dir, tmp_path)
    pictures = [e for e in out.evidence.values() if e.lane is Lane.PICTURE and e.reason is None]
    assert pictures and all(e.page_count is not None and e.parts >= 1 for e in pictures)


def test_routing_reader_sends_indian_pages_to_the_indic_engine():
    from conftest import FakeReader
    from docsort.reader import RoutingReader
    latin, indic = FakeReader("latin", engine_id="L"), FakeReader("indic", engine_id="I")
    router = RoutingReader(latin, indic, detect=lambda png: (0, "Devanagari"))
    result = router.read(b"png", langs="auto")
    assert result.text == "indic" and result.script == "Devanagari" and "hin" in result.langs
    router = RoutingReader(latin, indic, detect=lambda png: (0, "Latin"))
    assert router.read(b"png").text == "latin"
    assert router.engine_id == "routed[L|I]"


def test_another_draw_with_the_runs_own_seed_repeats_the_run(slice_dir, tmp_path):
    out, _, _, truth = run(slice_dir, tmp_path)
    types = {k: r.doc_type for k, r in truth.items()}
    (again,) = score_other_draws(out, types, seeds=[7])
    def essence(results):
        return sorted((r.key, r.label, r.outcome, r.reason, r.detail) for r in results)
    assert essence(again) == essence(out.results)


# ---- judging a set with a model trained elsewhere (the stress set uses the stream's pilot) ----
from docsort.runner import run_with_model


def test_a_set_can_be_judged_with_a_model_trained_elsewhere(slice_dir, tmp_path):
    out, _, _, truth = run(slice_dir, tmp_path)
    meter = CostMeter()
    bucket = Bucket(slice_dir / "bucket", meter)
    again = run_with_model(bucket, CachedReader(tmp_path / "cache", WordsEngine()), out.model, meter)
    assert {r.key for r in again.results} == set(truth)            # every file is scored: no pilot is drawn
    assert again.pilot_keys == frozenset() and again.trained_on == frozenset()
    assert not any(c.step.startswith("pilot:") for c in meter.charges)
    by_key = {r.key: r for r in again.results}
    for r in out.results:                                          # same model, same evidence, same verdict
        assert (by_key[r.key].label, by_key[r.key].outcome, by_key[r.key].reason) == (r.label, r.outcome, r.reason)


def test_an_email_with_several_attachments_is_not_accepted_from_the_first_one():
    text = "Sahyadri Bank Statement of Account Opening Balance 10,000.00 Closing Balance 12,500.00 " * 3
    probs = _Model({T.BANK_STATEMENT: 0.99, T.ITR: 0.01})
    bundle = Evidence("k", Lane.TEXT, "eml", text, None, None, parts=3, container="eml")
    assert _judge(bundle, probs, Cutoffs())[:3] == (None, "review", "several_parts")
    single = Evidence("k", Lane.TEXT, "eml", text, None, None, parts=1, container="eml")
    assert _judge(single, probs, Cutoffs())[:2] == (T.BANK_STATEMENT, "accepted")
    long_pdf = Evidence("k", Lane.TEXT, "pdf", text, None, None, parts=12)          # pages, not attachments
    assert _judge(long_pdf, probs, Cutoffs())[:2] == (T.BANK_STATEMENT, "accepted")


def test_an_email_bundle_in_the_pilot_does_not_teach_the_model_its_first_attachment():
    from datetime import datetime, timezone
    from docsort.bucket import InventoryRow
    from docsort.runner import _train
    when = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rows = [InventoryRow(f"k{i}", 2000, when, f"c{i}") for i in range(5)]
    evidence = {
        "k0": Evidence("k0", Lane.TEXT, "pdf", "Statement of Account Opening Balance", None, None),
        "k1": Evidence("k1", Lane.TEXT, "pdf", "Payslip Basic HRA Net Pay", None, None),
        "k2": Evidence("k2", Lane.TEXT, "pdf", "Statement of Account Closing Balance", None, None),
        "k3": Evidence("k3", Lane.TEXT, "pdf", "Salary Slip Basic HRA Net Salary", None, None),
        "k4": Evidence("k4", Lane.TEXT, "eml", "Statement of Account Opening Balance", None, None, parts=3, container="eml"),
    }
    truth = {"k0": T.BANK_STATEMENT, "k1": T.SALARY_SLIP, "k2": T.BANK_STATEMENT, "k3": T.SALARY_SLIP,
             "k4": T.PROPERTY_COLLATERAL}                      # the bundle's label is its most critical attachment
    model, trained_on = _train(rows, evidence, truth, seed=7)
    assert "k4" not in trained_on and trained_on == {"k0", "k1", "k2", "k3"}


# ---- plan 3: a rerun with the evidence store ----
def test_a_second_run_with_the_store_opens_no_file_and_bills_the_same(slice_dir, tmp_path):
    from docsort.evidence import EvidenceStore

    class NoFiles(Bucket):
        def read(self, key, step="read"):
            raise AssertionError(f"{key} was opened again")

    truth = {k: r.doc_type for k, r in read_truth(slice_dir / "truth.csv").items()}
    first_meter = CostMeter()
    first = run_slice(Bucket(slice_dir / "bucket", first_meter), CachedReader(tmp_path / "cache", WordsEngine()),
                      truth, first_meter, store=EvidenceStore(tmp_path / "e.json", stamp="v1"))
    second_meter = CostMeter()
    second = run_slice(NoFiles(slice_dir / "bucket", second_meter),
                       CachedReader(tmp_path / "empty", None, replay_engine_id="none"),
                       truth, second_meter, store=EvidenceStore(tmp_path / "e.json", stamp="v1"))
    assert [(r.key, r.label, r.outcome, r.reason) for r in second.results] == \
           [(r.key, r.label, r.outcome, r.reason) for r in first.results]
    replayed = ("read", "open", "ocr", "pilot:read", "pilot:open", "pilot:ocr")
    assert {s: second_meter.by_step().get(s, 0.0) for s in replayed} == \
           pytest.approx({s: first_meter.by_step().get(s, 0.0) for s in replayed})
