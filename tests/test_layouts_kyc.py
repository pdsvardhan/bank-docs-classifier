import io
import random

import numpy as np
import pymupdf
import pytest
from PIL import Image

from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, generate
from corpusgen.render import pdf_page_to_png
from docsort.taxonomy import DocType as T
from docsort.validators import aadhaar_valid, find_aadhaar, mrz_check_digit

KYC = ("pan_a", "pan_b", "pan_company", "aadhaar_front", "aadhaar_back", "aadhaar_both", "eaadhaar_letter",
       "passport_data", "passport_address", "dl_a", "dl_b", "voter_a", "voter_b")


def text_of(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(page.get_text() for page in doc)


def build(layout: str, seed: int = 1, options: GenOptions = GenOptions()):
    return generate(next(iter(sorted(SPECS[layout].types))), layout, random.Random(seed), options)


def mark_pixels(pdf: bytes, page: int = 0):
    """Boolean array: the pixels of one page, at 150 dpi, that are pink, which only the mark is."""
    picture = np.asarray(Image.open(io.BytesIO(pdf_page_to_png(pdf, page=page, dpi=150))).convert("RGB")).astype(int)
    return (picture[:, :, 0] - picture[:, :, 1] > 12) & (picture[:, :, 0] > 150)


def test_mrz_check_digit_matches_the_icao_worked_example():
    assert mrz_check_digit("L898902C3") == 6 and mrz_check_digit("740812") == 2 and mrz_check_digit("120415") == 9


@pytest.mark.parametrize("layout", KYC)
def test_every_id_layout_builds_with_a_specimen_mark_and_no_image(layout):
    made = build(layout)
    assert mark_pixels(made.pdf).sum() > 400
    assert "<img" not in made.html.lower()


@pytest.mark.parametrize("layout", KYC)
def test_the_specimen_mark_is_seen_but_is_not_text(layout):
    # Real cards carry no such word. As text it reached typed ID PDFs and the small model learnt it.
    made = build(layout)
    assert "SPECIMEN" not in text_of(made.pdf)
    assert mark_pixels(made.pdf).sum() > 400


@pytest.mark.parametrize("layout", ["aadhaar_front", "aadhaar_back", "aadhaar_both", "eaadhaar_letter"])
def test_aadhaar_numbers_pass_verhoeff_unless_masked(layout):
    numbers = find_aadhaar(text_of(build(layout).pdf))
    assert numbers and all(aadhaar_valid(n) for n in numbers)
    masked = build(layout, options=GenOptions(masked=True))
    assert not find_aadhaar(text_of(masked.pdf)) and "masked" in masked.applied


def test_passport_machine_readable_zone_check_digits_verify():
    text = text_of(build("passport_data").pdf)
    line2 = next(line.strip() for line in text.splitlines() if line.strip()[10:13] == "IND")
    assert mrz_check_digit(line2[0:9]) == int(line2[9])
    assert mrz_check_digit(line2[13:19]) == int(line2[19])
    assert mrz_check_digit(line2[21:27]) == int(line2[27])


def test_roles_and_held_out_layouts():
    assert len(LAYOUTS[T.PROOF_OF_IDENTITY]) >= 5 and len(LAYOUTS[T.PROOF_OF_ADDRESS]) >= 5
    assert "voter_a" not in LAYOUTS[T.PROOF_OF_IDENTITY] and "pan_a" not in LAYOUTS[T.PROOF_OF_ADDRESS]
    held = {name for name in KYC if SPECS[name].held_out}
    assert held == {"eaadhaar_letter", "voter_b"}


def test_cards_are_card_sized():
    with pymupdf.open(stream=build("pan_a").pdf, filetype="pdf") as doc:
        assert round(doc[0].rect.width) == 243


def test_a_company_pan_builds_when_the_birth_date_is_29_february(monkeypatch):
    # The formation date moves the birth date to 1995 or later; 1995 has no 29 February.
    from dataclasses import replace
    from datetime import date

    from corpusgen.layouts import kyc
    real = kyc.make_person
    monkeypatch.setattr(kyc, "make_person", lambda rng: replace(real(rng), dob=date(1988, 2, 29)))
    assert "28/02/1995" in text_of(build("pan_company").pdf)


WITH_PHOTO = ("pan_a", "pan_b", "aadhaar_front", "aadhaar_both", "eaadhaar_letter", "passport_data", "dl_a", "dl_b",
              "voter_a", "voter_b")


def photo_box(pdf: bytes):
    """(the grey portrait placeholder's rectangle, the page's rectangle), from the PDF's drawings."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        grey = [d["rect"] for d in page.get_drawings()
                if d.get("fill") and all(abs(c - 0xBB / 255) < 0.02 for c in d["fill"]) and d["rect"].width > 10]
        assert grey                      # the renderer also fills a small rectangle behind the label itself
        return max(grey, key=lambda rect: rect.width * rect.height), page.rect


@pytest.mark.parametrize("layout", WITH_PHOTO)
def test_no_text_is_printed_over_the_photo_box(layout):
    import io

    import numpy as np
    from PIL import Image

    from corpusgen.render import pdf_page_to_png
    made = build(layout)
    box, _ = photo_box(made.pdf)
    scale = 150 / 72
    page = np.asarray(Image.open(io.BytesIO(pdf_page_to_png(made.pdf, dpi=150))).convert("RGB"))
    inside = page[round((box.y0 + 1.5) * scale):round((box.y1 - 1.5) * scale),
                  round((box.x0 + 1.5) * scale):round((box.x1 - 1.5) * scale)]
    # The "PHOTO" label is mid-grey and the SPECIMEN mark is pale red; only printed text is near-black.
    assert int((inside.max(axis=2) < 70).sum()) == 0


@pytest.mark.parametrize("layout", WITH_PHOTO)
def test_the_photo_box_is_a_box_not_a_band_across_the_card(layout):
    box, page = photo_box(build(layout).pdf)
    assert box.width < 0.4 * page.width


@pytest.mark.parametrize("layout", KYC)
def test_the_specimen_mark_lies_across_the_document_not_beside_it(layout):
    # On an A4 page the ID sits in the top third; a mark in the middle of the page would miss it.
    made = build(layout)
    with pymupdf.open(stream=made.pdf, filetype="pdf") as doc:
        for number, page in enumerate(doc):
            words = page.get_text("words")
            ys, xs = np.nonzero(mark_pixels(made.pdf, number))
            assert words and len(ys) > 0
            content = pymupdf.Rect(min(w[0] for w in words), min(w[1] for w in words),
                                   max(w[2] for w in words), max(w[3] for w in words))
            to_points = 72 / 150
            centre = pymupdf.Point((xs.min() + xs.max()) / 2 * to_points, (ys.min() + ys.max()) / 2 * to_points)
            assert content.contains(centre)


def test_the_specimen_mark_does_not_hide_a_scanned_card_from_the_reader():
    # Real cards carry no such mark, so it must not decide what the reader finds. At 35% opacity
    # across the print, the reader found a PAN card's sign on none of these scans; unmarked, on all.
    from corpusgen.degrade import MILD
    from corpusgen.formats import to_form
    from docsort.opener import open_file
    from docsort.reader import make_reader, tesseract_available
    from docsort.signs import find_signs, sign_verdict
    if not tesseract_available():
        pytest.skip("Tesseract is not installed")
    reader = make_reader()
    found = 0
    for seed in (1, 2, 3):
        scan, _ = to_form(build("pan_b", seed), "scanned_pdf", MILD, random.Random(seed + 100))
        text = reader.read(open_file(scan).first_page_png).text
        found += sign_verdict(find_signs(text))[0] is T.PROOF_OF_IDENTITY
    assert found >= 2
