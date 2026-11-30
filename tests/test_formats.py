import csv
import email
import io
import random
import zipfile

import pymupdf
import pytest

from corpusgen.blocks import parse_blocks
from corpusgen.degrade import MILD
from corpusgen.formats import (FORMS, FORMS_BY_KIND, bad_text_layer, email_with, old_font_hindi_pdf, stamp_only_text,
                               to_form)
from corpusgen.layouts import generate
from docsort.opener import enough_real_words, sniff_format
from docsort.taxonomy import DocType as T

SNIFFED = {"typed_pdf": "pdf", "scanned_pdf": "pdf", "jpg": "jpg", "tiff": "tiff", "png": "png",
           "docx_text": "docx", "docx_pictures": "docx", "xlsx": "xlsx", "pptx_pictures": "pptx",
           "eml": "eml", "txt": "txt", "zip": "zip"}
BANK = generate(T.BANK_STATEMENT, "bank_a", random.Random(1))


def test_blocks_find_headings_paragraphs_and_tables():
    blocks = parse_blocks("<h1>Bank</h1><h2>Statement of Account</h2><p>Period</p>"
                          "<table><tr><th>Date</th><th>Amount</th></tr><tr><td>01-04</td><td>10.00</td></tr></table>")
    assert blocks[0] == ("heading", "Bank") and blocks[1] == ("heading", "Statement of Account")
    assert blocks[2] == ("para", "Period") and blocks[3] == ("table", [["Date", "Amount"], ["01-04", "10.00"]])


@pytest.mark.parametrize("form", FORMS_BY_KIND["bank_statement"])
def test_every_bank_statement_form_has_the_right_bytes(form):
    data, extension = to_form(BANK, form, MILD, random.Random(2))
    assert extension.startswith(".")
    if form == "rtf":
        assert data.startswith(b"{\\rtf1")
    elif form == "csv":
        rows = list(csv.reader(data.decode("utf-8").splitlines()))
        assert len(rows) > 3 and len({len(row) for row in rows}) == 1
    else:
        assert sniff_format(data) == SNIFFED[form]


def test_all_forms_are_known():
    for forms in FORMS_BY_KIND.values():
        assert set(forms) <= set(FORMS)


def test_docx_text_holds_the_words_and_xlsx_the_rows():
    docx, _ = to_form(BANK, "docx_text", MILD, random.Random(3))
    assert b"Statement of Account" in zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml")
    xlsx, _ = to_form(BANK, "xlsx", MILD, random.Random(3))
    names = zipfile.ZipFile(io.BytesIO(xlsx)).namelist()
    assert any(name.startswith("xl/worksheets/") for name in names)


def test_picture_office_files_hold_images():
    docx, _ = to_form(BANK, "docx_pictures", MILD, random.Random(4))
    assert any(n.startswith("word/media/") for n in zipfile.ZipFile(io.BytesIO(docx)).namelist())
    pptx, _ = to_form(BANK, "pptx_pictures", MILD, random.Random(4))
    assert any(n.startswith("ppt/media/") for n in zipfile.ZipFile(io.BytesIO(pptx)).namelist())


def test_email_with_three_attachments_parses_back():
    data = email_with([("a.pdf", BANK.pdf), ("b.pdf", BANK.pdf), ("c.jpg", b"\xff\xd8\xff" + b"0" * 2000)],
                      "Please find attached.", random.Random(5))
    message = email.message_from_bytes(data)
    names = [part.get_filename() for part in message.walk() if part.get_filename()]
    assert names == ["a.pdf", "b.pdf", "c.jpg"] and sniff_format(data) == "eml"


def test_bad_text_layer_extracts_as_nonsense():
    scanned, _ = to_form(BANK, "scanned_pdf", MILD, random.Random(6))
    with pymupdf.open(stream=BANK.pdf, filetype="pdf") as doc:
        source = doc[0].get_text()
    trapped = bad_text_layer(scanned, random.Random(6), source)
    with pymupdf.open(stream=trapped, filetype="pdf") as doc:
        text = doc[0].get_text()
    assert len(text) > 200 and not enough_real_words(text)


def test_stamp_only_text_has_only_a_stamp():
    scanned, _ = to_form(BANK, "scanned_pdf", MILD, random.Random(7))
    with pymupdf.open(stream=stamp_only_text(scanned), filetype="pdf") as doc:
        text = doc[0].get_text()
    assert "Downloaded" in text and not enough_real_words(text)


def test_old_font_hindi_reads_as_latin_gibberish():
    deed = generate(T.PROPERTY_COLLATERAL, "sale_deed_hi", random.Random(8))
    with pymupdf.open(stream=old_font_hindi_pdf(deed), filetype="pdf") as doc:
        text = doc[0].get_text()
        has_image = bool(doc[0].get_images())
    assert has_image and not any("ऀ" <= c <= "ॿ" for c in text) and not enough_real_words(text)


def test_a_long_scan_saved_as_tiff_is_a_bilevel_fax_style_file():
    from PIL import Image
    from corpusgen.layouts import GenOptions
    long_doc = generate(T.BANK_STATEMENT, "bank_a", random.Random(9), GenOptions(min_pages=12))
    data, _ = to_form(long_doc, "tiff", MILD, random.Random(9))
    image = Image.open(io.BytesIO(data))
    assert image.n_frames >= 12 and image.mode == "1" and len(data) < 3_000_000
    short, _ = to_form(BANK, "tiff", MILD, random.Random(9))
    assert Image.open(io.BytesIO(short)).mode == "L"


@pytest.mark.parametrize("form", ["docx_text", "docx_pictures", "xlsx", "pptx_pictures", "eml", "zip", "scanned_pdf",
                                  "tiff", "rtf"])
def test_the_same_document_and_seed_give_the_same_bytes(form):
    import time
    first, _ = to_form(BANK, form, MILD, random.Random(11))
    time.sleep(2.1)                       # zip timestamps have two-second resolution
    second, _ = to_form(BANK, form, MILD, random.Random(11))
    assert first == second
