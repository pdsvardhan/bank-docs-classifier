import io
import random

from PIL import Image

from conftest import ENGLISH, big_png, locked_pdf, tiff_pages, typed_pdf
from corpusgen.degrade import to_jpg
from corpusgen.formats import email_with
from corpusgen.render import html_to_pdf, images_to_pdf, pdf_page_to_png
from corpusgen.stream import merge_pdfs
from docsort.pages import crop_to_ink, page_count, page_png, page_text


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _size(png: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(png)).size


def _two_pages() -> bytes:
    return merge_pdfs([html_to_pdf("<p>first page words here</p>"), html_to_pdf("<p>second page words here</p>")])


def test_pages_of_a_typed_and_a_scanned_pdf():
    typed = _two_pages()
    assert page_count(typed) == 2
    assert "second page" in page_text(typed, 1) and page_text(typed, 5) == ""
    assert page_png(typed, 1) is not None and page_png(typed, 2) is None
    scan = images_to_pdf([pdf_page_to_png(typed, 0), pdf_page_to_png(typed, 1)])
    assert page_count(scan) == 2 and page_text(scan, 1) == "" and page_png(scan, 1) is not None


def test_frames_of_a_tiff_and_the_single_page_of_a_photo():
    tiff = tiff_pages(3)
    assert page_count(tiff) == 3 and page_png(tiff, 2) is not None and page_png(tiff, 3) is None
    jpg = to_jpg(pdf_page_to_png(typed_pdf(ENGLISH), dpi=72))
    assert page_count(jpg) == 1 and page_png(jpg, 0) is not None and page_png(jpg, 1) is None
    assert page_text(jpg, 0) == ""


def test_a_file_that_cannot_be_opened_has_no_pages():
    locked = locked_pdf()
    assert page_count(locked) == 0 and page_png(locked, 0) is None and page_text(locked, 0) == ""
    assert page_count(b"") == 0 and page_count(b"not a document \x00\x01\x02") == 0


def test_full_size_is_larger_than_working_size_and_capped():
    big = big_png(6000, 8000)
    assert max(_size(page_png(big, 0))) == 2000
    assert max(_size(page_png(big, 0, long_side=None))) == 4000


def test_a_scan_at_full_size_keeps_the_scanners_detail():
    scan = images_to_pdf([_png(Image.new("L", (2481, 3508), 255))])      # an A4 sheet at 300 dpi
    assert max(_size(page_png(scan, 0))) <= 2000
    assert max(_size(page_png(scan, 0, long_side=None))) >= 3400


def test_crop_to_ink_finds_a_small_card_on_a_white_page():
    page = Image.new("L", (2480, 3508), 255)
    page.paste(0, (300, 400, 1100, 900))
    width, height = _size(crop_to_ink(_png(page)))
    assert max(width, height) == 1800 and width > height


def test_crop_to_ink_leaves_a_full_page_and_a_blank_page_alone():
    full = pdf_page_to_png(typed_pdf(ENGLISH * 40), dpi=200)
    assert _size(crop_to_ink(full))[0] >= 0.7 * _size(full)[0]
    blank = _png(Image.new("L", (800, 1000), 255))
    assert crop_to_ink(blank) == blank


def test_an_emails_pages_are_those_of_its_first_usable_attachment():
    mail = email_with([("a.zip", b"PK\x03\x04junk"), ("deed.pdf", _two_pages())], "PFA", random.Random(3))
    assert page_count(mail) == 2 and "second page" in page_text(mail, 1) and page_png(mail, 1) is not None
