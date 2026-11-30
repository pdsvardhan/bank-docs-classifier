import pytest
from docsort.rates import BRIEF_RATES, BUDGET_RS, N_FILES, BUDGET_PER_FILE, BRIEF_FORMAT_SHARES


def test_rate_card_units():
    assert BRIEF_RATES.core_second == pytest.approx(32 / (8 * 3600))
    assert BRIEF_RATES.t4_second == pytest.approx(80 / 3600)
    assert BRIEF_RATES.a100_second == pytest.approx(320 / 3600)
    assert BRIEF_RATES.token_in == pytest.approx(22e-6)
    assert BRIEF_RATES.token_out == pytest.approx(88e-6)
    assert BRIEF_RATES.read == pytest.approx(0.033 / 1000)


def test_budget_and_format_shares():
    assert BUDGET_RS == 100_000 and N_FILES == 5_000_000
    assert BUDGET_PER_FILE == pytest.approx(0.02)
    assert BRIEF_FORMAT_SHARES == {"pdf": 0.45, "jpg": 0.18, "tiff": 0.10, "docx": 0.08,
                                   "png": 0.06, "eml": 0.05, "xlsx": 0.04, "txt": 0.02,
                                   "pptx": 0.015, "other": 0.005}
    assert sum(BRIEF_FORMAT_SHARES.values()) == pytest.approx(1.0)
