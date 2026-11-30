import pytest

from docsort.llm import (CachedLLM, FakeLLM, LLMUnavailable, OllamaLLM, ask, build_prompt, mask_numbers,
                         parse_answer, parse_id_kind, trim_to_tokens)
from docsort.meter import CostMeter
from docsort.rates import BRIEF_RATES
from docsort.taxonomy import BRIEF_NAMES, THE_15
from docsort.taxonomy import DocType as T


@pytest.mark.parametrize("before,after", [
    ("Aadhaar 2215 7368 1938 issued", "Aadhaar XXXX XXXX XXXX issued"),
    ("A/c 50100234567890", "A/c XXXXXXXXXXXXXX"),
    ("Mobile: 9929081003", "Mobile: XXXXXXXXXX"),
    ("PAN IXLPM8073U", "PAN IXLPMXXXXU"),
    ("GSTIN 29RYOAP7893F1ZU", "GSTIN XXRYOAPXXXXFXZU"),
    ("Rs. 2,49,250.00 on 15/12/1979", "Rs. 2,49,250.00 on 15/12/1979"),
    ("Assessment Year 2023-24", "Assessment Year 2023-24"),
    ("खाता संख्या 50100234567890", "खाता संख्या XXXXXXXXXXXXXX"),
])
def test_long_numbers_are_blanked_and_amounts_and_dates_are_not(before, after):
    assert mask_numbers(before) == after


def test_trimming_cuts_at_a_word_and_never_exceeds_the_limit():
    out = trim_to_tokens("word " * 5000, 600)
    assert len(out) <= 2400 and out.endswith("word") and trim_to_tokens("short", 600) == "short"
    assert trim_to_tokens("x" * 5000, 600) == "x" * 2400               # one endless word is simply cut


@pytest.mark.parametrize("raw,expected", [
    ('{"type": 1}', (T.BANK_STATEMENT, False)),
    ('{"type": 0}', (T.NONE, False)),
    ('{"type": "7"}', (T.ITR, False)),
    ('Here you go:\n```json\n{"type": 15}\n```', (T.AUDITED_FINANCIALS, False)),
    ('{"type": "unsure"}', (None, True)),
    ('{"type": 99}', (None, True)),
    ('{"type": -1}', (None, True)),
    ('{"kind": 3}', (None, True)),
    ("I think it is a bank statement", (None, True)),
    ("", (None, True)),
])
def test_only_an_allowed_answer_counts(raw, expected):
    assert parse_answer(raw) == expected


def test_the_kind_of_id_is_read_when_given():
    assert parse_id_kind('{"type": 4, "id": "aadhaar"}') == "aadhaar"
    assert parse_id_kind('{"type": 3, "id": "Driving Licence"}') == "driving_licence"
    assert parse_id_kind('{"type": 3, "id": "library card"}') is None and parse_id_kind('{"type": 1}') is None


def test_the_question_names_every_type_as_the_brief_does_and_the_candidates():
    prompt = build_prompt("some text", candidates=(T.BANK_STATEMENT, T.CREDIT_CARD_STATEMENT))
    for doc_type in THE_15:
        assert f"{int(doc_type)}. {BRIEF_NAMES[doc_type]}" in prompt
    assert "0. None of these" in prompt and '"unsure"' in prompt and "some text" in prompt
    assert "most likely one of: Bank Statement, Credit Card statement" in prompt
    assert "most likely" not in build_prompt("some text")


def test_asking_blanks_trims_and_bills_at_the_briefs_rates():
    seen = []
    llm = FakeLLM(lambda prompt: seen.append(prompt) or '{"type": 6}')
    meter = CostMeter()
    answer = ask(llm, "Payslip Aadhaar 2215 7368 1938 " + "x " * 9000, 600, meter, "k")
    assert answer.label is T.SALARY_SLIP and not answer.unsure and not answer.failed
    assert "2215" not in seen[0] and "XXXX XXXX XXXX" in seen[0] and len(seen[0]) < 4500
    charges = {c.kind: c for c in meter.charges}
    assert charges["llm_in"].quantity == answer.tokens_in and charges["llm_out"].quantity == answer.tokens_out
    assert meter.total() == pytest.approx(answer.tokens_in * BRIEF_RATES.token_in
                                          + answer.tokens_out * BRIEF_RATES.token_out)
    assert {c.step for c in meter.charges} == {"llm"} and {c.file_key for c in meter.charges} == {"k"}


def test_a_runner_that_is_down_costs_nothing_and_stops_nothing():
    class Down:
        name = "down"

        def complete(self, prompt, max_tokens):
            raise LLMUnavailable("no runner")

    meter = CostMeter()
    answer = ask(Down(), "some text", 600, meter, "k")
    assert answer.failed and answer.unsure and answer.label is None and meter.total() == 0


def test_a_runner_that_breaks_in_any_other_way_is_treated_the_same():
    class Broken:
        name = "broken"

        def complete(self, prompt, max_tokens):
            raise ValueError("half a reply")

    meter = CostMeter()
    assert ask(Broken(), "some text", 600, meter, "k").failed and meter.total() == 0


def test_the_cache_replays_without_a_runner(tmp_path):
    first = CachedLLM(tmp_path, FakeLLM('{"type": 7}'))
    a = first.complete("prompt", 16)
    b = first.complete("prompt", 16)
    assert (first.misses, first.hits) == (1, 1) and a == b
    again = CachedLLM(tmp_path, None, replay_name=first.name).complete("prompt", 16)
    assert again.text == a.text and again.tokens_in == a.tokens_in and again.tokens_out == a.tokens_out
    with pytest.raises(LLMUnavailable):
        CachedLLM(tmp_path, None, replay_name=first.name).complete("another prompt", 16)
    with pytest.raises(LLMUnavailable):
        CachedLLM(tmp_path, None, replay_name="another-model").complete("prompt", 16)


def test_a_runner_that_is_not_there_holds_no_models_and_is_not_reachable():
    nowhere = "http://127.0.0.1:9"                      # nothing listens here
    assert OllamaLLM.models(host=nowhere, timeout=0.5) == [] and not OllamaLLM.reachable(nowhere, timeout=0.5)
    assert OllamaLLM.version(nowhere, timeout=0.5) == ""


def _a_model_on_the_runner() -> str | None:
    """The chosen model when the runner holds it, else the first one it holds, else nothing."""
    from docsort.llm import DEFAULT_LLM
    held = OllamaLLM.models()
    if DEFAULT_LLM in held:
        return DEFAULT_LLM
    return held[0] if held else None


@pytest.mark.skipif(_a_model_on_the_runner() is None, reason="the local model runner is not running, or holds no model")
def test_ollama_answers_in_the_allowed_form():
    import json
    done = OllamaLLM(_a_model_on_the_runner()).complete(
        build_prompt("Payslip for the month of March. Basic HRA Net Pay."), 24)
    reply = json.loads(done.text)                       # nothing but the JSON object that was asked for
    assert reply["type"] == "unsure" or 0 <= reply["type"] <= 15
    assert done.tokens_in > 50 and done.tokens_out >= 1 and done.seconds > 0


def test_the_runner_is_told_to_refuse_a_question_that_does_not_fit_rather_than_cut_it():
    # Without this, two of the three models tried cut the start of an over-long question,
    # which is where the instructions are, and answered all the same.
    body = OllamaLLM("any-model")._body("a question", 24)
    assert body["truncate"] is False and body["options"]["num_ctx"] == 4096
    assert body["options"]["temperature"] == 0 and body["options"]["num_predict"] == 24
    assert body["think"] is False and body["stream"] is False


@pytest.mark.skipif(_a_model_on_the_runner() is None, reason="the local model runner is not running, or holds no model")
def test_a_question_too_long_for_the_model_is_refused_and_costs_nothing():
    meter = CostMeter()
    answer = ask(OllamaLLM(_a_model_on_the_runner()), "Pay slip for March. Net pay. " * 900, 6000, meter, "k")
    assert answer.failed and answer.unsure and meter.total() == 0


def test_the_default_model_is_the_bakeoff_choice():
    from docsort.llm import DEFAULT_LLM
    assert DEFAULT_LLM == "qwen3:4b"          # reports/llm-bakeoff.md


def test_no_llm_at_all_is_a_choice_and_every_call_then_fails_for_free():
    from docsort.llm import NoLLM
    meter = CostMeter()
    answer = ask(NoLLM(), "some text", 600, meter, "k")
    assert NoLLM().name == "none" and answer.failed and meter.total() == 0


def test_a_character_outside_ascii_counts_as_a_whole_token_when_trimming():
    # Measured on the chosen model: Hindi, Marathi and Tamil cost it about one token a character,
    # against five characters a token for English. Counted like English, a page of Hindi sent
    # four times the tokens asked for, and at 1,200 tokens no longer fitted the model at all.
    hindi = "आयकर विभाग स्थायी लेखा संख्या कार्ड " * 400
    out = trim_to_tokens(hindi, 600)
    assert 400 <= sum(1 for c in out if ord(c) > 127) <= 600 and out == hindi[:len(out)]
    assert not out.endswith(" ") and hindi[len(out)] == " "          # cut at the end of a word
    english = "income tax department permanent account number card " * 400
    assert 2300 <= len(trim_to_tokens(english, 600)) <= 2400          # English is counted as before
    mixed = ("Statement of account खाता विवरण " * 400)
    cut = trim_to_tokens(mixed, 600)
    assert sum(1 if ord(c) > 127 else 0.25 for c in cut) <= 600


@pytest.mark.skipif(_a_model_on_the_runner() is None, reason="the local model runner is not running, or holds no model")
def test_a_long_passage_of_hindi_still_fits_the_model():
    meter = CostMeter()
    hindi = "आयकर विभाग स्थायी लेखा संख्या कार्ड भारत सरकार " * 600
    answer = ask(OllamaLLM(_a_model_on_the_runner()), hindi, 1200, meter, "k")
    assert not answer.failed and answer.tokens_in < 4096
