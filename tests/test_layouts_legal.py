import random
import re

import pymupdf
import pytest

from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, generate
from docsort.taxonomy import DocType as T

LEGAL = (T.LEGAL_CONTRACT, T.PROPERTY_COLLATERAL, T.COMPANY_CONSTITUTION)


def text_of(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(page.get_text() for page in doc)


@pytest.mark.parametrize("doc_type", LEGAL)
def test_five_layouts_and_one_held_out(doc_type):
    assert len(LAYOUTS[doc_type]) >= 5
    assert sum(SPECS[n].held_out for n in LAYOUTS[doc_type]) == 1


@pytest.mark.parametrize("doc_type,layout", [(t, n) for t in LEGAL for n in LAYOUTS[t]])
def test_each_layout_builds(doc_type, layout):
    made = generate(doc_type, layout, random.Random(2))
    assert made.pages >= 1 and made.html == generate(doc_type, layout, random.Random(2)).html


@pytest.mark.parametrize("doc_type,layout", [(T.PROPERTY_COLLATERAL, "sale_deed_en"),
                                             (T.COMPANY_CONSTITUTION, "moa"),
                                             (T.LEGAL_CONTRACT, "loan_agreement")])
def test_min_pages_gives_long_documents(doc_type, layout):
    made = generate(doc_type, layout, random.Random(3), GenOptions(min_pages=10))
    assert made.pages >= 10 and "min_pages" in made.applied


def test_hindi_deed_is_mainly_devanagari():
    text = text_of(generate(T.PROPERTY_COLLATERAL, "sale_deed_hi", random.Random(4)).pdf)
    letters = [c for c in text if c.isalpha() or "ऀ" <= c <= "ॿ"]
    devanagari = [c for c in letters if "ऀ" <= c <= "ॿ"]
    assert len(devanagari) / len(letters) > 0.6


@pytest.mark.parametrize("layout,language", [("sale_deed_hi", "hi"), ("sale_deed_mr", "mr"), ("sale_deed_ta", "ta")])
def test_indian_language_deeds_declare_their_language(layout, language):
    assert SPECS[layout].language == language


def test_certificate_of_incorporation_has_a_cin():
    text = text_of(generate(T.COMPANY_CONSTITUTION, "coi", random.Random(5)).pdf)
    assert re.search(r"[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}", text)
