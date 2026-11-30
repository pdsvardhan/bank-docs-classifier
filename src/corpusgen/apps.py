"""Customer applications: who submitted which documents, and where the files landed.

Files are generated as applications, not one by one (design section 8). Each
application has an identity proof, an address proof and supporting documents,
and lands in one of three places: an application folder (with upload context),
a scanner batch, or a flat upload area."""
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal

from docsort.taxonomy import DocType

T = DocType
Place = Literal["folder", "scanner", "flat"]

IDENTITY_SHARES = {"pan": 0.60, "aadhaar": 0.25, "passport": 0.08, "driving_licence": 0.07}
ADDRESS_SHARES = {"aadhaar": 0.55, "voter_id": 0.23, "driving_licence": 0.12, "passport": 0.10}
PLACE_SHARES = {"folder": 0.50, "scanner": 0.30, "flat": 0.20}
SAME_DOC_BOTH_ROLES = 0.01          # the same Aadhaar submitted as identity and as address
_FIRST = datetime(2019, 1, 1, tzinfo=timezone.utc)
_SPAN = int((datetime(2026, 1, 1, tzinfo=timezone.utc) - _FIRST).total_seconds())
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def _draw(shares: dict[str, float], rng: random.Random) -> str:
    return rng.choices(list(shares), weights=list(shares.values()))[0]


def _address_weights(iterations: int = 200) -> dict[str, float]:
    """Weights for drawing the address proof among kinds other than the identity proof's,
    solved so the address shares overall still match ADDRESS_SHARES."""
    weights = dict(ADDRESS_SHARES)
    for _ in range(iterations):
        got = {k: 0.0 for k in weights}
        for identity, p in IDENTITY_SHARES.items():
            others = {k: w for k, w in weights.items() if k != identity}
            total = sum(others.values())
            for k, w in others.items():
                got[k] += p * w / total
        weights = {k: w * ADDRESS_SHARES[k] / got[k] for k, w in weights.items()}
    return weights


_ADDRESS_WEIGHTS = _address_weights()


@dataclass
class Application:
    app_id: str
    identity_kind: str
    address_kind: str
    place: Place
    when: datetime
    same_doc_both_roles: bool = False
    batch: int = 0
    scans: list[int] = field(default_factory=list)

    def upload_time(self, rng: random.Random) -> datetime:
        return self.when + timedelta(seconds=rng.randrange(30 * 60))


def make_applications(n: int, rng: random.Random) -> list[Application]:
    apps: list[Application] = []
    for i in range(n):
        identity = _draw(IDENTITY_SHARES, rng)
        both = identity == "aadhaar" and rng.random() < SAME_DOC_BOTH_ROLES / IDENTITY_SHARES["aadhaar"]
        if both:
            address = "aadhaar"
        else:
            address = _draw({k: w for k, w in _ADDRESS_WEIGHTS.items() if k != identity}, rng)
        when = _FIRST + timedelta(seconds=rng.randrange(_SPAN))
        apps.append(Application(f"APP{i + 1:05d}", identity, address, _draw(PLACE_SHARES, rng), when, both,
                                batch=rng.randrange(1, 60)))
    return apps


def place_key(app: Application, file_name: str, extension: str, rng: random.Random) -> str:
    """Where a file of this application lands. Scanner batches rename every file."""
    if app.place == "folder":
        return f"applications/{app.app_id}/{file_name}"
    if app.place == "scanner":
        number = rng.randrange(1, 10000)
        return f"scans/{app.when:%Y-%m-%d}/batch_{app.batch:02d}/SCN_{number:04d}{extension}"
    return f"uploads/{app.when:%Y}/{app.when:%m}/{file_name}"


# Informative file names, by kind; {n} a number, {mon} a month, {yy} a year.
_BY_KIND: dict[str, tuple[str, ...]] = {
    "bank_statement": ("bank_statement_{n}", "stmt_{mon}{yy}", "account statement {n}", "passbook_{n}"),
    "card_statement": ("cc_statement_{n}", "card_bill_{mon}", "credit card stmt {mon}{yy}"),
    "salary_slip": ("salary_slip_{mon}", "payslip_{n}", "pay slip {mon} 20{yy}"),
    "itr": ("itr_ack_{yy}", "ITR-V_20{yy}", "income tax return {n}"),
    "loan_application": ("loan_form_{n}", "loan application {n}", "home loan application form"),
    "card_application": ("cc_application_{n}", "credit card form", "card_apply_{n}"),
    "rent_agreement": ("rent_agreement_{n}", "lease agreement", "leave_licence_{yy}"),
    "loan_agreement": ("loan_agreement_{n}", "sanction_and_agreement"),
    "power_of_attorney": ("POA_{n}", "power of attorney"),
    "service_agreement": ("service_agreement_{n}", "contract_{n}"),
    "sale_deed": ("sale_deed_{n}", "registered sale deed", "property_deed_{yy}"),
    "agreement_to_sell": ("agreement_to_sell_{n}", "ATS_{n}"),
    "valuation_report": ("valuation_report_{n}", "property valuation"),
    "title_report": ("title_report_{n}", "legal_scrutiny_{n}"),
    "mortgage_deed": ("mortgage_{n}", "MODT_{n}"),
    "certificate_of_incorporation": ("COI_{n}", "incorporation certificate"),
    "moa": ("MOA_{n}", "memorandum"), "aoa": ("AOA_{n}", "articles"),
    "board_resolution": ("board_resolution_{n}", "BR_{mon}{yy}"),
    "partnership_deed": ("partnership_deed_{n}",),
    "gst_registration": ("gst_certificate", "GST_REG06_{n}"), "gst_return": ("gstr3b_{mon}{yy}", "GST_return_{n}"),
    "audited_statements": ("audited_financials_{yy}", "balance_sheet_FY{yy}"),
    "annual_report": ("annual_report_20{yy}",),
    "marksheet_x": ("10th_marksheet", "class10_marks", "ssc_marksheet"),
    "marksheet_xii": ("12th_marksheet", "class12_marks", "hsc_marksheet"),
    "pan": ("pan_card", "PAN_{n}", "pancard"), "aadhaar": ("aadhaar", "aadhar_card", "aadhaar_{n}"),
    "passport": ("passport", "passport_copy"), "driving_licence": ("driving_licence", "DL_{n}"),
    "voter_id": ("voter_id", "epic_card"),
    "form16": ("form16_{yy}", "Form 16"), "form26as": ("26AS_{yy}",), "gst_invoice": ("invoice_{n}", "tax_invoice_{n}"),
    "provisional_accounts": ("provisional_bs_{yy}", "projections"), "utility_bill": ("electricity_bill_{mon}", "light_bill"),
    "ration_card": ("ration_card",), "cancelled_cheque": ("cancelled_cheque", "cheque"),
    "account_opening_form": ("AOF_{n}", "account_opening"), "insurance_policy": ("policy_{n}", "insurance"),
    "degree_certificate": ("degree", "graduation_certificate"), "semester_marksheet": ("sem_{n}_marks",),
    "salary_certificate": ("salary_certificate",), "house_photo": ("house", "property_photo_{n}"),
    "blank_page": ("page_{n}",),
}
_ROLE_NAMES = {"identity": ("id_proof_{kind}", "identity_proof", "kyc_poi_{n}"),
               "address": ("address_proof_{kind}", "address_proof", "kyc_poa_{n}")}


def _uninformative(extension: str, when: datetime, rng: random.Random) -> str:
    number = rng.randrange(10000)
    token = f"{rng.getrandbits(32):08x}"
    if extension == ".jpg":
        return rng.choice((f"IMG_{number:04d}.jpg", f"WhatsApp Image {when:%Y-%m-%d} at {when:%H.%M.%S}.jpeg",
                           f"{token}.jpg"))
    if extension == ".tif":
        return rng.choice((f"scan{number:04d}.tif", f"SCN_{number:05d}.tiff"))
    if extension == ".png":
        return rng.choice((f"Screenshot_{when:%Y%m%d}-{when:%H%M%S}.png", f"image{number % 1000:03d}.png"))
    return rng.choice((f"doc_{number:05d}{extension}", f"scan{number:04d}{extension}",
                       f"document ({number % 9 + 1}){extension}", f"{token}{extension}"))


def _fill(pattern: str, when: datetime, rng: random.Random, kind: str = "") -> str:
    return pattern.format(n=f"{rng.randrange(10000):04d}", mon=_MONTHS[when.month - 1], yy=f"{when.year % 100:02d}",
                          kind=kind)


# Names for a document whose kind has no entry above (public documents, bundles), by its type.
_BY_TYPE: dict[DocType, tuple[str, ...]] = {
    T.BANK_STATEMENT: _BY_KIND["bank_statement"], T.CREDIT_CARD_STATEMENT: _BY_KIND["card_statement"],
    T.SALARY_SLIP: _BY_KIND["salary_slip"], T.ITR: _BY_KIND["itr"],
    T.LOAN_APPLICATION: _BY_KIND["loan_application"], T.CREDIT_CARD_APPLICATION: _BY_KIND["card_application"],
    T.LEGAL_CONTRACT: ("agreement_{n}", "contract_{n}", "legal agreement {n}"),
    T.PROPERTY_COLLATERAL: ("property_documents_{n}", "property papers", "deed_{n}"),
    T.COMPANY_CONSTITUTION: ("company_documents_{n}", "MOA_AOA_{n}", "incorporation_docs"),
    T.GST: ("gst_{n}", "GST_documents"), T.AUDITED_FINANCIALS: _BY_KIND["audited_statements"],
    T.CLASS_10_MARKSHEET: _BY_KIND["marksheet_x"], T.CLASS_12_MARKSHEET: _BY_KIND["marksheet_xii"],
    T.NONE: ("form_{n}", "application_form_{n}", "other_document_{n}"),
}
_FAMILIES = ({"salary_slip", "salary_certificate"}, {"marksheet_x", "marksheet_xii", "semester_marksheet"},
             {"gst_registration", "gst_return", "gst_invoice"}, {"audited_statements", "annual_report",
                                                                 "provisional_accounts"})


def _same_family(a: str, b: str) -> bool:
    return any(a in f and b in f for f in _FAMILIES)


def _types_of_kind() -> dict[str, frozenset[DocType]]:
    """Which types each kind can be, from the layout registry."""
    from corpusgen.layouts import SPECS
    types: dict[str, set[DocType]] = {}
    for spec in SPECS.values():
        types.setdefault(spec.kind, set()).update(spec.types)
    return {kind: frozenset(found) for kind, found in types.items()}


def name_for(name_kind: str, doc_type: DocType, kind: str, extension: str, rng: random.Random,
             role: str = "", when: datetime | None = None) -> tuple[str, str]:
    """(file name, the kind of name it is): uninformative, informative about the document
    (or its ID role), or misleading. A document with no known name pattern gets an
    uninformative name even when an informative one was asked for, and the second value says so."""
    when = when or _FIRST + timedelta(seconds=rng.randrange(_SPAN))
    patterns = _BY_KIND.get(kind) or _BY_TYPE.get(doc_type)
    if name_kind == "uninformative" or (name_kind == "informative" and not patterns and not role):
        return _uninformative(extension, when, rng), "uninformative"
    if name_kind == "misleading":
        types = _types_of_kind()
        others = [k for k in _BY_KIND
                  if doc_type not in types.get(k, frozenset()) and k != kind and not _same_family(k, kind)]
        return _fill(rng.choice(_BY_KIND[rng.choice(others)]), when, rng) + extension, "misleading"
    if role and (not patterns or rng.random() < 0.5):
        return _fill(rng.choice(_ROLE_NAMES[role]), when, rng, kind or "kyc") + extension, "informative"
    return _fill(rng.choice(patterns), when, rng) + extension, "informative"


def place_named(app: Application, name_kind: str, doc_type: DocType, kind: str, extension: str, role: str,
                when: datetime, used: set[str], rng: random.Random) -> tuple[str, str]:
    """(a key no other file has, the kind of name it carries).

    When a fixed name such as `ration_card.pdf` is already taken in its folder, the name gets
    a numbered suffix, as browsers and phones do. A scanner batch renames every file, so its
    names are always uninformative."""
    for attempt in range(1, 500):
        name, actual = name_for(name_kind, doc_type, kind, extension, rng, role, when)
        if attempt > 3:
            stem, dot, ending = name.rpartition(".")
            name = f"{stem} ({attempt - 2}){dot}{ending}" if dot else f"{name} ({attempt - 2})"
        key = place_key(app, name, extension, rng)
        if key not in used:
            used.add(key)
            return key, ("uninformative" if app.place == "scanner" else actual)
    raise RuntimeError(f"no free name for a {kind or doc_type.name} file in {app.app_id}")
