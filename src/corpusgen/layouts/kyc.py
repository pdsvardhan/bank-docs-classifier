"""Specimen ID documents: PAN, Aadhaar, passport, driving licence and voter ID.

Approximate layouts only. No emblem, logo or photograph: a grey box stands in
for the portrait, and `generate` stamps a diagonal SPECIMEN mark on every page.
States, transport offices and companies are fictional; government bodies are
named in plain text only where the document type requires it."""
import random
from datetime import date, timedelta
from html import escape

from corpusgen.fake import make_person
from corpusgen.indic import HI, TA
from corpusgen.layouts.common import _day, _ref
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register
from docsort.taxonomy import DocType
from docsort.validators import mrz_check_digit

ID, ADDR = DocType.PROOF_OF_IDENTITY, DocType.PROOF_OF_ADDRESS
_SMALL = '<div style="font-size:5.5pt">'
# The grey box that stands in for the portrait. The renderer lays out a cell given a width in
# em and a table given a width in per cent; a table nested in a cell, or a cell with a per-cent
# width, comes out narrower than its contents and the next cell's text is printed over it.
_PHOTO_STYLE = "background-color:#bbbbbb;color:#666666;padding:14pt 6pt"
_PHOTO_CELL = f'<td style="width:6em;{_PHOTO_STYLE}">PHOTO</td>'                 # beside the holder's details
_PHOTO = f'<table style="width:26%"><tr><td style="{_PHOTO_STYLE}">PHOTO</td></tr></table>'   # on a line of its own
_FICTIONAL_STATES = (("Kaveri Pradesh", "KV"), ("Vindhyachal", "VD"), ("Sahyadri State", "SH"),
                     ("Narmada Pradesh", "NP"))
_MASKED = frozenset({"masked"})


def _aadhaar_number(person, masked: bool) -> str:
    digits = person.aadhaar
    if masked:
        return f"XXXX XXXX {digits[-4:]}"
    return f"{digits[:4]} {digits[4:8]} {digits[8:]}"


def _gender(rng: random.Random) -> tuple[str, str]:
    return rng.choice(((HI["gender_male"], "MALE"), (HI["gender_female"], "FEMALE")))


def _pan_a(rng: random.Random, options: GenOptions) -> str:
    p = make_person(rng)
    father = make_person(rng).name.split()[0] + " " + p.name.split()[-1]
    return (f"{_SMALL}<p><b>{HI['income_tax_department']} &nbsp; INCOME TAX DEPARTMENT</b></p>"
            f"<p>{HI['government_of_india']} &nbsp; GOVT. OF INDIA</p>"
            f"<p>{HI['permanent_account_number']} / Permanent Account Number</p>"
            f"<p><b>{p.pan}</b></p>{_PHOTO}"
            f"<p>{HI['name']} / Name: {escape(p.name.upper())}</p>"
            f"<p>{HI['father_name']} / Father's Name: {escape(father.upper())}</p>"
            f"<p>{HI['date_of_birth']} / Date of Birth: {p.dob:%d/%m/%Y}</p>"
            f"<p>{HI['signature']} / Signature</p></div>")


def _pan_b(rng: random.Random, options: GenOptions) -> str:
    p = make_person(rng)
    return (f"{_SMALL}<p>INCOME TAX DEPARTMENT &nbsp;&nbsp; GOVT. OF INDIA</p>"
            f"<p><b>Permanent Account Number Card</b></p><p><b>{p.pan}</b></p>"
            f"<table><tr>{_PHOTO_CELL}<td>"
            f"<p>Name<br/>{escape(p.name.upper())}</p>"
            f"<p>Father's Name<br/>{escape(make_person(rng).name.upper())}</p>"
            f"<p>Date of Birth<br/>{p.dob:%d/%m/%Y}</p></td>"
            '<td style="width:3em;background-color:#dddddd">QR</td></tr></table></div>')


def _formed(born: date) -> date:
    """A formation date for a company: the person's birth date, moved to 1995 when earlier."""
    year = max(1995, born.year)
    try:
        return born.replace(year=year)
    except ValueError:                      # 29 February, moved to a year that has none
        return born.replace(year=year, day=28)


def _pan_company(rng: random.Random, options: GenOptions) -> str:
    p = make_person(rng)
    pan = p.pan[:3] + "C" + p.employer[0].upper() + p.pan[5:]
    return (f"{_SMALL}<p>{HI['income_tax_department']} &nbsp; INCOME TAX DEPARTMENT</p>"
            f"<p>{HI['government_of_india']} &nbsp; GOVT. OF INDIA</p>"
            f"<p>Permanent Account Number</p><p><b>{pan}</b></p>"
            f"<p>Name<br/>{escape(p.employer.upper())}</p>"
            f"<p>Date of Incorporation/Formation<br/>{_formed(p.dob):%d/%m/%Y}</p></div>")


def _aadhaar_front_html(p, rng: random.Random, masked: bool) -> str:
    hindi, english = _gender(rng)
    return (f"<p><b>{HI['government_of_india']} &nbsp; Government of India</b></p>"
            f"<table><tr>{_PHOTO_CELL}<td>"
            f"<p>{escape(p.name)}</p><p>{HI['date_of_birth']}/DOB: {p.dob:%d/%m/%Y}</p>"
            f"<p>{hindi}/ {english}</p></td></tr></table>"
            f"<p><b>{_aadhaar_number(p, masked)}</b></p>"
            f"<p>{HI['aadhaar_tagline']}</p>")


def _aadhaar_back_html(p, rng: random.Random, masked: bool) -> str:
    relation = rng.choice(("S/O", "D/O", "W/O", "C/O"))
    guardian = make_person(rng).name
    return ("<p><b>Unique Identification Authority of India</b></p>"
            f"<p>{HI['address']}: {relation} {escape(guardian)}, {escape(p.address)}, {escape(p.city)} - {p.pin}</p>"
            f"<p>Address: {relation} {escape(guardian)}, {escape(p.address)}, {escape(p.city)} - {p.pin}</p>"
            f"<p><b>{_aadhaar_number(p, masked)}</b></p>"
            "<p>help@uidai.gov.in &nbsp; www.uidai.gov.in</p>")


def _aadhaar_front(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    return _SMALL + _aadhaar_front_html(p, rng, options.masked) + "</div>", _masked(options)


def _aadhaar_back(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    return _SMALL + _aadhaar_back_html(p, rng, options.masked) + "</div>", _masked(options)


def _aadhaar_both(rng: random.Random, options: GenOptions):
    """Both sides photocopied on one A4 sheet, as branches ask for."""
    p = make_person(rng)
    return ("<table><tr><td>" + _aadhaar_front_html(p, rng, options.masked) + "</td></tr>"
            "<tr><td>" + _aadhaar_back_html(p, rng, options.masked) + "</td></tr></table>"
            "<p>Self attested copy</p>"), _masked(options)


def _eaadhaar_letter(rng: random.Random, options: GenOptions):
    p = make_person(rng)
    enrolment = f"{rng.randrange(1000, 9999)}/{_ref(rng, 5)}/{_ref(rng, 5)}"
    issued = date(rng.randrange(2012, 2025), rng.randrange(1, 13), rng.randrange(1, 28))
    return (f"<p>{HI['aadhaar']} &nbsp; Unique Identification Authority of India</p>"
            f"<p>Enrolment No.: {enrolment}</p>"
            f"<p>To<br/>{escape(p.name)}<br/>{escape(p.address)}<br/>{escape(p.city)} - {p.pin}<br/>Mobile: {p.phone}</p>"
            f"<p>Aadhaar no. issued: {issued:%d/%m/%Y}</p>"
            f"<h2>Your Aadhaar No. : {_aadhaar_number(p, options.masked)}</h2>"
            "<p>This is electronically generated letter. Aadhaar is a proof of identity, not of citizenship.</p>"
            "<p>------------------------------------------------------------</p>"
            + _aadhaar_front_html(p, rng, options.masked)), _masked(options)


def _masked(options: GenOptions) -> frozenset[str]:
    return _MASKED if options.masked else frozenset()


def _mrz(p, number: str, sex: str, expiry: date) -> tuple[str, str]:
    surname, *given = p.name.upper().replace(".", "").split()[::-1]
    given_names = "<".join(reversed(given)) if given else ""
    line1 = (f"P<IND{surname}<<{given_names}")[:44].ljust(44, "<")
    dob = f"{p.dob:%y%m%d}"
    exp = f"{expiry:%y%m%d}"
    personal = "<" * 14
    body = (f"{number}{mrz_check_digit(number)}IND{dob}{mrz_check_digit(dob)}{sex}"
            f"{exp}{mrz_check_digit(exp)}{personal}{mrz_check_digit(personal)}")
    composite = body[0:10] + body[13:20] + body[21:43]
    return line1, body + str(mrz_check_digit(composite))


def _passport_data(rng: random.Random, options: GenOptions) -> str:
    p = make_person(rng)
    number = rng.choice("JKLMNPRSTUVWZ") + _ref(rng, 7) + "<"
    sex = rng.choice("MF")
    issue = date(rng.randrange(2015, 2025), rng.randrange(1, 13), rng.randrange(1, 28))
    expiry = issue + timedelta(days=3652)
    line1, line2 = _mrz(p, number, sex, expiry)
    surname, *given = p.name.split()[::-1]
    return (f"<p>REPUBLIC OF INDIA</p><table><tr>{_PHOTO_CELL}<td>"
            f"<p>Type: P &nbsp; Country Code: IND &nbsp; Passport No.: {number.rstrip('<')}</p>"
            f"<p>Surname: {escape(surname.upper())}</p><p>Given Name(s): {escape(' '.join(reversed(given)).upper())}</p>"
            f"<p>Nationality: INDIAN &nbsp; Sex: {sex} &nbsp; Date of Birth: {p.dob:%d/%m/%Y}</p>"
            f"<p>Place of Birth: {escape(p.city.upper())}</p><p>Place of Issue: {escape(p.city.upper())}</p>"
            f"<p>Date of Issue: {issue:%d/%m/%Y} &nbsp; Date of Expiry: {expiry:%d/%m/%Y}</p>"
            f'</td></tr></table><p style="font-family:monospace">{escape(line1)}</p>'
            f'<p style="font-family:monospace">{escape(line2)}</p>')


def _passport_address(rng: random.Random, options: GenOptions) -> str:
    p, father, mother = make_person(rng), make_person(rng), make_person(rng)
    return ("<p>Name of Father / Legal Guardian</p>" f"<p>{escape(father.name.upper())}</p>"
            "<p>Name of Mother</p>" f"<p>{escape(mother.name.upper())}</p>"
            "<p>Name of Spouse</p><p></p>"
            "<p>Address</p>" f"<p>{escape(p.address.upper())}, {escape(p.city.upper())} - {p.pin}</p>"
            f"<p>Old Passport No. with Date and Place of Issue</p><p>{rng.choice('JKLM')}{_ref(rng, 7)}</p>"
            f"<p>File No. {rng.choice(('PN', 'MB', 'BN', 'DL'))}{_ref(rng, 10)}</p>")


def _dl(rng: random.Random, style: str) -> str:
    p = make_person(rng)
    state, code = rng.choice(_FICTIONAL_STATES)
    number = f"{code}{rng.randrange(1, 60):02d} {rng.randrange(2005, 2024)}{_ref(rng, 7)}"
    issue = date(rng.randrange(2010, 2025), rng.randrange(1, 13), rng.randrange(1, 28))
    valid = issue + timedelta(days=365 * 20)
    classes = rng.choice(("MCWG, LMV", "LMV", "MCWG", "LMV-NT, TRANS"))
    relation = rng.choice(("S/O", "D/O", "W/O"))
    if style == "a":
        return (f"{_SMALL}<p><b>{escape(state.upper())} &nbsp; Transport Department</b></p>"
                f"<p><b>DRIVING LICENCE</b></p><p>DL No.: {number}</p>{_PHOTO}"
                f"<p>Name: {escape(p.name)}</p><p>{relation}: {escape(make_person(rng).name)}</p>"
                f"<p>DOB: {p.dob:%d-%m-%Y} &nbsp; BG: {rng.choice(('A+', 'B+', 'O+', 'AB+', 'O-'))}</p>"
                f"<p>Address: {escape(p.address)}, {escape(p.city)} - {p.pin}</p>"
                f"<p>Issue Date: {issue:%d-%m-%Y} &nbsp; Valid Till: {valid:%d-%m-%Y}</p>"
                f"<p>COV: {classes}</p></div>")
    return (f"{_SMALL}<p>Indian Union Driving Licence &nbsp; Issued by {escape(state)}</p>"
            f"<table><tr>{_PHOTO_CELL}<td><p>{number}</p>"
            f"<p>{escape(p.name.upper())}</p><p>Date of Birth {p.dob:%d/%m/%Y}</p>"
            f"<p>Son/Daughter/Wife of {escape(make_person(rng).name.upper())}</p></td></tr></table>"
            f"<p>{escape(p.address.upper())} {escape(p.city.upper())} {p.pin}</p>"
            f"<p>Validity (NT) {valid:%d/%m/%Y} &nbsp; Authorisation to drive: {classes}</p></div>")


def _dl_a(rng: random.Random, options: GenOptions) -> str:
    return _dl(rng, "a")


def _dl_b(rng: random.Random, options: GenOptions) -> str:
    return _dl(rng, "b")


def _voter(rng: random.Random, table: dict[str, str]) -> str:
    p = make_person(rng)
    epic = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(3)) + _ref(rng, 7)
    sex = rng.choice(("Male", "Female"))
    front = (f"{_SMALL}<p><b>{table['election_commission']} &nbsp; ELECTION COMMISSION OF INDIA</b></p>"
             f"<p>{table['election_identity_card']} / ELECTOR PHOTO IDENTITY CARD</p>"
             f"<p><b>{epic}</b></p>{_PHOTO}"
             f"<p>{table['name']} / Elector's Name: {escape(p.name)}</p>"
             f"<p>{table['father_name']} / Father's Name: {escape(make_person(rng).name)}</p>"
             f"<p>Sex: {sex} &nbsp; {table['date_of_birth']} / Date of Birth: {p.dob:%d/%m/%Y}</p></div>")
    back = (f"{_SMALL}<p>{table['address']} / Address:</p>"
            f"<p>{escape(p.address)}, {escape(p.city)} - {p.pin}</p>"
            f"<p>Assembly Constituency: {rng.randrange(1, 290)} - {escape(p.city)}</p>"
            f"<p>Part No.: {rng.randrange(1, 300)} &nbsp; Electoral Registration Officer</p></div>")
    return front + back


def _voter_a(rng: random.Random, options: GenOptions) -> str:
    return _voter(rng, HI)


def _voter_b(rng: random.Random, options: GenOptions) -> str:
    return _voter(rng, {**TA, "election_identity_card": TA["election_identity_card"],
                        "election_commission": TA["election_commission"]})


for _name, _types, _kind, _builder, _lang, _held, _page in (
        ("pan_a", {ID}, "pan", _pan_a, "hi+en", False, "card"),
        ("pan_b", {ID}, "pan", _pan_b, "en", False, "card"),
        ("pan_company", {ID}, "pan", _pan_company, "hi+en", False, "card"),
        ("aadhaar_front", {ID, ADDR}, "aadhaar", _aadhaar_front, "hi+en", False, "card"),
        ("aadhaar_back", {ID, ADDR}, "aadhaar", _aadhaar_back, "hi+en", False, "card"),
        ("aadhaar_both", {ID, ADDR}, "aadhaar", _aadhaar_both, "hi+en", False, "a4"),
        ("eaadhaar_letter", {ID, ADDR}, "aadhaar", _eaadhaar_letter, "hi+en", True, "a4"),
        ("passport_data", {ID, ADDR}, "passport", _passport_data, "en", False, "a4"),
        ("passport_address", {ADDR}, "passport", _passport_address, "en", False, "a4"),
        ("dl_a", {ID, ADDR}, "driving_licence", _dl_a, "en", False, "card"),
        ("dl_b", {ID, ADDR}, "driving_licence", _dl_b, "en", False, "card"),
        ("voter_a", {ADDR}, "voter_id", _voter_a, "hi+en", False, "card"),
        ("voter_b", {ADDR}, "voter_id", _voter_b, "ta+en", True, "card")):
    register(LayoutSpec(_name, frozenset(_types), _kind, _lang, _held, _page), _builder)
