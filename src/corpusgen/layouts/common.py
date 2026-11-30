"""Helpers shared by the layouts: Indian number formats, dates, tables and word lists."""
import random
from datetime import date, timedelta
from html import escape

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December")
_BRANCHES = ("Shivajinagar", "M G Road", "Station Road", "Civil Lines", "Gandhi Chowk",
             "Sector 17", "Anna Nagar", "Park Street")
_DESIGNATIONS = ("Senior Executive", "Assistant Manager", "Software Engineer", "Accounts Officer",
                 "Sales Manager", "Team Lead", "Supervisor", "Analyst")
_BANK_DEBITS = ("UPI/{ref}/Payment", "NEFT-{ref}-Transfer", "ATM WDL {ref}", "IMPS/{ref}/Sent",
                "POS {ref} Purchase", "BILL PAY {ref} Electricity", "ACH D- {ref} EMI")
_BANK_CREDITS = ("NEFT-{ref}-Salary", "CHQ DEP {ref}", "INT.PD: {ref}", "CASH DEP {ref}",
                 "UPI/{ref}/Received", "IMPS/{ref}/Credit")
_CARD_MERCHANTS = ("FUEL STATION", "GROCERY MART", "ONLINE SHOPPING", "FAMILY RESTAURANT",
                   "RAILWAY TICKET", "ELECTRICITY BILL", "MOBILE RECHARGE", "PHARMACY",
                   "DEPARTMENT STORE", "AIR TICKET", "INSURANCE PREMIUM", "BOOK STORE")
_ONES = ("", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
         "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
         "Eighteen", "Nineteen")
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _inr(amount: float) -> str:
    """Formats an amount the Indian way: 12,34,567.50."""
    whole, frac = f"{abs(amount):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if amount < 0 else "") + whole + "." + frac


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return (_TENS[n // 10] + " " + _ONES[n % 10]).strip()


def _in_words(n: int) -> str:
    """Whole rupees in words, Indian system, up to crores."""
    if n == 0:
        return "Zero"
    parts = []
    for size, name in ((10_000_000, "Crore"), (100_000, "Lakh"), (1000, "Thousand"), (100, "Hundred")):
        if n >= size:
            parts.append(f"{_two_digits(n // size)} {name}")
            n %= size
    if n:
        parts.append(_two_digits(n))
    return " ".join(parts)


def _ref(rng: random.Random, n: int = 9) -> str:
    return "".join(rng.choice("0123456789") for _ in range(n))


def _day(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def _period(rng: random.Random) -> tuple[date, date]:
    start = date(rng.randrange(2019, 2026), rng.randrange(1, 13), 1)
    return start, start + timedelta(days=rng.choice((29, 30, 89, 90)))


def _rows(cells: list[list[str]], header: list[str]) -> str:
    head = "<tr>" + "".join(f"<th>{escape(h)}</th>" for h in header) + "</tr>"
    body = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in cells)
    return f"<table>{head}{body}</table>"


def _pairs(pairs: list[tuple[str, str]], hand: bool = False) -> str:
    """A two-column table of labels and values; `hand` writes the values in a handwriting font."""
    def value(v: str) -> str:
        return f'<span class="hand">{escape(v)}</span>' if hand else escape(v)
    return "<table>" + "".join(
        f"<tr><td><b>{escape(k)}</b></td><td>{value(v)}</td></tr>" for k, v in pairs) + "</table>"
