import pytest
from docsort.project import project_bill
from docsort.rates import BRIEF_FORMAT_SHARES


def test_every_format_measured():
    p = project_bill({fmt: 0.01 for fmt in BRIEF_FORMAT_SHARES})
    assert (p.before_buffer, p.buffer, p.total) == (pytest.approx(50_000), pytest.approx(7_500), pytest.approx(57_500))
    assert p.within_budget and p.assumed_formats == ()


def test_unmeasured_formats_use_the_measured_mean():
    p = project_bill({"pdf": 0.004, "jpg": 0.012})
    mean = (0.45 * 0.004 + 0.18 * 0.012) / 0.63
    assert p.per_format["tiff"] == pytest.approx(mean)
    assert set(p.assumed_formats) == set(BRIEF_FORMAT_SHARES) - {"pdf", "jpg"}
    assert p.before_buffer == pytest.approx(5_000_000 * mean)
    assert p.total == pytest.approx(5_000_000 * mean * 1.15)


def test_fixed_costs_join_before_the_buffer():
    p = project_bill({"pdf": 0.004, "jpg": 0.012}, fixed_costs=2_500)
    mean = (0.45 * 0.004 + 0.18 * 0.012) / 0.63
    assert p.total == pytest.approx((5_000_000 * mean + 2_500) * 1.15)


def test_over_budget_and_empty_input():
    assert not project_bill({fmt: 0.02 for fmt in BRIEF_FORMAT_SHARES}).within_budget
    with pytest.raises(ValueError, match="no measured costs"):
        project_bill({})


def test_formats_the_brief_does_not_list_are_ignored():
    p = project_bill({"pdf": 0.004, "empty": 0.5, "unknown": 0.9})
    assert p.per_format["jpg"] == pytest.approx(0.004) and "empty" not in p.per_format


def test_a_step_can_be_priced_at_a_share_of_what_it_cost():
    from docsort.project import scaled_cost
    steps = {"read": 0.001, "llm": 0.010, "spot:llm": 0.020, "spot:fix:pages": 0.004}
    assert scaled_cost(steps, {"spot:": 0.05}) == pytest.approx(0.001 + 0.010 + 0.05 * 0.024)
    assert scaled_cost(steps, {}) == pytest.approx(0.035) and scaled_cost({}, {"spot:": 0.05}) == 0.0
