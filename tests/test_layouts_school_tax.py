import random
import re
import time

import pymupdf
import pytest

from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, generate
from docsort.taxonomy import DocType as T
from docsort.validators import find_gstin, gstin_valid, make_gstin

TYPES = (T.CLASS_10_MARKSHEET, T.CLASS_12_MARKSHEET, T.GST, T.AUDITED_FINANCIALS)


def text_of(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(page.get_text() for page in doc)


def test_make_gstin_is_valid():
    assert gstin_valid(make_gstin(27, "ABCPK1234F", 1))


@pytest.mark.parametrize("doc_type", TYPES)
def test_five_layouts_and_one_held_out(doc_type):
    assert len(LAYOUTS[doc_type]) >= 5
    assert sum(SPECS[n].held_out for n in LAYOUTS[doc_type]) == 1


@pytest.mark.parametrize("doc_type,layout", [(t, n) for t in TYPES for n in LAYOUTS[t]])
def test_each_layout_builds(doc_type, layout):
    assert generate(doc_type, layout, random.Random(6)).pages >= 1


@pytest.mark.parametrize("layout", ["gst_reg06", "gstr3b", "gstr1_summary", "gstr9_annual", "gst_reg06_amended"])
def test_every_gstin_is_valid(layout):
    found = find_gstin(text_of(generate(T.GST, layout, random.Random(7)).pdf))
    assert found and all(gstin_valid(g) for g in found)


def test_a_200_page_audited_report_builds_quickly():
    start = time.perf_counter()
    made = generate(T.AUDITED_FINANCIALS, "audit_full", random.Random(8), GenOptions(min_pages=200))
    assert made.pages >= 200 and time.perf_counter() - start < 20


def test_class_10_and_12_look_alike():
    def words(layout, doc_type):
        text = text_of(generate(doc_type, layout, random.Random(9)).pdf)
        return {w.lower() for w in re.findall(r"[A-Za-z]{4,}", text)}
    x, xii = words("x_board_a", T.CLASS_10_MARKSHEET), words("xii_board_a", T.CLASS_12_MARKSHEET)
    assert len(x & xii) / min(len(x), len(xii)) >= 0.6
