"""The 15 document types from the brief, plus "none of the 15"."""
from enum import IntEnum


class DocType(IntEnum):
    NONE = 0
    BANK_STATEMENT = 1
    LEGAL_CONTRACT = 2
    PROOF_OF_IDENTITY = 3
    PROOF_OF_ADDRESS = 4
    LOAN_APPLICATION = 5
    SALARY_SLIP = 6
    ITR = 7
    PROPERTY_COLLATERAL = 8
    CREDIT_CARD_APPLICATION = 9
    CREDIT_CARD_STATEMENT = 10
    CLASS_10_MARKSHEET = 11
    CLASS_12_MARKSHEET = 12
    COMPANY_CONSTITUTION = 13
    GST = 14
    AUDITED_FINANCIALS = 15


# Names exactly as the brief prints them.
BRIEF_NAMES: dict[DocType, str] = {
    DocType.NONE: "None of the 15",
    DocType.BANK_STATEMENT: "Bank Statement",
    DocType.LEGAL_CONTRACT: "Legal Contract",
    DocType.PROOF_OF_IDENTITY: "Proof of Identity (Aadhaar/DL/Passport/PAN)",
    DocType.PROOF_OF_ADDRESS: "Proof of Address (Aadhaar/DL/Passport/Voter ID)",
    DocType.LOAN_APPLICATION: "Loan application form",
    DocType.SALARY_SLIP: "Salary Slip",
    DocType.ITR: "ITR",
    DocType.PROPERTY_COLLATERAL: "Property & Collateral Documents (sale deed, title, valuation report)",
    DocType.CREDIT_CARD_APPLICATION: "Credit Card Application",
    DocType.CREDIT_CARD_STATEMENT: "Credit Card statement",
    DocType.CLASS_10_MARKSHEET: "Class 10 Marksheet",
    DocType.CLASS_12_MARKSHEET: "Class 12 Marksheet",
    DocType.COMPANY_CONSTITUTION: "Company Constitution & Board Resolution (MOA/AOA, incorporation, BR)",
    DocType.GST: "GST Registration / GST Return",
    DocType.AUDITED_FINANCIALS: "Audited Financial Statements (Balance Sheet / P&L)",
}

# The same names without the examples in brackets, for tables and lists.
SHORT_NAMES: dict[DocType, str] = {t: name.split(" (")[0] for t, name in BRIEF_NAMES.items()}

THE_15: tuple[DocType, ...] = tuple(t for t in DocType if t is not DocType.NONE)

# The types that must not be missed (design section 11, decision 1).
CRITICAL: frozenset[DocType] = frozenset({
    DocType.LEGAL_CONTRACT,
    DocType.PROPERTY_COLLATERAL,
    DocType.COMPANY_CONSTITUTION,
    DocType.PROOF_OF_IDENTITY,
    DocType.PROOF_OF_ADDRESS,
})

# Identity and address share three of their four documents in the brief's own list.
KYC_FAMILY: frozenset[DocType] = frozenset({DocType.PROOF_OF_IDENTITY, DocType.PROOF_OF_ADDRESS})

# Types that are easily mistaken for each other.
LOOKALIKE_GROUPS: tuple[frozenset[DocType], ...] = (
    frozenset({DocType.BANK_STATEMENT, DocType.CREDIT_CARD_STATEMENT}),
    frozenset({DocType.CLASS_10_MARKSHEET, DocType.CLASS_12_MARKSHEET}),
    frozenset({DocType.LOAN_APPLICATION, DocType.CREDIT_CARD_APPLICATION}),
    frozenset({DocType.LEGAL_CONTRACT, DocType.PROPERTY_COLLATERAL, DocType.COMPANY_CONSTITUTION}),
    frozenset({DocType.ITR, DocType.AUDITED_FINANCIALS}),
)
