import random

import pymupdf
import pytest
from corpusgen.layouts import LAYOUTS, generate
from docsort.taxonomy import DocType as T


def text_of(pdf: bytes) -> str:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    return " ".join(" ".join(page.get_text().split()) for page in doc)


MUST = {
    "bank_a": ["Statement of Account", "IFSC", "Opening Balance", "Closing Balance"],
    "bank_b": ["Account Summary", "IFSC", "Balance B/F", "Balance C/F"],
    "card_a": ["Credit Card Statement", "Credit Limit", "Minimum Amount Due", "Payment Due Date"],
    "card_b": ["Your Card Bill", "Credit Line", "Min. Amt. Due", "Pay By"],
    "slip_a": ["Payslip for the month of", "Basic", "HRA", "Provident Fund", "Net Pay"],
    "slip_b": ["Pay Advice", "Basic Pay", "House Rent Allowance", "Net Salary"],
    "itrv_a": ["INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT", "Assessment Year", "Acknowledgement Number"],
    "itr1_a": ["ITR-1 SAHAJ", "PART A GENERAL INFORMATION", "Assessment Year"],
    "loan_a": ["Loan Application Form", "Loan Amount", "Tenure"],
    "loan_b": ["Application Form", "Housing Finance", "Co-applicant", "Amount Required"],
}
MUST_NOT = {
    "bank_b": ["Statement of Account"],
    "card_b": ["Credit Card Statement", "Minimum Amount Due"],
    "slip_b": ["Payslip", "Salary Slip"],
    "itr1_a": ["ACKNOWLEDGEMENT"],
    "loan_b": ["Loan Application"],
}
ALL = [(t, layout) for t, layouts in LAYOUTS.items() for layout in layouts if layout in MUST]


@pytest.mark.parametrize("doc_type,layout", ALL)
def test_layout_contents(doc_type, layout):
    made = generate(doc_type, layout, random.Random(7))
    text = text_of(made.pdf)
    assert made.doc_type == doc_type and made.layout == layout and 1 <= made.pages <= 4
    for phrase in MUST[layout]:
        assert phrase in text, phrase
    for phrase in MUST_NOT.get(layout, []):
        assert phrase not in text, phrase


def test_same_seed_same_document_and_different_seed_differs():
    a = text_of(generate(T.SALARY_SLIP, "slip_a", random.Random(7)).pdf)
    assert a == text_of(generate(T.SALARY_SLIP, "slip_a", random.Random(7)).pdf)
    assert a != text_of(generate(T.SALARY_SLIP, "slip_a", random.Random(8)).pdf)


def test_bank_narrations_match_their_direction():
    from datetime import date
    from corpusgen.layouts import _bank_transactions
    for seed in range(20):
        rows, _ = _bank_transactions(random.Random(seed), date(2023, 4, 1), date(2023, 6, 30), 50000.0)
        assert 15 <= len(rows) <= 40
        for _, narration, _, withdrawal, deposit, _ in rows:
            assert (withdrawal == "") != (deposit == "")          # exactly one side is filled
            if narration.startswith(("ATM WDL", "POS", "BILL PAY", "ACH D-")):
                assert deposit == "", narration
            if "Salary" in narration or "DEP" in narration or narration.startswith("INT.PD"):
                assert withdrawal == "", narration


def test_unknown_layout_is_rejected():
    with pytest.raises(KeyError):
        generate(T.ITR, "bank_a", random.Random(7))


# ---- plan 2: the registry ----
import hashlib

from corpusgen.layouts import SPECS, GenOptions, LayoutSpec


def test_every_type_and_none_has_layouts():
    assert set(LAYOUTS) == set(T)


@pytest.mark.parametrize("doc_type,layout,digest", [
    (T.BANK_STATEMENT, "bank_a", "0803e7353d9da4ffe05967bbb174ed48a92676b4e047746b40551ebe7f2cddaa"),
    (T.LOAN_APPLICATION, "loan_b", "8926850d2e00d9c3a4b0c71858cb37559b4850d76061465c74263dd2b8c8acfa"),
    (T.ITR, "itr1_a", "d1ed24d90214ffd5264959f0edb36c80e4b7f9797fc35ed2bd7b367d5b1fc683"),
])
def test_plan_1_layouts_make_the_same_documents(doc_type, layout, digest):
    """Pinned from plan 1's code before it moved."""
    assert hashlib.sha256(generate(doc_type, layout, random.Random(5)).pdf).hexdigest() == digest


def test_specs_describe_each_layout():
    spec = SPECS["bank_a"]
    assert isinstance(spec, LayoutSpec) and T.BANK_STATEMENT in spec.types and spec.kind == "bank_statement"
    assert spec.language == "en" and spec.page == "a4"


def test_generated_carries_kind_language_html_and_applied_options():
    made = generate(T.BANK_STATEMENT, "bank_a", random.Random(5), GenOptions())
    assert made.kind == "bank_statement" and made.language == "en"
    assert "Statement of Account" in made.html and made.applied == frozenset()
