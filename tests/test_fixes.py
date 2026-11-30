import random
from dataclasses import replace

import pytest

from conftest import ENGLISH, FakeReader, scanned_pdf
from corpusgen.degrade import MILD
from corpusgen.formats import email_with, to_form
from corpusgen.layouts import generate
from corpusgen.layouts.wrappers import make_wrapper
from corpusgen.stream import merge_pdfs
from docsort.fixes import attachments, looks_like_a_wrapper, needs_reread, next_pages, sharper_reread
from docsort.meter import CostMeter
from docsort.opener import Lane, open_file
from docsort.reader import CachedReader, make_reader, tesseract_available
from docsort.runner import Evidence
from docsort.signs import SignHit, find_signs, sign_verdict
from docsort.taxonomy import DocType as T

needs_tesseract = pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")


# ---- the sharper re-read ----
def _pan_scan(seed: int) -> bytes:
    """A PAN card laid on a scanner: it fills about a tenth of the sheet."""
    made = generate(T.PROOF_OF_IDENTITY, "pan_a", random.Random(seed))
    return to_form(made, "scanned_pdf", MILD, random.Random(seed + 100))[0]


@needs_tesseract
def test_a_pan_card_scanned_on_a_full_page_is_read_after_the_sharper_reread(tmp_path):
    reader = CachedReader(tmp_path, make_reader())
    found = 0
    for seed in (1, 2, 3):
        result = sharper_reread(_pan_scan(seed), f"c{seed}", reader, CostMeter(), "k")
        found += sign_verdict(find_signs(result.text))[0] is T.PROOF_OF_IDENTITY
    assert found == 3


@needs_tesseract
def test_the_sharper_reread_finds_more_of_a_small_card_than_the_first_read(tmp_path):
    reader = CachedReader(tmp_path, make_reader())
    first = second = 0
    for seed in (1, 2, 3):
        scan = _pan_scan(seed)
        first += len(reader.read(open_file(scan).first_page_png).text.split())
        second += len(sharper_reread(scan, f"c{seed}", reader, CostMeter(), "k").text.split())
    assert second > first


def test_only_a_picture_with_few_words_and_no_sign_is_read_again():
    few = Evidence("k", Lane.PICTURE, "jpg", "Name DOB 1979", 0.8, None)
    assert needs_reread(few, [], below_words=30)
    assert needs_reread(few, [SignHit(T.ITR, "assessment year", False)], 30)          # a weak sign settles nothing
    assert not needs_reread(replace(few, lane=Lane.TEXT), [], 30)
    assert not needs_reread(few, [SignHit(T.ITR, "itr-v", True)], 30)
    assert not needs_reread(few, [SignHit(None, "aadhaar", True, "aadhaar")], 30)     # the ID was recognised
    assert not needs_reread(replace(few, text="word " * 60), [], 30)
    assert not needs_reread(replace(few, text="", reason="reader_unavailable"), [], 30)


def test_the_reread_is_billed_to_its_own_step(tmp_path):
    meter = CostMeter()
    reader = CachedReader(tmp_path, FakeReader("INCOME TAX DEPARTMENT Permanent Account Number Card"))
    result = sharper_reread(scanned_pdf(ENGLISH), "c1", reader, meter, "k")
    assert result.text.startswith("INCOME TAX DEPARTMENT")
    assert [(charge.step, charge.kind, charge.file_key) for charge in meter.charges] == [("fix:reread", "cpu", "k")]
    # The fake read takes one second; cutting the page out takes some more. Laptop seconds count double.
    assert meter.charges[0].quantity >= 2.0


def test_the_reread_has_its_own_place_in_the_cache(tmp_path):
    engine = FakeReader("first reading")
    reader = CachedReader(tmp_path, engine)
    scan = scanned_pdf(ENGLISH)
    reader.read(open_file(scan).first_page_png, cache_key="c1:p0:prep3")       # the first look, saved
    sharper_reread(scan, "c1", reader, CostMeter(), "k")
    assert engine.calls == 3                         # not a replay of the first look; with no sign found, once more turned round
    sharper_reread(scan, "c1", reader, CostMeter(), "k")
    assert engine.calls == 3                         # but a replay of itself


def test_a_file_with_no_picture_cannot_be_read_again(tmp_path):
    meter = CostMeter()
    reader = CachedReader(tmp_path, FakeReader("anything"))
    assert sharper_reread(b"plain text, with no picture in it\n", "c2", reader, meter, "k") is None
    assert meter.total() == 0


# ---- the next pages, behind a wrapper ----
def evidence_of(data: bytes, read_as: str = "") -> Evidence:
    """What the first look finds; a picture's reading is given, so no OCR engine is needed."""
    opened = open_file(data)
    text = opened.text if opened.lane is Lane.TEXT else read_as
    return Evidence("k", opened.lane, opened.real_format, text, None if opened.lane is Lane.TEXT else 0.8,
                    opened.reason, page_count=opened.page_count, parts=opened.parts, container=opened.container)


def test_a_sale_deed_behind_stamp_paper_is_found_on_the_next_page(tmp_path):
    deed = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(4))
    wrapped = merge_pdfs([make_wrapper("stamp_paper", random.Random(5)), deed.pdf])
    first_look = evidence_of(wrapped)
    assert sign_verdict(find_signs(first_look.text))[0] is None and looks_like_a_wrapper(first_look)
    meter = CostMeter()
    text = next_pages(wrapped, "c1", CachedReader(tmp_path, None), meter, "k")     # typed pages: no OCR engine needed
    assert sign_verdict(find_signs(text))[0] is T.PROPERTY_COLLATERAL
    assert {charge.step for charge in meter.charges} == {"fix:pages"}


def test_the_next_pages_of_a_scan_are_read_and_billed(tmp_path):
    engine = FakeReader("Statement of account")
    meter = CostMeter()
    text = next_pages(scanned_pdf(ENGLISH, pages=4), "c1", CachedReader(tmp_path, engine), meter, "k")
    assert tuple(charge.step for charge in meter.charges) == ("fix:pages", "fix:pages")
    assert engine.calls == 2 and text.count("Statement of account") == 2          # pages two and three, not page one
    assert all(charge.file_key == "k" and charge.quantity >= 2.0 for charge in meter.charges)


def test_a_page_already_read_is_replayed_from_the_cache(tmp_path):
    engine = FakeReader("Statement of account")
    reader = CachedReader(tmp_path, engine)
    scan = scanned_pdf(ENGLISH, pages=3)
    next_pages(scan, "c1", reader, CostMeter(), "k")
    again = CostMeter()
    next_pages(scan, "c1", reader, again, "k")
    assert engine.calls == 2 and len(again.charges) == 2        # nothing read twice, and the same steps billed


def test_a_file_of_one_page_has_no_next_pages(tmp_path):
    meter = CostMeter()
    assert next_pages(scanned_pdf(ENGLISH), "c1", CachedReader(tmp_path, FakeReader("anything")), meter, "k") == ""
    assert next_pages(b"plain text, one page of it\n", "c2", CachedReader(tmp_path, FakeReader("x")), meter, "k") == ""
    assert meter.total() == 0


def test_a_short_first_page_of_a_longer_file_is_treated_as_a_wrapper():
    short = Evidence("k", Lane.PICTURE, "pdf", "Annexure A", 0.8, None, page_count=5)
    assert looks_like_a_wrapper(short)
    assert not looks_like_a_wrapper(replace(short, page_count=1))             # nothing lies behind it
    assert not looks_like_a_wrapper(replace(short, text="word " * 80))        # a full page of something else
    letter = "Dear Sir/Madam, Please find enclosed the documents requested by you. Kindly acknowledge receipt."
    assert looks_like_a_wrapper(replace(short, text=letter + " word" * 80))  # the wording gives it away
    assert not looks_like_a_wrapper(replace(short, text=letter, page_count=1))


# ---- each attachment of an email ----
BANK = generate(T.BANK_STATEMENT, "bank_a", random.Random(1))
DEED = generate(T.PROPERTY_COLLATERAL, "sale_deed_en", random.Random(2))
PAN_JPG = to_form(generate(T.PROOF_OF_IDENTITY, "pan_a", random.Random(3)), "jpg", MILD, random.Random(3))[0]


def test_an_emails_usable_attachments_are_listed_in_order():
    archive = to_form(BANK, "zip", MILD, random.Random(3))[0]
    mail = email_with([("s.pdf", BANK.pdf), ("p.jpg", PAN_JPG), ("z.zip", archive)], "PFA", random.Random(3))
    found = attachments(mail)
    assert [name for name, _ in found] == ["s.pdf", "p.jpg"] and found[0][1] == BANK.pdf


def test_an_email_inside_an_email_gives_up_its_attachments():
    inner = email_with([("deed.pdf", DEED.pdf)], "FYI", random.Random(4))
    outer = email_with([("s.pdf", BANK.pdf)], "PFA", random.Random(5), nested=inner)
    assert [name for name, _ in attachments(outer)] == ["s.pdf", "deed.pdf"]


def test_a_file_that_is_not_an_email_has_no_attachments():
    assert attachments(BANK.pdf) == [] and attachments(b"") == []


# ---- the same fixes inside the pilot or a spot-check are billed under that name ----
def test_a_fix_can_be_billed_under_another_step_name(tmp_path):
    meter = CostMeter()
    reader = CachedReader(tmp_path, FakeReader("Statement of account"))
    scan = scanned_pdf(ENGLISH, pages=2)
    next_pages(scan, "c1", reader, meter, "k", step="pilot:fix:pages")
    sharper_reread(scan, "c1", reader, meter, "k", step="spot:fix:reread")
    assert [charge.step for charge in meter.charges] == ["pilot:fix:pages", "spot:fix:reread"]


class _Turned:
    """An OCR engine that reads rubbish from a page the wrong way up and the card once it is turned."""
    name = "fake"
    engine_id = "fake-turned"

    def __init__(self) -> None:
        self.sizes = []

    def read(self, png, langs="auto"):
        from docsort.reader import ReadResult
        self.sizes.append(len(png))
        text = "SunTeUBIS 2Rwa3 NOGNV NOruy eweN" if len(self.sizes) == 1 else \
            "INCOME TAX DEPARTMENT GOVT. OF INDIA Permanent Account Number Card Name Father's Name"
        return ReadResult(text, 0.8, 0, 1.0, "fake", False, "Latin", langs)


def test_a_page_read_upside_down_is_read_once_more_the_other_way_up(tmp_path):
    meter = CostMeter()
    engine = _Turned()
    result = sharper_reread(scanned_pdf(ENGLISH), "c1", CachedReader(tmp_path, engine), meter, "k")
    assert "Permanent Account Number Card" in result.text and len(engine.sizes) == 2
    assert [charge.step for charge in meter.charges] == ["fix:reread"]       # one charge, for both readings
    assert meter.charges[0].quantity >= 4.0                                  # two reads of one second, doubled


def test_a_page_that_reads_well_is_not_turned(tmp_path):
    engine = FakeReader("INCOME TAX DEPARTMENT Permanent Account Number Card")
    sharper_reread(scanned_pdf(ENGLISH), "c1", CachedReader(tmp_path, engine), CostMeter(), "k")
    assert engine.calls == 1


# ---- the stronger, slower reader ----
def test_the_stronger_reader_has_its_own_step_and_its_own_place_in_the_cache(tmp_path):
    from docsort.fixes import strong_reread
    meter = CostMeter()
    weak = CachedReader(tmp_path, FakeReader("Na me", engine_id="weak"))
    strong_engine = FakeReader("INCOME TAX DEPARTMENT Permanent Account Number Card", engine_id="strong")
    strong = CachedReader(tmp_path, strong_engine)
    scan = scanned_pdf(ENGLISH)
    sharper_reread(scan, "c1", weak, CostMeter(), "k")
    result = strong_reread(scan, "c1", strong, meter, "k")
    assert result.text.startswith("INCOME TAX") and [charge.step for charge in meter.charges] == ["fix:strong"]
    strong_reread(scan, "c1", strong, CostMeter(), "k")
    assert strong_engine.calls == 1                           # read once, upright only, then replayed
    assert strong_reread(b"plain text, no picture in it", "c2", strong, meter, "k") is None
