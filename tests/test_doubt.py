import random

import pytest

from conftest import ENGLISH, FakeReader, locked_pdf, scanned_pdf, typed_pdf
from corpusgen.formats import email_with
from corpusgen.layouts import generate
from corpusgen.layouts.wrappers import make_wrapper
from corpusgen.stream import merge_pdfs
from docsort.bucket import Bucket, write_inventory
from docsort.cutoffs import NEVER
from docsort.decide import Cutoffs, Decision
from docsort.dial import LEVELS
from docsort.doubt import MAX_FIXES, SPEND_CAP, diagnose, llm_verdict, settle
from docsort.llm import FakeLLM, LLMAnswer, LLMUnavailable
from docsort.meter import CostMeter
from docsort.opener import Lane
from docsort.pilot import TARGETS, PilotResult
from docsort.reader import CachedReader, ReadResult
from docsort.runner import Evidence, gather_evidence
from docsort.signs import SignHit
from docsort.taxonomy import DocType as T
from docsort.validators import verhoeff_check_digit

DEFAULTS = {"aadhaar": T.PROOF_OF_ADDRESS, "passport": T.PROOF_OF_IDENTITY, "driving_licence": T.PROOF_OF_ADDRESS}
ON_TRACK, WELL_UNDER, CLEARLY_OVER, ABOUT_TO_BREACH = LEVELS[1], LEVELS[0], LEVELS[3], LEVELS[4]
PLAIN = ("These pages hold notes of a meeting between two friends about a holiday they hope to take next "
         "summer, with a list of towns, trains and things to pack. ") * 3          # no sign of any type


# ------------------------------------------------------------------ helpers
class WordModel:
    """A small model whose confidences depend on a word in the text."""

    def __init__(self, by_word: dict, otherwise: dict) -> None:
        self.by_word, self.otherwise = by_word, otherwise

    def predict_proba(self, text: str) -> dict:
        for word, probs in self.by_word.items():
            if word.lower() in text.lower():
                return probs
        return self.otherwise


def always(probs: dict) -> WordModel:
    return WordModel({}, probs)


def pilot_with(model, accept: float = 0.90, critical_accept: float | None = None, hint: float = NEVER,
               reread_below: int = 30, llm_limit: int = 1200, by_limit: dict | None = None) -> PilotResult:
    cutoffs = {target: Cutoffs(accept if target < 0.98 or critical_accept is None else critical_accept, hint)
               for target in TARGETS}
    return PilotResult(model, cutoffs, reread_below, llm_limit, 0, 0, DEFAULTS, 0.0, frozenset(), {},
                       accuracy_by_limit=by_limit or {})


class Readings:
    """An OCR engine that gives each reading in turn, then repeats the last."""
    name = "fake"
    engine_id = "fake-readings"

    def __init__(self, *texts: str) -> None:
        self.texts, self.calls = texts, 0

    def read(self, png, langs="auto"):
        text = self.texts[min(self.calls, len(self.texts) - 1)]
        self.calls += 1
        return ReadResult(text, 0.9, 0, 1.0, "fake", False, "Latin", langs)


def one_file(tmp_path, name: str, data: bytes, engine=None):
    root = tmp_path / "bucket"
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)
    write_inventory(root)
    meter = CostMeter()
    bucket = Bucket(root, meter)
    row = next(r for r in bucket.inventory() if r.key == name)
    reader = CachedReader(tmp_path / "ocr", engine)
    return row, gather_evidence(bucket, row, reader, meter), bucket, reader, meter


def steps(meter) -> list[str]:
    return [charge.step for charge in meter.charges]


def answer(label, unsure=False, failed=False, kind=None) -> LLMAnswer:
    return LLMAnswer(label, unsure, failed, 700, 6, kind)


def test_the_plain_text_used_below_carries_no_sign():
    from docsort.signs import find_signs
    assert find_signs(PLAIN) == [] and find_signs(LONG) == [] and 1200 < LONG.index("telling words") < 2400


# ------------------------------------------------------------------ why a file is unsure
UNSURE = Decision(False, None, ("no_sign",))


def test_the_first_matching_reason_is_the_diagnosis():
    email = Evidence("k", Lane.TEXT, "eml", "Statement", None, None, parts=3, container="eml")
    card = Evidence("k", Lane.PICTURE, "jpg", "Name DOB", 0.6, None)
    cover = Evidence("k", Lane.TEXT, "pdf", "Please find enclosed the documents", None, None, page_count=4)
    page = Evidence("k", Lane.TEXT, "pdf", "word " * 200, None, None)
    assert diagnose(email, UNSURE, [], 30) == "several_parts"
    assert diagnose(card, UNSURE, [], 30) == "cant_read"
    assert diagnose(cover, UNSURE, [], 30) == "wrapper"
    assert diagnose(page, UNSURE, [], 30) == "other"


def test_a_recognised_id_needs_no_better_read():
    card = Evidence("k", Lane.PICTURE, "pdf", "Name DOB", 0.6, None, page_count=2)
    is_an_id = Decision(False, None, ("id_document",), "aadhaar")
    assert diagnose(card, is_an_id, [SignHit(None, "aadhaar", True, "aadhaar")], 30) == "id_document"


def test_a_fix_already_tried_is_not_the_diagnosis_again():
    short_scan = Evidence("k", Lane.PICTURE, "pdf", "Annexure", 0.5, None, page_count=3)
    assert diagnose(short_scan, UNSURE, [], 30) == "cant_read"
    assert diagnose(short_scan, UNSURE, [], 30, tried={"cant_read"}) == "wrapper"
    assert diagnose(short_scan, UNSURE, [], 30, tried={"cant_read", "wrapper"}) == "other"


# ------------------------------------------------------------------ when an LLM answer is accepted
def test_rule_1_a_failed_call():
    assert llm_verdict(answer(None, True, True), [], {}, True) == (None, "llm_failed")


def test_rule_2_unsure_asks_for_one_deeper_call():
    assert llm_verdict(answer(None, True), [], {}, True) == (None, "deeper")
    assert llm_verdict(answer(None, True), [], {}, True, deeper_done=True) == (None, "unsure")


def test_rule_3_a_validated_sign_pointing_elsewhere_overrules_the_llm():
    aadhaar = [SignHit(None, "aadhaar", True, "aadhaar", True)]
    assert llm_verdict(answer(T.LOAN_APPLICATION), aadhaar, {T.LOAN_APPLICATION: 0.9}, True) == (None, "unsure")
    assert llm_verdict(answer(T.PROOF_OF_ADDRESS), aadhaar, {T.ITR: 0.9}, False) == (T.PROOF_OF_ADDRESS, "accepted")


def test_rule_4_a_non_critical_answer_against_a_critical_hint():
    hint = [SignHit(T.PROPERTY_COLLATERAL, "sub-registrar", False)]
    probs = {T.BANK_STATEMENT: 0.7, T.PROPERTY_COLLATERAL: 0.3}
    assert llm_verdict(answer(T.BANK_STATEMENT), hint, probs, True) == (T.BANK_STATEMENT, "deeper_hint")
    # The same answer again stands only with a cheap check agreeing, however good the LLM is.
    assert llm_verdict(answer(T.BANK_STATEMENT), hint, probs, True, deeper_done=True) == (T.BANK_STATEMENT, "accepted")
    assert llm_verdict(answer(T.SALARY_SLIP), hint, probs, True, deeper_done=True) == (None, "unsure")


def test_rule_4_counts_a_critical_confidence_at_the_hint_cutoff_as_a_hint():
    probs = {T.BANK_STATEMENT: 0.8, T.LEGAL_CONTRACT: 0.2}
    assert llm_verdict(answer(T.BANK_STATEMENT), [], probs, True, hint_cutoff=0.15)[1] == "deeper_hint"
    assert llm_verdict(answer(T.BANK_STATEMENT), [], probs, True, hint_cutoff=0.25) == (T.BANK_STATEMENT, "accepted")


def test_rule_5_accepted_when_the_llm_met_the_target_or_a_cheap_check_agrees():
    probs = {T.ITR: 0.6, T.SALARY_SLIP: 0.4}
    assert llm_verdict(answer(T.SALARY_SLIP), [], probs, True) == (T.SALARY_SLIP, "accepted")     # the LLM met the target
    assert llm_verdict(answer(T.SALARY_SLIP), [], probs, False) == (None, "unsure")               # nothing agrees
    assert llm_verdict(answer(T.ITR), [], probs, False) == (T.ITR, "accepted")                    # the model's first choice
    weak = [SignHit(T.SALARY_SLIP, "net pay", False)]
    assert llm_verdict(answer(T.SALARY_SLIP), weak, probs, False) == (T.SALARY_SLIP, "accepted")  # a sign of that type
    # ... but not when the signs, taken together, name another type
    bank_too = weak + [SignHit(T.BANK_STATEMENT, "statement of account", True)]
    assert llm_verdict(answer(T.SALARY_SLIP), bank_too, probs, False) == (None, "unsure")
    assert llm_verdict(answer(T.BANK_STATEMENT), bank_too, probs, False) == (T.BANK_STATEMENT, "accepted")


def test_rule_5_a_critical_answer_is_not_second_guessed_by_a_critical_hint():
    hint = [SignHit(T.PROPERTY_COLLATERAL, "sub-registrar", False)]
    assert llm_verdict(answer(T.PROPERTY_COLLATERAL), hint, {T.BANK_STATEMENT: 0.9}, False) == \
        (T.PROPERTY_COLLATERAL, "accepted")


def test_rule_6_none_of_the_15_needs_a_cheap_check_and_no_critical_hint():
    off_list = [SignHit(T.NONE, "tax invoice", True)]
    assert llm_verdict(answer(T.NONE), off_list, {T.ITR: 0.6, T.NONE: 0.4}, False) == (T.NONE, "accepted")
    # The small model calling it "none" too is not enough: both say so of any page too poorly read to tell.
    # On the development stream 31 of 45 wrong labels were files of the 15 waved through this way.
    assert llm_verdict(answer(T.NONE), [], {T.NONE: 0.9, T.ITR: 0.1}, False) == (None, "unsure")
    assert llm_verdict(answer(T.NONE), [], {T.ITR: 0.6, T.NONE: 0.4}, True) == (None, "unsure")       # even a good LLM
    hint = off_list + [SignHit(T.LEGAL_CONTRACT, "agreement", False)]
    assert llm_verdict(answer(T.NONE), hint, {T.NONE: 0.9}, True)[1] == "deeper_hint"
    assert llm_verdict(answer(T.NONE), hint, {T.NONE: 0.9}, True, deeper_done=True) == (None, "unsure")


def test_an_id_answer_agrees_with_any_id_sign_or_an_id_first_choice():
    assert llm_verdict(answer(T.PROOF_OF_IDENTITY), [], {T.PROOF_OF_ADDRESS: 0.8}, False)[1] == "accepted"
    passport = [SignHit(None, "passport", True, "passport")]
    assert llm_verdict(answer(T.PROOF_OF_ADDRESS), passport, {T.ITR: 0.9}, False)[1] == "accepted"
    assert llm_verdict(answer(T.PROOF_OF_ADDRESS), [], {T.ITR: 0.9}, False) == (None, "unsure")


# ------------------------------------------------------------------ settling one file
def test_a_file_the_cheap_checks_settle_needs_nothing_more(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(ENGLISH))
    llm = FakeLLM('{"type": 1}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.BANK_STATEMENT: 0.95})), ON_TRACK, meter)
    assert (result.label, result.outcome, result.decided_by, result.fixes) == (T.BANK_STATEMENT, "accepted", "cheap", ())
    assert llm.calls == 0 and steps(meter) == ["read", "open", "decide"]
    assert (result.lane, result.real_format) == ("text", "pdf")


def test_a_critical_label_must_also_clear_the_critical_cutoff(tmp_path):
    deed = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(4)).pdf
    row, found, bucket, reader, meter = one_file(tmp_path, "deed.pdf", deed)
    pilot = pilot_with(always({T.PROPERTY_COLLATERAL: 0.92, T.LEGAL_CONTRACT: 0.08}), accept=0.80, critical_accept=0.95)
    llm = FakeLLM('{"type": 2}')                              # the LLM says legal contract; nothing agrees with it
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter)
    assert result.outcome == "review" and llm.calls >= 1      # 0.92 clears 0.80 but not the critical 0.95
    easier = pilot_with(always({T.PROPERTY_COLLATERAL: 0.92, T.LEGAL_CONTRACT: 0.08}), accept=0.80, critical_accept=0.90)
    again = settle(row, found, bucket, reader, FakeLLM("{}"), easier, ON_TRACK, CostMeter())
    assert (again.label, again.decided_by) == (T.PROPERTY_COLLATERAL, "cheap")


def test_a_picture_read_badly_is_read_again_first(tmp_path):
    engine = Readings("Name DOB 1979", "INCOME TAX DEPARTMENT  GOVT. OF INDIA  Permanent Account Number Card")
    row, found, bucket, reader, meter = one_file(tmp_path, "card.pdf", scanned_pdf(ENGLISH), engine)
    llm = FakeLLM('{"type": 3}')
    pilot = pilot_with(always({T.PROOF_OF_IDENTITY: 0.95}))
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter)
    assert (result.label, result.decided_by, result.fixes) == (T.PROOF_OF_IDENTITY, "cheap", ("reread",))
    assert llm.calls == 0 and "fix:reread" in steps(meter) and result.cost == pytest.approx(meter.spent_on("card.pdf"))


def test_a_reread_that_finds_no_more_does_not_replace_the_first_reading(tmp_path):
    engine = Readings("Statement Name DOB 1979 Mumbai", "Na")
    row, found, bucket, reader, meter = one_file(tmp_path, "card.pdf", scanned_pdf(ENGLISH), engine)
    seen = []
    llm = FakeLLM(lambda prompt: seen.append(prompt) or '{"type": "unsure"}')
    settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.5})), ON_TRACK, meter)
    assert "Statement Name DOB 1979 Mumbai" in seen[0]


def test_a_document_behind_a_cover_page_is_found_on_the_next_pages(tmp_path):
    deed = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(4)).pdf
    wrapped = merge_pdfs([make_wrapper("cover_letter", random.Random(5)), deed])
    row, found, bucket, reader, meter = one_file(tmp_path, "doc.pdf", wrapped)
    model = WordModel({"Vendor": {T.PROPERTY_COLLATERAL: 0.96}}, {T.LOAN_APPLICATION: 0.5, T.NONE: 0.5})
    llm = FakeLLM('{"type": 5}')
    result = settle(row, found, bucket, reader, llm, pilot_with(model), ON_TRACK, meter)
    assert (result.label, result.decided_by, result.fixes) == (T.PROPERTY_COLLATERAL, "cheap", ("pages",))
    assert llm.calls == 0 and "fix:pages" in steps(meter)


BANK = generate(T.BANK_STATEMENT, "bank_a", random.Random(1)).pdf
DEED = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(2)).pdf
BY_WORD = WordModel({"Vendor": {T.PROPERTY_COLLATERAL: 0.96}, "Balance": {T.BANK_STATEMENT: 0.96}},
                    {T.NONE: 0.5, T.ITR: 0.5})


def test_an_email_with_several_attachments_is_labelled_by_the_most_critical_one(tmp_path):
    mail = email_with([("statement.pdf", BANK), ("deed.pdf", DEED)], "PFA", random.Random(3))
    row, found, bucket, reader, meter = one_file(tmp_path, "mail.eml", mail)
    assert found.parts == 2 and found.container == "eml"
    llm = FakeLLM('{"type": 1}')
    result = settle(row, found, bucket, reader, llm, pilot_with(BY_WORD), ON_TRACK, meter)
    assert (result.label, result.outcome, result.decided_by) == (T.PROPERTY_COLLATERAL, "accepted", "attachments")
    assert result.fixes == ("attachments",) and llm.calls == 0 and "fix:attachments" in steps(meter)


def test_an_email_with_an_attachment_nothing_can_settle_goes_to_a_person(tmp_path):
    mail = email_with([("statement.pdf", BANK), ("notes.pdf", typed_pdf(PLAIN))], "PFA", random.Random(3))
    row, found, bucket, reader, meter = one_file(tmp_path, "mail.eml", mail)
    result = settle(row, found, bucket, reader, FakeLLM('{"type": "unsure"}'), pilot_with(BY_WORD), ON_TRACK, meter)
    assert (result.label, result.outcome, result.reason) == (None, "review", "several_parts")


def aadhaar_text() -> str:
    body = "49837261054"
    number = f"{body[:4]} {body[4:8]} {body[8:]}{verhoeff_check_digit(body)}"
    return f"Unique Identification Authority of India  Address: 14 Lake Road, Indore  {number}  " * 3


def test_an_id_document_waits_for_the_role_rule(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "id.pdf", typed_pdf(aadhaar_text()))
    llm = FakeLLM('{"type": 4}')
    pilot = pilot_with(always({T.PROOF_OF_ADDRESS: 0.7, T.PROOF_OF_IDENTITY: 0.3}))
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter)
    assert (result.label, result.outcome, result.reason, result.detail) == (None, "review", "id_document", ("aadhaar",))
    assert llm.calls == 0 and result.fixes == ()


def test_what_is_left_goes_to_the_llm_and_a_cheap_check_must_agree(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    pilot = pilot_with(always({T.ITR: 0.6, T.SALARY_SLIP: 0.4}))
    agreed = settle(row, found, bucket, reader, FakeLLM('{"type": 7}'), pilot, ON_TRACK, meter)
    assert (agreed.label, agreed.outcome, agreed.decided_by, agreed.fixes) == (T.ITR, "accepted", "llm+check", ("llm",))
    assert steps(meter).count("llm") == 2                     # tokens read, tokens written
    alone = settle(row, found, bucket, reader, FakeLLM('{"type": 6}'), pilot, ON_TRACK, CostMeter())
    assert (alone.label, alone.outcome, alone.reason, alone.fixes) == (None, "review", "unsure", ("llm",))


def test_an_llm_that_met_the_target_in_the_pilot_is_believed_alone(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    pilot = pilot_with(always({T.ITR: 0.6, T.SALARY_SLIP: 0.4}), by_limit={600: (400, 400)})
    result = settle(row, found, bucket, reader, FakeLLM('{"type": 6}'), pilot, ON_TRACK, meter)
    assert (result.label, result.decided_by) == (T.SALARY_SLIP, "llm")


def test_signs_and_model_disagreeing_are_both_named_to_the_llm(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(ENGLISH))      # a statement's wording
    seen = []
    llm = FakeLLM(lambda prompt: seen.append(prompt) or '{"type": 1}')
    pilot = pilot_with(always({T.CREDIT_CARD_STATEMENT: 0.8, T.BANK_STATEMENT: 0.2}))
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter)
    assert "most likely one of: Bank Statement, Credit Card statement" in seen[0]
    assert (result.label, result.decided_by) == (T.BANK_STATEMENT, "llm+check")              # the sign agrees with it


LONG = PLAIN * 3 + " The telling words come late. " + PLAIN       # one page; the telling words lie past 300 tokens


def late_reader(prompt: str) -> str:
    return '{"type": 7}' if "telling words" in prompt else '{"type": "unsure"}'


def test_an_unsure_llm_gets_one_deeper_call_with_more_text(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(LONG))
    pilot = pilot_with(always({T.ITR: 0.6, T.SALARY_SLIP: 0.4}), llm_limit=300)
    llm = FakeLLM(late_reader)
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter)
    assert (result.label, result.decided_by, result.fixes) == (T.ITR, "llm+check", ("llm", "deeper"))
    assert llm.calls == 2 and "llm:deeper" in steps(meter)


def test_no_deeper_call_when_the_level_forbids_it_or_there_is_no_more_text(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(LONG))
    pilot = pilot_with(always({T.ITR: 0.6, T.SALARY_SLIP: 0.4}), llm_limit=300)
    llm = FakeLLM(late_reader)
    over = settle(row, found, bucket, reader, llm, pilot, CLEARLY_OVER, meter)
    assert (over.outcome, over.reason, over.fixes) == ("review", "unsure", ("llm",)) and llm.calls == 1
    short = one_file(tmp_path / "short", "b.pdf", typed_pdf(PLAIN))
    quiet = FakeLLM('{"type": "unsure"}')
    result = settle(short[0], short[1], short[2], short[3], quiet, pilot_with(always({T.ITR: 0.6})), ON_TRACK, short[4])
    assert (result.reason, result.fixes) == ("unsure", ("llm",)) and quiet.calls == 1


def test_a_failed_call_sends_the_file_to_a_person_and_bills_nothing(tmp_path):
    class Down:
        name = "down"

        def complete(self, prompt, max_tokens):
            raise LLMUnavailable("no runner")

    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    result = settle(row, found, bucket, reader, Down(), pilot_with(always({T.ITR: 0.6})), ON_TRACK, meter)
    assert (result.label, result.outcome, result.reason) == (None, "review", "llm_failed")
    assert "llm" not in steps(meter)


def test_at_most_three_fixes(tmp_path):
    engine = Readings("Annexure", "Annexure B", "more words on page two", "and on page three")
    row, found, bucket, reader, meter = one_file(tmp_path, "scan.pdf", scanned_pdf(ENGLISH, pages=4), engine)
    llm = FakeLLM('{"type": "unsure"}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.5, T.NONE: 0.5})), ON_TRACK, meter)
    assert MAX_FIXES == 3 and result.fixes == ("reread", "pages", "llm")
    assert (result.outcome, result.reason) == ("review", "spend_cap") and llm.calls == 1      # no fourth: the deeper call


def test_the_spend_cap_stops_a_file(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    meter.cpu("ocr", SPEND_CAP / (2 * meter.rates.core_second), "a.pdf")       # the file has already cost the cap
    llm = FakeLLM('{"type": 7}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6})), ON_TRACK, meter)
    assert SPEND_CAP == 0.10 and (result.outcome, result.reason, result.fixes) == ("review", "spend_cap", ())
    assert llm.calls == 0


def test_an_llm_call_that_would_pass_the_cap_is_not_made(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    meter.cpu("ocr", 0.099 / (2 * meter.rates.core_second), "a.pdf")           # a call costs more than what is left
    llm = FakeLLM('{"type": 7}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6})), ON_TRACK, meter)
    assert (result.reason, llm.calls) == ("spend_cap", 0)


def test_at_the_last_level_only_critical_hints_reach_the_llm(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    llm = FakeLLM('{"type": 7}')
    plain = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6})), ABOUT_TO_BREACH, meter)
    assert (plain.outcome, plain.reason, llm.calls) == ("review", "budget", 0)
    hinted = one_file(tmp_path / "hint", "b.pdf", typed_pdf(PLAIN + " Registered before the Sub-Registrar. "))
    pilot = pilot_with(always({T.PROPERTY_COLLATERAL: 0.6, T.ITR: 0.4}))
    result = settle(hinted[0], hinted[1], hinted[2], hinted[3], FakeLLM('{"type": 8}'), pilot, ABOUT_TO_BREACH, hinted[4])
    assert (result.label, result.decided_by) == (T.PROPERTY_COLLATERAL, "llm+check")


def test_with_no_money_to_spend_an_unsure_file_goes_to_a_person_as_budget(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    llm = FakeLLM('{"type": 7}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6})), ON_TRACK, meter, spend_more=False)
    assert (result.outcome, result.reason, result.fixes, llm.calls) == ("review", "budget", (), 0)
    settled = one_file(tmp_path / "ok", "b.pdf", typed_pdf(ENGLISH))
    fine = settle(settled[0], settled[1], settled[2], settled[3], llm, pilot_with(always({T.BANK_STATEMENT: 0.95})),
                  ON_TRACK, settled[4], spend_more=False)
    assert fine.label is T.BANK_STATEMENT                     # what the cheap checks settle costs nothing more


def test_a_file_that_could_not_be_opened_goes_straight_to_a_person(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", locked_pdf())
    llm = FakeLLM('{"type": 7}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6})), ON_TRACK, meter)
    assert (result.outcome, result.reason, llm.calls) == ("review", "locked", 0)


def test_the_llm_naming_an_id_makes_the_file_wait_for_the_role_rule(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(PLAIN))
    pilot = pilot_with(always({T.PROOF_OF_ADDRESS: 0.6, T.ITR: 0.4}))
    result = settle(row, found, bucket, reader, FakeLLM('{"type": 3, "id": "aadhaar"}'), pilot, ON_TRACK, meter)
    assert (result.label, result.outcome, result.reason, result.detail) == (None, "review", "id_document", ("aadhaar",))
    assert result.fixes == ("llm",)


def test_at_level_0_a_trusted_llm_looks_again_at_an_accepted_label(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(ENGLISH))
    trusted = pilot_with(always({T.BANK_STATEMENT: 0.95}), by_limit={1200: (400, 400)})
    differs = settle(row, found, bucket, reader, FakeLLM('{"type": 10}'), trusted, WELL_UNDER, meter)
    assert (differs.label, differs.outcome, differs.reason) == (None, "review", "second_look")
    same = settle(row, found, bucket, reader, FakeLLM('{"type": 1}'), trusted, WELL_UNDER, CostMeter())
    assert (same.label, same.decided_by, same.fixes) == (T.BANK_STATEMENT, "cheap", ("second_look",))
    untrusted = pilot_with(always({T.BANK_STATEMENT: 0.95}))
    llm = FakeLLM('{"type": 10}')
    kept = settle(row, found, bucket, reader, llm, untrusted, WELL_UNDER, CostMeter())
    assert kept.label is T.BANK_STATEMENT and llm.calls == 0       # a weaker checker is not worth paying for


def test_the_text_sent_is_capped_by_the_level_and_by_what_the_pilot_found_enough(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(LONG))
    seen = []
    llm = FakeLLM(lambda prompt: seen.append(prompt) or '{"type": 7}')
    settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6}), llm_limit=300), ON_TRACK, meter)
    assert "telling words" not in seen[0]                     # they come after the first 300 tokens
    again = []
    llm = FakeLLM(lambda prompt: again.append(prompt) or '{"type": 7}')
    settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.6}), llm_limit=1200), WELL_UNDER, CostMeter())
    assert "telling words" in again[0]


def test_an_id_whose_sign_names_its_role_keeps_that_role_when_the_llm_confirms_an_id(tmp_path):
    pan = "INCOME TAX DEPARTMENT  GOVT. OF INDIA  Permanent Account Number Card  Name  Father's Name  " * 2
    row, found, bucket, reader, meter = one_file(tmp_path, "a.pdf", typed_pdf(pan))
    pilot = pilot_with(always({T.ITR: 0.6, T.PROOF_OF_IDENTITY: 0.4}))        # the small model disagrees with the sign
    result = settle(row, found, bucket, reader, FakeLLM('{"type": 4}'), pilot, ON_TRACK, meter)
    assert (result.label, result.outcome, result.decided_by) == (T.PROOF_OF_IDENTITY, "accepted", "llm+check")


def test_when_the_dial_allows_it_any_unsettled_picture_is_read_again(tmp_path):
    many = "word " * 60                                       # more words than the pilot's re-read line of 30
    engine = Readings(many, "INCOME TAX DEPARTMENT  GOVT. OF INDIA  Permanent Account Number Card")
    row, found, bucket, reader, meter = one_file(tmp_path, "card.pdf", scanned_pdf(ENGLISH), engine)
    pilot = pilot_with(always({T.PROOF_OF_IDENTITY: 0.95}))
    result = settle(row, found, bucket, reader, FakeLLM("{}"), pilot, ON_TRACK, meter)
    assert (result.label, result.fixes) == (T.PROOF_OF_IDENTITY, ("reread",))
    tight = one_file(tmp_path / "tight", "card.pdf", scanned_pdf(ENGLISH), Readings(many, "INCOME TAX DEPARTMENT"))
    result = settle(tight[0], tight[1], tight[2], tight[3], FakeLLM('{"type": "unsure"}'), pilot, LEVELS[2], tight[4])
    assert "reread" not in result.fixes                       # one level tighter, only pictures with few words


# ---- the stronger reader, as the second stage of the re-read ----
PAN_CARD = "INCOME TAX DEPARTMENT  GOVT. OF INDIA  Permanent Account Number Card"


def test_a_picture_the_sharper_read_cannot_settle_goes_to_the_stronger_reader(tmp_path):
    row, found, bucket, reader, meter = one_file(tmp_path, "card.pdf", scanned_pdf(ENGLISH), Readings("Na me"))
    strong = CachedReader(tmp_path / "strong", FakeReader(PAN_CARD, engine_id="strong"))
    llm = FakeLLM('{"type": 3}')
    pilot = pilot_with(always({T.PROOF_OF_IDENTITY: 0.95}))
    result = settle(row, found, bucket, reader, llm, pilot, ON_TRACK, meter, strong=strong)
    assert (result.label, result.decided_by, result.fixes) == (T.PROOF_OF_IDENTITY, "cheap", ("reread", "strong"))
    assert llm.calls == 0 and "fix:strong" in steps(meter)


def test_the_stronger_reader_is_not_used_when_the_first_reread_settles_it_or_the_dial_is_tight(tmp_path):
    strong_engine = FakeReader(PAN_CARD, engine_id="strong")
    strong = CachedReader(tmp_path / "strong", strong_engine)
    pilot = pilot_with(always({T.PROOF_OF_IDENTITY: 0.95}))
    row, found, bucket, reader, meter = one_file(tmp_path, "card.pdf", scanned_pdf(ENGLISH), Readings("Na me", PAN_CARD))
    settled = settle(row, found, bucket, reader, FakeLLM("{}"), pilot, ON_TRACK, meter, strong=strong)
    assert settled.fixes == ("reread",) and strong_engine.calls == 0
    tight = one_file(tmp_path / "tight", "card.pdf", scanned_pdf(ENGLISH), Readings("Na me"))
    result = settle(tight[0], tight[1], tight[2], tight[3], FakeLLM('{"type": "unsure"}'), pilot, LEVELS[2], tight[4],
                    strong=strong)
    assert "strong" not in result.fixes and strong_engine.calls == 0


def test_both_stages_of_the_reread_count_as_one_second_look(tmp_path):
    engine = Readings("Annexure", "Annexure B", "Annexure B", "more words on page two", "and on page three")
    row, found, bucket, reader, meter = one_file(tmp_path, "scan.pdf", scanned_pdf(ENGLISH, pages=4), engine)
    strong = CachedReader(tmp_path / "strong", FakeReader("Annexure B again", engine_id="strong"))
    llm = FakeLLM('{"type": "unsure"}')
    result = settle(row, found, bucket, reader, llm, pilot_with(always({T.ITR: 0.5, T.NONE: 0.5})), ON_TRACK, meter,
                    strong=strong)
    assert result.fixes == ("reread", "strong", "pages", "llm") and llm.calls == 1      # three second looks, as before
