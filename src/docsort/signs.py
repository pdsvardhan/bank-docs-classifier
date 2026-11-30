"""Cheap check A: wording and numbers that belong to one document type.

A strong sign is enough, on its own, to name a type. A weak sign is only a
hint. Matching ignores case and line breaks and looks for whole words; in
Indian scripts a vowel sign or virama counts as part of the word. Phrases are
regular expressions, so "statements?" also matches the plural.

Aadhaar, driving licence and passport cannot say whether they prove identity
or address, so their signs name an `id_kind` and no type. "None of the 15" has
signs of its own, for documents a bank holds that are not on the list.

Every sign was written from development documents and the forms' published
wording; none from sealed test data."""
import re
import unicodedata
from dataclasses import dataclass
from typing import Sequence

from docsort.taxonomy import DocType
from docsort.validators import aadhaar_valid, find_aadhaar, find_ifsc

T = DocType


@dataclass(frozen=True)
class SignHit:
    doc_type: DocType | None
    name: str
    strong: bool
    id_kind: str | None = None
    validated: bool = False       # the sign rests on a number whose check digit is right


@dataclass(frozen=True)
class _Sign:
    doc_type: DocType | None
    name: str
    strong: bool
    all_of: tuple[str, ...]            # every one of these must be present
    any_of: tuple[str, ...] = ()       # and at least one of these, when given
    needs_ifsc: bool = False           # and an IFSC-shaped code
    id_kind: str | None = None
    needs_aadhaar: bool = False        # and a 12-digit number whose check digit is right


def _whole(pattern: str) -> re.Pattern[str]:
    edge = r"\wऀ-෿"
    return re.compile(rf"(?<![{edge}])(?:{pattern})(?![{edge}])")


def _strong(doc_type: DocType, *all_of: str, any_of: tuple[str, ...] = (), needs_ifsc: bool = False) -> _Sign:
    return _Sign(doc_type, " + ".join(all_of), True, all_of, any_of, needs_ifsc)


def _weak(doc_type: DocType, phrase: str) -> _Sign:
    return _Sign(doc_type, phrase, False, (phrase,))


def _id(kind: str, *all_of: str, any_of: tuple[str, ...] = (), needs_aadhaar: bool = False) -> _Sign:
    return _Sign(None, " + ".join(all_of), True, all_of, any_of, id_kind=kind, needs_aadhaar=needs_aadhaar)


# One entry per sign. Phrases are lower-case regular expressions.
_SIGNS: tuple[_Sign, ...] = (
    # ---- Bank Statement
    _strong(T.BANK_STATEMENT, "statements? of accounts?"),
    _strong(T.BANK_STATEMENT, "account statements?"),
    _strong(T.BANK_STATEMENT, "opening balance", "closing balance"),
    _strong(T.BANK_STATEMENT, "transaction", "balance", needs_ifsc=True),
    _strong(T.BANK_STATEMENT, "pass ?book"),
    _strong(T.BANK_STATEMENT, "खाता विवरण"),
    _weak(T.BANK_STATEMENT, "withdrawals?"),
    _weak(T.BANK_STATEMENT, "deposits?"),
    _weak(T.BANK_STATEMENT, "ifsc"),
    _weak(T.BANK_STATEMENT, "narration"),

    # ---- Credit Card statement
    _strong(T.CREDIT_CARD_STATEMENT, "credit card statements?"),
    _strong(T.CREDIT_CARD_STATEMENT, "statement of card account"),
    _strong(T.CREDIT_CARD_STATEMENT, "card statements?"),
    _strong(T.CREDIT_CARD_STATEMENT, "minimum amount due"),
    _strong(T.CREDIT_CARD_STATEMENT, "credit limit", "payment due date"),
    _weak(T.CREDIT_CARD_STATEMENT, "card number"),
    _weak(T.CREDIT_CARD_STATEMENT, "total amount due"),
    _weak(T.CREDIT_CARD_STATEMENT, "available credit"),
    _weak(T.CREDIT_CARD_STATEMENT, "reward points"),

    # ---- Salary Slip
    _strong(T.SALARY_SLIP, "payslips?"),
    _strong(T.SALARY_SLIP, "pay slips?"),
    _strong(T.SALARY_SLIP, "salary slips?"),
    _strong(T.SALARY_SLIP, "वेतन पर्ची"),
    _strong(T.SALARY_SLIP, "basic", "hra", any_of=("net pay", "net salary")),
    _weak(T.SALARY_SLIP, "provident fund"),
    _weak(T.SALARY_SLIP, "professional tax"),
    _weak(T.SALARY_SLIP, "earnings"),
    _weak(T.SALARY_SLIP, "deductions"),

    # ---- ITR
    _strong(T.ITR, "itr-v"),
    _strong(T.ITR, "indian income tax return"),
    _strong(T.ITR, "income tax return acknowledgement"),
    _strong(T.ITR, "income tax return verification form"),
    _strong(T.ITR, "computation of total income"),
    _strong(T.ITR, "itr-?[1-7]", "assessment year"),
    _weak(T.ITR, "assessment year"),
    _weak(T.ITR, "acknowledgement number"),

    # ---- Loan application form
    _strong(T.LOAN_APPLICATION, "loan application"),
    _strong(T.LOAN_APPLICATION, "application for (?:[a-z]+ )?loan"),
    _strong(T.LOAN_APPLICATION, "credit facility request"),
    _strong(T.LOAN_APPLICATION, "application (?:form )?for (?:[a-z,&]+ ){0,10}credit facilit(?:y|ies)"),
    _strong(T.LOAN_APPLICATION, "ऋण हेतु आवेदन"),
    _strong(T.LOAN_APPLICATION, "application form for msmes?"),
    _strong(T.LOAN_APPLICATION, "applicant", "co-applicant", any_of=("loan amount", "amount required")),
    _strong(T.LOAN_APPLICATION, "ऋण आवेदन पत्र"),
    _strong(T.LOAN_APPLICATION, "கடன் விண்ணப்பப் படிவம்"),
    _weak(T.LOAN_APPLICATION, "tenure"),
    _weak(T.LOAN_APPLICATION, "emi"),
    _weak(T.LOAN_APPLICATION, "applicant"),

    # ---- Credit Card Application
    _strong(T.CREDIT_CARD_APPLICATION, "credit card application"),
    _strong(T.CREDIT_CARD_APPLICATION, "application for credit card"),
    _strong(T.CREDIT_CARD_APPLICATION, "add-on card request"),
    _strong(T.CREDIT_CARD_APPLICATION, "क्रेडिट कार्ड आवेदन"),
    _weak(T.CREDIT_CARD_APPLICATION, "name to appear on card"),
    _weak(T.CREDIT_CARD_APPLICATION, "card variant"),

    # ---- Legal Contract
    _strong(T.LEGAL_CONTRACT, "rent agreement"),
    _strong(T.LEGAL_CONTRACT, "leave and licen[cs]e agreement"),
    _strong(T.LEGAL_CONTRACT, "lease deed"),
    _strong(T.LEGAL_CONTRACT, "loan agreement"),
    _strong(T.LEGAL_CONTRACT, "power of attorney"),
    _strong(T.LEGAL_CONTRACT, "service agreement"),
    _strong(T.LEGAL_CONTRACT, "किरायानामा"),
    _strong(T.LEGAL_CONTRACT, "रजा व परवाना करारनामा"),
    _weak(T.LEGAL_CONTRACT, "this agreement"),
    _weak(T.LEGAL_CONTRACT, "arbitrator"),

    # ---- Property & Collateral
    _strong(T.PROPERTY_COLLATERAL, "sale deed"),
    _strong(T.PROPERTY_COLLATERAL, "deed of sale"),
    _strong(T.PROPERTY_COLLATERAL, "agreement to sell"),
    _strong(T.PROPERTY_COLLATERAL, "valuation report"),
    _strong(T.PROPERTY_COLLATERAL, "report on title"),
    _strong(T.PROPERTY_COLLATERAL, "title search report"),
    _strong(T.PROPERTY_COLLATERAL, "mortgage deed"),
    _strong(T.PROPERTY_COLLATERAL, "memorandum of deposit of title deeds"),
    _strong(T.PROPERTY_COLLATERAL, "विक्रय पत्र"),
    _strong(T.PROPERTY_COLLATERAL, "खरेदीखत"),
    _strong(T.PROPERTY_COLLATERAL, "கிரைய பத்திரம்"),
    _weak(T.PROPERTY_COLLATERAL, "schedule property"),
    _weak(T.PROPERTY_COLLATERAL, "sub-registrar"),
    _weak(T.PROPERTY_COLLATERAL, "encumbrances?"),

    # ---- Company Constitution & Board Resolution
    _strong(T.COMPANY_CONSTITUTION, "memorandum of association"),
    _strong(T.COMPANY_CONSTITUTION, "articles of association"),
    _strong(T.COMPANY_CONSTITUTION, "certificate of incorporation"),
    _strong(T.COMPANY_CONSTITUTION, "board resolution"),
    _strong(T.COMPANY_CONSTITUTION, "resolution passed at the meeting of the board of directors"),
    _strong(T.COMPANY_CONSTITUTION, "deed of partnership"),
    _strong(T.COMPANY_CONSTITUTION, "partnership deed"),
    # A CIN or the registrar's name is printed on every company's papers, audited accounts
    # included, so neither is a hint of this type.
    _weak(T.COMPANY_CONSTITUTION, "resolved that"),

    # ---- GST Registration / GST Return
    _strong(T.GST, "form gst reg-?\\d{2}"),
    _strong(T.GST, "gstr-?\\d{1,2}[a-c]?"),
    _weak(T.GST, "gstin"),
    _weak(T.GST, "goods and services tax"),

    # ---- Audited Financial Statements
    _strong(T.AUDITED_FINANCIALS, "independent auditor'?s'? report"),
    _strong(T.AUDITED_FINANCIALS, "audited financial statements?"),
    _strong(T.AUDITED_FINANCIALS, "audited (?:standalone |consolidated |standalone and consolidated )?financial results"),
    _strong(T.AUDITED_FINANCIALS, "auditor'?s'? report", "balance sheet"),
    _weak(T.AUDITED_FINANCIALS, "balance sheet"),
    _weak(T.AUDITED_FINANCIALS, "statement of profit and loss"),

    # ---- Class 10 and Class 12 marksheets
    _strong(T.CLASS_10_MARKSHEET, "secondary school examination"),
    _strong(T.CLASS_10_MARKSHEET, "secondary school leaving certificate"),
    _strong(T.CLASS_10_MARKSHEET, "class x(?!i)"),
    _strong(T.CLASS_10_MARKSHEET, "(?<!उच्चतर )माध्यमिक परीक्षा"),
    _strong(T.CLASS_10_MARKSHEET, "இடைநிலைக் கல்விச் சான்றிதழ்"),
    _strong(T.CLASS_12_MARKSHEET, "senior school certificate examination"),
    _strong(T.CLASS_12_MARKSHEET, "higher secondary examination"),
    _strong(T.CLASS_12_MARKSHEET, "class xii"),
    _strong(T.CLASS_12_MARKSHEET, "उच्चतर माध्यमिक"),
    _strong(T.CLASS_12_MARKSHEET, "மேல்நிலைக் கல்வி"),
    _weak(T.CLASS_10_MARKSHEET, "statement of marks"),
    _weak(T.CLASS_12_MARKSHEET, "statement of marks"),

    # ---- Proof of Identity (PAN) and Proof of Address (voter ID)
    # These must recognise the card itself. Forms list the documents they accept, tax forms print
    # "Income Tax Department" and "Permanent Account Number", and none of those is the card.
    _strong(T.PROOF_OF_IDENTITY, "permanent account number card", any_of=("income tax department", "आयकर विभाग")),
    _strong(T.PROOF_OF_IDENTITY, "income tax department", "govt\\.? of india", "permanent account number"),
    # A card whose title was misread: the issuer, and the two fields only the card prints together.
    _strong(T.PROOF_OF_IDENTITY, "income tax department", "father.?s name", "date of birth?"),
    _strong(T.PROOF_OF_IDENTITY, "आयकर विभाग", "भारत सरकार", "स्थायी लेखा संख्या"),
    _strong(T.PROOF_OF_ADDRESS, "elector photo identity card"),
    _strong(T.PROOF_OF_ADDRESS, "election commission of india", any_of=("elector'?s? name", "epic no")),
    _strong(T.PROOF_OF_ADDRESS, "निर्वाचक फोटो पहचान पत्र"),
    _strong(T.PROOF_OF_ADDRESS, "வாக்காளர் புகைப்பட அடையாள அட்டை"),

    # ---- ID documents whose role the document cannot tell
    # Aadhaar: its wording together with a number that passes the check digit, or a masked
    # number. The Hindi word "आधार" alone also means "basis", so it is never enough.
    _id("aadhaar", "aadhaar|आधार|unique identification authority of india", needs_aadhaar=True),
    # The front of the card prints no "Aadhaar" in English: the issuer, a person's details and the number.
    _id("aadhaar", "government of india|भारत सरकार",
        any_of=("dob", "date of birth", "year of birth", "male", "female", "जन्म", "पुरुष", "महिला"),
        needs_aadhaar=True),
    _id("aadhaar", "x{4} ?x{4} ?\\d{4}", any_of=("aadhaar", "आधार", "unique identification authority of india",
                                                  "government of india", "भारत सरकार")),
    _id("driving_licence", "driving licen[cs]e", any_of=("dl no", "valid till", "validity", "authorisation to drive",
                                                        "cov")),
    _id("passport", "republic of india", "passport no"),
    _id("passport", "old passport no", "file no"),

    # ---- None of the 15: documents banks hold that are not on the list
    _strong(T.NONE, "form no\\. ?16"),
    _strong(T.NONE, "form 26as"),
    _strong(T.NONE, "annual tax statement"),
    _strong(T.NONE, "tax invoice"),
    _strong(T.NONE, "provisional balance sheet"),
    _strong(T.NONE, "projected profit and loss"),
    _strong(T.NONE, "electricity bill", any_of=("consumer no", "units consumed")),   # not a purchase on a statement
    _strong(T.NONE, "ration card"),
    _strong(T.NONE, "account opening form"),
    _strong(T.NONE, "policy schedule"),
    _strong(T.NONE, "admitted to the degree"),
    _strong(T.NONE, "statement of marks - semester"),
    _strong(T.NONE, "salary certificate"),
    _strong(T.NONE, "cancelled", "or bearer"),
)

_PATTERNS: dict[str, re.Pattern[str]] = {
    phrase: _whole(phrase)
    for sign in _SIGNS for phrase in sign.all_of + sign.any_of
}


def _present(phrase: str, text: str) -> bool:
    return bool(_PATTERNS[phrase].search(text))


def find_signs(text: str) -> list[SignHit]:
    """Every sign found in the text, strong and weak."""
    normal = " ".join(unicodedata.normalize("NFKC", text).lower().split())     # "ﬁ" ligatures become "fi"
    has_ifsc: bool | None = None
    has_aadhaar: bool | None = None
    hits: list[SignHit] = []
    for sign in _SIGNS:
        if not all(_present(p, normal) for p in sign.all_of):
            continue
        if sign.any_of and not any(_present(p, normal) for p in sign.any_of):
            continue
        if sign.needs_ifsc:
            if has_ifsc is None:
                has_ifsc = bool(find_ifsc(text))
            if not has_ifsc:
                continue
        if sign.needs_aadhaar:
            if has_aadhaar is None:
                has_aadhaar = any(aadhaar_valid(number) for number in find_aadhaar(text))
            if not has_aadhaar:
                continue
        hits.append(SignHit(sign.doc_type, sign.name, sign.strong, sign.id_kind, sign.needs_aadhaar))
    return hits


# Wording of a page that sits in front of the real document: stamp paper, a covering letter,
# a fax sheet. Written from the development wrappers and the wording such pages carry in India.
_WRAPPER_WORDING = tuple(_whole(phrase) for phrase in (
    "india non[- ]?judicial", "भारतीय गैर न्यायिक", "e-?stamp",
    "please find (?:enclosed|attached)", "enclosed (?:herewith|please find)", "kindly acknowledge receipt",
    "pages?,? including (?:this )?cover", "fax cover", "facsimile transmission",
))
_REPORT_COVER = _whole("annual report")
REPORT_COVER_WORDS = 40        # a report's cover holds a name, a year and a line or two; its contents page holds more


def is_wrapper(text: str) -> bool:
    """Whether the page reads like stamp paper, a covering letter, a fax sheet or a report's cover."""
    normal = " ".join(unicodedata.normalize("NFKC", text).lower().split())
    if any(pattern.search(normal) for pattern in _WRAPPER_WORDING):
        return True
    return bool(_REPORT_COVER.search(normal)) and len(normal.split()) < REPORT_COVER_WORDS


def sign_verdict(hits: Sequence[SignHit]) -> tuple[DocType | None, bool]:
    """(type, conflict): the one type with a strong sign, and whether strong signs disagree.

    ID-kind hits name no type and so never decide or conflict here."""
    strong_types = {hit.doc_type for hit in hits if hit.strong and hit.doc_type is not None}
    if len(strong_types) == 1:
        return next(iter(strong_types)), False
    return None, len(strong_types) > 1


def id_kinds(hits: Sequence[SignHit]) -> tuple[str, ...]:
    return tuple(sorted({hit.id_kind for hit in hits if hit.id_kind}))
