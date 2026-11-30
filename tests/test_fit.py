import pytest

from corpusgen.fit import FORM_TARGET, brief_shares, fit_counts
from corpusgen.formats import forms_for
from docsort.rates import BRIEF_FORMAT_SHARES

KINDS = {"bank_statement": 560, "aadhaar": 300, "pan": 312, "voter_id": 92, "salary_slip": 360,
         "loan_application": 320, "itr": 280, "card_statement": 200, "card_application": 160,
         "rent_agreement": 160, "sale_deed": 160, "gst_return": 120, "audited_statements": 100,
         "marksheet_x": 80, "marksheet_xii": 80, "moa": 60, "form16": 120, "gst_invoice": 100, "utility_bill": 100}


def test_targets_add_up_to_one_and_follow_the_brief():
    assert abs(sum(FORM_TARGET.values()) - 1.0) < 1e-9
    assert brief_shares({form: share for form, share in FORM_TARGET.items()}) == pytest.approx(BRIEF_FORMAT_SHARES)


def test_rows_keep_their_counts_and_cells_stay_allowed():
    cells = fit_counts(KINDS, {k: forms_for(k) for k in KINDS}, FORM_TARGET)
    for kind, count in KINDS.items():
        assert sum(n for (k, _), n in cells.items() if k == kind) == count
    for (kind, form), n in cells.items():
        assert n == 0 or form in forms_for(kind)


def test_brief_format_shares_land_within_one_and_a_half_points():
    cells = fit_counts(KINDS, {k: forms_for(k) for k in KINDS}, FORM_TARGET)
    total = sum(cells.values())
    by_form = {}
    for (_, form), n in cells.items():
        by_form[form] = by_form.get(form, 0) + n / total
    for fmt, share in brief_shares(by_form).items():
        assert abs(share - BRIEF_FORMAT_SHARES[fmt]) <= 0.015, fmt
