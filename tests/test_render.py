import io

import pymupdf
from PIL import Image
from corpusgen.render import html_to_pdf, pdf_page_to_png, images_to_pdf, images_to_tiff

HTML = "<h1>Statement of Account</h1><p>Opening Balance 10,000.00</p>"


def test_html_to_pdf_has_a_text_layer():
    pdf = html_to_pdf(HTML)
    assert pdf.startswith(b"%PDF")
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    assert "Statement of Account" in doc[0].get_text()


def test_long_html_flows_onto_more_pages():
    rows = "".join(f"<p>Row {i} of the table</p>" for i in range(300))
    assert pymupdf.open(stream=html_to_pdf(rows), filetype="pdf").page_count >= 2


def test_page_to_png_and_back_to_an_image_only_pdf():
    png = pdf_page_to_png(html_to_pdf(HTML), dpi=100)
    assert png.startswith(b"\x89PNG")
    width, height = Image.open(io.BytesIO(png)).size
    assert 800 <= width <= 850 and height > width             # A4 at 100 dpi is about 827 wide
    scanned = pymupdf.open(stream=images_to_pdf([png, png]), filetype="pdf")
    assert scanned.page_count == 2 and scanned[0].get_text().strip() == ""


def test_same_input_gives_identical_bytes():
    assert html_to_pdf(HTML) == html_to_pdf(HTML)
    png = pdf_page_to_png(html_to_pdf(HTML), dpi=72)
    assert pdf_page_to_png(html_to_pdf(HTML), dpi=72) == png
    assert images_to_pdf([png, png]) == images_to_pdf([png, png])
    assert images_to_tiff([png]) == images_to_tiff([png])


def test_images_to_tiff_keeps_every_page():
    png = pdf_page_to_png(html_to_pdf(HTML), dpi=72)
    assert Image.open(io.BytesIO(images_to_tiff([png, png, png]))).n_frames == 3


# ---- plan 2: Indian scripts and card pages ----
import random

from conftest import ink_share, needs_fonts, pdf_text
from corpusgen.render import card_on_page


@needs_fonts
def test_devanagari_round_trips_through_the_text_layer():
    assert "विक्रय पत्र" in pdf_text(html_to_pdf("<p>विक्रय पत्र</p>"))


@needs_fonts
def test_tamil_round_trips_through_the_text_layer():
    assert "கிரைய பத்திரம்" in pdf_text(html_to_pdf("<p>கிரைய பத்திரம்</p>"))


@needs_fonts
def test_devanagari_page_is_not_tofu():
    png = pdf_page_to_png(html_to_pdf("<h1>अंक पत्र विक्रय पत्र आयकर विभाग</h1>"), dpi=100)
    assert ink_share(png) > 0.0005          # one heading line on an A4 page; blank is 0


@needs_fonts
def test_hand_class_renders_in_caveat():
    pdf = html_to_pdf('<p class="hand">Ramesh Kumar</p>')
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        fonts = {f[3] for f in doc[0].get_fonts()}
    assert any("caveat" in name.lower() for name in fonts)


def test_card_page_size():
    with pymupdf.open(stream=html_to_pdf("<p>x</p>", page="card"), filetype="pdf") as d:
        assert (round(d[0].rect.width), round(d[0].rect.height)) == (243, 153)


def test_card_on_page_is_deterministic_and_larger():
    card = pdf_page_to_png(html_to_pdf("<p>SPECIMEN</p>", page="card"), dpi=300)
    for kind in ("scan", "photo"):
        a = card_on_page(card, random.Random(1), kind)
        assert a == card_on_page(card, random.Random(1), kind)
        assert Image.open(io.BytesIO(a)).width > Image.open(io.BytesIO(card)).width


@needs_fonts
def test_text_inside_inline_tags_survives_on_indian_pages():
    text = pdf_text(html_to_pdf("<p>आधार</p><p><b>2345 6789 0123</b> and <span>more</span></p>"))
    assert "2345 6789 0123" in text and "more" in text


def test_a_scanned_card_is_at_true_size_at_300_dpi():
    card = pdf_page_to_png(html_to_pdf("<p>SPECIMEN</p>", page="card"), dpi=300)
    page = Image.open(io.BytesIO(card_on_page(card, random.Random(2), "scan")))
    assert page.width == round(8.27 * 300)


def test_bilevel_tiff_keeps_pages_and_is_far_smaller():
    page = pdf_page_to_png(html_to_pdf(HTML + "<p>Opening Balance 10,000.00 Closing Balance 12,500.00</p>" * 30), dpi=150)
    grey = images_to_tiff([page] * 4)
    fax = images_to_tiff([page] * 4, bilevel=True)
    opened = Image.open(io.BytesIO(fax))
    assert opened.n_frames == 4 and opened.mode == "1"
    assert len(fax) < len(grey) / 3
