import pytest
from docsort.meter import CostMeter


def test_cpu_seconds_are_doubled_then_billed_per_core_second():
    m = CostMeter()
    assert m.cpu("ocr", 3.0, "a.jpg") == pytest.approx(3.0 * 2.0 * 32 / (8 * 3600))


def test_one_machine_hour_costs_32_rupees_without_the_factor():
    assert CostMeter(laptop_factor=1.0).cpu("x", 8 * 3600) == pytest.approx(32.0)


def test_tokens_reads_and_gpu():
    m = CostMeter()
    assert m.tokens("llm", 600, 3, "a.jpg") == pytest.approx(600 * 22e-6 + 3 * 88e-6)
    assert m.read("a.jpg") == pytest.approx(0.000033)
    assert m.gpu("reader", 1.0) == pytest.approx(2.0 * 80 / 3600)
    assert m.gpu("reader", 1.0, kind="a100") == pytest.approx(2.0 * 320 / 3600)


def test_totals_by_step_and_by_file():
    m = CostMeter()
    m.read("a"); m.read("b"); m.cpu("open", 1.0, "a"); m.cpu("train", 2.0)
    assert m.total() == pytest.approx(sum(c.rupees for c in m.charges))
    assert set(m.by_step()) == {"read", "open", "train"}
    assert set(m.by_file()) == {"a", "b"}          # charges with no file are left out
    assert m.by_step()["read"] == pytest.approx(2 * 0.000033)


def test_a_read_can_be_billed_under_another_step_name():
    m = CostMeter()
    assert m.read("a", step="pilot:read") == pytest.approx(0.000033)
    assert m.by_step() == {"pilot:read": pytest.approx(0.000033)}


def test_negative_quantities_are_rejected():
    with pytest.raises(ValueError):
        CostMeter().cpu("x", -1.0)


def test_timed_cpu_bills_elapsed_time(monkeypatch):
    ticks = iter([10.0, 12.5])
    monkeypatch.setattr("docsort.meter.time.perf_counter", lambda: next(ticks))
    m = CostMeter()
    with m.timed_cpu("open", "a"):
        pass
    assert m.total() == pytest.approx(2.5 * 2.0 * 32 / (8 * 3600))


def test_what_one_file_has_cost_so_far_is_kept_as_the_run_goes():
    m = CostMeter()
    assert m.spent_on("a") == 0.0
    m.read("a"); m.cpu("ocr", 1.0, "a"); m.read("b"); m.cpu("train", 5.0)
    assert m.spent_on("a") == pytest.approx(0.000033 + 2.0 * 32 / (8 * 3600))
    assert m.spent_on("a") == pytest.approx(m.by_file()["a"]) and m.spent_on("never seen") == 0.0


def test_the_steps_billed_since_a_mark_can_be_read_back():
    m = CostMeter()
    m.read("a")
    mark = m.mark()
    m.cpu("open", 1.0, "b"); m.tokens("llm", 10, 2, "b")
    assert m.steps_since(mark) == ("open", "llm", "llm") and m.steps_since(m.mark()) == ()
