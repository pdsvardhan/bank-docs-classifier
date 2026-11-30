from docsort.results import FileResult
from docsort.spot import SpotChecks
from docsort.taxonomy import DocType as T


def accepted(key: str = "a.pdf", label: T = T.BANK_STATEMENT) -> FileResult:
    return FileResult(key, label, "accepted", lane="text", real_format="pdf", cost=0.004, decided_by="cheap",
                      fixes=("pages",))


def test_a_fixed_share_of_files_is_chosen_and_the_same_ones_each_time():
    keys = [f"uploads/2024/01/doc_{i:05d}.pdf" for i in range(2000)]
    spot = SpotChecks(share=0.10, seed=7)
    chosen = [key for key in keys if spot.chosen(key)]
    assert 0.08 * len(keys) <= len(chosen) <= 0.12 * len(keys)
    assert chosen == [key for key in keys if SpotChecks(0.10, 7).chosen(key)]
    assert chosen != [key for key in keys if SpotChecks(0.10, 8).chosen(key)]        # another seed, other files
    assert not any(SpotChecks(0.0, 7).chosen(key) for key in keys) and all(SpotChecks(1.0, 7).chosen(key) for key in keys)


def test_agreement_keeps_the_label_and_disagreement_sends_the_file_to_a_person():
    spot = SpotChecks(0.10, 7)
    kept = spot.check(accepted(), T.BANK_STATEMENT)
    assert kept == accepted() and (spot.checked, spot.suspected) == (1, 0)
    doubted = spot.check(accepted(), T.CREDIT_CARD_STATEMENT)
    assert (doubted.label, doubted.outcome, doubted.reason) == (None, "review", "spot_check")
    assert (doubted.key, doubted.lane, doubted.cost, doubted.fixes) == ("a.pdf", "text", 0.004, ("pages",))
    assert doubted.detail == ("1", "10")                      # what the label was, and what the second look said
    assert (spot.checked, spot.suspected) == (2, 1)


def test_identity_and_address_are_not_told_apart_by_a_spot_check():
    spot = SpotChecks(0.10, 7)
    kept = spot.check(accepted(label=T.PROOF_OF_ADDRESS), T.PROOF_OF_IDENTITY)
    assert kept.label is T.PROOF_OF_ADDRESS and (spot.checked, spot.suspected) == (1, 0)


def test_a_second_look_that_gives_no_label_is_no_check():
    spot = SpotChecks(0.10, 7)
    assert spot.check(accepted(), None) == accepted() and (spot.checked, spot.suspected) == (0, 0)


def spot_with(suspected: int, checked: int) -> SpotChecks:
    spot = SpotChecks(0.10, 7)
    for i in range(checked):
        spot.check(accepted(f"{i}.pdf"), T.ITR if i < suspected else T.BANK_STATEMENT)
    return spot


def test_tightening_needs_enough_checks_and_more_disagreement_than_the_target_allows():
    assert spot_with(3, 20).should_tighten(0.97)              # 15% disagree where 3% is allowed
    assert not spot_with(0, 20).should_tighten(0.97)
    assert not spot_with(3, 10).should_tighten(0.97)          # too few checks to say
    assert not spot_with(1, 100).should_tighten(0.97) and spot_with(4, 100).should_tighten(0.97)


def test_the_checkers_own_mistakes_are_allowed_for():
    # An LLM that is itself wrong one time in ten disagrees with right labels that often.
    assert spot_with(12, 100).should_tighten(0.97)
    assert not spot_with(12, 100).should_tighten(0.97, checker_error=0.10)
    assert spot_with(14, 100).should_tighten(0.97, checker_error=0.10)


def test_a_checker_that_is_not_trusted_is_counted_but_does_not_unseat_the_label():
    # On the development stream every one of 29 labels the stand-in LLM disagreed with was right.
    spot = SpotChecks(0.10, 7)
    kept = spot.check(accepted(), T.CREDIT_CARD_STATEMENT, act=False)
    assert kept == accepted() and (spot.checked, spot.suspected) == (1, 1)
