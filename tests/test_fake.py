import random

from corpusgen.fake import make_person, FICTIONAL_BANKS, FICTIONAL_EMPLOYERS
from docsort.validators import aadhaar_valid, pan_shape, ifsc_shape


def test_person_details_are_valid_and_fictional():
    p = make_person(random.Random(7))
    assert aadhaar_valid(p.aadhaar) and pan_shape(p.pan) and p.pan[3] == "P"
    assert ifsc_shape(p.ifsc) and p.ifsc[:4] in {code for _, code in FICTIONAL_BANKS}
    assert p.bank in {name for name, _ in FICTIONAL_BANKS} and p.employer in FICTIONAL_EMPLOYERS
    assert len(p.pin) == 6 and p.pin.isdigit() and "X" in p.card_no_masked
    assert len(FICTIONAL_EMPLOYERS) >= 8


def test_same_seed_same_person():
    assert make_person(random.Random(7)) == make_person(random.Random(7))
    assert make_person(random.Random(7)) != make_person(random.Random(8))
