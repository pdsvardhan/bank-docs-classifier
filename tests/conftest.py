"""Builders for test files. Plain functions, imported by the tests that need them."""
import io
from html import escape

import pymupdf
from PIL import Image, ImageDraw

from corpusgen.render import html_to_pdf, images_to_pdf, images_to_tiff, pdf_page_to_png

ENGLISH = ("Statement of Account for the period from 1 April 2023 to 31 March 2024. "
           "Opening Balance 10,000.00 Closing Balance 12,500.00 Withdrawal Deposit Narration")
HINDI = ("भारत सरकार वित्त मंत्रालय राजस्व विभाग आयकर विभाग स्थायी लेखा संख्या कार्ड "
         "यह प्रमाणित किया जाता है कि नीचे दिए गए विवरण सही हैं और कार्यालय के अभिलेखों के अनुसार हैं")
# Hindi typed in a pre-Unicode font: it extracts as Latin letters that are not words.
OLD_FONT_HINDI = ("Hkkjr ljdkj foRr ea=ky; jktLo foHkkx vk;dj foHkkx LFkk;h ys[kk la[;k dkMZ xzke iapk;r "
                  "ftyk rglhy ukxfjdrk izek.k i= tUe frfFk firk dk uke LFkk;h irk fuokZpu vk;ksx "
                  "Hkkjr ljdkj jktLo foHkkx ftyk rglhy xzke iapk;r LFkk;h ys[kk la[;k dkMZ")


def typed_pdf(text: str) -> bytes:
    """A PDF with a real text layer."""
    return html_to_pdf(f"<p>{escape(text)}</p>")


def scanned_pdf(text: str, pages: int = 1) -> bytes:
    """A PDF whose pages are images of the text, with no text layer."""
    page = pdf_page_to_png(typed_pdf(text), dpi=100)
    return images_to_pdf([page] * pages)


def stamp_only_pdf() -> bytes:
    """A scanned page whose only real text is a download stamp."""
    with pymupdf.open(stream=scanned_pdf(ENGLISH), filetype="pdf") as doc:
        doc[0].insert_text((40, 30), "Downloaded on 12/03/2021", fontsize=8)
        return doc.tobytes()


def locked_pdf() -> bytes:
    """Needs a password to open."""
    with pymupdf.open(stream=typed_pdf(ENGLISH), filetype="pdf") as doc:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")


def owner_locked_pdf() -> bytes:
    """Has an owner password only, so it opens without one."""
    with pymupdf.open(stream=typed_pdf(ENGLISH), filetype="pdf") as doc:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner")


def truncated_pdf() -> bytes:
    """The first 2,048 bytes of a longer PDF."""
    return html_to_pdf("".join(f"<p>{escape(ENGLISH)} {i}</p>" for i in range(120)))[:2048]


def tiff_pages(n: int) -> bytes:
    page = pdf_page_to_png(typed_pdf(ENGLISH), dpi=72)
    return images_to_tiff([page] * n)


def big_png(width: int = 6000, height: int = 8000) -> bytes:
    """A very large mostly white image, like a phone photo of a page."""
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    for y in range(400, height, 400):
        draw.line((300, y, width - 300, y), fill=0, width=6)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


# ---- plan 2 helpers ----
import pytest as _pytest

from corpusgen.fonts import fonts_available as _fonts_available

needs_fonts = _pytest.mark.skipif(not _fonts_available(), reason="fonts not fetched: run scripts/fetch_assets.py")


def pdf_text(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return "".join(page.get_text() for page in doc)


def ink_share(png: bytes) -> float:
    histogram = Image.open(io.BytesIO(png)).convert("L").histogram()
    return sum(histogram[:128]) / max(1, sum(histogram))


def devanagari_page_png() -> bytes:
    """An A4 page in Hindi, as a scanner at 150 dpi would see it."""
    from corpusgen.indic import HI
    lines = "".join(f"<p>{HI['sale_deed_body']}</p>" for _ in range(4))
    return pdf_page_to_png(html_to_pdf(f"<h1>{HI['sale_deed']}</h1>{lines}"), dpi=150)


def small_grey_png(width: int, height: int) -> bytes:
    image = Image.new("L", (width, height), 200)
    ImageDraw.Draw(image).rectangle((10, 10, width // 2, height // 2), fill=40)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class FakeReader:
    """A reader that returns fixed text; `engine_id` tells cache entries apart."""

    def __init__(self, text: str, engine_id: str = "fake-1", script: str = "Latin"):
        from docsort.reader import ReadResult
        self.name = "fake"
        self.engine_id = engine_id
        self.calls = 0
        self._result = lambda langs: ReadResult(text, 0.9, 0, 1.0, "fake", False, script, langs)

    def read(self, png, langs="auto"):
        self.calls += 1
        return self._result(langs)
