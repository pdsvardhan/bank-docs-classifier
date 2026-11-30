"""Finance layouts: bank and card statements, salary slips, ITRs, loan and card applications.

The plan 1 layouts are here unchanged. Layouts marked "no usual title" avoid the
type's usual title on purpose, so that nothing downstream can rely on one phrase."""
import random
from datetime import date, timedelta
from html import escape

from corpusgen.fake import Person, make_person
from corpusgen.layouts.common import (_BANK_CREDITS, _BANK_DEBITS, _BRANCHES, _CARD_MERCHANTS, _DESIGNATIONS,
                                      _MONTHS, _day, _in_words, _inr, _pairs, _period, _ref, _rows)
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register

ROWS_PER_PAGE = 50          # table rows that comfortably fill more than an A4 page


def _rows_for(options: GenOptions) -> int:
    return ROWS_PER_PAGE * options.min_pages if options.min_pages > 1 else 0
from docsort.taxonomy import DocType

def _bank_transactions(rng: random.Random, start: date, end: date, opening: float, at_least: int = 0):
    """Returns (rows of (date, narration, ref, debit, credit, balance), closing balance)."""
    n = max(rng.randrange(15, 41), at_least)
    days = sorted(rng.randrange((end - start).days + 1) for _ in range(n))
    balance = opening
    rows = []
    for offset in days:
        credit = rng.random() < 0.3
        narration = rng.choice(_BANK_CREDITS if credit else _BANK_DEBITS).format(ref=_ref(rng))
        amount = round(rng.uniform(150, 60000 if credit else 18000), 2)
        if not credit and amount > balance:
            amount = round(balance * rng.uniform(0.05, 0.4), 2)
        balance = round(balance + amount if credit else balance - amount, 2)
        rows.append((_day(start + timedelta(days=offset)), narration, _ref(rng, 6),
                     "" if credit else _inr(amount), _inr(amount) if credit else "", _inr(balance)))
    return rows, balance


def _bank_a(rng: random.Random, options: GenOptions = GenOptions()) -> str:
    p = make_person(rng)
    start, end = _period(rng)
    opening = round(rng.uniform(2000, 250000), 2)
    rows, closing = _bank_transactions(rng, start, end, opening, _rows_for(options))
    details = _pairs([("Customer Name", p.name), ("Address", f"{p.address}, {p.city} - {p.pin}"),
                      ("Account Number", p.account_no), ("Account Type", "Savings Account"),
                      ("IFSC", p.ifsc), ("Branch", rng.choice(_BRANCHES)),
                      ("Customer ID", _ref(rng, 8))])
    table = _rows([list(r) for r in rows],
                  ["Date", "Narration", "Chq/Ref No.", "Withdrawal", "Deposit", "Balance"])
    return (f"<h1>{escape(p.bank)}</h1><h2>Statement of Account</h2>"
            f"<p>For the period {_day(start)} to {_day(end)}</p>{details}"
            f"<p><b>Opening Balance:</b> Rs. {_inr(opening)}</p>{table}"
            f"<p><b>Closing Balance:</b> Rs. {_inr(closing)}</p>"
            "<p>This is a computer generated statement and does not require a signature.</p>")


def _bank_b(rng: random.Random) -> str:
    p = make_person(rng)
    start, end = _period(rng)
    opening = round(rng.uniform(2000, 250000), 2)
    rows, closing = _bank_transactions(rng, start, end, opening)
    body = [["", "", "Balance B/F", "", "", _inr(opening)]]
    body += [[r[0], r[0], r[1], r[3], r[4], r[5]] for r in rows]
    body += [["", "", "Balance C/F", "", "", _inr(closing)]]
    table = _rows(body, ["Txn Date", "Value Date", "Particulars", "Dr", "Cr", "Balance"])
    return (f"<h1>{escape(p.bank)}</h1><h2>Account Summary</h2>"
            f"<p>A/c No: {p.account_no} &nbsp; IFSC: {p.ifsc} &nbsp; Branch: {rng.choice(_BRANCHES)}</p>"
            f"<p>{escape(p.name)}<br/>{escape(p.address)}, {escape(p.city)} - {p.pin}</p>"
            f"<p>From {_day(start)} To {_day(end)} &nbsp; Currency: INR</p>{table}"
            "<p>Please examine the entries and report any discrepancy within 15 days.</p>")


def _card_transactions(rng: random.Random, start: date, end: date):
    n = rng.randrange(8, 26)
    days = sorted(rng.randrange((end - start).days + 1) for _ in range(n))
    rows, total = [], 0.0
    for offset in days:
        payment = rng.random() < 0.1
        amount = round(rng.uniform(120, 22000), 2)
        total += -amount if payment else amount
        text = "PAYMENT RECEIVED - THANK YOU" if payment else \
            f"{rng.choice(_CARD_MERCHANTS)} {rng.choice(('PUNE', 'MUMBAI', 'DELHI', 'CHENNAI', 'KOLKATA'))}"
        rows.append([_day(start + timedelta(days=offset)), text, _inr(amount) + (" Cr" if payment else "")])
    return rows, max(total, 500.0)


def _card_a(rng: random.Random) -> str:
    p = make_person(rng)
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 20))
    end = start + timedelta(days=30)
    rows, total = _card_transactions(rng, start, end)
    limit = rng.choice((50000, 75000, 100000, 150000, 200000, 300000))
    summary = _pairs([("Card Number", p.card_no_masked), ("Statement Date", _day(end)),
                      ("Payment Due Date", _day(end + timedelta(days=20))),
                      ("Credit Limit", "Rs. " + _inr(limit)),
                      ("Available Credit Limit", "Rs. " + _inr(max(limit - total, 0))),
                      ("Total Amount Due", "Rs. " + _inr(total)),
                      ("Minimum Amount Due", "Rs. " + _inr(round(total * 0.05, 2)))])
    table = _rows(rows, ["Date", "Transaction Details", "Amount (Rs.)"])
    return (f"<h1>{escape(p.bank)}</h1><h2>Credit Card Statement</h2>"
            f"<p>{escape(p.name)}<br/>{escape(p.address)}, {escape(p.city)} - {p.pin}</p>{summary}{table}"
            "<p>Please pay at least the Minimum Amount Due by the Payment Due Date to avoid late "
            "payment charges. Interest is charged on the outstanding balance.</p>")


def _card_b(rng: random.Random) -> str:
    p = make_person(rng)
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 20))
    end = start + timedelta(days=30)
    rows, total = _card_transactions(rng, start, end)
    line = rng.choice((50000, 75000, 100000, 150000, 200000, 300000))
    summary = _rows([[_day(end), _day(end + timedelta(days=18)), _inr(total),
                      _inr(round(total * 0.05, 2)), _inr(line), _inr(max(line - total, 0))]],
                    ["Bill Date", "Pay By", "Total Dues", "Min. Amt. Due", "Credit Line", "Available Line"])
    table = _rows(rows, ["Date", "Description", "Amount"])
    points = rng.randrange(100, 9000)
    return (f"<h1>{escape(p.bank)} Cards</h1><h2>Your Card Bill</h2>"
            f"<p>{escape(p.name)} &nbsp; Card ending {p.card_no_masked}</p>{summary}{table}"
            f"<p>Reward points earned this cycle: {points}. Dues not cleared by the Pay By date "
            "attract finance charges on the unpaid amount.</p>")


def _slip_amounts(rng: random.Random):
    basic = rng.randrange(12, 90) * 1000
    hra = round(basic * rng.choice((0.4, 0.5)))
    special = rng.randrange(2, 30) * 1000
    pf = round(min(basic, 15000) * 0.12)
    pt = 200
    tax = round((basic + hra + special) * rng.choice((0.0, 0.05, 0.1)))
    gross = basic + hra + special
    return basic, hra, special, pf, pt, tax, gross, gross - pf - pt - tax


def _slip_a(rng: random.Random) -> str:
    p = make_person(rng)
    month, year = rng.choice(_MONTHS), rng.randrange(2019, 2026)
    basic, hra, special, pf, pt, tax, gross, net = _slip_amounts(rng)
    who = _pairs([("Employee Name", p.name), ("Employee ID", "E" + _ref(rng, 5)),
                  ("Designation", rng.choice(_DESIGNATIONS)), ("PAN", p.pan),
                  ("UAN", _ref(rng, 12)), ("Bank A/c No.", p.account_no), ("Days Paid", "30")])
    pay = _rows([["Basic", _inr(basic), "Provident Fund", _inr(pf)],
                 ["HRA", _inr(hra), "Professional Tax", _inr(pt)],
                 ["Special Allowance", _inr(special), "TDS", _inr(tax)],
                 ["Gross Earnings", _inr(gross), "Total Deductions", _inr(pf + pt + tax)]],
                ["Earnings", "Amount (Rs.)", "Deductions", "Amount (Rs.)"])
    return (f"<h1>{escape(p.employer)}</h1><h2>Payslip for the month of {month} {year}</h2>{who}{pay}"
            f"<p><b>Net Pay:</b> Rs. {_inr(net)} (Rupees {_in_words(net)} Only)</p>"
            "<p>This is a system generated payslip and does not require a signature.</p>")


def _slip_b(rng: random.Random) -> str:
    p = make_person(rng)
    month, year = rng.choice(_MONTHS), rng.randrange(2019, 2026)
    basic, hra, special, pf, pt, tax, gross, net = _slip_amounts(rng)
    who = (f"<p>Name: {escape(p.name)} &nbsp; Emp. Code: {_ref(rng, 6)} &nbsp; "
           f"Dept: {rng.choice(('Finance', 'Operations', 'Sales', 'IT', 'HR'))}<br/>"
           f"Grade: {rng.choice(('M1', 'M2', 'E3', 'S4'))} &nbsp; PAN: {p.pan} &nbsp; "
           f"Paid Days: {rng.choice(('30', '31', '28'))}</p>")
    pay = _rows([["Basic Pay", _inr(basic)], ["House Rent Allowance", _inr(hra)],
                 ["Dearness Allowance", _inr(special)], ["Total Earnings", _inr(gross)],
                 ["PF", _inr(pf)], ["PT", _inr(pt)], ["Income Tax", _inr(tax)],
                 ["Total Recoveries", _inr(pf + pt + tax)]],
                ["Particulars", "Rs."])
    return (f"<h1>{escape(p.employer)}</h1><h2>Pay Advice</h2><p>{month} {year}</p>{who}{pay}"
            f"<p><b>Net Salary:</b> Rs. {_inr(net)}</p><p>In words: Rupees {_in_words(net)} Only</p>"
            f"<p>Credited to A/c {p.account_no} with {escape(p.bank)}.</p>")


def _assessment_year(rng: random.Random) -> str:
    year = rng.randrange(2019, 2026)
    return f"{year}-{str(year + 1)[2:]}"


def _itrv_a(rng: random.Random) -> str:
    p = make_person(rng)
    ay = _assessment_year(rng)
    income = rng.randrange(300, 2500) * 1000
    tax = round(income * rng.choice((0.0, 0.05, 0.1, 0.2)))
    paid = tax + rng.choice((0, 0, 500, 2500))
    filed = date(int(ay[:4]), rng.randrange(6, 9), rng.randrange(1, 28))
    who = _pairs([("PAN", p.pan), ("Name", p.name),
                  ("Address", f"{p.address}, {p.city} - {p.pin}"), ("Status", "Individual"),
                  ("Form Number", rng.choice(("ITR-1", "ITR-2", "ITR-4"))),
                  ("Filed u/s", "139(1) - On or before due date"),
                  ("e-Filing Acknowledgement Number", _ref(rng, 15))])
    lines = _rows([["Current Year business loss, if any", "0"], ["Total Income", _inr(income)],
                   ["Book Profit under MAT, where applicable", "0"],
                   ["Net tax payable", _inr(tax)], ["Interest and Fee Payable", "0"],
                   ["Total tax, interest and Fee payable", _inr(tax)], ["Taxes Paid", _inr(paid)],
                   ["(+) Tax Payable / (-) Refundable", _inr(tax - paid)]],
                  ["Taxable Income and Tax details", "Amount (Rs.)"])
    return ("<h1>INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT</h1>"
            "<p>[Where the data of the Return of Income in Form ITR-1 (SAHAJ), ITR-2, ITR-3, ITR-4 (SUGAM), "
            "ITR-5, ITR-6, ITR-7 filed and verified]</p>"
            f"<p><b>Assessment Year {ay}</b></p>{who}{lines}"
            f"<p>Income Tax Return submitted electronically on {_day(filed)} and verified by "
            f"{escape(p.name)} having PAN {p.pan} using Electronic Verification Code.</p>"
            "<p>DO NOT SEND THIS ACKNOWLEDGEMENT TO CPC, BENGALURU</p>")


def _itr1_a(rng: random.Random) -> str:
    p = make_person(rng)
    ay = _assessment_year(rng)
    salary = rng.randrange(300, 2000) * 1000
    other = rng.randrange(0, 60) * 1000
    c80, d80 = rng.choice((0, 50000, 150000)), rng.choice((0, 12000, 25000))
    total = max(salary + other - c80 - d80, 0)
    general = _pairs([("PAN", p.pan), ("Name", p.name), ("Date of Birth", _day(p.dob)),
                      ("Aadhaar Number", p.aadhaar), ("Mobile No.", p.phone),
                      ("Address", f"{p.address}, {p.city} - {p.pin}"),
                      ("Filed u/s", "139(1)"), ("Nature of employment", "Others")])
    income = _rows([["B1", "Income from Salary / Pension", _inr(salary)],
                    ["B2", "Income from one House Property", "0.00"],
                    ["B3", "Income from Other Sources", _inr(other)],
                    ["B4", "Gross Total Income (B1+B2+B3)", _inr(salary + other)]],
                   ["", "PART B GROSS TOTAL INCOME", "Rs."])
    deductions = _rows([["80C", _inr(c80)], ["80D", _inr(d80)], ["Total Income", _inr(total)]],
                       ["PART C DEDUCTIONS AND TAXABLE TOTAL INCOME", "Rs."])
    return ("<h1>FORM ITR-1 SAHAJ</h1><p>INDIAN INCOME TAX RETURN</p>"
            "<p>[For individuals being a resident (other than not ordinarily resident) having total "
            "income upto Rs.50 lakh, having Income from Salaries, one house property, other sources]</p>"
            f"<p><b>Assessment Year {ay}</b></p><h2>PART A GENERAL INFORMATION</h2>{general}"
            f"{income}{deductions}<h2>PART D COMPUTATION OF TAX PAYABLE</h2>"
            f"<p>Tax payable on total income: Rs. {_inr(round(total * 0.05))}</p>")


def _loan_a(rng: random.Random, options: GenOptions = GenOptions()) -> str:
    hand = options.handwritten
    p = make_person(rng)
    amount = rng.randrange(1, 40) * 50000
    applicant = _pairs(hand=hand, pairs=[("Name of Applicant", p.name), ("Date of Birth", _day(p.dob)), ("PAN", p.pan),
                        ("Residential Address", f"{p.address}, {p.city} - {p.pin}"),
                        ("Mobile", p.phone), ("Marital Status", rng.choice(("Single", "Married")))])
    work = _pairs(hand=hand, pairs=[("Employer", p.employer), ("Designation", rng.choice(_DESIGNATIONS)),
                   ("Monthly Income", "Rs. " + _inr(rng.randrange(20, 200) * 1000)),
                   ("Years in Current Job", str(rng.randrange(1, 20)))])
    loan = _pairs(hand=hand, pairs=[("Type of Loan", "Personal Loan"), ("Loan Amount", "Rs. " + _inr(amount)),
                   ("Tenure", f"{rng.choice((12, 24, 36, 48, 60))} months"),
                   ("Purpose", rng.choice(("Marriage", "Medical", "Home renovation", "Education", "Travel"))),
                   ("Savings A/c for disbursal", p.account_no)])
    return (f"<h1>{escape(p.bank)}</h1><h2>Loan Application Form</h2><h2>Personal Details</h2>{applicant}"
            f"<h2>Employment Details</h2>{work}<h2>Loan Details</h2>{loan}<h2>Declaration</h2>"
            "<p>I declare that the information given above is true and correct. I authorise the bank to "
            "make enquiries with credit information companies in connection with this application.</p>"
            f"<p>Place: {escape(p.city)} &nbsp; Date: {_day(date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 28)))}"
            " &nbsp; Signature of Applicant: ____________</p>")


def _loan_b(rng: random.Random) -> str:
    p, co = make_person(rng), make_person(rng)
    amount = rng.randrange(10, 150) * 100000

    def party(person: Person) -> str:
        return _pairs([("Full Name", person.name), ("Date of Birth", _day(person.dob)),
                       ("PAN", person.pan), ("Occupation", rng.choice(("Salaried", "Self-employed", "Professional"))),
                       ("Gross Monthly Income", "Rs. " + _inr(rng.randrange(30, 300) * 1000)),
                       ("Present Address", f"{person.address}, {person.city} - {person.pin}")])

    facility = _pairs([("Facility", rng.choice(("Purchase of flat", "Construction of house", "Balance transfer"))),
                       ("Amount Required", "Rs. " + _inr(amount)),
                       ("Repayment Period", f"{rng.choice((10, 15, 20, 25))} years"),
                       ("Own Contribution", "Rs. " + _inr(round(amount * 0.2)))])
    prop = _pairs([("Property Address", f"Flat {rng.randrange(1, 900)}, {co.address}, {p.city} - {p.pin}"),
                   ("Built-up Area", f"{rng.randrange(450, 2400)} sq. ft."),
                   ("Agreement Value", "Rs. " + _inr(round(amount * 1.25)))])
    return (f"<h1>{escape(p.bank)}</h1><h2>Application Form – Housing Finance</h2>"
            f"<h2>Applicant</h2>{party(p)}<h2>Co-applicant</h2>{party(co)}"
            f"<h2>Facility Requested</h2>{facility}<h2>Details of Property</h2>{prop}<h2>Declaration</h2>"
            "<p>We confirm that the particulars furnished are true and that the property is free from "
            "encumbrance to the best of our knowledge.</p>"
            "<p>Signature of Applicant: ____________ &nbsp; Signature of Co-applicant: ____________</p>")


def _plain(builder):
    return lambda rng, options: builder(rng)


for _name, _type, _kind, _builder in (
        ("bank_b", DocType.BANK_STATEMENT, "bank_statement", _bank_b),
        ("card_a", DocType.CREDIT_CARD_STATEMENT, "card_statement", _card_a),
        ("card_b", DocType.CREDIT_CARD_STATEMENT, "card_statement", _card_b),
        ("slip_a", DocType.SALARY_SLIP, "salary_slip", _slip_a),
        ("slip_b", DocType.SALARY_SLIP, "salary_slip", _slip_b),
        ("itrv_a", DocType.ITR, "itr", _itrv_a),
        ("itr1_a", DocType.ITR, "itr", _itr1_a),
        ("loan_b", DocType.LOAN_APPLICATION, "loan_application", _loan_b)):
    register(LayoutSpec(_name, frozenset({_type}), _kind, "en", False, "a4"), _plain(_builder))



# ---------------------------------------------------------------- plan 2 layouts

from corpusgen.indic import HI, TA  # noqa: E402

_HAND = frozenset({"handwritten"})
_LONG = frozenset({"min_pages"})


def _applied(options: GenOptions, honours: frozenset[str]) -> frozenset[str]:
    done = set()
    if "handwritten" in honours and options.handwritten:
        done.add("handwritten")
    if "min_pages" in honours and options.min_pages > 1:
        done.add("min_pages")
    return frozenset(done)


def _boxes(label: str, value: str, hand: bool) -> str:
    """A form row with one box per character, as on printed application forms."""
    cells = []
    for ch in value[:24].upper():
        inner = escape(ch)
        if hand and ch.strip():
            inner = f'<span class="hand">{inner}</span>'
        cells.append(f"<td>{inner}</td>")
    return f"<tr><td><b>{escape(label)}</b></td>{''.join(cells)}</tr>"


def _box_table(rows: list[tuple[str, str]], hand: bool) -> str:
    return "<table>" + "".join(_boxes(k, v, hand) for k, v in rows) + "</table>"


def _bank_a_long(rng: random.Random, options: GenOptions):
    return _bank_a(rng, options), _applied(options, _LONG)


def _bank_c(rng: random.Random, options: GenOptions):
    """Passbook pages: printed by a branch passbook printer."""
    p = make_person(rng)
    start, end = _period(rng)
    opening = round(rng.uniform(1000, 90000), 2)
    rows, _ = _bank_transactions(rng, start, end, opening, _rows_for(options))
    body = [[r[0], r[1][:22], r[2], r[3], r[4], r[5]] for r in rows]
    return (f"<h1>{escape(p.bank)}</h1><h2>Pass Book</h2>"
            f"<p>Savings Bank Account No. {p.account_no} &nbsp; CIF {_ref(rng, 9)}</p>"
            f"<p>{escape(p.name)}, {escape(p.city)}</p>"
            f"<p>Brought forward: {_inr(opening)}</p>"
            + _rows(body, ["Date", "Particulars", "Chq No", "Withdrawals", "Deposits", "Balance"])
            + "<p>Get your passbook updated regularly.</p>"), _applied(options, _LONG)


def _bank_d(rng: random.Random, options: GenOptions):
    """Bilingual header, Hindi and English, as public sector banks print."""
    p = make_person(rng)
    start, end = _period(rng)
    opening = round(rng.uniform(2000, 250000), 2)
    rows, closing = _bank_transactions(rng, start, end, opening, _rows_for(options))
    head = (f"<h1>{escape(p.bank)}</h1><h2>{HI['statement_of_account']} / Statement of Account</h2>"
            f"<p>{HI['name']} / Name: {escape(p.name)}</p>"
            f"<p>{HI['account_number']} / Account No.: {p.account_no} &nbsp; IFSC: {p.ifsc}</p>"
            f"<p>{HI['branch']} / Branch: {rng.choice(_BRANCHES)}</p>"
            f"<p>{HI['opening_balance']} / Opening Balance: {_inr(opening)}</p>")
    table = _rows([[r[0], r[1], r[3], r[4], r[5]] for r in rows],
                  [f"{HI['date']} / Date", "Description", "Debit", "Credit", "Balance"])
    return head + table + f"<p>{HI['closing_balance']} / Closing Balance: {_inr(closing)}</p>", \
        _applied(options, _LONG)


def _bank_e(rng: random.Random, options: GenOptions):
    """No usual title: a core-banking export with terse column names."""
    p = make_person(rng)
    start, end = _period(rng)
    opening = round(rng.uniform(2000, 250000), 2)
    rows, closing = _bank_transactions(rng, start, end, opening, _rows_for(options))
    table = _rows([[r[0], r[2], r[1], r[3], r[4], r[5]] for r in rows],
                  ["Tran Date", "Chq No", "Remarks", "Withdrawals", "Deposits", "Balance"])
    return (f"<p>{escape(p.bank)} &nbsp;&nbsp; Generated on {_day(end)}</p>"
            f"<p>A/C {p.account_no} &nbsp; {escape(p.name)} &nbsp; IFSC {p.ifsc}</p>"
            f"<p>Period {_day(start)} - {_day(end)}</p>{table}"
            f"<p>Total balance as on {_day(end)}: {_inr(closing)}</p>"), _applied(options, _LONG)


def _card_rows(rng: random.Random, start: date, end: date, options: GenOptions):
    rows, total = _card_transactions(rng, start, end)
    extra = _rows_for(options)
    while len(rows) < extra:
        more, _ = _card_transactions(rng, start, end)
        rows += more
    return rows, total


def _card_c(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 20))
    end = start + timedelta(days=30)
    rows, total = _card_rows(rng, start, end, options)
    limit = rng.choice((60000, 90000, 125000, 250000))
    summary = _pairs([("Card Account No.", p.card_no_masked), ("Statement Period", f"{_day(start)} to {_day(end)}"),
                      ("Payment Due Date", _day(end + timedelta(days=21))), ("Credit Limit", _inr(limit)),
                      ("Cash Limit", _inr(limit * 0.4)), ("Total Amount Due", _inr(total)),
                      ("Minimum Amount Due", _inr(round(total * 0.05, 2)))])
    return (f"<h1>{escape(p.bank)}</h1><h2>Statement of Card Account</h2>"
            f"<p>{escape(p.name)}<br/>{escape(p.address)}, {escape(p.city)} - {p.pin}</p>{summary}"
            + _rows(rows, ["Transaction Date", "Details", "Amount (Rs.)"])
            + "<p>Late payment fee is levied if the Minimum Amount Due is not paid by the due date.</p>"), \
        _applied(options, _LONG)


def _card_d(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 20))
    end = start + timedelta(days=30)
    rows, total = _card_rows(rng, start, end, options)
    opening_points, earned = rng.randrange(0, 40000), rng.randrange(50, 4000)
    rewards = _rows([[str(opening_points), str(earned), str(rng.randrange(0, 500)),
                      str(opening_points + earned)]],
                    ["Opening Points", "Earned", "Redeemed", "Closing Points"])
    return (f"<h1>{escape(p.bank)}</h1><h2>Card Statement</h2>"
            f"<p>{escape(p.name)} &nbsp; Card No. {p.card_no_masked}</p>"
            f"<p>Statement Date {_day(end)} &nbsp; Payment Due Date {_day(end + timedelta(days=20))}</p>"
            f"<p>Total Dues Rs. {_inr(total)} &nbsp; Minimum Due Rs. {_inr(round(total * 0.05, 2))}</p>"
            f"<h2>Reward Points Summary</h2>{rewards}" + _rows(rows, ["Date", "Merchant", "Amount"])
            + "<p>Reward points expire 36 months after they are earned.</p>"), _applied(options, _LONG)


def _card_e(rng: random.Random, options: GenOptions):
    """No usual title: a billing summary page."""
    p = make_person(rng)
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), rng.randrange(1, 20))
    end = start + timedelta(days=30)
    rows, total = _card_rows(rng, start, end, options)
    return (f"<h1>{escape(p.bank)}</h1><h2>Billing Summary</h2>"
            f"<p>{escape(p.name)} &nbsp; xx{p.card_no_masked[-4:]}</p>"
            + _rows([[_day(end), _inr(total), _inr(round(total * 0.05, 2)), _day(end + timedelta(days=15))]],
                    ["Bill Date", "Amount Payable", "Least Payable", "Pay Before"])
            + _rows(rows, ["Date", "Description", "Rs."])
            + "<p>Pay the full amount to avoid finance charges.</p>"), _applied(options, _LONG)


def _slip_c(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    month, year = rng.choice(_MONTHS), rng.randrange(2019, 2026)
    basic, hra, special, pf, pt, tax, gross, net = _slip_amounts(rng)
    grid = _rows([["Employee Name", p.name, "Employee No.", "EMP" + _ref(rng, 4)],
                  ["Designation", rng.choice(_DESIGNATIONS), "PAN", p.pan],
                  ["Bank Account", p.account_no, "Month", f"{month} {year}"],
                  ["Basic", _inr(basic), "PF", _inr(pf)], ["HRA", _inr(hra), "Professional Tax", _inr(pt)],
                  ["Conveyance & Special", _inr(special), "TDS", _inr(tax)],
                  ["Gross Salary", _inr(gross), "Net Salary", _inr(net)]], ["", "", "", ""])
    return (f"<h1>{escape(p.employer)}</h1><h2>Salary Slip - {month} {year}</h2>{grid}"
            f"<p>Net Salary in words: Rupees {_in_words(net)} Only</p>")


def _slip_d(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    month, year = rng.choice(_MONTHS), rng.randrange(2019, 2026)
    basic, hra, special, pf, pt, tax, gross, net = _slip_amounts(rng)
    pay = _rows([["Basic", _inr(basic), "PF", _inr(pf)], ["HRA", _inr(hra), "PT", _inr(pt)],
                 ["DA", _inr(special), "TDS", _inr(tax)]],
                [f"{HI['earnings']} / Earnings", "Rs.", f"{HI['deductions']} / Deductions", "Rs."])
    return (f"<h1>{escape(p.employer)}</h1><h2>{HI['pay_slip']} / Pay Slip</h2>"
            f"<p>{month} {year}</p><p>{HI['name']} / Name: {escape(p.name)} &nbsp; PAN: {p.pan}</p>{pay}"
            f"<p>{HI['net_pay']} / Net Pay: Rs. {_inr(net)}</p>")


def _slip_e(rng: random.Random, options: GenOptions):
    """No usual title: an earnings and deductions statement."""
    p = make_person(rng)
    month, year = rng.choice(_MONTHS), rng.randrange(2019, 2026)
    basic, hra, special, pf, pt, tax, gross, net = _slip_amounts(rng)
    return (f"<h1>{escape(p.employer)}</h1><h2>Earnings &amp; Deductions Statement</h2>"
            f"<p>Period: {month} {year} &nbsp; Staff No. {_ref(rng, 5)} &nbsp; {escape(p.name)}</p>"
            + _rows([["Basic Salary", _inr(basic)], ["Rent Allowance", _inr(hra)], ["Other Allowance", _inr(special)],
                     ["Employee PF", "-" + _inr(pf)], ["Profession Tax", "-" + _inr(pt)],
                     ["Tax Deducted", "-" + _inr(tax)], ["Amount Credited", _inr(net)]], ["Head", "Amount"])
            + f"<p>Credited to account {p.account_no}.</p>")


def _itr4_a(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    ay = _assessment_year(rng)
    turnover = rng.randrange(10, 190) * 100000
    presumptive = round(turnover * rng.choice((0.06, 0.08)))
    general = _pairs([("PAN", p.pan), ("Name", p.name), ("Aadhaar Number", p.aadhaar),
                      ("Address", f"{p.address}, {p.city} - {p.pin}"), ("Filed u/s", "139(1)"),
                      ("Nature of Business", rng.choice(("Retail trade", "Tailoring", "Repair services")))])
    income = _rows([["E1", "Gross Turnover or Gross Receipts", _inr(turnover)],
                    ["E2", "Presumptive Income under section 44AD", _inr(presumptive)],
                    ["E3", "Gross Total Income", _inr(presumptive)]], ["", "PART B", "Rs."])
    return ("<h1>FORM ITR-4 SUGAM</h1><p>INDIAN INCOME TAX RETURN</p>"
            "<p>[For Individuals, HUFs and Firms (other than LLP) being a resident having total income upto "
            "Rs.50 lakh and having income from business or profession computed under sections 44AD, 44ADA or 44AE]</p>"
            f"<p><b>Assessment Year {ay}</b></p><h2>PART A GENERAL INFORMATION</h2>{general}{income}")


def _itr_comp_a(rng: random.Random, options: GenOptions):
    """A tax practitioner's computation of total income, filed with the return."""
    p = make_person(rng)
    ay = _assessment_year(rng)
    salary = rng.randrange(300, 3000) * 1000
    lines = [["Income from Salary", "", _inr(salary)], ["Less: Standard Deduction u/s 16(ia)", "", "50,000.00"],
             ["Income from House Property", "", "0.00"], ["Income from Other Sources", "", _inr(rng.randrange(0, 90000))]]
    while len(lines) < max(12, _rows_for(options)):
        month = _MONTHS[len(lines) % 12]
        lines.append([f"Interest on deposits - {month}", _inr(rng.randrange(100, 9000)), ""])
    table = _rows(lines, ["Particulars", "Rs.", "Rs."])
    return (f"<h1>Computation of Total Income</h1><p>Name: {escape(p.name)} &nbsp; PAN: {p.pan}</p>"
            f"<p>Assessment Year {ay} &nbsp; Status: Individual &nbsp; Residential Status: Resident</p>{table}"
            f"<p>Tax on total income as per the return filed under section 139(1).</p>"), _applied(options, _LONG)


def _itrv_b(rng: random.Random, options: GenOptions):
    """The older ITR-V: income tax return verification form."""
    p = make_person(rng)
    ay = _assessment_year(rng)
    income = rng.randrange(300, 2500) * 1000
    tax = round(income * rng.choice((0.0, 0.05, 0.1)))
    return ("<h1>ITR-V</h1><h2>INCOME TAX RETURN VERIFICATION FORM</h2>"
            "<p>[Where the data of the Return of Income has been transmitted electronically without digital signature]</p>"
            f"<p>Assessment Year {ay}</p>"
            + _pairs([("Name", p.name), ("PAN", p.pan), ("Flat/Door/Block No", p.address), ("Town/City", p.city),
                      ("Form No. which has been electronically transmitted", "ITR-1"),
                      ("Gross Total Income", _inr(income)), ("Net Tax Payable", _inr(tax)),
                      ("E-filing Acknowledgement Number", _ref(rng, 15))])
            + f"<p>I, {escape(p.name)}, son/daughter of the above, solemnly declare that the information "
              "given in the return is correct and complete.</p>")


def _loan_c(rng: random.Random, options: GenOptions):
    """Gold loan, bilingual Hindi and English."""
    hand = options.handwritten
    p = make_person(rng)
    grams = rng.randrange(5, 200)
    details = _pairs([(f"{HI['name']} / Name", p.name), (f"{HI['address']} / Address", f"{p.address}, {p.city}"),
                      ("Mobile", p.phone), ("Gross weight of ornaments (g)", str(grams)),
                      (f"{HI['loan_amount']} / Loan Amount", "Rs. " + _inr(grams * rng.randrange(3000, 5000)))],
                     hand=hand)
    return (f"<h1>{escape(p.bank)}</h1><h2>{HI['gold_loan_application']} / Gold Loan Application Form</h2>"
            f"{details}<h2>{HI['declaration']} / Declaration</h2><p>{HI['declaration_body']}</p>"
            f"<p>{HI['signature']} / Signature: ____________</p>"), _applied(options, _HAND)


def _loan_d(rng: random.Random, options: GenOptions):
    """Vehicle loan with one box per character, filled by hand."""
    hand = options.handwritten
    p = make_person(rng)
    rows = [("Name", p.name), ("Date of Birth", _day(p.dob)), ("PAN", p.pan), ("Mobile", p.phone),
            ("City", p.city), ("Vehicle", rng.choice(("Two Wheeler", "Car", "Tractor"))),
            ("Ex-showroom Price", _inr(rng.randrange(60, 1500) * 1000)),
            ("Loan Amount Sought", _inr(rng.randrange(50, 1200) * 1000))]
    return (f"<h1>{escape(p.bank)}</h1><h2>Application for Vehicle Loan</h2>"
            "<p>Please fill in BLOCK LETTERS, one letter per box.</p>" + _box_table(rows, hand)
            + "<p>Applicant's signature: ____________</p>"), _applied(options, _HAND)


def _loan_e(rng: random.Random, options: GenOptions):
    """MSME credit facility request, Tamil and English."""
    p = make_person(rng)
    amount = rng.randrange(5, 200) * 100000
    return (f"<h1>{escape(p.bank)}</h1><h2>{TA['loan_application']} / MSME Credit Facility Request</h2>"
            + _pairs([(f"{TA['name']} / Name of Unit", p.employer), (f"{TA['address']} / Address", p.address),
                      ("Udyam Registration No.", f"UDYAM-TN-{rng.randrange(10, 38):02d}-{_ref(rng, 7)}"),
                      (f"{TA['loan_amount']} / Amount Requested", "Rs. " + _inr(amount)),
                      ("Purpose", rng.choice(("Working capital", "Machinery purchase", "Shed construction")))])
            + f"<h2>{TA['declaration']} / Declaration</h2><p>{TA['declaration_body']}</p>")


def _ccapp_a(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    return (f"<h1>{escape(p.bank)}</h1><h2>Credit Card Application Form</h2>"
            + _pairs([("Name to appear on card", p.name.upper()[:22]), ("Date of Birth", _day(p.dob)),
                      ("PAN", p.pan), ("Residential Address", f"{p.address}, {p.city} - {p.pin}"),
                      ("Employer", p.employer), ("Annual Income", "Rs. " + _inr(rng.randrange(3, 40) * 100000)),
                      ("Card Variant", rng.choice(("Classic", "Gold", "Platinum", "Signature")))])
            + "<h2>Declaration</h2><p>I request the bank to issue me a credit card and agree to the "
              "Most Important Terms and Conditions.</p>")


def _ccapp_b(rng: random.Random, options: GenOptions):
    """No usual title: a short card request."""
    p = make_person(rng)
    return (f"<h1>{escape(p.bank)} Cards</h1><h2>Card Request</h2>"
            f"<p>I would like to apply for a {rng.choice(('Rewards', 'Travel', 'Fuel', 'Shopping'))} card.</p>"
            + _pairs([("Full Name", p.name), ("Mobile", p.phone), ("PAN", p.pan),
                      ("Monthly Income", "Rs. " + _inr(rng.randrange(25, 300) * 1000)),
                      ("Preferred credit limit", "Rs. " + _inr(rng.randrange(1, 10) * 50000))])
            + "<p>Joining fee and annual fee as per the schedule of charges.</p>")


def _ccapp_c(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    return (f"<h1>{escape(p.bank)}</h1><h2>{HI['credit_card_application']} / Credit Card Application</h2>"
            + _pairs([(f"{HI['name']} / Name", p.name), (f"{HI['date_of_birth']} / Date of Birth", _day(p.dob)),
                      (f"{HI['address']} / Address", f"{p.address}, {p.city}"), ("PAN", p.pan),
                      ("Annual Income", "Rs. " + _inr(rng.randrange(3, 30) * 100000))])
            + f"<p>{HI['declaration_body']}</p>")


def _ccapp_d(rng: random.Random, options: GenOptions):
    hand = options.handwritten
    p = make_person(rng)
    rows = [("Name", p.name), ("Date of Birth", _day(p.dob)), ("PAN", p.pan), ("Mobile", p.phone),
            ("Employer", p.employer), ("Annual Income", _inr(rng.randrange(3, 30) * 100000))]
    return (f"<h1>{escape(p.bank)}</h1><h2>Application for Credit Card</h2>"
            "<p>Fill in CAPITAL letters.</p>" + _box_table(rows, hand)
            + "<p>Signature of applicant: ____________</p>"), _applied(options, _HAND)


def _ccapp_e(rng: random.Random, options: GenOptions):
    """Add-on card request from an existing cardholder."""
    p, family = make_person(rng), make_person(rng)
    return (f"<h1>{escape(p.bank)}</h1><h2>Add-on Card Request</h2>"
            + _pairs([("Primary Cardholder", p.name), ("Primary Card No.", p.card_no_masked),
                      ("Add-on Applicant", family.name),
                      ("Relationship", rng.choice(("Spouse", "Parent", "Child", "Sibling"))),
                      ("Add-on Applicant Date of Birth", _day(family.dob))])
            + "<p>The primary cardholder is liable for all charges on the add-on card.</p>")


def _loan_a_options(rng: random.Random, options: GenOptions):
    return _loan_a(rng, options), _applied(options, _HAND)


for _name, _type, _kind, _builder, _lang, _held in (
        ("bank_a", DocType.BANK_STATEMENT, "bank_statement", _bank_a_long, "en", False),
        ("bank_c", DocType.BANK_STATEMENT, "bank_statement", _bank_c, "en", False),
        ("bank_d", DocType.BANK_STATEMENT, "bank_statement", _bank_d, "hi+en", False),
        ("bank_e", DocType.BANK_STATEMENT, "bank_statement", _bank_e, "en", True),
        ("card_c", DocType.CREDIT_CARD_STATEMENT, "card_statement", _card_c, "en", False),
        ("card_d", DocType.CREDIT_CARD_STATEMENT, "card_statement", _card_d, "en", False),
        ("card_e", DocType.CREDIT_CARD_STATEMENT, "card_statement", _card_e, "en", True),
        ("slip_c", DocType.SALARY_SLIP, "salary_slip", _slip_c, "en", False),
        ("slip_d", DocType.SALARY_SLIP, "salary_slip", _slip_d, "hi+en", False),
        ("slip_e", DocType.SALARY_SLIP, "salary_slip", _slip_e, "en", True),
        ("itr4_a", DocType.ITR, "itr", _itr4_a, "en", False),
        ("itr_comp_a", DocType.ITR, "itr", _itr_comp_a, "en", False),
        ("itrv_b", DocType.ITR, "itr", _itrv_b, "en", True),
        ("loan_a", DocType.LOAN_APPLICATION, "loan_application", _loan_a_options, "en", False),
        ("loan_c", DocType.LOAN_APPLICATION, "loan_application", _loan_c, "hi+en", False),
        ("loan_d", DocType.LOAN_APPLICATION, "loan_application", _loan_d, "en", False),
        ("loan_e", DocType.LOAN_APPLICATION, "loan_application", _loan_e, "ta+en", True),
        ("ccapp_a", DocType.CREDIT_CARD_APPLICATION, "card_application", _ccapp_a, "en", False),
        ("ccapp_b", DocType.CREDIT_CARD_APPLICATION, "card_application", _ccapp_b, "en", False),
        ("ccapp_c", DocType.CREDIT_CARD_APPLICATION, "card_application", _ccapp_c, "hi+en", False),
        ("ccapp_d", DocType.CREDIT_CARD_APPLICATION, "card_application", _ccapp_d, "en", False),
        ("ccapp_e", DocType.CREDIT_CARD_APPLICATION, "card_application", _ccapp_e, "en", True)):
    register(LayoutSpec(_name, frozenset({_type}), _kind, _lang, _held, "a4"), _builder)
