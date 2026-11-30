from docsort.signs import find_signs, sign_verdict
from docsort.taxonomy import DocType as T


def verdict(text):
    return sign_verdict(find_signs(text))


def test_each_type_has_a_strong_sign():
    assert verdict("Sahyadri Bank Statement of Account IFSC: SAHY0001234") == (T.BANK_STATEMENT, False)
    assert verdict("Minimum Amount Due 2,500.00 Credit Limit 1,50,000") == (T.CREDIT_CARD_STATEMENT, False)
    assert verdict("Payslip for the month of March 2024 Basic 30,000 HRA 12,000 Net Pay 38,500") == (T.SALARY_SLIP, False)
    assert verdict("INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT Assessment Year 2023-24") == (T.ITR, False)
    assert verdict("Application for Loan. Applicant name: A. Co-applicant: B. Loan Amount 5,00,000") == (T.LOAN_APPLICATION, False)


def test_combined_signs_need_every_part():
    assert verdict("Opening Balance 10,000.00 ... Closing Balance 12,500.00") == (T.BANK_STATEMENT, False)
    assert verdict("Opening Balance 10,000.00 only") == (None, False)
    assert verdict("ITR-1 SAHAJ Assessment Year 2023-24") == (T.ITR, False)
    assert verdict("Assessment Year 2023-24") == (None, False)
    assert verdict("the criteria for itr-9 do not exist") == (None, False)


def test_two_types_with_strong_signs_is_a_conflict():
    assert verdict("Statement of Account ... Minimum Amount Due 2,500.00") == (None, True)


def test_weak_signs_alone_decide_nothing():
    hits = find_signs("withdrawal deposit narration")
    assert hits and all(not h.strong and h.doc_type == T.BANK_STATEMENT for h in hits)
    assert sign_verdict(hits) == (None, False)
    assert verdict("Minutes of the meeting held on Monday") == (None, False)


def test_case_and_line_breaks_do_not_matter():
    assert verdict("STATEMENT OF\nACCOUNT") == (T.BANK_STATEMENT, False)
    assert verdict("minimum   amount\n due") == (T.CREDIT_CARD_STATEMENT, False)


def test_short_signs_match_whole_words_only():
    # "hra" hides inside "phrase" and "emi" inside "premium"
    assert verdict("A basic phrase about net pay") == (None, False)
    assert not [h for h in find_signs("insurance premium receipt") if h.name == "emi"]


# ---- plan 2: every type, Indian scripts, off-list and ID kinds ----
import random

import pymupdf
import pytest

from corpusgen.layouts import LAYOUTS, SPECS, generate

# Layouts written without their type's usual title. They may still carry a correct strong sign
# from their fields, but never a wrong one.
NO_TITLE = {"bank_b", "bank_e", "card_b", "card_e", "slip_b", "slip_e", "loan_b", "ccapp_b"}
ID_KINDS = {"aadhaar", "passport", "driving_licence"}


def page_text(doc_type, layout, seed=11):
    with pymupdf.open(stream=generate(doc_type, layout, random.Random(seed)).pdf, filetype="pdf") as doc:
        return doc[0].get_text()


CASES = [(t, name) for t in T for name in LAYOUTS[t]]
SEEDS = range(11, 19)          # several documents of each layout: their contents vary, and a sign can leak in


@pytest.mark.parametrize("doc_type,layout", CASES)
def test_every_layout_gets_its_own_type_or_no_strong_sign(doc_type, layout):
    kind = SPECS[layout].kind
    for seed in SEEDS:
        hits = find_signs(page_text(doc_type, layout, seed))
        got, conflict = sign_verdict(hits)
        strong = [h.name for h in hits if h.strong]
        assert not conflict, (seed, strong)
        if kind in ID_KINDS:
            assert got is None and any(h.id_kind == kind for h in hits), seed
        elif doc_type == T.NONE:
            assert got in (None, T.NONE), (seed, strong)
        elif layout in NO_TITLE:
            assert got in (None, doc_type), (seed, strong)
        else:
            assert got == doc_type, (seed, strong)


def test_indian_script_signs_respect_word_edges():
    assert verdict("यह विक्रय पत्र आज निष्पादित") == (T.PROPERTY_COLLATERAL, False)
    assert not [h for h in find_signs("आयकर विभाग") if h.name == "कर"]
    assert verdict("उच्चतर माध्यमिक परीक्षा अंक पत्र") == (T.CLASS_12_MARKSHEET, False)
    assert verdict("माध्यमिक परीक्षा अंक पत्र") == (T.CLASS_10_MARKSHEET, False)
    assert verdict("இந்த கிரைய பத்திரம் இன்று") == (T.PROPERTY_COLLATERAL, False)


def test_plurals_match():
    assert verdict("Account Statements for the period") == (T.BANK_STATEMENT, False)


def test_id_documents_name_their_kind_not_a_type():
    hits = find_signs("Unique Identification Authority of India Address: Pune 2345 6789 0124")
    assert sign_verdict(hits) == (None, False) and {h.id_kind for h in hits} == {"aadhaar"}
    assert not find_signs("Unique Identification Authority of India Address: Pune")      # no number: only a mention


def test_off_list_documents_have_their_own_strong_signs():
    assert verdict("FORM NO. 16 Certificate under section 203") == (T.NONE, False)
    assert verdict("Tax Invoice GSTIN 27ABCPK1234F1Z5") == (T.NONE, False)


def test_ligatures_from_pdf_text_still_match():
    assert verdict("Certiﬁcate of Incorporation") == (T.COMPANY_CONSTITUTION, False)


def test_a_purchase_called_electricity_bill_does_not_make_a_card_statement_a_utility_bill():
    statement = "Credit Card Statement Minimum Amount Due 2,500.00 17-02-2025 ELECTRICITY BILL CHENNAI 12,535.18"
    assert verdict(statement) == (T.CREDIT_CARD_STATEMENT, False)
    assert verdict("Electricity Bill Consumer No. 123456789012 Units Consumed 240") == (T.NONE, False)


def test_a_listed_companys_results_letter_names_audited_financials():
    letter = "Sub.: Audited Financial Results for the Quarter and Year ended March 31, 2023"
    assert verdict(letter) == (T.AUDITED_FINANCIALS, False)
    assert verdict("Audited Standalone and Consolidated Financial Results of the Company") == (T.AUDITED_FINANCIALS, False)


# ---- signs must recognise the document itself, not a mention of it (found on real public forms) ----
from docsort.taxonomy import CRITICAL
from docsort.validators import verhoeff_check_digit

AADHAAR = "23456789012" + str(verhoeff_check_digit("23456789012"))
AADHAAR_SPACED = f"{AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}"


def kinds(text):
    return {h.id_kind for h in find_signs(text) if h.id_kind}


def test_a_form_that_lists_kyc_documents_is_not_an_id_document():
    form = ("निवासी व्यक्ति का खाता खोलने का फार्म। इस आधार पर खाता खोला जाएगा। Documents accepted: Passport / "
            "Driving Licence / Voter ID card issued by Election Commission of India / Aadhaar / "
            "Permanent Account Number Card. Unique Identification Authority of India consent.")
    assert kinds(form) == set()
    assert not [h for h in find_signs(form) if h.doc_type == T.PROOF_OF_ADDRESS]


def test_the_cards_themselves_are_recognised():
    assert kinds(f"भारत सरकार Government of India DOB: 01/01/1990 MALE {AADHAAR_SPACED} मेरा आधार, मेरी पहचान") == {"aadhaar"}
    assert kinds(f"Unique Identification Authority of India Address: S/O Ram, Pune {AADHAAR_SPACED}") == {"aadhaar"}
    assert kinds("Government of India XXXX XXXX 9012 मेरा आधार, मेरी पहचान") == {"aadhaar"}          # masked
    assert kinds("Indian Union Driving Licence Issued by Sahyadri State SH30 2019 0730213 Validity (NT) 23/02/2039") \
        == {"driving_licence"}
    assert kinds("VINDHYACHAL Transport Department DRIVING LICENCE DL No.: VD06 20130114327 Valid Till: 01-01-2033") \
        == {"driving_licence"}
    assert kinds("REPUBLIC OF INDIA Type: P Country Code: IND Passport No.: W9962979") == {"passport"}
    assert kinds("Name of Father / Legal Guardian Old Passport No. with Date and Place of Issue File No. PN1234567890") \
        == {"passport"}
    assert verdict("ELECTION COMMISSION OF INDIA ELECTOR PHOTO IDENTITY CARD ABC1234567 Elector's Name: Asha") \
        == (T.PROOF_OF_ADDRESS, False)


def test_a_pan_card_is_not_confused_with_tax_forms_that_print_the_same_words():
    assert verdict("आयकर विभाग INCOME TAX DEPARTMENT भारत सरकार GOVT. OF INDIA Permanent Account Number ABCPK1234F") \
        == (T.PROOF_OF_IDENTITY, False)
    # Page-one wording of a real ITR-V form (development split).
    itr_v = ("FORM ITR-V INDIAN INCOME TAX RETURN VERIFICATION FORM Assessment Year 2025-26 Permanent Account Number "
             "Name INCOME TAX DEPARTMENT Centralized Processing Centre, Bengaluru")
    assert verdict(itr_v) == (T.ITR, False)


def test_asking_for_a_pan_or_a_cin_is_not_a_hint_of_a_critical_type():
    gst = "Form GST REG-01 [See rule 8(1)] Application for Registration Permanent Account Number of the applicant"
    assert verdict(gst) == (T.GST, False)
    assert not [h for h in find_signs(gst) if h.doc_type in CRITICAL]
    audited = ("Independent Auditor's Report To the Members Balance Sheet as at 31st March Corporate Identity Number "
               "U72200KA2015PTC012345 filed with the Registrar of Companies")
    assert verdict(audited) == (T.AUDITED_FINANCIALS, False)
    assert not [h for h in find_signs(audited) if h.doc_type in CRITICAL]


def test_real_loan_form_titles_are_loan_applications():
    assert verdict("Application Form for Micro, Small and Medium Enterprises For Credit Facilities of over Rs.2 Crore") \
        == (T.LOAN_APPLICATION, False)
    assert verdict("गृह ऋण हेतु आवेदन (निवासी भारतीयों के लिए)") == (T.LOAN_APPLICATION, False)


def test_the_common_msme_loan_form_title_is_a_loan_application():
    assert verdict("APPLICATION FORM FOR MSMEs To be submitted along with documents as per the checklist") \
        == (T.LOAN_APPLICATION, False)


# ---- wrapper pages ----
@pytest.mark.parametrize("wrapper", ["stamp_paper", "cover_letter", "fax_sheet", "report_cover"])
def test_each_wrapper_page_is_recognised(wrapper):
    import random

    from conftest import pdf_text
    from corpusgen.layouts.wrappers import make_wrapper
    from docsort.signs import is_wrapper
    for seed in range(5):
        assert is_wrapper(pdf_text(make_wrapper(wrapper, random.Random(seed))))


def test_a_hindi_stamp_paper_is_recognised():
    from docsort.signs import is_wrapper
    assert is_wrapper("भारतीय गैर न्यायिक  INDIA NON JUDICIAL  पचास रुपये  Rs. 50")


@pytest.mark.parametrize("doc_type,layout", [(T.BANK_STATEMENT, "bank_a"), (T.PROPERTY_COLLATERAL, "sale_deed_en"),
                                              (T.LEGAL_CONTRACT, "rent_agreement"), (T.AUDITED_FINANCIALS, None),
                                              (T.LOAN_APPLICATION, None), (T.NONE, "utility_bill")])
def test_a_document_is_not_taken_for_a_wrapper(doc_type, layout):
    import random

    from conftest import pdf_text
    from corpusgen.layouts import LAYOUTS, generate
    from docsort.signs import is_wrapper
    for seed in range(3):
        made = generate(doc_type, layout or LAYOUTS[doc_type][seed % len(LAYOUTS[doc_type])], random.Random(seed))
        assert not is_wrapper(pdf_text(made.pdf)[:3000])


def test_a_sign_resting_on_a_number_whose_check_digit_is_right_says_so():
    from docsort.validators import verhoeff_check_digit
    body = "49837261054"
    number = f"{body[:4]} {body[4:8]} {body[8:]}{verhoeff_check_digit(body)}"
    hits = find_signs(f"Unique Identification Authority of India  {number}  Statement of Account")
    validated = [hit for hit in hits if hit.validated]
    assert [hit.id_kind for hit in validated] == ["aadhaar"]
    assert any(hit.doc_type is T.BANK_STATEMENT and not hit.validated for hit in hits)


# ---- plan 3: ID cards as OCR really reads them (wording from development files) ----
def test_a_pan_card_is_known_by_its_issuer_and_its_fields_when_its_title_is_misread():
    card = ("sever fv INCOME TAX DEPARTMENT / STUER GOVT. OF INDIA / 38 / Name; FARI KAPOOR / "
            "Father's Name: KASHISH KAPOOR / Date of Birt: 0905/1978")
    assert verdict(card) == (T.PROOF_OF_IDENTITY, False)
    split = "PARTMENT GOVT. OF INDIA / unt Number Card / INCOME TAX DE! / Permanent Acco / Name / Father's Name"
    assert verdict(split)[0] is None                    # the issuer's name itself must have been read


def test_the_income_tax_departments_other_papers_are_not_taken_for_a_pan_card():
    assert verdict("INCOME TAX DEPARTMENT Indian Income Tax Return Acknowledgement ITR-V Assessment Year")[0] is T.ITR
    assert verdict("INCOME TAX DEPARTMENT Form 26AS Annual Tax Statement Date of Birth")[0] is not T.PROOF_OF_IDENTITY
    form = "Loan application form. Name. Father's Name. Date of Birth. Monthly income. Loan amount requested."
    assert verdict(form)[0] is not T.PROOF_OF_IDENTITY


def test_the_front_of_an_aadhaar_card_is_known_by_its_number_without_the_word_aadhaar():
    from docsort.signs import id_kinds
    from docsort.validators import verhoeff_check_digit
    body = "42429494436"
    number = f"{body[:4]} {body[4:8]} {body[8:]}{verhoeff_check_digit(body)}"
    front = f"sre FA Government of India / Mrinda Mutt / DOB: 24/08/1990 / MALE / {number}"
    hits = find_signs(front)
    assert id_kinds(hits) == ("aadhaar",) and any(hit.validated for hit in hits)
    wrong_digit = front[:-1] + str((int(front[-1]) + 1) % 10)
    assert id_kinds(find_signs(wrong_digit)) == ()       # the check digit must be right
    assert id_kinds(find_signs(f"Government of India Gazette notification {number}")) == ()   # and a person's details shown
