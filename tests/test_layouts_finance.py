import random
import re

import pymupdf
import pytest

from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, generate
from docsort.taxonomy import DocType as T

FINANCE = (T.BANK_STATEMENT, T.CREDIT_CARD_STATEMENT, T.SALARY_SLIP, T.ITR, T.LOAN_APPLICATION,
           T.CREDIT_CARD_APPLICATION)
ALL = [(t, name) for t in FINANCE for name in LAYOUTS[t]]
_INDIC = re.compile(r"[ऀ-෿]")


def text_of(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(" ".join(page.get_text().split()) for page in doc)


@pytest.mark.parametrize("doc_type", FINANCE)
def test_five_layouts_and_exactly_one_held_out(doc_type):
    names = LAYOUTS[doc_type]
    assert len(names) >= 5
    assert sum(SPECS[n].held_out for n in names) == 1


@pytest.mark.parametrize("doc_type,layout", ALL)
def test_each_layout_builds_and_repeats_for_a_seed(doc_type, layout):
    for seed in range(5):
        a = generate(doc_type, layout, random.Random(seed))
        assert a.pages >= 1 and a.html == generate(doc_type, layout, random.Random(seed)).html


@pytest.mark.parametrize("doc_type,layout", [(T.BANK_STATEMENT, "bank_a"), (T.CREDIT_CARD_STATEMENT, "card_c"),
                                             (T.ITR, "itr_comp_a")])
def test_min_pages_lengthens_long_documents(doc_type, layout):
    made = generate(doc_type, layout, random.Random(1), GenOptions(min_pages=12))
    assert made.pages >= 12 and "min_pages" in made.applied


def test_layouts_without_the_usual_title():
    assert "Loan Application" not in text_of(generate(T.LOAN_APPLICATION, "loan_b", random.Random(2)).pdf)
    assert "Credit Card Application" not in text_of(
        generate(T.CREDIT_CARD_APPLICATION, "ccapp_b", random.Random(2)).pdf)


@pytest.mark.parametrize("layout", ["bank_d", "slip_d", "loan_c", "loan_e", "ccapp_c"])
def test_bilingual_layouts_hold_indian_script(layout):
    spec = SPECS[layout]
    made = generate(next(iter(spec.types)), layout, random.Random(3))
    assert _INDIC.search(text_of(made.pdf)) and "+" in spec.language


@pytest.mark.parametrize("doc_type,layout", [(T.LOAN_APPLICATION, "loan_a"), (T.LOAN_APPLICATION, "loan_d"),
                                             (T.CREDIT_CARD_APPLICATION, "ccapp_d")])
def test_handwritten_values_use_the_hand_font(doc_type, layout):
    made = generate(doc_type, layout, random.Random(4), GenOptions(handwritten=True))
    assert 'class="hand"' in made.html and "handwritten" in made.applied
    with pymupdf.open(stream=made.pdf, filetype="pdf") as doc:
        assert any("caveat" in f[3].lower() for f in doc[0].get_fonts())
