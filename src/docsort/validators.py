"""Check digits and shapes of Indian identifiers.

An Aadhaar number carries a Verhoeff check digit and a GSTIN carries a check
character, so a number that passes is strong evidence and not a guess.
PAN and IFSC have no public check digit; only their shape can be tested."""
import re

# Verhoeff: multiplication table of the dihedral group D5, the permutation
# table, and the inverse table.
_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)

_ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# A match must be a whole token, not part of a longer run of letters and digits.
_START = r"(?<![A-Za-z0-9])"
_END = r"(?![A-Za-z0-9])"

_PAN = r"[A-Z]{3}[PCHFATBLJG][A-Z][0-9]{4}[A-Z]"
_IFSC = r"[A-Z]{4}0[A-Z0-9]{6}"
_GSTIN = r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]"
# Twelve digits, optionally in groups of four, and not a slice of a longer
# grouped number such as a 16-digit card number.
_AADHAAR_IN_TEXT = re.compile(
    _START + r"(?<![0-9][ -])([2-9][0-9]{3})[ -]?([0-9]{4})[ -]?([0-9]{4})" + _END + r"(?![ -][0-9])"
)


def verhoeff_check_digit(digits: str) -> int:
    """The digit to append to `digits` so the whole number is Verhoeff valid."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return _INV[c]


def verhoeff_valid(digits: str) -> bool:
    if not digits.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def aadhaar_valid(text: str) -> bool:
    """12 digits (spaces or hyphens allowed), first digit 2-9, Verhoeff valid."""
    digits = re.sub(r"[ -]", "", text)
    return len(digits) == 12 and digits.isdigit() and digits[0] in "23456789" and verhoeff_valid(digits)


def _gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = _ALNUM.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _ALNUM[(36 - total % 36) % 36]


def gstin_valid(text: str) -> bool:
    """15 characters in the GSTIN shape with a correct check character."""
    return bool(re.fullmatch(_GSTIN, text)) and _gstin_check_char(text[:14]) == text[14]


def pan_shape(text: str) -> bool:
    """5 letters, 4 digits, 1 letter; the 4th letter is a holder type."""
    return bool(re.fullmatch(_PAN, text))


def ifsc_shape(text: str) -> bool:
    """4 letters, a zero, then 6 letters or digits."""
    return bool(re.fullmatch(_IFSC, text))


def find_aadhaar(text: str) -> list[str]:
    found = ("".join(m.groups()) for m in _AADHAAR_IN_TEXT.finditer(text))
    return [digits for digits in found if aadhaar_valid(digits)]


def find_gstin(text: str) -> list[str]:
    return [m for m in re.findall(_START + _GSTIN + _END, text) if gstin_valid(m)]


def find_pan(text: str) -> list[str]:
    return re.findall(_START + _PAN + _END, text)


def find_ifsc(text: str) -> list[str]:
    return re.findall(_START + _IFSC + _END, text)


def mrz_check_digit(field: str) -> int:
    """ICAO 9303 check digit: weights 7, 3, 1; digits as themselves, A-Z as 10-35, '<' as 0."""
    total = 0
    for i, ch in enumerate(field):
        if ch.isdigit():
            value = int(ch)
        elif "A" <= ch <= "Z":
            value = ord(ch) - ord("A") + 10
        else:
            value = 0
        total += value * (7, 3, 1)[i % 3]
    return total % 10


def make_gstin(state: int, pan: str, entity: int = 1) -> str:
    """A GSTIN for generated documents: state code, PAN, entity number, 'Z' and a valid check character."""
    first14 = f"{state:02d}{pan}{_ALNUM[entity]}Z"
    return first14 + _gstin_check_char(first14)
