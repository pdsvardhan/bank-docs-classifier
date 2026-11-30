"""GST registration and returns, and audited financial statements, of fictional businesses."""
import random
from datetime import date
from html import escape

from corpusgen.fake import make_person
from corpusgen.layouts.common import _day, _inr, _pairs, _ref, _rows
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register
from docsort.taxonomy import DocType
from docsort.validators import make_gstin

_LONG = frozenset({"min_pages"})
NOTES_PER_PAGE = 9
_STATE_CODES = (("Maharashtra", 27), ("Karnataka", 29), ("Tamil Nadu", 33), ("Gujarat", 24), ("Delhi", 7),
                ("Uttar Pradesh", 9), ("West Bengal", 19), ("Telangana", 36))
_CONSTITUTIONS = ("Proprietorship", "Partnership", "Private Limited Company", "Public Limited Company",
                  "Limited Liability Partnership")


def _business(rng: random.Random):
    p = make_person(rng)
    state, code = rng.choice(_STATE_CODES)
    pan = p.pan[:3] + rng.choice("CPFA") + p.pan[4:]
    return p, state, make_gstin(code, pan, rng.randrange(1, 4))


def _period(rng: random.Random) -> tuple[str, int]:
    year = rng.randrange(2018, 2026)
    return rng.choice(("April", "May", "June", "July", "August", "September", "October")), year


def _gst_reg06(rng, options, amended: bool = False):
    p, state, gstin = _business(rng)
    liable = date(rng.randrange(2017, 2025), rng.randrange(1, 13), 1)
    title = "Form GST REG-06" + (" (Amended)" if amended else "")
    body = _pairs([("Registration Number", gstin), ("1. Legal Name", p.employer),
                   ("2. Trade Name, if any", p.employer.split(" ")[0] + " Traders"),
                   ("3. Constitution of Business", rng.choice(_CONSTITUTIONS)),
                   ("4. Address of Principal Place of Business", f"{p.address}, {p.city}, {state}, {p.pin}"),
                   ("5. Date of Liability", _day(liable)), ("6. Period of Validity", f"From {_day(liable)} To Not Applicable"),
                   ("7. Type of Registration", "Regular"),
                   ("8. Particulars of Approving Authority", "Superintendent, Range-" + _ref(rng, 2))])
    extra = ("<p>Amendment approved: change in address of principal place of business with effect from "
             f"{_day(date(liable.year + 1, rng.randrange(1, 13), 1))}.</p>") if amended else ""
    return (f"<p>Government of India</p><h1>{title}</h1><p>[See Rule 10(1)]</p>"
            f"<h2>Registration Certificate</h2>{body}{extra}"
            "<p>Annexure A: Details of Additional Places of Business - none.</p>"
            "<p>Annexure B: Details of Managing / Authorized Partners / Karta.</p>")


def _gst_reg06_plain(rng, options):
    return _gst_reg06(rng, options)


def _gst_reg06_amended(rng, options):
    return _gst_reg06(rng, options, amended=True)


def _gstr3b(rng, options):
    p, state, gstin = _business(rng)
    month, year = _period(rng)
    taxable = rng.randrange(1, 900) * 10000
    rate = rng.choice((0.05, 0.12, 0.18))
    tax = round(taxable * rate)
    table = _rows([["(a) Outward taxable supplies (other than zero rated, nil rated and exempted)",
                    _inr(taxable), _inr(tax if state == "Delhi" else 0), _inr(tax / 2), _inr(tax / 2)],
                   ["(b) Outward taxable supplies (zero rated)", "0.00", "0.00", "0.00", "0.00"],
                   ["(c) Other outward supplies (Nil rated, exempted)", _inr(rng.randrange(0, 90000)), "", "", ""]],
                  ["Nature of Supplies", "Total Taxable Value", "Integrated Tax", "Central Tax", "State/UT Tax"])
    return ("<h1>Form GSTR-3B</h1><p>[See rule 61(5)]</p>"
            f"<p>Year {year}-{str(year + 1)[2:]} &nbsp; Month {month}</p>"
            + _pairs([("1. GSTIN", gstin), ("2(a). Legal name of the registered person", p.employer)])
            + "<h2>3.1 Details of Outward Supplies and inward supplies liable to reverse charge</h2>" + table
            + "<h2>4. Eligible ITC</h2><p>(A) ITC Available: " + _inr(round(tax * 0.6)) + "</p>"
            + "<p>Verification: I hereby solemnly affirm that the information given herein above is true.</p>")


def _gstr1_summary(rng, options):
    p, state, gstin = _business(rng)
    month, year = _period(rng)
    rows = [[f"{rng.randrange(10, 37):02d}{_ref(rng, 3)}", f"INV/{year}/{_ref(rng, 4)}",
             _inr(rng.randrange(5, 500) * 1000)] for _ in range(rng.randrange(6, 18))]
    return (f"<h1>GSTR-1 Summary</h1><p>Details of outward supplies of goods or services</p>"
            f"<p>GSTIN: {gstin} &nbsp; Legal Name: {escape(p.employer)}</p>"
            f"<p>Tax Period: {month} {year}</p><h2>4A - Taxable outward supplies made to registered persons (B2B)</h2>"
            + _rows(rows, ["Recipient State Code", "Invoice No.", "Taxable Value"]))


def _gstr9_annual(rng, options):
    p, state, gstin = _business(rng)
    year = rng.randrange(2018, 2025)
    turnover = rng.randrange(20, 5000) * 100000
    return ("<h1>Form GSTR-9</h1><p>[See rule 80]</p><h2>Annual Return</h2>"
            + _pairs([("1. Financial Year", f"{year}-{str(year + 1)[2:]}"), ("2. GSTIN", gstin),
                      ("3A. Legal Name", p.employer), ("3B. Trade Name (if any)", p.employer.split(" ")[0])])
            + "<h2>Pt. II Details of Outward and inward supplies declared during the financial year</h2>"
            + _rows([["4A", "Supplies made to un-registered persons (B2C)", _inr(round(turnover * 0.3))],
                     ["4B", "Supplies made to registered persons (B2B)", _inr(round(turnover * 0.7))],
                     ["4N", "Supplies and advances on which tax is to be paid", _inr(turnover)]],
                    ["", "Nature of Supplies", "Taxable Value"]))


def _company_name(rng) -> tuple[str, str]:
    p = make_person(rng)
    return p.employer, p.city


def _money(rng, low: int, high: int) -> int:
    return rng.randrange(low, high) * 1000


def _auditor_report(rng, company: str, city: str, entity: str = "Company") -> str:
    firm = make_person(rng).name.split()[-1] + " & Associates, Chartered Accountants"
    return (f"<h2>Independent Auditor's Report</h2><p>To the Members of {escape(company)}</p>"
            "<h2>Report on the Audit of the Financial Statements</h2>"
            f"<p>Opinion: We have audited the financial statements of {escape(company)} (the {entity}), which "
            "comprise the Balance Sheet as at 31st March, the Statement of Profit and Loss and the Cash Flow "
            "Statement for the year then ended, and notes to the financial statements. In our opinion, the "
            "financial statements give a true and fair view in conformity with the accounting principles "
            "generally accepted in India.</p>"
            f"<p>For {escape(firm)} &nbsp; Firm Registration No. {_ref(rng, 6)}W</p>"
            f"<p>Partner, Membership No. {_ref(rng, 6)} &nbsp; Place: {escape(city)} &nbsp; UDIN: {_ref(rng, 18)}</p>")


def _balance_sheet(rng, year: int) -> str:
    equity, reserves, borrowings = _money(rng, 100, 5000), _money(rng, 100, 9000), _money(rng, 0, 4000)
    payables = _money(rng, 50, 3000)
    total = equity + reserves + borrowings + payables
    fixed = round(total * rng.uniform(0.3, 0.6))
    return (f"<h2>Balance Sheet as at 31st March, {year}</h2>"
            + _rows([["EQUITY AND LIABILITIES", "", ""], ["Share Capital", "1", _inr(equity)],
                     ["Reserves and Surplus", "2", _inr(reserves)], ["Long-term Borrowings", "3", _inr(borrowings)],
                     ["Trade Payables", "4", _inr(payables)], ["TOTAL", "", _inr(total)],
                     ["ASSETS", "", ""], ["Property, Plant and Equipment", "5", _inr(fixed)],
                     ["Trade Receivables", "6", _inr(round((total - fixed) * 0.6))],
                     ["Cash and Cash Equivalents", "7", _inr(total - fixed - round((total - fixed) * 0.6))],
                     ["TOTAL", "", _inr(total)]], ["Particulars", "Note", "Amount (Rs.)"]))


def _profit_and_loss(rng, year: int) -> str:
    revenue = _money(rng, 500, 90000)
    expenses = round(revenue * rng.uniform(0.7, 0.97))
    tax = round((revenue - expenses) * 0.25)
    return (f"<h2>Statement of Profit and Loss for the year ended 31st March, {year}</h2>"
            + _rows([["Revenue from Operations", _inr(revenue)], ["Other Income", _inr(_money(rng, 0, 900))],
                     ["Total Expenses", _inr(expenses)], ["Profit before Tax", _inr(revenue - expenses)],
                     ["Tax Expense", _inr(tax)], ["Profit for the year", _inr(revenue - expenses - tax)]],
                    ["Particulars", "Amount (Rs.)"]))


_NOTES = ("Significant accounting policies: the financial statements are prepared under the historical cost "
          "convention on the accrual basis of accounting.",
          "Property, plant and equipment are stated at cost less accumulated depreciation and impairment.",
          "Revenue is recognised when control of goods passes to the customer.",
          "Inventories are valued at the lower of cost and net realisable value.",
          "Employee benefits: contributions to provident fund are charged to the Statement of Profit and Loss.",
          "Contingent liabilities not provided for in respect of claims not acknowledged as debts.",
          "Related party disclosures as required by Accounting Standard 18.",
          "Previous year figures have been regrouped wherever necessary.")


def _notes(rng, options: GenOptions, default: int) -> str:
    n = max(default, NOTES_PER_PAGE * options.min_pages if options.min_pages > 1 else 0)
    return "<h2>Notes to the Financial Statements</h2>" + "".join(
        f"<p>Note {i + 1}: {_NOTES[i % len(_NOTES)]} Amounts are in rupees unless stated otherwise; "
        f"reference schedule {i + 1}.</p>" for i in range(n))


def _applied(options: GenOptions) -> frozenset[str]:
    return _LONG if options.min_pages > 1 else frozenset()


def _audit_full(rng, options):
    company, city = _company_name(rng)
    year = rng.randrange(2016, 2026)
    return (f"<h1>{escape(company)}</h1>" + _auditor_report(rng, company, city) + _balance_sheet(rng, year)
            + _profit_and_loss(rng, year) + _notes(rng, options, 8)), _applied(options)


def _audit_small(rng, options):
    company, city = _company_name(rng)
    year = rng.randrange(2016, 2026)
    return (f"<h1>{escape(company)}</h1><p>Audited Financial Statements for the year ended 31st March, {year}</p>"
            + _balance_sheet(rng, year) + _profit_and_loss(rng, year)
            + f"<p>As per our report of even date. For {escape(make_person(rng).name.split()[-1])} & Co., "
              "Chartered Accountants.</p>")


def _annual_report(rng, options):
    company, city = _company_name(rng)
    year = rng.randrange(2016, 2026)
    return (f"<h1>{escape(company)}</h1><h1>Annual Report {year - 1}-{str(year)[2:]}</h1>"
            "<h2>Directors' Report</h2><p>Your Directors have pleasure in presenting the Annual Report "
            "together with the Audited Financial Statements for the year.</p>"
            + _auditor_report(rng, company, city) + _balance_sheet(rng, year) + _profit_and_loss(rng, year)
            + _notes(rng, options, 4)), _applied(options)


def _audit_llp(rng, options):
    company, city = _company_name(rng)
    llp = company.split(" ")[0] + " Consultants LLP"
    year = rng.randrange(2016, 2026)
    return (f"<h1>{escape(llp)}</h1><p>LLPIN: AA{rng.choice('ABCDE')}-{_ref(rng, 4)}</p>"
            + _auditor_report(rng, llp, city, "LLP")
            + _balance_sheet(rng, year).replace("Share Capital", "Partners' Contribution")
            + _profit_and_loss(rng, year)), _applied(options)


def _audit_consolidated(rng, options):
    company, city = _company_name(rng)
    year = rng.randrange(2016, 2026)
    return (f"<h1>{escape(company)} and its Subsidiaries</h1>"
            + _auditor_report(rng, company, city).replace("financial statements", "consolidated financial statements")
            + _balance_sheet(rng, year).replace("Balance Sheet", "Consolidated Balance Sheet")
            + _profit_and_loss(rng, year).replace("Statement of Profit", "Consolidated Statement of Profit")
            + _notes(rng, options, 6)), _applied(options)


for _name, _type, _kind, _builder, _held in (
        ("gst_reg06", DocType.GST, "gst_registration", _gst_reg06_plain, False),
        ("gstr3b", DocType.GST, "gst_return", _gstr3b, False),
        ("gstr1_summary", DocType.GST, "gst_return", _gstr1_summary, False),
        ("gstr9_annual", DocType.GST, "gst_return", _gstr9_annual, False),
        ("gst_reg06_amended", DocType.GST, "gst_registration", _gst_reg06_amended, True),
        ("audit_full", DocType.AUDITED_FINANCIALS, "audited_statements", _audit_full, False),
        ("audit_small", DocType.AUDITED_FINANCIALS, "audited_statements", _audit_small, False),
        ("annual_report", DocType.AUDITED_FINANCIALS, "annual_report", _annual_report, False),
        ("audit_llp", DocType.AUDITED_FINANCIALS, "audited_statements", _audit_llp, False),
        ("audit_consolidated", DocType.AUDITED_FINANCIALS, "audited_statements", _audit_consolidated, True)):
    register(LayoutSpec(_name, frozenset({_type}), _kind, "en", _held, "a4"), _builder)
