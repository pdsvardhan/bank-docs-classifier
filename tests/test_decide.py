from docsort.decide import Cutoffs, Decision, cheap_decision
from docsort.signs import SignHit
from docsort.taxonomy import DocType as T

BANK = [SignHit(T.BANK_STATEMENT, "statement of account", True)]


def test_agreement_above_the_cutoff_is_accepted():
    assert cheap_decision(BANK, {T.BANK_STATEMENT: 0.95, T.CREDIT_CARD_STATEMENT: 0.05}) == \
           Decision(True, T.BANK_STATEMENT, ("agree",))


def test_no_strong_sign():
    weak = [SignHit(T.BANK_STATEMENT, "deposit", False)]
    for hits in ([], weak):
        d = cheap_decision(hits, {T.BANK_STATEMENT: 0.99})
        assert (d.accepted, d.doc_type, d.reasons) == (False, None, ("no_sign",))


def test_conflicting_signs():
    hits = BANK + [SignHit(T.CREDIT_CARD_STATEMENT, "minimum amount due", True)]
    assert cheap_decision(hits, {T.BANK_STATEMENT: 0.99}).reasons == ("conflicting_sign",)


def test_signs_and_model_disagree():
    d = cheap_decision(BANK, {T.BANK_STATEMENT: 0.2, T.CREDIT_CARD_STATEMENT: 0.8})
    assert not d.accepted and d.reasons == ("disagree",)


def test_agreement_below_the_cutoff():
    assert cheap_decision(BANK, {T.BANK_STATEMENT: 0.85, T.SALARY_SLIP: 0.15}).reasons == ("below_cutoff",)
    assert cheap_decision(BANK, {T.BANK_STATEMENT: 0.85, T.SALARY_SLIP: 0.15}, Cutoffs(accept=0.8)).accepted


def test_a_hint_of_a_critical_type_blocks_a_non_critical_label():
    slip = [SignHit(T.SALARY_SLIP, "payslip", True)]
    d = cheap_decision(slip, {T.SALARY_SLIP: 0.88, T.LEGAL_CONTRACT: 0.12})
    assert d.reasons == ("below_cutoff", "critical_hint")
    assert cheap_decision(slip, {T.SALARY_SLIP: 0.95, T.LEGAL_CONTRACT: 0.05}).accepted
    hinted = slip + [SignHit(T.LEGAL_CONTRACT, "this agreement", True)]
    assert "conflicting_sign" in cheap_decision(hinted, {T.SALARY_SLIP: 0.99}).reasons


def test_the_hint_rule_does_not_apply_to_a_critical_label():
    pan = [SignHit(T.PROOF_OF_IDENTITY, "permanent account number card", True)]
    assert cheap_decision(pan, {T.PROOF_OF_IDENTITY: 0.92, T.PROOF_OF_ADDRESS: 0.08}).accepted


def test_the_model_alone_saying_none_of_the_15_is_not_enough():
    assert not cheap_decision(BANK, {T.NONE: 0.97, T.BANK_STATEMENT: 0.03}).accepted
    assert not cheap_decision([], {T.NONE: 0.99}).accepted


# ---- plan 2: new reasons ----
def test_a_confident_off_list_file_is_labelled_none_of_the_15():
    from docsort.signs import find_signs
    hits = find_signs("FORM NO. 16 Certificate under section 203 of the Income-tax Act")
    assert cheap_decision(hits, {T.NONE: 0.97, T.ITR: 0.03}) == Decision(True, T.NONE, ("agree",))


def test_a_hint_of_a_critical_type_blocks_the_off_list_label():
    from docsort.signs import find_signs
    hits = find_signs("Tax Invoice ... sub-registrar")                  # an invoice, with one word of a property deed
    d = cheap_decision(hits, {T.NONE: 0.97, T.PROPERTY_COLLATERAL: 0.03})
    assert not d.accepted and d.reasons == ("critical_hint",)
    form16 = [SignHit(T.NONE, "form no. 16", True)]
    assert not cheap_decision(form16, {T.NONE: 0.85, T.LEGAL_CONTRACT: 0.15}, Cutoffs(accept=0.8)).accepted


def test_an_off_list_file_below_the_cutoff_is_not_labelled():
    form16 = [SignHit(T.NONE, "form no. 16", True)]
    d = cheap_decision(form16, {T.NONE: 0.80, T.ITR: 0.20})
    assert not d.accepted and d.reasons == ("below_cutoff",)


def test_an_id_document_without_a_type_sign_is_its_own_reason():
    aadhaar = [SignHit(None, "unique identification authority of india", True, id_kind="aadhaar")]
    d = cheap_decision(aadhaar, {T.PROOF_OF_ADDRESS: 0.6, T.PROOF_OF_IDENTITY: 0.4})
    assert (d.accepted, d.reasons, d.id_kind) == (False, ("id_document",), "aadhaar")


def test_a_weak_critical_sign_is_a_hint():
    slip = [SignHit(T.SALARY_SLIP, "payslip", True), SignHit(T.COMPANY_CONSTITUTION, "resolved that", False)]
    d = cheap_decision(slip, {T.SALARY_SLIP: 0.99})
    assert not d.accepted and d.reasons == ("critical_hint",)


def test_an_id_sign_counts_only_when_the_model_also_sees_an_id_document():
    aadhaar = [SignHit(None, "aadhaar", True, id_kind="aadhaar")]
    d = cheap_decision(aadhaar, {T.LOAN_APPLICATION: 0.8, T.PROOF_OF_ADDRESS: 0.2})
    assert (d.accepted, d.reasons, d.id_kind) == (False, ("disagree",), None)
    d = cheap_decision(aadhaar, {T.PROOF_OF_IDENTITY: 0.55, T.LOAN_APPLICATION: 0.45})
    assert (d.reasons, d.id_kind) == (("id_document",), "aadhaar")


# ---- a file holding several documents ----
def test_the_one_critical_type_among_several_documents_names_the_file():
    from docsort.decide import most_critical
    assert most_critical([T.BANK_STATEMENT, T.PROOF_OF_IDENTITY, T.SALARY_SLIP]) is T.PROOF_OF_IDENTITY
    assert most_critical([T.BANK_STATEMENT, T.PROOF_OF_IDENTITY, T.PROOF_OF_IDENTITY]) is T.PROOF_OF_IDENTITY


def test_with_no_critical_type_or_two_of_them_the_first_document_names_the_file():
    from docsort.decide import most_critical
    assert most_critical([T.LOAN_APPLICATION, T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS]) is T.LOAN_APPLICATION
    assert most_critical([T.BANK_STATEMENT, T.SALARY_SLIP]) is T.BANK_STATEMENT
    assert most_critical([T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS]) is T.PROOF_OF_IDENTITY     # PAN and Aadhaar on one sheet


def test_the_rule_for_several_documents_is_the_one_the_test_data_is_labelled_by():
    import itertools

    from corpusgen.stream import several_label
    from docsort.decide import most_critical
    kinds = [T.BANK_STATEMENT, T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS, T.PROPERTY_COLLATERAL, T.SALARY_SLIP]
    for parts in itertools.permutations(kinds, 3):
        assert most_critical(parts) is several_label(parts)
