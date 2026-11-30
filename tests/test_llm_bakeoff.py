import pytest

from docsort.llm import FakeLLM
from docsort.llm_bakeoff import ModelScore, choose, draw_sample, render_llm_bakeoff, score_model
from docsort.taxonomy import DocType as T


def test_scoring_counts_right_unsure_and_wrong():
    replies = {"text-a": '{"type": 1}', "text-b": '{"type": 1}', "text-c": '{"type": "unsure"}',
               "text-d": '{"type": 3, "id": "aadhaar"}', "text-e": '{"type": 0}'}
    llm = FakeLLM(lambda prompt: next(reply for text, reply in replies.items() if text in prompt))
    sample = [("text-a", T.BANK_STATEMENT), ("text-b", T.SALARY_SLIP), ("text-c", T.ITR),
              ("text-d", T.PROOF_OF_ADDRESS), ("text-e", T.NONE)]
    score = score_model(llm, sample)
    # a is right; b is wrong; c is unsure; d is right, because which proof an Aadhaar is gets decided
    # by the role rule, not by the model; e is right: none of the 15.
    assert (score.asked, score.right, score.wrong, score.unsure, score.failed) == (5, 3, 1, 1, 0)
    assert score.accuracy == 0.6 and score.unsure_share == 0.2 and score.wrong_share == 0.2
    assert score.per_type["Bank Statement"] == (1, 1) and score.per_type["Salary Slip"] == (0, 1)
    assert score.tokens_in_mean > 50 and score.tokens_out_mean >= 1


def test_a_model_that_is_down_scores_nothing_and_says_so():
    class Down:
        name = "down"

        def complete(self, prompt, max_tokens):
            raise RuntimeError("no runner")

    score = score_model(Down(), [("text", T.ITR)])
    assert (score.asked, score.right, score.failed) == (1, 0, 1) and score.accuracy == 0.0


def _score(accuracy: float, seconds: float) -> ModelScore:
    right = round(accuracy * 100)
    return ModelScore(100, right, 0, 100 - right, 0, 700.0, 6.0, seconds, {})


def test_the_choice_is_the_most_accurate_and_the_faster_within_a_point():
    assert choose({"slow": _score(0.90, 3.0), "fast": _score(0.895, 1.0), "poor": _score(0.70, 0.2)}) == "fast"
    assert choose({"slow": _score(0.92, 3.0), "fast": _score(0.90, 1.0)}) == "slow"


def test_the_report_names_each_model_its_accuracy_and_its_price_per_call():
    text = render_llm_bakeoff({"model-a": _score(0.90, 1.5), "model-b": _score(0.80, 0.5)}, chosen="model-a",
                              notes=["model-a: 3.3 GB"])
    assert "| model-a | 100 | 0.90 |" in text and "| model-b | 100 | 0.80 |" in text
    assert "0.0159" in text                      # 700 tokens read and 6 written at the brief's rates, in rupees
    assert "Chosen: model-a" in text and "model-a: 3.3 GB" in text
    assert "not billed" in text                  # the laptop's own time is not part of the bill


def test_the_sample_has_a_floor_for_every_type_and_is_the_same_each_time():
    files = [(f"bank{i}", "t", T.BANK_STATEMENT) for i in range(400)] + \
            [(f"gst{i}", "t", T.GST) for i in range(30)] + [(f"moa{i}", "t", T.COMPANY_CONSTITUTION) for i in range(5)]
    sample = draw_sample(files, n=100, per_type=20, seed=11)
    kinds = [truth for _, _, truth in sample]
    assert len(sample) == 100 and kinds.count(T.GST) >= 20 and kinds.count(T.COMPANY_CONSTITUTION) == 5
    assert kinds.count(T.BANK_STATEMENT) == 100 - kinds.count(T.GST) - 5
    assert draw_sample(files, n=100, per_type=20, seed=11) == sample
    assert len({key for key, _, _ in sample}) == 100
    assert draw_sample(files[:10], n=100, per_type=20, seed=11) == sorted(files[:10])   # fewer than asked: all of them


def test_accuracy_of_an_empty_sample_is_zero_not_an_error():
    assert score_model(FakeLLM('{"type": 1}'), []).accuracy == 0.0


def test_only_files_the_cheap_step_was_unsure_of_and_that_have_text_are_candidates(tmp_path):
    from docsort.evidence import EvidenceStore
    from docsort.llm_bakeoff import unsure_files
    from docsort.opener import Lane
    from docsort.runner import Evidence

    store = EvidenceStore(tmp_path / "e.json", stamp="v1")
    store.put("sum-a", Evidence("a.pdf", Lane.TEXT, "pdf", "Statement of account", None, None), 0.1, None)
    store.put("sum-b", Evidence("b.jpg", Lane.PICTURE, "jpg", "   ", 0.2, None), 0.1, 1.0)
    store.put("sum-c", Evidence("c.pdf", Lane.TEXT, "pdf", "Sale deed", None, None), 0.1, None)
    results = [{"key": "a.pdf", "outcome": "review", "reason": "unsure"},
               {"key": "b.jpg", "outcome": "review", "reason": "unsure"},        # nothing was read from it
               {"key": "c.pdf", "outcome": "accepted", "reason": ""},            # the cheap step settled it
               {"key": "d.pdf", "outcome": "review", "reason": "unsure"},        # not in the store
               {"key": "e.pdf", "outcome": "review", "reason": "locked"}]        # no LLM can help
    truth = {"a.pdf": T.BANK_STATEMENT, "b.jpg": T.ITR, "c.pdf": T.PROPERTY_COLLATERAL, "d.pdf": T.GST,
             "e.pdf": T.ITR}
    checksums = {"a.pdf": "sum-a", "b.jpg": "sum-b", "c.pdf": "sum-c", "d.pdf": "sum-d", "e.pdf": "sum-e"}
    assert unsure_files(results, truth, checksums, store) == [("a.pdf", "Statement of account", T.BANK_STATEMENT)]


def test_the_command_has_no_way_to_sample_sealed_files(capsys):
    from docsort.cli import main
    with pytest.raises(SystemExit):
        main(["llm-bakeoff", "--models", "any", "--split", "sealed"])
    assert "invalid choice: 'sealed'" in capsys.readouterr().err


def test_the_command_says_what_to_run_first_when_there_is_no_cheap_run(tmp_path, capsys):
    from docsort.cli import main
    code = main(["llm-bakeoff", "--models", "any", "--data", str(tmp_path / "data"), "--cache", str(tmp_path / "cache"),
                 "--reports", str(tmp_path / "reports"), "--out", str(tmp_path / "bakeoff.md")])
    assert code == 2 and "run --set stream --split dev" in capsys.readouterr().err
    assert not (tmp_path / "bakeoff.md").exists()


def test_the_report_shows_the_share_right_on_named_parts_of_the_sample():
    parts = {"The first page is the document itself": {"model-a": _score(0.95, 1.5)},
             "The first page is a cover sheet": {"model-a": ModelScore(20, 1, 19, 0, 0, 700.0, 6.0, 1.0, {})}}
    text = render_llm_bakeoff({"model-a": _score(0.90, 1.5)}, chosen="model-a", parts=parts)
    assert "| The first page is the document itself | 0.95 (95 of 100) |" in text
    assert "| The first page is a cover sheet | 0.05 (1 of 20) |" in text
