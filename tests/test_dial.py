import pytest

from docsort.dial import LEVELS, Dial, Level


def test_the_five_levels_are_the_designs():
    rows = [(l.number, l.accept_target, l.critical_target, l.llm_limit, l.deeper_call, l.llm_for_all, l.second_looks)
            for l in LEVELS]
    assert rows == [(0, 0.99, 0.99, 1200, True, True, True),
                    (1, 0.97, 0.98, 600, True, True, False),
                    (2, 0.97, 0.98, 450, True, True, False),
                    (3, 0.95, 0.98, 300, False, True, False),
                    (4, 0.95, 0.98, 300, False, False, False)]
    # "Optional fixes: all on" at the first two levels: any unsettled picture may be read again.
    assert [l.reread_any for l in LEVELS] == [True, True, False, False, False]
    assert all(isinstance(level, Level) for level in LEVELS)


def test_the_dial_starts_at_the_default_level_and_moves_one_level_at_a_time():
    dial = Dial(budget=100.0, n_files=1000)
    assert dial.level.number == 1
    assert dial.checkpoint(100, 20.0).number == 2      # forecast 200 against 85: level 4 is wanted, one step is taken
    assert dial.checkpoint(200, 40.0).number == 3 and dial.checkpoint(300, 60.0).number == 4
    assert [(done, level) for done, _, level in dial.path] == [(100, 2), (200, 3), (300, 4)]
    assert [forecast for _, forecast, _ in dial.path] == pytest.approx([200.0, 200.0, 200.0])
    assert dial.checkpoint(400, 80.0).number == 4      # there is no level past the last


def test_under_budget_it_loosens_to_level_0():
    dial = Dial(100.0, 1000)
    assert dial.checkpoint(100, 5.0).number == 0
    assert dial.checkpoint(200, 10.0).number == 0


def test_the_reserve_is_released_in_the_last_fifth():
    dial = Dial(100.0, 1000)
    assert dial.checkpoint(500, 46.0).number == 2      # forecast 92 against 85
    assert dial.checkpoint(850, 78.2).number == 1      # forecast 92 against 100


def test_each_step_of_the_ratio_asks_for_its_level():
    for spent_at_100, wanted in ((6.7, 0), (6.9, 1), (8.5, 1), (8.6, 2), (9.3, 2), (9.4, 3), (10.6, 3), (10.7, 4)):
        dial = Dial(100.0, 1000, start_level=wanted)        # already there, so it stays if that is what is wanted
        assert dial.checkpoint(100, spent_at_100).number == wanted, spent_at_100


def test_the_forecast_prices_the_files_left_at_what_the_present_level_costs():
    # The first tenth cost twice the budget's rate. After the dial tightened, a file costs 0.06.
    # The whole-run average would still say 150 and tighten again; the files left will not cost that.
    dial = Dial(100.0, 1000)
    assert dial.checkpoint(100, 20.0).number == 2
    level = dial.checkpoint(200, 26.0)
    assert dial.path[-1][1] == pytest.approx(26.0 + 0.06 * 800)        # 74: under budget again
    assert level.number == 1                                           # so it eases, where the average would tighten


def test_the_cap_is_never_planned_past():
    dial = Dial(100.0, 1000)
    assert not dial.can_afford(900, 99.0, cheapest_per_file=0.02) and dial.can_afford(900, 97.0, 0.02)
    assert dial.can_afford(1000, 100.0, 0.02) and not dial.can_afford(1000, 100.01, 0.02)


def test_a_checkpoint_before_any_file_changes_nothing():
    dial = Dial(100.0, 1000)
    assert dial.checkpoint(0, 0.0).number == 1 and dial.path == []
