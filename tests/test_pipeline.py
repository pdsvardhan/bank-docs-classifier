import json
import random

import pymupdf
import pytest

from conftest import locked_pdf
from corpusgen.layouts import generate
from docsort.bucket import Bucket, write_inventory
from docsort.evidence import EvidenceStore
from docsort.llm import CachedLLM, FakeLLM, LLMUnavailable, mask_numbers
from docsort.meter import CostMeter
from docsort.pipeline import FullOutput, run_full, run_full_with_pilot, summary
from docsort.reader import CachedReader
from docsort.runner import run_slice
from docsort.taxonomy import KYC_FAMILY
from docsort.taxonomy import DocType as T

OPENING: dict[str, T] = {}       # how each built document starts, long numbers blanked -> its true type
ID, ADDRESS = T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS
EITHER = ("aadhaar", "passport", "driving_licence")


def build_applications(root, n_apps: int = 24) -> tuple[dict[str, T], dict[str, str]]:
    """A bucket of application folders, typed PDFs only: (true type of each file, ID kind of each ID file)."""
    truth: dict[str, T] = {}
    kinds: dict[str, str] = {}

    def put(key: str, doc_type: T, layout: str, seed: int, kind: str = "") -> bytes:
        made = generate(doc_type, layout, random.Random(seed))
        (root / key).parent.mkdir(parents=True, exist_ok=True)
        (root / key).write_bytes(made.pdf)
        truth[key] = doc_type
        if kind:
            kinds[key] = kind
        with pymupdf.open(stream=made.pdf, filetype="pdf") as doc:
            OPENING[mask_numbers(doc[0].get_text())[:120]] = doc_type
        return made.pdf

    for i in range(n_apps):
        folder, seed = f"applications/APP{i + 1:05d}", 1000 + 10 * i
        if i % 3 == 0:                                   # a PAN, so the Aadhaar beside it is the address proof
            put(f"{folder}/pan_card.pdf", ID, "pan_a", seed, "pan")
            put(f"{folder}/aadhaar_{i:04d}.pdf", ADDRESS, "aadhaar_back", seed + 1, "aadhaar")
        elif i % 3 == 1:                                 # the file name says which proof the Aadhaar is
            put(f"{folder}/id_proof_aadhaar.pdf", ID, "aadhaar_front", seed, "aadhaar")
            put(f"{folder}/voter_id.pdf", ADDRESS, "voter_a", seed + 1, "voter_id")
        else:                                            # no names to go by: the passport's side decides
            put(f"{folder}/IMG_{i:04d}.pdf", ID, "passport_data", seed, "passport")
            put(f"{folder}/doc_{i:05d}.pdf", ADDRESS, "dl_a", seed + 1, "driving_licence")
        put(f"{folder}/statement_{i:04d}.pdf", T.BANK_STATEMENT, ("bank_a", "bank_b")[i % 2], seed + 2)
        put(f"{folder}/payslip_{i:04d}.pdf", T.SALARY_SLIP, "slip_a", seed + 3)
        put(f"{folder}/itr_{i:04d}.pdf", T.ITR, "itrv_a", seed + 4)
    # The same Aadhaar handed in as both proofs, a file that will not open, and one too small to be anything.
    both = put("applications/APP90001/id_proof_aadhaar.pdf", ID, "aadhaar_back", 7001, "aadhaar")
    (root / "applications/APP90001/address_proof_aadhaar.pdf").write_bytes(both)
    truth["applications/APP90001/address_proof_aadhaar.pdf"] = ADDRESS
    kinds["applications/APP90001/address_proof_aadhaar.pdf"] = "aadhaar"
    (root / "uploads/2024/01/locked.pdf").parent.mkdir(parents=True, exist_ok=True)
    (root / "uploads/2024/01/locked.pdf").write_bytes(locked_pdf())
    truth["uploads/2024/01/locked.pdf"] = T.BANK_STATEMENT
    (root / "uploads/2024/01/tiny.txt").write_bytes(b"x")
    truth["uploads/2024/01/tiny.txt"] = T.NONE
    write_inventory(root)
    return truth, kinds


@pytest.fixture(scope="module")
def applications(tmp_path_factory):
    root = tmp_path_factory.mktemp("apps") / "bucket"
    root.mkdir()
    truth, kinds = build_applications(root)
    return root, truth, kinds


def knows_the_truth(prompt: str) -> str:
    """An LLM that names every built document rightly."""
    text = prompt.split('Document text:\n"""\n', 1)[1]
    doc_type = next((kind for opening, kind in OPENING.items() if text.startswith(opening)), None)
    return json.dumps({"type": "unsure" if doc_type is None else int(doc_type)})


class Down:
    name = "down"

    def complete(self, prompt, max_tokens):
        raise LLMUnavailable("no runner")


def full_run(root, truth, tmp_path, llm=None, **options) -> tuple[FullOutput, CostMeter]:
    meter = CostMeter()
    bucket = Bucket(root, meter)
    out = run_full(bucket, CachedReader(tmp_path / "ocr", None), llm or FakeLLM(knows_the_truth), truth, meter,
                   EvidenceStore(tmp_path / "evidence.json"), **options)
    return out, meter


@pytest.fixture(scope="module")
def ordinary(applications, tmp_path_factory):
    root, truth, _ = applications
    return full_run(root, truth, tmp_path_factory.mktemp("ordinary"))


def labelled(results) -> int:
    return sum(1 for r in results if r.label is not None)


def test_every_run_file_gets_exactly_one_result(applications, ordinary):
    root, truth, _ = applications
    out, _ = ordinary
    keys = [r.key for r in out.results]
    assert len(keys) == len(set(keys)) and set(keys) | out.pilot_keys == set(truth)
    assert not set(keys) & out.pilot_keys and len(out.pilot_keys) >= 30


def test_the_full_run_labels_more_than_the_cheap_checks_alone_and_none_wrongly(applications, ordinary, tmp_path):
    root, truth, _ = applications
    out, _ = ordinary
    meter = CostMeter()
    cheap = run_slice(Bucket(root, meter), CachedReader(tmp_path / "ocr", None), truth, meter)
    assert labelled(out.results) > labelled(cheap.results)
    assert [r.key for r in out.results if r.label is not None and r.label is not truth[r.key]] == []
    assert labelled(out.results) >= 0.9 * len(out.results)


def test_id_documents_get_a_role_and_how_it_was_decided(applications, ordinary):
    _, truth, kinds = applications
    out, _ = ordinary
    ids = [r for r in out.results if kinds.get(r.key) in EITHER]
    assert len(ids) >= 20
    assert all(r.label in KYC_FAMILY and r.outcome in ("accepted", "copied") for r in ids)
    assert {r.decided_by for r in ids} >= {"name", "context", "side"}
    assert all(r.detail == (kinds[r.key],) for r in ids)


def test_the_same_aadhaar_as_both_proofs_gets_each_role_from_its_own_name(applications, ordinary):
    out, _ = ordinary
    by_key = {r.key: r for r in out.results}
    pair = [by_key.get(f"applications/APP90001/{name}_proof_aadhaar.pdf") for name in ("id", "address")]
    if None in pair:
        pytest.skip("one of the two fell in the pilot")
    assert [(r.label, r.decided_by) for r in pair] == [(ID, "name"), (ADDRESS, "name")]
    assert sorted(r.outcome for r in pair) == ["accepted", "copied"]      # one was read, its exact copy was not


def test_what_cannot_be_opened_or_is_too_small_goes_to_a_person(applications, ordinary):
    out, _ = ordinary
    by_key = {r.key: r for r in out.results}
    if "uploads/2024/01/locked.pdf" in by_key:
        assert (by_key["uploads/2024/01/locked.pdf"].outcome, by_key["uploads/2024/01/locked.pdf"].reason) == ("review", "locked")
    assert (by_key["uploads/2024/01/tiny.txt"].outcome, by_key["uploads/2024/01/tiny.txt"].reason) == ("set_aside", "empty")


def test_the_run_reports_what_it_did(ordinary):
    out, meter = ordinary
    assert out.llm_calls == sum(1 for c in meter.charges if c.kind == "llm_in" and c.step in ("llm", "llm:deeper"))
    assert out.llm_calls > 0 and out.fixes.get("llm", 0) > 0
    assert out.spot_checked > 0 and out.spot_suspected == 0
    assert any(charge.step == "spot:llm" for charge in meter.charges)
    assert out.dial_path and all(0 <= level <= 4 for _, _, level in out.dial_path)
    assert sum(out.levels.values()) == sum(1 for r in out.results if r.outcome not in ("copied", "set_aside"))
    assert out.budget > 0 and out.pilot.model is not None


def test_each_files_cost_is_what_the_meter_billed_to_it(ordinary):
    out, meter = ordinary
    for result in out.results:
        if result.outcome in ("accepted", "review"):
            assert result.cost == pytest.approx(meter.spent_on(result.key))
            assert result.steps and result.steps[0] == "read"
    pilot_cost = sum(c.rupees for c in meter.charges if c.step.startswith("pilot:"))
    assert sum(r.cost for r in out.results) == pytest.approx(meter.total() - pilot_cost)


def test_a_squeezed_budget_tightens_the_dial_and_the_cap_holds(applications, tmp_path):
    root, truth, _ = applications
    out, meter = full_run(root, truth, tmp_path, budget_per_file=0.003, checkpoint_every=0.05)
    assert max(level for _, _, level in out.dial_path) == 4
    assert any(r.reason == "budget" for r in out.results)
    pilot_cost = sum(c.rupees for c in meter.charges if c.step.startswith("pilot:"))
    spot_cost = sum(c.rupees for c in meter.charges if c.step.startswith("spot:"))
    run_files = sum(out.levels.values())
    assert meter.total() - pilot_cost - spot_cost * 0.95 <= out.budget <= 0.003 * run_files
    assert [r.key for r in out.results if r.label is not None and r.label is not truth[r.key]] == []


def test_with_almost_no_money_every_unsure_file_goes_to_a_person_at_once(applications, tmp_path):
    root, truth, _ = applications
    out, meter = full_run(root, truth, tmp_path, budget_per_file=0.0003)
    assert out.llm_calls == 0 and out.could_not_afford_from == 0
    assert {r.reason for r in out.results if r.outcome == "review"} <= {"budget", "locked"}
    assert any(r.decided_by in ("name", "context", "side", "default") for r in out.results)     # the role rule is free


def test_a_run_with_the_llm_down_completes(applications, tmp_path):
    root, truth, _ = applications
    out, meter = full_run(root, truth, tmp_path, llm=Down())
    assert len(out.results) > 80 and any(r.reason == "llm_failed" for r in out.results)
    assert not any(charge.kind in ("llm_in", "llm_out") for charge in meter.charges)
    assert [r.key for r in out.results if r.label is not None and r.label is not truth[r.key]] == []


def test_a_second_run_asks_the_llm_nothing_new_and_gives_the_same_results(applications, tmp_path):
    root, truth, _ = applications
    first_llm = CachedLLM(tmp_path / "llm", FakeLLM(knows_the_truth))
    first, first_meter = full_run(root, truth, tmp_path, llm=first_llm)
    again_llm = CachedLLM(tmp_path / "llm", None, replay_name=first_llm.name)
    again, again_meter = full_run(root, truth, tmp_path, llm=again_llm)
    assert again_llm.misses == 0 and again_llm.hits == first_llm.misses + first_llm.hits
    same = lambda out: [(r.key, r.label, r.outcome, r.reason, r.decided_by, r.fixes) for r in out.results]   # noqa: E731
    assert same(again) == same(first)
    tokens = lambda meter: sum(c.rupees for c in meter.charges if c.kind in ("llm_in", "llm_out"))           # noqa: E731
    assert tokens(again_meter) == pytest.approx(tokens(first_meter))


def test_another_bucket_can_be_judged_with_this_buckets_pilot(applications, ordinary, tmp_path):
    root, truth, _ = applications
    out, _ = ordinary
    meter = CostMeter()
    other = run_full_with_pilot(Bucket(root, meter), CachedReader(tmp_path / "ocr", None), FakeLLM(knows_the_truth),
                                out.pilot, meter, EvidenceStore(tmp_path / "evidence.json"))
    assert other.pilot_keys == frozenset() and {r.key for r in other.results} == set(truth)
    assert not any(charge.step.startswith("pilot:") for charge in meter.charges)
    assert [r.key for r in other.results if r.label is not None and r.label is not truth[r.key]] == []


def test_the_runs_own_account_of_itself_is_ready_for_the_report(ordinary):
    out, _ = ordinary
    run = summary(out, "fake", spot_share=0.10, budget_per_file=0.02)
    json.dumps(run)                                           # must be JSON-ready
    assert (run["pipeline"], run["llm"], run["spot_share"], run["budget_per_file"]) == ("full", "fake", 0.10, 0.02)
    assert run["dial"]["path"] == [list(step) for step in out.dial_path] and run["dial"]["budget"] == out.budget
    assert run["dial"]["levels"] == {str(level): count for level, count in out.levels.items()}
    pilot = run["pilot"]
    assert set(pilot["cutoffs"]) == {"0.95", "0.97", "0.98", "0.99"} and pilot["files"] == out.pilot.files > 0
    assert pilot["person_labelled"] == len(out.pilot.person_keys) and pilot["agree"] == [out.pilot.agree_right, out.pilot.agree_asked]
    assert set(pilot["id_defaults"].values()) <= {"Proof of Identity", "Proof of Address"}
    assert pilot["llm_labels_used"] is out.pilot.llm_labels_used
    assert run["spot"] == {"checked": out.spot_checked, "suspected": out.spot_suspected,
                           "acted_on": out.pilot.llm_labels_used}
    elsewhere = summary(out, "fake", 0.10, 0.02, own_pilot=False)
    assert elsewhere["pilot"]["person_labelled"] == 0 and elsewhere["pilot"]["from"] == "another bucket"


def test_the_stronger_reader_is_passed_down_to_the_router(applications, tmp_path):
    from conftest import FakeReader
    root, truth, _ = applications
    strong = CachedReader(tmp_path / "strong", FakeReader("nothing to add", engine_id="strong"))
    out, _ = full_run(root, truth, tmp_path, strong=strong)
    assert labelled(out.results) >= 0.9 * len(out.results)     # typed files: the stronger reader has nothing to do
    assert "strong" not in out.fixes
