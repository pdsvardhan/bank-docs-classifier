"""Legal family layouts: contracts, property documents and company constitution.

All parties, registrars, sub-registrar offices and companies are fictional.
Long documents grow clause by clause until `min_pages` is reached."""
import random
from datetime import date
from html import escape

from corpusgen.fake import make_person
from corpusgen.indic import HI, MR, TA
from corpusgen.layouts.common import _day, _in_words, _inr, _pairs, _ref, _rows
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register
from docsort.taxonomy import DocType

CLAUSES_PER_PAGE = 14
_LONG = frozenset({"min_pages"})
_STATES = (("Kaveri Pradesh", "KV"), ("Vindhyachal", "VD"), ("Sahyadri State", "SH"), ("Narmada Pradesh", "NP"))

_CONTRACT_CLAUSES = (
    "The parties shall perform their obligations under this agreement in good faith.",
    "Any notice under this agreement shall be in writing and delivered at the addresses given above.",
    "This agreement shall be governed by the laws of India and the courts at {city} shall have jurisdiction.",
    "No amendment to this agreement shall be valid unless it is in writing and signed by both parties.",
    "If any provision of this agreement is held invalid, the remaining provisions shall continue in force.",
    "Neither party shall assign its rights under this agreement without the prior written consent of the other.",
    "The stamp duty and registration charges on this agreement shall be borne by the {payer}.",
    "Any dispute arising out of this agreement shall be referred to a sole arbitrator appointed by mutual consent.",
    "Time shall be of the essence for the payments and obligations set out in this agreement.",
    "The failure of either party to enforce a provision shall not be a waiver of that provision.",
)
_PROPERTY_CLAUSES = (
    "The Vendor declares that the Schedule Property is free from all encumbrances, charges, liens and attachments.",
    "The Vendor has delivered vacant and peaceful possession of the Schedule Property to the Purchaser on this day.",
    "The Vendor shall indemnify the Purchaser against any loss arising from a defect in the Vendor's title.",
    "All taxes, cesses and outgoings on the Schedule Property up to this date have been paid by the Vendor.",
    "The Purchaser may get the Schedule Property mutated in the revenue records in the Purchaser's own name.",
    "The original title documents listed in the annexure have been handed over to the Purchaser.",
    "The market value of the Schedule Property for stamp duty is as assessed by the Sub-Registrar, {city}.",
)
_COMPANY_OBJECTS = (
    "To carry on the business of manufacturing, trading, importing and exporting {goods}.",
    "To acquire land, buildings and machinery required for the business of the Company.",
    "To borrow or raise money on such terms as the Board of Directors may think fit.",
    "To open accounts with banks and to draw, accept and negotiate bills of exchange and cheques.",
    "To enter into partnerships or joint ventures with any person carrying on similar business.",
    "To invest the surplus funds of the Company in such manner as the Board may decide.",
    "To employ staff and to pay salaries, wages, gratuities and pensions.",
)


def _applied(options: GenOptions) -> frozenset[str]:
    return _LONG if options.min_pages > 1 else frozenset()


def _clauses(rng: random.Random, pool: tuple[str, ...], default: int, options: GenOptions, **fill: str) -> str:
    n = max(default, CLAUSES_PER_PAGE * options.min_pages if options.min_pages > 1 else 0)
    items = []
    for i in range(n):
        text = pool[i % len(pool)].format(**fill)
        if i >= len(pool):
            text += f" This is further recorded as item {i + 1} of the schedule of covenants."
        items.append(f"<p>{i + 1}. {escape(text)}</p>")
    return "".join(items)


def _when(rng: random.Random) -> date:
    return date(rng.randrange(2012, 2026), rng.randrange(1, 13), rng.randrange(1, 28))


def _signatures(*who: str) -> str:
    return "".join(f"<p>Signed by {escape(w)}: ____________</p>" for w in who) + \
        "<p>Witness 1: ____________ &nbsp; Witness 2: ____________</p>"


# ------------------------------------------------------------------- contracts

def _rent_agreement(rng, options):
    owner, tenant = make_person(rng), make_person(rng)
    rent = rng.randrange(6, 90) * 1000
    return (f"<h1>Rent Agreement</h1><p>This Rent Agreement is made at {escape(owner.city)} on {_day(_when(rng))} "
            f"between {escape(owner.name)} (the Owner) and {escape(tenant.name)} (the Tenant).</p>"
            f"<p>The Owner lets the premises at {escape(owner.address)}, {escape(owner.city)} to the Tenant for "
            f"eleven months at a monthly rent of Rs. {_inr(rent)} (Rupees {_in_words(rent)} only), with a "
            f"security deposit of Rs. {_inr(rent * 3)}.</p>"
            + _clauses(rng, _CONTRACT_CLAUSES, 8, options, city=owner.city, payer="Tenant")
            + _signatures("the Owner", "the Tenant")), _applied(options)


def _leave_licence(rng, options):
    licensor, licensee = make_person(rng), make_person(rng)
    fee = rng.randrange(8, 80) * 1000
    return (f"<h1>{MR['leave_licence']} / Leave and Licence Agreement</h1><p>{MR['leave_licence_body']}</p>"
            f"<p>This Leave and Licence Agreement is made between {escape(licensor.name)} (the Licensor) and "
            f"{escape(licensee.name)} (the Licensee) for the flat at {escape(licensor.address)}, for a licence fee "
            f"of Rs. {_inr(fee)} per month.</p>"
            + _clauses(rng, _CONTRACT_CLAUSES, 8, options, city=licensor.city, payer="Licensee")
            + _signatures("the Licensor", "the Licensee")), _applied(options)


def _loan_agreement(rng, options):
    borrower = make_person(rng)
    amount = rng.randrange(2, 500) * 100000
    rate = rng.choice(("8.50", "9.25", "10.75", "12.00", "14.50"))
    schedule = _rows([["Sanctioned amount", "Rs. " + _inr(amount)], ["Rate of interest", f"{rate}% per annum"],
                      ["Tenure", f"{rng.choice((36, 60, 120, 180, 240))} months"],
                      ["Security", rng.choice(("Equitable mortgage of the property", "Hypothecation of vehicle",
                                               "Pledge of gold ornaments"))]], ["Term", "Details"])
    return (f"<h1>Loan Agreement</h1><p>This Loan Agreement is executed on {_day(_when(rng))} between "
            f"{escape(borrower.bank)} (the Lender) and {escape(borrower.name)} (the Borrower).</p>{schedule}"
            + _clauses(rng, _CONTRACT_CLAUSES, 10, options, city=borrower.city, payer="Borrower")
            + "<p>The Borrower shall repay the loan in equated monthly instalments as per the repayment schedule.</p>"
            + _signatures("the Borrower", "for the Lender")), _applied(options)


def _power_of_attorney(rng, options):
    principal, agent = make_person(rng), make_person(rng)
    return (f"<h1>General Power of Attorney</h1><p>KNOW ALL MEN BY THESE PRESENTS that I, {escape(principal.name)}, "
            f"residing at {escape(principal.address)}, {escape(principal.city)}, do hereby appoint "
            f"{escape(agent.name)} as my true and lawful attorney to do the following acts on my behalf:</p>"
            + _clauses(rng, ("To manage and look after my property and to collect rents.",
                             "To sign and present documents before any registering authority.",
                             "To appear before any court, tribunal or government office in my name.",
                             "To operate my bank accounts and to sign cheques and withdrawal forms."), 6, options)
            + "<p>I agree to ratify all acts done by my attorney under this power.</p>"
            + _signatures("the Executant")), _applied(options)


def _service_agreement(rng, options):
    client, provider = make_person(rng), make_person(rng)
    fee = rng.randrange(20, 900) * 1000
    return (f"<h1>Service Agreement</h1><p>This agreement is entered into between {escape(client.employer)} "
            f"(the Client) and {escape(provider.employer)} (the Service Provider) on {_day(_when(rng))}.</p>"
            f"<h2>Scope of Services</h2><p>The Service Provider shall provide "
            f"{rng.choice(('housekeeping', 'IT support', 'security', 'payroll processing'))} services at the "
            f"Client's premises for a monthly fee of Rs. {_inr(fee)}.</p>"
            + _clauses(rng, _CONTRACT_CLAUSES, 8, options, city=client.city, payer="Client")
            + _signatures("for the Client", "for the Service Provider")), _applied(options)


# ------------------------------------------------------------------- property

def _schedule(p, rng) -> str:
    return _pairs([("Survey No.", f"{rng.randrange(1, 900)}/{rng.randrange(1, 9)}"),
                   ("Plot / Flat", f"{rng.randrange(1, 400)}"), ("Area", f"{rng.randrange(400, 4000)} sq. ft."),
                   ("Village / Locality", p.city), ("Boundaries", "East: road; West: plot; North: plot; South: lane")])


def _sale_deed_en(rng, options):
    vendor, buyer = make_person(rng), make_person(rng)
    price = rng.randrange(10, 400) * 100000
    return (f"<h1>Sale Deed</h1><p>THIS DEED OF SALE is made and executed at {escape(vendor.city)} on "
            f"{_day(_when(rng))} by {escape(vendor.name)} (the Vendor) in favour of {escape(buyer.name)} "
            f"(the Purchaser), for a total sale consideration of Rs. {_inr(price)} "
            f"(Rupees {_in_words(price)} only), received in full.</p>"
            f"<h2>Schedule of Property</h2>{_schedule(vendor, rng)}"
            + _clauses(rng, _PROPERTY_CLAUSES, 7, options, city=vendor.city)
            + f"<p>Registered at the office of the Sub-Registrar, {escape(vendor.city)}, as Document No. "
              f"{rng.randrange(100, 9999)}/{_when(rng).year}.</p>" + _signatures("the Vendor", "the Purchaser")), \
        _applied(options)


def _deed_in(table: dict[str, str], rng, options):
    vendor, buyer = make_person(rng), make_person(rng)
    price = rng.randrange(10, 400) * 100000
    body = "".join(f"<p>{table['sale_deed_body']}</p>" for _ in range(max(3, 4 * options.min_pages)))
    rows = _rows([[table["seller"], vendor.name], [table["buyer"], buyer.name],
                  [table["sale_price"], _inr(price)], [table["date"], _day(_when(rng))]], ["", ""])
    return (f"<h1>{table['sale_deed']}</h1>{rows}<h2>{table['property_details']}</h2>"
            f"<p>{rng.randrange(1, 900)}/{rng.randrange(1, 9)} - {rng.randrange(400, 4000)}</p>{body}"
            f"<p>{table['witness']} 1: ____________</p><p>{table['witness']} 2: ____________</p>"), _applied(options)


def _sale_deed_hi(rng, options):
    return _deed_in(HI, rng, options)


def _sale_deed_mr(rng, options):
    return _deed_in(MR, rng, options)


def _sale_deed_ta(rng, options):
    return _deed_in(TA, rng, options)


def _agreement_to_sell(rng, options):
    seller, buyer = make_person(rng), make_person(rng)
    price = rng.randrange(10, 400) * 100000
    advance = round(price * rng.choice((0.1, 0.2, 0.25)))
    return (f"<h1>Agreement to Sell</h1><p>This Agreement to Sell is made on {_day(_when(rng))} between "
            f"{escape(seller.name)} (the Seller) and {escape(buyer.name)} (the Buyer). The Seller agrees to sell "
            f"the property described below for Rs. {_inr(price)}, of which Rs. {_inr(advance)} has been paid as "
            f"earnest money, the balance to be paid at the time of registration of the sale deed.</p>"
            f"{_schedule(seller, rng)}" + _clauses(rng, _PROPERTY_CLAUSES, 6, options, city=seller.city)
            + _signatures("the Seller", "the Buyer")), _applied(options)


def _valuation_report(rng, options):
    owner, valuer = make_person(rng), make_person(rng)
    land = rng.randrange(5, 300) * 100000
    building = rng.randrange(5, 200) * 100000
    table = _rows([["Land", _inr(land)], ["Building", _inr(building)], ["Fair Market Value", _inr(land + building)],
                   ["Realisable Value (90%)", _inr(round((land + building) * 0.9))],
                   ["Distress Value (75%)", _inr(round((land + building) * 0.75))]], ["Component", "Rs."])
    return (f"<h1>Valuation Report</h1><p>Report on the valuation of immovable property, prepared for "
            f"{escape(owner.bank)}, {escape(owner.city)} branch.</p>"
            + _pairs([("Owner", owner.name), ("Property Address", f"{owner.address}, {owner.city}"),
                      ("Date of Inspection", _day(_when(rng))), ("Approved Valuer", valuer.name),
                      ("Registration No. of Valuer", f"IBBI/RV/{_ref(rng, 2)}/{_ref(rng, 4)}/{_ref(rng, 5)}")])
            + table + "<p>I hereby certify that the above valuation is fair and that I have no interest in the "
                      "property.</p><p>Signature of Valuer: ____________</p>")


def _title_report(rng, options):
    owner, advocate = make_person(rng), make_person(rng)
    years = rng.choice((13, 30))
    return (f"<h1>Report on Title</h1><p>To the Branch Manager, {escape(owner.bank)}, {escape(owner.city)}.</p>"
            f"<p>I have examined the documents of title of the property belonging to {escape(owner.name)} for "
            f"a period of {years} years and the encumbrance certificate issued by the Sub-Registrar.</p>"
            + _rows([[str(i + 1), f"Sale deed dated {_day(_when(rng))}", "Original"] for i in range(5)],
                    ["S. No.", "Document", "Original / Copy"])
            + "<p>I certify that the owner has a clear and marketable title to the property and that the "
              "bank may create a valid mortgage over it.</p>"
              f"<p>{escape(advocate.name)}, Advocate</p>")


def _mortgage_deed(rng, options):
    mortgagor = make_person(rng)
    amount = rng.randrange(5, 300) * 100000
    return (f"<h1>Memorandum of Deposit of Title Deeds</h1><p>Equitable mortgage by deposit of title deeds. "
            f"{escape(mortgagor.name)} (the Mortgagor) has deposited the title deeds of the property described "
            f"below with {escape(mortgagor.bank)} (the Mortgagee) as security for a loan of Rs. {_inr(amount)}.</p>"
            f"{_schedule(mortgagor, rng)}" + _clauses(rng, _PROPERTY_CLAUSES, 5, options, city=mortgagor.city)
            + _signatures("the Mortgagor", "for the Mortgagee")), _applied(options)


# ------------------------------------------------------------------- company

def _company(rng):
    p = make_person(rng)
    state, code = rng.choice(_STATES)
    year = rng.randrange(1998, 2025)
    kind = rng.choice((("PTC", "Private Limited"), ("PLC", "Limited")))
    cin = (f"{rng.choice('UL')}{rng.randrange(10000, 99999)}{code}{year}{kind[0]}{rng.randrange(0, 999999):06d}")
    name = p.employer.split(" Pvt")[0].split(" Limited")[0].split(" Ltd")[0] + " " + kind[1]
    return p, state, year, cin, name


def _coi(rng, options):
    p, state, year, cin, name = _company(rng)
    return (f"<h1>Certificate of Incorporation</h1><p>Government of India, Ministry of Corporate Affairs</p>"
            f"<p>Registrar of Companies, {escape(state)}</p>"
            f"<p>I hereby certify that {escape(name.upper())} is incorporated on this {_day(date(year, rng.randrange(1, 13), rng.randrange(1, 28)))} "
            "under the Companies Act, 2013 and that the company is limited by shares.</p>"
            f"<p>The Corporate Identity Number of the company is {cin}.</p>"
            f"<p>The Permanent Account Number (PAN) of the company is {p.pan[:3]}C{name[0]}{p.pan[5:]}.</p>"
            f"<p>Given under my hand at {escape(p.city)}.</p><p>Registrar of Companies</p>")


def _moa(rng, options):
    p, state, year, cin, name = _company(rng)
    capital = rng.randrange(1, 500) * 100000
    goods = rng.choice(("textiles", "agricultural produce", "software", "engineering goods", "pharmaceuticals"))
    return (f"<h1>Memorandum of Association</h1><p>of {escape(name.upper())}</p>"
            f"<p>I. The name of the company is {escape(name)}.</p>"
            f"<p>II. The registered office of the company will be situated in the State of {escape(state)}.</p>"
            "<p>III. The objects to be pursued by the company on its incorporation are:</p>"
            + _clauses(rng, _COMPANY_OBJECTS, 7, options, goods=goods)
            + "<p>IV. The liability of the members is limited.</p>"
            f"<p>V. The authorised share capital of the company is Rs. {_inr(capital)} divided into "
            f"{capital // 10} equity shares of Rs. 10 each.</p>"
            "<p>We, the subscribers to this Memorandum of Association, desire to be formed into a company.</p>"
            + _rows([[make_person(rng).name, str(rng.randrange(1000, 50000))] for _ in range(2)],
                    ["Subscriber", "Shares taken"])), _applied(options)


def _aoa(rng, options):
    p, state, year, cin, name = _company(rng)
    articles = ("The regulations in Table F of Schedule I to the Companies Act, 2013 shall apply to the company.",
                "The shares of the company shall be under the control of the Board of Directors.",
                "The number of directors shall not be less than two and not more than fifteen.",
                "The quorum for a meeting of the Board shall be one third of its total strength or two directors.",
                "The Board may borrow money for the purposes of the company on the security of its assets.",
                "The seal of the company shall be used only by the authority of the Board.")
    return (f"<h1>Articles of Association</h1><p>of {escape(name.upper())}</p>"
            + _clauses(rng, articles, 8, options)), _applied(options)


def _board_resolution(rng, options):
    p, state, year, cin, name = _company(rng)
    director = make_person(rng)
    when = _when(rng)
    return (f"<h1>{escape(name.upper())}</h1><p>CIN: {cin}</p>"
            "<h2>Certified true copy of the resolution passed at the meeting of the Board of Directors</h2>"
            f"<p>held on {_day(when)} at the registered office of the company.</p>"
            f"<p>RESOLVED THAT the company do open a current account with {escape(p.bank)}, {escape(p.city)} "
            f"branch, and that {escape(director.name)}, Director, be and is hereby authorised to sign cheques, "
            "applications and other documents for the operation of the account.</p>"
            "<p>RESOLVED FURTHER THAT a certified copy of this resolution be given to the bank.</p>"
            "<p>For and on behalf of the Board of Directors</p><p>Director: ____________</p>")


def _partnership_deed(rng, options):
    partners = [make_person(rng) for _ in range(rng.randrange(2, 4))]
    firm = partners[0].employer.split(" ")[0] + " " + rng.choice(("Traders", "Enterprises", "Associates"))
    return (f"<h1>Deed of Partnership</h1><p>This deed of partnership is made on {_day(_when(rng))} between "
            + ", ".join(escape(p.name) for p in partners)
            + f", who agree to carry on business in partnership under the name M/s {escape(firm)}.</p>"
            + _rows([[p.name, f"{round(100 / len(partners))}%"] for p in partners], ["Partner", "Share of profit"])
            + _clauses(rng, _CONTRACT_CLAUSES, 6, options, city=partners[0].city, payer="firm")
            + _signatures(*(p.name for p in partners))), _applied(options)


for _name, _type, _kind, _builder, _lang, _held in (
        ("rent_agreement", DocType.LEGAL_CONTRACT, "rent_agreement", _rent_agreement, "en", False),
        ("leave_licence", DocType.LEGAL_CONTRACT, "rent_agreement", _leave_licence, "mr+en", False),
        ("loan_agreement", DocType.LEGAL_CONTRACT, "loan_agreement", _loan_agreement, "en", False),
        ("power_of_attorney", DocType.LEGAL_CONTRACT, "power_of_attorney", _power_of_attorney, "en", False),
        ("service_agreement", DocType.LEGAL_CONTRACT, "service_agreement", _service_agreement, "en", True),
        ("sale_deed_en", DocType.PROPERTY_COLLATERAL, "sale_deed", _sale_deed_en, "en", False),
        ("sale_deed_hi", DocType.PROPERTY_COLLATERAL, "sale_deed", _sale_deed_hi, "hi", False),
        ("sale_deed_mr", DocType.PROPERTY_COLLATERAL, "sale_deed", _sale_deed_mr, "mr", False),
        ("sale_deed_ta", DocType.PROPERTY_COLLATERAL, "sale_deed", _sale_deed_ta, "ta", False),
        ("agreement_to_sell", DocType.PROPERTY_COLLATERAL, "agreement_to_sell", _agreement_to_sell, "en", False),
        ("valuation_report", DocType.PROPERTY_COLLATERAL, "valuation_report", _valuation_report, "en", False),
        ("title_report", DocType.PROPERTY_COLLATERAL, "title_report", _title_report, "en", True),
        ("mortgage_deed", DocType.PROPERTY_COLLATERAL, "mortgage_deed", _mortgage_deed, "en", False),
        ("coi", DocType.COMPANY_CONSTITUTION, "certificate_of_incorporation", _coi, "en", False),
        ("moa", DocType.COMPANY_CONSTITUTION, "moa", _moa, "en", False),
        ("aoa", DocType.COMPANY_CONSTITUTION, "aoa", _aoa, "en", False),
        ("board_resolution", DocType.COMPANY_CONSTITUTION, "board_resolution", _board_resolution, "en", False),
        ("partnership_deed", DocType.COMPANY_CONSTITUTION, "partnership_deed", _partnership_deed, "en", True)):
    register(LayoutSpec(_name, frozenset({_type}), _kind, _lang, _held, "a4"), _builder)
