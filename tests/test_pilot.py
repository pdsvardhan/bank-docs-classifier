import json
import random

import pytest

from corpusgen.layouts import LAYOUTS, generate
from docsort.bucket import Bucket, write_inventory
from docsort.cutoffs import NEVER
from docsort.evidence import EvidenceStore
from docsort.llm import FakeLLM, LLMUnavailable
from docsort.meter import CostMeter
from docsort.pilot import TARGETS, PilotResult, run_pilot, thorough_label
from docsort.reader import CachedReader
from docsort.runner import gather_evidence
from docsort.signs import find_signs, sign_verdict
from docsort.taxonomy import DocType as T

TYPES = (T.BANK_STATEMENT, T.SALARY_SLIP, T.ITR, T.CREDIT_CARD_STATEMENT)


OPENING: dict[str, T] = {}       # how each built document starts, long numbers blanked -> its true type


def build_bucket(root, n_files: int) -> dict[str, T]:
    """A bucket of typed PDFs, the same number of each of four types; returns each file's true type."""
    import pymupdf

    from docsort.llm import mask_numbers
    truth = {}
    for i in range(n_files):
        doc_type = TYPES[i % len(TYPES)]
        made = generate(doc_type, LAYOUTS[doc_type][(i // len(TYPES)) % 2], random.Random(100 + i))
        key = f"uploads/2024/01/doc_{i:03d}.pdf"
        (root / key).parent.mkdir(parents=True, exist_ok=True)
        (root / key).write_bytes(made.pdf)
        truth[key] = doc_type
        with pymupdf.open(stream=made.pdf, filetype="pdf") as doc:
            OPENING[mask_numbers(doc[0].get_text())[:150]] = doc_type
    write_inventory(root)
    return truth


@pytest.fixture(scope="module")
def small_bucket(tmp_path_factory):
    root = tmp_path_factory.mktemp("pilot60") / "bucket"
    root.mkdir()
    return root, build_bucket(root, 60)


def _document(prompt: str) -> str:
    return prompt.split('Document text:\n"""\n', 1)[1]


def knows_the_truth(wrong_for=None):
    """An LLM that names every built document rightly, except that it calls one type a bank statement."""
    def answer(prompt: str) -> str:
        text = _document(prompt)
        doc_type = next((kind for opening, kind in OPENING.items() if text.startswith(opening)), None)
        if doc_type is None:
            return '{"type": "unsure"}'
        return json.dumps({"type": 1 if doc_type is wrong_for else int(doc_type)})
    return answer


def answer_from_signs(prompt: str) -> str:
    """An LLM that reads the type off the wording of whatever text it is given."""
    doc_type = sign_verdict(find_signs(_document(prompt)))[0]
    return json.dumps({"type": "unsure" if doc_type is None else int(doc_type)})


def pilot_of(root, truth, tmp_path, llm, **options):
    meter = CostMeter()
    bucket = Bucket(root, meter)
    result = run_pilot(bucket, bucket.inventory(), CachedReader(tmp_path / "ocr", None), llm, truth, meter,
                       EvidenceStore(tmp_path / "evidence.json"), **options)
    return result, meter


def test_the_pilot_labels_with_the_llm_and_checks_it_against_a_person(small_bucket, tmp_path):
    root, truth = small_bucket
    result, meter = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth(wrong_for=T.SALARY_SLIP)))
    assert isinstance(result, PilotResult) and len(result.person_keys) == 30 and result.files == 60
    slips_a_person_saw = sum(1 for key in result.person_keys if truth[key] is T.SALARY_SLIP)
    assert (result.llm_right, result.llm_asked) == (30 - slips_a_person_saw, 30)
    # An LLM that is wrong this often is not learned from: the small model would copy its mistakes.
    assert not result.llm_labels_used
    assert result.labels == {key: truth[key] for key in result.person_keys}
    assert result.model is not None and result.trained_on == result.person_keys
    assert set(result.cutoffs) == set(TARGETS) == {0.95, 0.97, 0.98, 0.99}
    assert set(result.model.predict_proba("Statement of Account")) <= set(TYPES)


def test_an_llm_that_is_not_trusted_is_not_asked_about_files_no_person_labelled(small_bucket, tmp_path):
    root, truth = small_bucket
    seen = []
    known = knows_the_truth(wrong_for=T.SALARY_SLIP)
    llm = FakeLLM(lambda prompt: seen.append(prompt) or known(prompt))
    result, _ = pilot_of(root, truth, tmp_path, llm)
    long_passages = [prompt for prompt in seen if len(prompt) > 0]
    asked_about = {opening for opening in OPENING for prompt in long_passages if opening in prompt}
    person_openings = len({key for key in result.person_keys})
    assert not result.llm_labels_used and len(asked_about) <= person_openings


def test_everything_the_pilot_does_is_billed_as_the_pilot(small_bucket, tmp_path):
    root, truth = small_bucket
    _, meter = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth()))
    steps = {charge.step for charge in meter.charges}
    assert all(step.startswith("pilot:") for step in steps)
    assert {"pilot:read", "pilot:open", "pilot:llm", "pilot:train", "pilot:cutoffs"} <= steps
    assert sum(1 for charge in meter.charges if charge.step == "pilot:read") == 60     # each file is read once


def test_thirty_person_labels_cannot_certify_any_target(small_bucket, tmp_path):
    root, truth = small_bucket
    result, _ = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth()))
    assert all(cutoffs.accept == NEVER for cutoffs in result.cutoffs.values())
    assert result.cutoffs_for(0.97) == (0.97, result.cutoffs[0.97])
    assert result.scored > 0 and result.critical_missed == 0
    assert result.cutoffs[0.97].critical_hint == NEVER       # no critical file was missed, so no confidence hint


def test_with_the_llm_down_the_pilot_still_learns_from_the_persons_labels(small_bucket, tmp_path):
    class Down:
        name = "down"

        def complete(self, prompt, max_tokens):
            raise LLMUnavailable("no runner")

    root, truth = small_bucket
    result, meter = pilot_of(root, truth, tmp_path, Down())
    assert result.trained_on == result.person_keys and len(result.labels) == 30
    assert (result.llm_right, result.llm_asked) == (0, 0) and result.model is not None
    assert "pilot:llm" not in {charge.step for charge in meter.charges}     # a failed call costs nothing
    assert not result.llm_meets(0.95, 600)


def test_files_kept_out_are_neither_labelled_nor_learned_from(small_bucket, tmp_path):
    root, truth = small_bucket
    kept_out = frozenset(key for key, doc_type in truth.items() if doc_type is T.ITR)
    result, _ = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth()), exclude=kept_out)
    assert not (set(result.labels) | set(result.trained_on)) & kept_out
    assert T.ITR not in result.model.predict_proba("anything")


def test_a_person_labels_the_share_asked_for_and_the_same_files_each_time(small_bucket, tmp_path):
    root, truth = small_bucket
    first, _ = pilot_of(root, truth, tmp_path / "a", FakeLLM(knows_the_truth()), person_share=0.2)
    again, _ = pilot_of(root, truth, tmp_path / "b", FakeLLM(knows_the_truth()), person_share=0.2)
    assert len(first.person_keys) == 12 and first.person_keys == again.person_keys
    other, _ = pilot_of(root, truth, tmp_path / "c", FakeLLM(knows_the_truth()), person_share=0.2, seed=8)
    assert other.person_keys != first.person_keys


def test_the_pilot_measures_the_llm_at_each_text_limit_and_reports_the_rest(small_bucket, tmp_path):
    root, truth = small_bucket
    result, _ = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth()))
    assert result.llm_limit in (300, 600, 1200) and 0.0 <= result.page_one_disagreement <= 1.0
    assert result.id_defaults == {"aadhaar": T.PROOF_OF_ADDRESS, "passport": T.PROOF_OF_ADDRESS,
                                  "driving_licence": T.PROOF_OF_ADDRESS}
    assert result.reread_below == 0                           # no picture in this bucket, so nothing to measure
    # With nothing certified every file is "unsure", so the LLM was measured on all 30 a person labelled.
    assert set(result.accuracy_by_limit) == {300, 600, 1200}
    assert all(asked == 30 for _, asked in result.accuracy_by_limit.values())
    assert result.llm_meets(0.80, 600) and not result.llm_meets(0.95, 600)   # 30 of 30: the range's lower end is 0.89
    assert result.agree_asked >= result.agree_right > 0


def test_a_pilot_with_enough_person_labels_certifies_the_lower_targets(tmp_path):
    root = tmp_path / "bucket"
    root.mkdir()
    truth = build_bucket(root, 320)
    result, _ = pilot_of(root, truth, tmp_path, FakeLLM(knows_the_truth()))
    assert len(result.person_keys) == 160 and 73 <= result.scored <= 160
    # 160 of 160 right puts the lower end of the LLM's range at 0.977: its labels may be learned from.
    assert (result.llm_right, result.llm_asked) == (160, 160) and result.llm_labels_used
    assert result.trained_on == frozenset(truth) and len(result.labels) == 320
    assert result.cutoffs[0.95].accept < NEVER               # 73 files right in a row are enough for 0.95
    assert result.cutoffs[0.99].accept == NEVER              # 0.99 needs 380 of them
    assert result.cutoffs[0.95].accept <= result.cutoffs[0.97].accept <= result.cutoffs[0.98].accept
    used, cutoffs = result.cutoffs_for(0.99)
    assert used < 0.99 and cutoffs.accept < NEVER            # the 0.99 level borrows what the pilot could certify
    assert cutoffs == result.cutoffs[used]


def test_the_thorough_label_reads_past_page_one(tmp_path):
    from corpusgen.layouts.wrappers import make_wrapper
    from corpusgen.stream import merge_pdfs
    root = tmp_path / "bucket"
    root.mkdir()
    deed = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(4))
    (root / "deed.pdf").write_bytes(merge_pdfs([make_wrapper("cover_letter", random.Random(5)), deed.pdf]))
    write_inventory(root)
    meter = CostMeter()
    bucket = Bucket(root, meter)
    row = bucket.inventory()[0]
    reader = CachedReader(tmp_path / "ocr", None)
    found = gather_evidence(bucket, row, reader, meter, "spot:")
    label, text = thorough_label(row, found, bucket, reader, FakeLLM(answer_from_signs), meter, "spot:")
    assert label is T.PROPERTY_COLLATERAL
    assert "The Branch Manager" in text and "Vendor" in text      # the covering letter, then the deed behind it
    assert {charge.step for charge in meter.charges} == {"spot:read", "spot:open", "spot:fix:pages", "spot:llm"}
