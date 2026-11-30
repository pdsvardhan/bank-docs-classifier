import random

import pymupdf
import pytest

from corpusgen.layouts import LAYOUTS, SPECS, generate
from corpusgen.layouts.wrappers import WRAPPERS, make_wrapper
from docsort.taxonomy import DocType as T

OFF_LIST = ("form16", "form26as", "gst_invoice", "provisional_accounts", "utility_bill", "ration_card",
            "cancelled_cheque", "account_opening_form", "insurance_policy", "degree_certificate",
            "semester_marksheet", "salary_certificate", "house_photo", "blank_page")


@pytest.mark.parametrize("name", OFF_LIST)
def test_off_list_kinds_build_under_none(name):
    assert name in LAYOUTS[T.NONE] and SPECS[name].types == frozenset({T.NONE})
    assert generate(T.NONE, name, random.Random(1)).pages >= 1


def test_none_has_one_held_out_layout():
    assert [n for n in LAYOUTS[T.NONE] if SPECS[n].held_out] == ["salary_certificate"]


@pytest.mark.parametrize("name", WRAPPERS)
def test_wrappers_are_one_page_pdfs(name):
    with pymupdf.open(stream=make_wrapper(name, random.Random(2)), filetype="pdf") as doc:
        assert doc.page_count == 1 and doc[0].get_text().strip()


def test_stamp_paper_says_non_judicial():
    with pymupdf.open(stream=make_wrapper("stamp_paper", random.Random(3)), filetype="pdf") as doc:
        assert "INDIA NON JUDICIAL" in doc[0].get_text()
