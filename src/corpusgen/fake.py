"""Fake people for generated documents. Nothing here describes a real person,
and every bank and employer name is invented."""
import random
import string
from dataclasses import dataclass
from datetime import date, timedelta

from faker import Faker

from docsort.validators import verhoeff_check_digit

FICTIONAL_BANKS: tuple[tuple[str, str], ...] = (
    ("Sahyadri Bank", "SAHY"),
    ("Narmada National Bank", "NARM"),
    ("Coromandel Bank", "CORO"),
    ("Vindhya Co-operative Bank", "VIND"),
)

FICTIONAL_EMPLOYERS: tuple[str, ...] = (
    "Kaveri Infotech Pvt Ltd",
    "Malwa Textiles Limited",
    "Deccan Agro Industries Ltd",
    "Konkan Logistics Pvt Ltd",
    "Aravalli Engineering Works",
    "Godavari Pharma Limited",
    "Nilgiri Foods Pvt Ltd",
    "Satpura Steel Limited",
    "Chambal Retail Pvt Ltd",
    "Tapti Software Services",
)

_FAKER = Faker("en_IN")


@dataclass(frozen=True)
class Person:
    name: str
    address: str
    city: str
    pin: str
    phone: str
    dob: date
    pan: str
    aadhaar: str
    employer: str
    bank: str
    account_no: str
    ifsc: str
    card_no_masked: str      # like "4XXX XXXX XXXX 1234"


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(string.digits) for _ in range(n))


def _letters(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(string.ascii_uppercase) for _ in range(n))


def make_person(rng: random.Random) -> Person:
    """A fake person whose details depend only on the state of `rng`."""
    _FAKER.seed_instance(rng.getrandbits(32))
    name = _FAKER.name()
    address = " ".join(_FAKER.street_address().split())
    city = _FAKER.city()
    pin = _FAKER.postcode()

    surname_initial = name.split()[-1][0].upper()
    if surname_initial not in string.ascii_uppercase:
        surname_initial = "K"
    pan = _letters(rng, 3) + "P" + surname_initial + _digits(rng, 4) + _letters(rng, 1)

    aadhaar_body = rng.choice("23456789") + _digits(rng, 10)
    aadhaar = aadhaar_body + str(verhoeff_check_digit(aadhaar_body))

    bank, bank_code = rng.choice(FICTIONAL_BANKS)
    return Person(
        name=name,
        address=address,
        city=city,
        pin=pin,
        phone=rng.choice("6789") + _digits(rng, 9),
        dob=date(1960, 1, 1) + timedelta(days=rng.randrange(0, 42 * 365)),
        pan=pan,
        aadhaar=aadhaar,
        employer=rng.choice(FICTIONAL_EMPLOYERS),
        bank=bank,
        account_no=rng.choice("123456789") + _digits(rng, rng.choice((10, 11, 13))),
        ifsc=bank_code + "0" + _digits(rng, 6),
        card_no_masked=f"{rng.choice('45')}XXX XXXX XXXX {_digits(rng, 4)}",
    )
