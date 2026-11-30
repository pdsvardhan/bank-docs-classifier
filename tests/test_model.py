import random

import pytest
from docsort.model import SmallModel
from docsort.taxonomy import DocType as T

WORDS = {
    T.SALARY_SLIP: ["basic", "hra", "allowance", "provident", "fund", "net", "pay", "employee", "month", "deductions"],
    T.BANK_STATEMENT: ["balance", "withdrawal", "deposit", "narration", "account", "branch", "cheque", "neft", "opening", "closing"],
    T.LOAN_APPLICATION: ["applicant", "tenure", "loan", "amount", "declaration", "signature", "employment", "residence", "nominee", "purpose"],
}


def sample(doc_type, rng):
    return " ".join(rng.choices(WORDS[doc_type], k=40))


def training(seed=7, per_type=12):
    rng = random.Random(seed)
    pairs = [(sample(t, rng), t) for t in WORDS for _ in range(per_type)]
    return [p[0] for p in pairs], [p[1] for p in pairs]


def test_learns_separable_types_and_gives_a_distribution():
    model = SmallModel().fit(*training())
    probs = model.predict_proba(sample(T.SALARY_SLIP, random.Random(99)))
    assert set(probs) == set(WORDS) and sum(probs.values()) == pytest.approx(1.0)
    assert model.top(sample(T.SALARY_SLIP, random.Random(99)))[0] == T.SALARY_SLIP
    assert probs[T.SALARY_SLIP] > 0.6


def test_text_it_has_never_seen_gets_no_confident_answer():
    model = SmallModel().fit(*training())
    assert max(model.predict_proba("").values()) < 0.6
    assert max(model.predict_proba("zzqx vvkp wwrt").values()) < 0.6


def test_save_and_load_give_the_same_answers(tmp_path):
    model = SmallModel().fit(*training())
    model.save(tmp_path / "model.bin")
    text = sample(T.BANK_STATEMENT, random.Random(5))
    assert SmallModel.load(tmp_path / "model.bin").predict_proba(text) == pytest.approx(model.predict_proba(text))


def test_two_fits_with_the_same_seed_agree():
    text = sample(T.LOAN_APPLICATION, random.Random(5))
    assert SmallModel(seed=7).fit(*training()).predict_proba(text) == pytest.approx(
           SmallModel(seed=7).fit(*training()).predict_proba(text))


def test_misuse_is_rejected():
    with pytest.raises(ValueError):
        SmallModel().fit(["a b c", "d e f"], [T.ITR, T.ITR])
    with pytest.raises(RuntimeError):
        SmallModel().predict_proba("anything")


def test_many_texts_at_once_give_the_same_confidences():
    texts = ["Statement of Account Opening Balance", "Payslip Basic HRA Net Pay", "ITR-V Assessment Year"] * 4
    labels = [T.BANK_STATEMENT, T.SALARY_SLIP, T.ITR] * 4
    model = SmallModel(seed=7).fit(texts, labels)
    many = model.predict_proba_many(["Statement of Account", "Net Pay for the month", ""])
    assert len(many) == 3
    for text, probs in zip(["Statement of Account", "Net Pay for the month", ""], many):
        single = model.predict_proba(text)
        assert set(probs) == set(single) and all(abs(probs[t] - single[t]) < 1e-9 for t in single)
    assert model.predict_proba_many([]) == []
