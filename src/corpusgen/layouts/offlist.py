"""Documents a bank holds that are none of the 15 types.

Several are look-alikes on purpose: a GST invoice beside GST returns, provisional
accounts beside audited ones, a semester marksheet beside board marksheets, and a
salary certificate beside salary slips. All are labelled "None of the 15"."""
import random
from datetime import date, timedelta
from html import escape

from corpusgen.fake import make_person
from corpusgen.layouts.common import _MONTHS, _day, _in_words, _inr, _pairs, _ref, _rows
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register
from docsort.taxonomy import DocType
from docsort.validators import make_gstin


def _form16(rng, options):
    p = make_person(rng)
    year = rng.randrange(2018, 2026)
    salary = rng.randrange(300, 3000) * 1000
    return ("<h1>FORM NO. 16</h1><p>[See rule 31(1)(a)]</p>"
            "<h2>Certificate under section 203 of the Income-tax Act, 1961 for tax deducted at source on salary</h2>"
            + _pairs([("Name and address of the Employer", p.employer), ("Name of the Employee", p.name),
                      ("PAN of the Employee", p.pan), ("TAN of the Deductor", f"{p.pan[:4]}{_ref(rng, 5)}{p.pan[-1]}"),
                      ("Assessment Year", f"{year}-{str(year + 1)[2:]}"), ("Gross Salary", _inr(salary)),
                      ("Total tax deducted", _inr(round(salary * 0.08)))])
            + "<p>Part A: Details of tax deducted and deposited in the Central Government account.</p>")


def _form26as(rng, options):
    p = make_person(rng)
    year = rng.randrange(2018, 2026)
    rows = [[make_person(rng).employer, f"{p.pan[:4]}{_ref(rng, 5)}A", _inr(rng.randrange(10, 900) * 1000),
             _inr(rng.randrange(1, 90) * 1000)] for _ in range(rng.randrange(2, 6))]
    return ("<h1>Annual Tax Statement</h1><p>Form 26AS under section 203AA of the Income Tax Act, 1961</p>"
            f"<p>Permanent Account Number (PAN): {p.pan} &nbsp; Assessment Year {year}-{str(year + 1)[2:]}</p>"
            f"<p>Name of Assessee: {escape(p.name)}</p><h2>PART-I - Details of Tax Deducted at Source</h2>"
            + _rows(rows, ["Name of Deductor", "TAN of Deductor", "Total Amount Paid / Credited", "Total Tax Deducted"]))


def _gst_invoice(rng, options):
    seller, buyer = make_person(rng), make_person(rng)
    gstin = make_gstin(27, seller.pan[:3] + "C" + seller.pan[4:], 1)
    rows, total = [], 0
    for _ in range(rng.randrange(2, 8)):
        qty, rate = rng.randrange(1, 50), rng.randrange(100, 9000)
        total += qty * rate
        rows.append([rng.choice(("Steel pipes", "Cotton fabric", "LED lamps", "Printer paper", "Spare parts")),
                     f"{rng.randrange(1000, 9999)}", str(qty), _inr(rate), _inr(qty * rate)])
    gst = round(total * 0.18)
    return (f"<h1>{escape(seller.employer)}</h1><h2>Tax Invoice</h2>"
            f"<p>GSTIN: {gstin} &nbsp; Invoice No.: INV-{_ref(rng, 5)} &nbsp; Date: {_day(date(rng.randrange(2018, 2026), rng.randrange(1, 13), 1))}</p>"
            f"<p>Bill to: {escape(buyer.employer)}, {escape(buyer.city)}</p>"
            + _rows(rows, ["Description of Goods", "HSN", "Qty", "Rate", "Amount"])
            + f"<p>CGST 9%: {_inr(gst / 2)} &nbsp; SGST 9%: {_inr(gst / 2)} &nbsp; Invoice Total: {_inr(total + gst)}</p>"
            f"<p>Amount in words: Rupees {_in_words(total + gst)} Only</p>")


def _provisional_accounts(rng, options):
    p = make_person(rng)
    year = rng.randrange(2018, 2027)
    sales = rng.randrange(50, 9000) * 1000
    return (f"<h1>{escape(p.employer)}</h1><h2>Provisional Balance Sheet as at 31st March, {year}</h2>"
            "<p>(Unaudited - prepared by the management for bank submission)</p>"
            + _rows([["Capital", _inr(sales * 0.3)], ["Unsecured Loans", _inr(sales * 0.1)],
                     ["Sundry Creditors", _inr(sales * 0.2)], ["Fixed Assets", _inr(sales * 0.35)],
                     ["Stock", _inr(sales * 0.15)], ["Sundry Debtors", _inr(sales * 0.1)]], ["Particulars", "Rs."])
            + f"<h2>Projected Profit and Loss Account for the year ending 31st March, {year + 1}</h2>"
            + _rows([["Sales", _inr(sales * 1.15)], ["Net Profit", _inr(sales * 0.08)]], ["Particulars", "Rs."])
            + "<p>Certified by the proprietor. Figures are provisional and subject to audit.</p>")


def _utility_bill(rng, options):
    p = make_person(rng)
    units = rng.randrange(50, 900)
    return (f"<h1>{rng.choice(('Kaveri', 'Vindhya', 'Sahyadri'))} Power Distribution Company Ltd</h1>"
            "<h2>Electricity Bill</h2>"
            + _pairs([("Consumer No.", _ref(rng, 12)), ("Name", p.name), ("Address", f"{p.address}, {p.city}"),
                      ("Bill Month", f"{rng.choice(_MONTHS)} {rng.randrange(2018, 2026)}"),
                      ("Units Consumed", str(units)), ("Amount Payable", "Rs. " + _inr(units * rng.uniform(5, 9))),
                      ("Due Date", _day(date(2025, rng.randrange(1, 13), rng.randrange(1, 28))))]))


def _ration_card(rng, options):
    p = make_person(rng)
    members = [make_person(rng).name for _ in range(rng.randrange(1, 5))]
    return (f"<h1>Department of Food and Civil Supplies, {rng.choice(('Kaveri Pradesh', 'Vindhyachal'))}</h1>"
            f"<h2>Ration Card</h2><p>Card No.: {_ref(rng, 10)} &nbsp; Category: {rng.choice(('APL', 'BPL', 'AAY'))}</p>"
            f"<p>Head of Family: {escape(p.name)} &nbsp; Address: {escape(p.address)}, {escape(p.city)}</p>"
            + _rows([[m, rng.choice(("Spouse", "Son", "Daughter", "Mother"))] for m in members], ["Member", "Relation"]))


def _cancelled_cheque(rng, options):
    p = make_person(rng)
    return (f"<h1>{escape(p.bank)}</h1><p>{escape(rng.choice(('Shivajinagar', 'Civil Lines', 'Anna Nagar')))} Branch "
            f"&nbsp; IFSC: {p.ifsc}</p><p>Pay ______________________ or Bearer</p>"
            "<p>Rupees ___________________________________ &nbsp; Rs. ________</p>"
            f"<p>A/c No. {p.account_no}</p><h1>CANCELLED</h1><p>{escape(p.name)}</p>"
            f"<p>⑈{_ref(rng, 6)}⑈ {_ref(rng, 9)}⑆ {_ref(rng, 6)}⑈ 31</p>")


def _account_opening_form(rng, options):
    p = make_person(rng)
    return (f"<h1>{escape(p.bank)}</h1><h2>Account Opening Form - Individuals</h2>"
            + _pairs([("Type of Account", rng.choice(("Savings", "Current"))), ("Name", p.name),
                      ("Date of Birth", _day(p.dob)), ("PAN", p.pan), ("Address", f"{p.address}, {p.city}"),
                      ("Nominee", make_person(rng).name), ("KYC documents enclosed", "PAN, Aadhaar")])
            + "<p>I agree to abide by the terms and conditions governing the account.</p>")


def _insurance_policy(rng, options):
    p = make_person(rng)
    cover = rng.randrange(5, 100) * 100000
    start = date(rng.randrange(2018, 2026), rng.randrange(1, 13), 1)
    return (f"<h1>{rng.choice(('Ganga', 'Himalaya', 'Konark'))} General Insurance Co. Ltd</h1>"
            "<h2>Policy Schedule - Health Insurance</h2>"
            + _pairs([("Policy No.", f"{_ref(rng, 4)}/{_ref(rng, 8)}"), ("Insured", p.name),
                      ("Sum Insured", "Rs. " + _inr(cover)), ("Premium", "Rs. " + _inr(cover * 0.012)),
                      ("Period of Insurance", f"{_day(start)} to {_day(start + timedelta(days=364))}")]))


def _degree_certificate(rng, options):
    p = make_person(rng)
    return (f"<h1>University of {rng.choice(('Kaveri', 'Vindhya', 'Konkan', 'Malwa'))} (Fictional)</h1>"
            f"<p>This is to certify that</p><h2>{escape(p.name)}</h2>"
            f"<p>has been admitted to the degree of {rng.choice(('Bachelor of Commerce', 'Bachelor of Science', 'Master of Business Administration', 'Bachelor of Engineering'))}"
            f" having passed the examination held in {rng.choice(_MONTHS)} {rng.randrange(2000, 2025)} in First Division.</p>"
            "<p>Vice-Chancellor &nbsp;&nbsp; Registrar</p>")


def _semester_marksheet(rng, options):
    p = make_person(rng)
    subjects = ("Financial Accounting", "Business Law", "Microeconomics", "Statistics", "Business Communication")
    return (f"<h1>University of {rng.choice(('Kaveri', 'Vindhya', 'Konkan'))} (Fictional)</h1>"
            f"<h2>Statement of Marks - Semester {rng.randrange(1, 7)}</h2>"
            f"<p>Name: {escape(p.name)} &nbsp; Enrolment No.: {_ref(rng, 9)} &nbsp; Programme: B.Com.</p>"
            + _rows([[s, str(rng.randrange(40, 100)), rng.choice(("A", "B", "C"))] for s in subjects],
                    ["Course", "Marks", "Grade"]) + f"<p>SGPA: {rng.randrange(55, 100) / 10:.1f} &nbsp; Result: PASS</p>")


def _salary_certificate(rng, options):
    p = make_person(rng)
    salary = rng.randrange(20, 300) * 1000
    return (f"<h1>{escape(p.employer)}</h1><h2>Salary Certificate</h2><p>To whom it may concern</p>"
            f"<p>This is to certify that {escape(p.name)} has been working with us since "
            f"{_day(date(rng.randrange(2005, 2024), rng.randrange(1, 13), 1))} and draws a gross monthly salary of "
            f"Rs. {_inr(salary)} (Rupees {_in_words(salary)} only).</p>"
            "<p>This certificate is issued at the request of the employee for submission to the bank.</p>"
            "<p>For the company, Authorised Signatory</p>")


def _house_photo(rng, options):
    """A photograph of a house: no text at all apart from what the camera adds."""
    return ('<table><tr><td style="background-color:#88aacc;padding:60pt">&nbsp;</td></tr>'
            '<tr><td style="background-color:#aa6644;padding:80pt">&nbsp;</td></tr>'
            '<tr><td style="background-color:#557744;padding:30pt">&nbsp;</td></tr></table>'
            f"<p>IMG_{rng.randrange(1000, 9999)}</p>")


def _blank_page(rng, options):
    return "<p>&nbsp;</p>"


for _name, _held in (("form16", False), ("form26as", False), ("gst_invoice", False),
                     ("provisional_accounts", False), ("utility_bill", False), ("ration_card", False),
                     ("cancelled_cheque", False), ("account_opening_form", False), ("insurance_policy", False),
                     ("degree_certificate", False), ("semester_marksheet", False), ("salary_certificate", True),
                     ("house_photo", False), ("blank_page", False)):
    register(LayoutSpec(_name, frozenset({DocType.NONE}), _name, "en", _held, "a4"), globals()["_" + _name])
