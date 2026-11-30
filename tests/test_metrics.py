import pytest
from docsort.metrics import score, wilson_interval
from docsort.results import FileResult
from docsort.taxonomy import DocType as T

TRUTH = {"a": T.BANK_STATEMENT, "b": T.BANK_STATEMENT, "c": T.CREDIT_CARD_STATEMENT,
         "d": T.NONE, "e": T.LEGAL_CONTRACT, "f": T.LEGAL_CONTRACT,
         "g": T.PROOF_OF_IDENTITY, "h": T.PROOF_OF_ADDRESS}
RESULTS = [
    FileResult("a", T.BANK_STATEMENT, "accepted"),
    FileResult("b", T.CREDIT_CARD_STATEMENT, "accepted"),
    FileResult("c", T.CREDIT_CARD_STATEMENT, "accepted"),
    FileResult("d", None, "review", "not_on_list"),
    FileResult("e", T.LEGAL_CONTRACT, "accepted"),
    FileResult("f", None, "review", "unreadable"),
    FileResult("g", T.PROOF_OF_ADDRESS, "accepted"),
    FileResult("h", T.PROOF_OF_ADDRESS, "accepted"),
]


def test_scores_when_review_counts_as_not_classified():
    card = score(TRUTH, RESULTS)
    assert set(card.types_scored) == {T.BANK_STATEMENT, T.CREDIT_CARD_STATEMENT, T.LEGAL_CONTRACT,
                                      T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS}
    bank = card.per_type[T.BANK_STATEMENT]
    assert (bank.precision, bank.recall, bank.support) == (1.0, 0.5, 2)
    assert bank.f1 == pytest.approx(2 / 3)
    card_stmt = card.per_type[T.CREDIT_CARD_STATEMENT]
    assert (card_stmt.precision, card_stmt.recall) == (0.5, 1.0)
    assert card.per_type[T.LEGAL_CONTRACT].recall == 0.5
    assert card.per_type[T.PROOF_OF_IDENTITY].f1 == 0.0
    assert card.macro_f1 == pytest.approx((4 * (2 / 3) + 0.0) / 5)


def test_critical_recall_both_ways_and_kyc_family():
    card = score(TRUTH, RESULTS)
    assert card.critical_recall[T.LEGAL_CONTRACT] == 1.0
    assert card.critical_recall_strict[T.LEGAL_CONTRACT] == 0.5
    assert card.critical_recall[T.PROOF_OF_IDENTITY] == 0.0
    assert card.critical_recall_pooled == pytest.approx(3 / 4)
    assert card.critical_recall_strict_pooled == pytest.approx(2 / 4)
    assert card.kyc_family_recall == 1.0


def test_review_and_off_list_counts():
    card = score(TRUTH, RESULTS)
    assert card.review_count == 2
    assert card.review_by_reason == {"not_on_list": 1, "unreadable": 1}
    assert (card.off_list_total, card.off_list_sent_to_review) == (1, 1)


def test_scores_when_review_is_left_out():
    card = score(TRUTH, RESULTS, review_counts_as="left_out")
    assert card.per_type[T.LEGAL_CONTRACT].f1 == 1.0
    assert card.macro_f1 == pytest.approx((3 * (2 / 3) + 1.0 + 0.0) / 5)


def test_off_list_file_given_a_label_hurts_that_types_precision():
    card = score({"x": T.ITR, "y": T.NONE},
                 [FileResult("x", T.ITR, "accepted"), FileResult("y", T.ITR, "accepted")])
    assert card.per_type[T.ITR].precision == 0.5 and card.off_list_sent_to_review == 0


def test_wilson_interval():
    lo, hi = wilson_interval(9, 10)
    assert lo == pytest.approx(0.5958, abs=1e-3) and hi == pytest.approx(0.9821, abs=1e-3)
    assert wilson_interval(0, 0) == (0.0, 1.0)
    assert score(TRUTH, RESULTS).per_type[T.BANK_STATEMENT].recall_range == pytest.approx(wilson_interval(1, 2))


def test_nothing_to_score_gives_zeros_not_errors():
    assert score({}, []).macro_f1 == 0.0
    card = score({"a": T.ITR}, [FileResult("a", None, "review", "unsure")])
    assert card.macro_f1 == 0.0 and card.per_type[T.ITR].recall == 0.0
    assert score({"a": T.ITR}, [FileResult("a", None, "review", "unsure")], "left_out").types_scored == ()


# ---- plan 3: "none of the 15" is a label ----
def test_a_critical_file_labelled_off_list_is_missed_both_ways():
    truth = {"a": T.PROPERTY_COLLATERAL, "b": T.PROPERTY_COLLATERAL}
    card = score(truth, [FileResult("a", T.NONE, "accepted"), FileResult("b", T.PROPERTY_COLLATERAL, "accepted")])
    assert card.critical_recall[T.PROPERTY_COLLATERAL] == 0.5
    assert card.critical_recall_strict[T.PROPERTY_COLLATERAL] == 0.5
    assert card.missed_as_off_list == {T.PROPERTY_COLLATERAL: 1}
    assert card.per_type[T.PROPERTY_COLLATERAL].recall == 0.5 and card.per_type[T.PROPERTY_COLLATERAL].precision == 1.0


def test_an_off_list_file_labelled_off_list_is_settled_and_is_not_a_wrong_label():
    truth = {"a": T.NONE, "b": T.NONE, "c": T.NONE, "d": T.ITR}
    card = score(truth, [FileResult("a", T.NONE, "accepted"), FileResult("b", None, "review", "unsure"),
                         FileResult("c", T.ITR, "accepted"), FileResult("d", T.ITR, "accepted")])
    assert (card.off_list_total, card.off_list_labelled, card.off_list_sent_to_review) == (3, 1, 1)
    assert card.off_list_wrongly_labelled == {T.ITR: 1} and card.missed_as_off_list == {}
    assert card.per_type[T.ITR].precision == 0.5            # the off-list file called an ITR still counts against ITR
    assert T.NONE not in card.per_type                       # macro-F1 stays over the 15 types


def test_a_kyc_file_labelled_off_list_is_missed_as_a_family_too():
    card = score({"a": T.PROOF_OF_IDENTITY}, [FileResult("a", T.NONE, "accepted")])
    assert card.kyc_family_recall == 0.0 and card.kyc_family_recall_strict == 0.0


# ---- plan 3: identity and address as one family, counted strictly ----
def test_strict_recall_with_identity_and_address_as_one_family():
    truth = {"a": T.PROOF_OF_IDENTITY, "b": T.PROOF_OF_ADDRESS, "c": T.LEGAL_CONTRACT, "d": T.LEGAL_CONTRACT,
             "e": T.PROPERTY_COLLATERAL}
    results = [FileResult("a", T.PROOF_OF_ADDRESS, "accepted"),       # the wrong role, the right family
               FileResult("b", None, "review", "unsure"),            # sent to a person: a miss, counted strictly
               FileResult("c", T.LEGAL_CONTRACT, "accepted"),
               FileResult("d", T.PROPERTY_COLLATERAL, "accepted"),
               FileResult("e", T.PROPERTY_COLLATERAL, "accepted")]
    card = score(truth, results)
    assert card.critical_recall_strict_pooled == pytest.approx(2 / 5)        # the role counts
    assert card.critical_recall_strict_family_pooled == pytest.approx(3 / 5)  # the role does not
    assert card.critical_recall_strict_family == {"Identity or address proof": 0.5, T.LEGAL_CONTRACT: 0.5,
                                                  T.PROPERTY_COLLATERAL: 1.0}


def test_macro_f1_with_identity_and_address_as_one_type_is_over_fourteen_types():
    truth = {"a": T.PROOF_OF_IDENTITY, "b": T.PROOF_OF_ADDRESS, "c": T.BANK_STATEMENT}
    results = [FileResult("a", T.PROOF_OF_ADDRESS, "accepted"), FileResult("b", T.PROOF_OF_ADDRESS, "accepted"),
               FileResult("c", T.BANK_STATEMENT, "accepted")]
    card = score(truth, results)
    assert card.macro_f1 == pytest.approx((0.0 + 2 / 3 + 1.0) / 3)           # identity missed, address half wrong
    assert card.macro_f1_kyc_family == pytest.approx(1.0)                    # as one type, both are right
