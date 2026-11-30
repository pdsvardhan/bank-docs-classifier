import pytest

from docsort.cutoffs import accept_cutoff, hint_cutoff, llm_text_limit, nearest_certified, reread_below
from docsort.metrics import wilson_interval


def test_the_accept_cutoff_is_the_lowest_confidence_that_still_meets_the_target():
    scored = [(0.99, True)] * 200 + [(0.80, True)] * 200 + [(0.60, False)] * 20
    assert accept_cutoff(scored, 0.97) == 0.80           # 400 right of 400: the lower end of its range is 0.990
    assert accept_cutoff(scored, 0.995) == 1.01          # nothing qualifies
    assert accept_cutoff([(0.9, True)] * 20, 0.97) == 1.01    # too few files to be sure
    assert accept_cutoff([], 0.95) == 1.01


def test_a_wrong_file_above_the_cutoff_counts_against_it():
    scored = [(0.95, True)] * 300 + [(0.90, False)] * 5 + [(0.70, True)] * 300
    assert wilson_interval(600, 605)[0] == pytest.approx(0.981, abs=0.001)
    assert accept_cutoff(scored, 0.97) == 0.70           # 600 right of 605 still meets 0.97
    assert accept_cutoff(scored, 0.985) == 0.95          # only the 300 above the wrong ones meet 0.985


def test_the_cutoff_uses_the_cautious_end_of_the_range_not_the_raw_share():
    scored = [(0.9, True)] * 97 + [(0.9, False)] * 3     # 97% right, but of only 100 files
    assert accept_cutoff(scored, 0.97) == 1.01
    assert accept_cutoff(scored, 0.90) == 0.9


def test_the_hint_cutoff_still_catches_98_in_100_missed_critical_files():
    assert hint_cutoff([0.5] * 98 + [0.02] * 2) == 0.5
    assert hint_cutoff([0.3, 0.2, 0.05]) == 0.05         # with few examples every one of them is caught


def test_with_no_missed_critical_file_the_confidence_hint_is_off():
    # The highest value that catches all of none is no limit at all. Signs of a critical type still block.
    assert hint_cutoff([]) == 1.01


def test_reread_below_is_the_tenth_percentile_of_words_on_settled_pictures():
    assert reread_below(list(range(1, 101))) == 10
    assert reread_below([300] * 9 + [12]) == 12 and reread_below([]) == 0


def test_the_text_limit_is_the_smallest_that_is_as_good_as_the_best():
    assert llm_text_limit({300: 0.80, 600: 0.90, 1200: 0.905}) == 600
    assert llm_text_limit({300: 0.90, 600: 0.90, 1200: 0.90}) == 300
    assert llm_text_limit({1200: 0.70}) == 1200
    with pytest.raises(ValueError):
        llm_text_limit({})


def test_a_target_the_pilot_cannot_certify_borrows_the_highest_one_below_it_that_it_can():
    by_target = {0.95: 0.62, 0.97: 0.80, 0.98: 1.01, 0.99: 1.01}
    assert nearest_certified(by_target, 0.97) == (0.97, 0.80)
    assert nearest_certified(by_target, 0.98) == (0.97, 0.80)
    assert nearest_certified(by_target, 0.99) == (0.97, 0.80)
    # With nothing certified, nothing is accepted on the small model's confidence.
    assert nearest_certified({0.95: 1.01, 0.97: 1.01}, 0.97) == (0.97, 1.01)
