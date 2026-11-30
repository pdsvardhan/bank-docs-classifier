from docsort.taxonomy import DocType, BRIEF_NAMES, THE_15, CRITICAL, KYC_FAMILY, LOOKALIKE_GROUPS


def test_the_15_types_match_the_brief():
    assert len(THE_15) == 15 and DocType.NONE not in THE_15
    assert [t.value for t in THE_15] == list(range(1, 16))
    assert BRIEF_NAMES[DocType.BANK_STATEMENT] == "Bank Statement"
    assert BRIEF_NAMES[DocType.PROOF_OF_IDENTITY] == "Proof of Identity (Aadhaar/DL/Passport/PAN)"
    assert BRIEF_NAMES[DocType.CREDIT_CARD_STATEMENT] == "Credit Card statement"
    assert BRIEF_NAMES[DocType.COMPANY_CONSTITUTION] == "Company Constitution & Board Resolution (MOA/AOA, incorporation, BR)"
    assert BRIEF_NAMES[DocType.NONE] == "None of the 15"
    assert set(BRIEF_NAMES) == set(DocType)


def test_critical_types_and_families():
    assert CRITICAL == {DocType.LEGAL_CONTRACT, DocType.PROPERTY_COLLATERAL,
                        DocType.COMPANY_CONSTITUTION, DocType.PROOF_OF_IDENTITY,
                        DocType.PROOF_OF_ADDRESS}
    assert KYC_FAMILY == {DocType.PROOF_OF_IDENTITY, DocType.PROOF_OF_ADDRESS}
    assert len(LOOKALIKE_GROUPS) == 5
    assert frozenset({DocType.BANK_STATEMENT, DocType.CREDIT_CARD_STATEMENT}) in LOOKALIKE_GROUPS
    assert frozenset({DocType.LEGAL_CONTRACT, DocType.PROPERTY_COLLATERAL, DocType.COMPANY_CONSTITUTION}) in LOOKALIKE_GROUPS
