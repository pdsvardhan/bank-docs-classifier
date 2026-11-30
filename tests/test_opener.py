import io
import zipfile

from PIL import Image
from docsort.opener import Lane, enough_real_words, open_file, sniff_format
from corpusgen.degrade import to_jpg
from corpusgen.render import pdf_page_to_png
from conftest import (ENGLISH, HINDI, OLD_FONT_HINDI, big_png, locked_pdf, owner_locked_pdf,
                      scanned_pdf, stamp_only_pdf, tiff_pages, truncated_pdf, typed_pdf)


def zip_with(*names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in names:
            z.writestr(n, "x")
    return buf.getvalue()


def test_sniff_format_reads_bytes_only():
    page = pdf_page_to_png(typed_pdf(ENGLISH), dpi=72)
    assert sniff_format(typed_pdf(ENGLISH)) == "pdf"
    assert sniff_format(to_jpg(page)) == "jpg" and sniff_format(page) == "png"
    assert sniff_format(tiff_pages(2)) == "tiff"
    assert sniff_format(zip_with("word/document.xml")) == "docx"
    assert sniff_format(zip_with("xl/workbook.xml")) == "xlsx"
    assert sniff_format(zip_with("ppt/presentation.xml")) == "pptx"
    assert sniff_format(zip_with("a.txt")) == "zip"
    assert sniff_format(b"From: a@example.com\r\nSubject: PFA\r\n\r\nPlease find attached.") == "eml"
    assert sniff_format(ENGLISH.encode("utf-8")) == "txt"
    assert sniff_format(b"") == "empty" and sniff_format(b"\x00\x01\x02\x03" * 50) == "unknown"


def test_enough_real_words():
    assert enough_real_words(ENGLISH) and enough_real_words(HINDI)
    assert sum(c.isalnum() for c in OLD_FONT_HINDI) >= 120
    assert not enough_real_words(OLD_FONT_HINDI)                 # long enough, but not words
    assert not enough_real_words("Downloaded on 12/03/2021")      # too short
    assert not enough_real_words("l1I|! ;:., ~~ ^^ rn rn " * 10)


def test_typed_pdf_goes_to_the_text_lane():
    opened = open_file(typed_pdf(ENGLISH))
    assert (opened.lane, opened.real_format, opened.page_count) == (Lane.TEXT, "pdf", 1)
    assert "Statement of Account" in opened.text and opened.first_page_png is None


def test_pictures_go_to_the_picture_lane():
    for data, fmt in [(scanned_pdf(ENGLISH), "pdf"), (to_jpg(pdf_page_to_png(typed_pdf(ENGLISH))), "jpg")]:
        opened = open_file(data)
        assert (opened.lane, opened.real_format, opened.text) == (Lane.PICTURE, fmt, "")
        assert opened.first_page_png.startswith(b"\x89PNG")


def test_text_that_is_only_a_stamp_or_nonsense_is_a_picture():
    assert open_file(stamp_only_pdf()).lane == Lane.PICTURE
    assert open_file(typed_pdf(OLD_FONT_HINDI)).lane == Lane.PICTURE


def test_only_page_one_of_a_multi_page_picture_is_rendered():
    tiff = open_file(tiff_pages(3))
    assert (tiff.lane, tiff.page_count) == (Lane.PICTURE, 3)
    one_page = Image.open(io.BytesIO(open_file(tiff_pages(1)).first_page_png)).size
    assert Image.open(io.BytesIO(tiff.first_page_png)).size == one_page
    assert open_file(scanned_pdf(ENGLISH, pages=20)).page_count == 20


def test_huge_images_are_shrunk_and_small_ones_left_alone():
    assert max(Image.open(io.BytesIO(open_file(big_png()).first_page_png)).size) == 2000
    small = pdf_page_to_png(typed_pdf(ENGLISH), dpi=72)
    assert Image.open(io.BytesIO(open_file(small).first_page_png)).size == Image.open(io.BytesIO(small)).size


def test_files_that_cannot_be_opened():
    assert (open_file(b"").lane, open_file(b"").reason) == (Lane.CANNOT_OPEN, "empty")
    assert open_file(locked_pdf()).reason == "locked"
    assert open_file(truncated_pdf()).reason == "damaged"
    assert open_file(zip_with("word/document.xml")).reason == "damaged"        # its XML does not parse
    assert open_file(b"\x00\x01\x02\x03" * 50).reason == "unsupported"


def test_a_cut_off_pdf_repaired_into_a_blank_page_is_damaged():
    import random
    from corpusgen.layouts import generate
    from docsort.taxonomy import DocType
    cut = generate(DocType.BANK_STATEMENT, "bank_a", random.Random(7)).pdf[:2048]
    opened = open_file(cut)
    assert (opened.lane, opened.reason) == (Lane.CANNOT_OPEN, "damaged")


def test_fixed_signatures_win_over_a_pdf_marker():
    stored = io.BytesIO()
    with zipfile.ZipFile(stored, "w", zipfile.ZIP_STORED) as z:
        z.writestr("a.pdf", typed_pdf(ENGLISH))
        z.writestr("b.pdf", typed_pdf(ENGLISH))
    assert sniff_format(stored.getvalue()) == "zip"
    assert open_file(stored.getvalue()).reason == "unsupported"
    mail = b"From: a@example.com\r\nSubject: your file\r\n\r\nThe attachment starts with %PDF-1.7 as usual.\r\n"
    assert sniff_format(mail) == "eml"


def test_sniffing_never_raises_on_corrupt_archives():
    import random
    deflated = io.BytesIO()
    with zipfile.ZipFile(deflated, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<w:document>" + "text " * 200 + "</w:document>")
        z.writestr("[Content_Types].xml", "<Types/>")
    base = deflated.getvalue()
    rng = random.Random(7)
    for _ in range(600):
        data = bytearray(base)
        for _ in range(rng.randrange(1, 6)):
            data[rng.randrange(4, len(data))] = rng.randrange(256)
        assert isinstance(sniff_format(bytes(data)), str)
        assert open_file(bytes(data)).lane is not None


def test_a_pdf_with_huge_pages_is_rendered_at_the_working_size():
    photo = Image.open(io.BytesIO(big_png()))
    as_pdf = io.BytesIO()
    photo.save(as_pdf, format="PDF")              # one pixel per point: a 6000 by 8000 point page
    opened = open_file(as_pdf.getvalue())
    assert (opened.lane, opened.reason) == (Lane.PICTURE, None)
    assert max(Image.open(io.BytesIO(opened.first_page_png)).size) == 2000


def test_owner_password_alone_does_not_lock_a_pdf():
    assert open_file(owner_locked_pdf()).lane == Lane.TEXT


def test_text_files():
    assert open_file(ENGLISH.encode("utf-8")).lane == Lane.TEXT
    assert open_file(b"ok").reason == "empty"


# ---- plan 2: every format ----
import random as _random
import time

import pytest

from conftest import devanagari_page_png
from corpusgen.degrade import MILD, exif_turned_jpg
from corpusgen.formats import email_with, old_font_hindi_pdf, to_form
from corpusgen.layouts import generate as _generate
from corpusgen.render import html_to_pdf
from docsort.rates import BRIEF_FORMAT_OF, BRIEF_FORMAT_SHARES
from docsort.taxonomy import DocType as _T

_BANK = _generate(_T.BANK_STATEMENT, "bank_a", _random.Random(1))
_ENCRYPTED_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 500 + "EncryptionInfo".encode("utf-16-le") + b"\x00" * 600
_PLAIN_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 500 + "WordDocument".encode("utf-16-le") + b"\x00" * 600


def _form(form):
    return to_form(_BANK, form, MILD, _random.Random(2))[0]


def test_sniffing_rtf_csv_and_ole():
    assert sniff_format(_form("rtf")) == "rtf"
    assert sniff_format(_form("csv")) == "csv"
    assert sniff_format(_PLAIN_OLE) == "ole"
    assert sniff_format(b"one line, with a comma\nand another line without") == "txt"


@pytest.mark.parametrize("form,fmt", [("docx_text", "docx"), ("xlsx", "xlsx"), ("rtf", "rtf"), ("csv", "csv"),
                                      ("txt", "txt")])
def test_text_bearing_formats_go_to_the_text_lane(form, fmt):
    opened = open_file(_form(form))
    assert (opened.lane, opened.real_format) == (Lane.TEXT, fmt) and "Statement of Account" in opened.text \
        or (opened.lane, opened.real_format) == (Lane.TEXT, fmt) and form == "csv"


@pytest.mark.parametrize("form,fmt", [("docx_pictures", "docx"), ("pptx_pictures", "pptx")])
def test_picture_only_office_files_go_to_the_picture_lane(form, fmt):
    opened = open_file(_form(form))
    assert (opened.lane, opened.real_format) == (Lane.PICTURE, fmt) and opened.first_page_png
    assert opened.parts >= 1


def test_email_uses_its_first_usable_attachment():
    mail = email_with([("empty.pdf", b""), ("archive.zip", _form("zip")), ("locked.pdf", locked_pdf()),
                       ("stmt.pdf", _BANK.pdf)], "Please find attached.", _random.Random(3))
    opened = open_file(mail)
    assert (opened.lane, opened.real_format, opened.container) == (Lane.TEXT, "eml", "eml")
    assert "Statement of Account" in opened.text and opened.parts == 4


def test_email_inside_an_email_is_followed_two_deep_only():
    inner = email_with([("stmt.pdf", _BANK.pdf)], "inner", _random.Random(4))
    middle = email_with([], "middle", _random.Random(5), nested=inner)
    outer = email_with([], "outer", _random.Random(6), nested=middle)
    assert "Statement of Account" in open_file(middle).text
    assert "Statement of Account" not in open_file(outer).text


def test_email_with_nothing_usable_falls_back_to_its_body_or_gives_up():
    with_body = email_with([("archive.zip", _form("zip"))],
                           "Dear Sir, please find the statement of my account for the last six months attached "
                           "to this message. Kindly process my loan application at the earliest.", _random.Random(7))
    assert open_file(with_body).lane is Lane.TEXT
    bare = email_with([("archive.zip", _form("zip"))], "PFA", _random.Random(8))
    assert (open_file(bare).lane, open_file(bare).reason) == (Lane.CANNOT_OPEN, "no_usable_part")


def test_encrypted_office_files_are_locked_and_other_ole_unsupported():
    assert open_file(_ENCRYPTED_OLE).reason == "locked"
    assert open_file(_PLAIN_OLE).reason == "unsupported"


def test_corrupt_office_xml_is_damaged_and_never_raises():
    broken = io.BytesIO()
    with zipfile.ZipFile(broken, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook")
        z.writestr("xl/sharedStrings.xml", "<sst><si><t>half")
    assert open_file(broken.getvalue()).reason == "damaged"


def test_huge_spreadsheet_and_many_slides_open_quickly():
    from openpyxl import Workbook
    book = Workbook()
    for i in range(50_000):
        book.active.append([f"row {i}", "Statement of Account opening balance closing balance", i])
    big = io.BytesIO()
    book.save(big)
    start = time.perf_counter()
    assert open_file(big.getvalue()).lane is Lane.TEXT
    assert time.perf_counter() - start < 2.0
    from corpusgen.formats import _pptx_pictures
    page = pdf_page_to_png(_BANK.pdf, dpi=60)
    deck = _pptx_pictures([page] * 80)
    start = time.perf_counter()
    assert open_file(deck).lane is Lane.PICTURE
    assert time.perf_counter() - start < 2.0


def test_a_200_page_pdf_opens_quickly_from_page_one():
    import pymupdf
    long = pymupdf.open()
    with pymupdf.open(stream=_BANK.pdf, filetype="pdf") as one:
        for _ in range(200):
            long.insert_pdf(one, from_page=0, to_page=0)
    data = long.tobytes()
    start = time.perf_counter()
    opened = open_file(data)
    assert (opened.lane, opened.page_count) == (Lane.TEXT, 200)
    assert time.perf_counter() - start < 2.0


def test_typed_tamil_reads_as_text_and_old_font_hindi_as_a_picture():
    from conftest import needs_fonts  # noqa: F401
    tamil = html_to_pdf("<p>" + " ".join(["கிரைய பத்திரம் விற்பவர் வாங்குபவர் சொத்து விவரம்"] * 8) + "</p>")
    assert open_file(tamil).lane is Lane.TEXT
    deed = _generate(_T.PROPERTY_COLLATERAL, "sale_deed_hi", _random.Random(9))
    assert open_file(old_font_hindi_pdf(deed)).lane is Lane.PICTURE


def test_mixed_english_and_devanagari_counts_indian_words():
    assert enough_real_words("Sale deed विक्रय पत्र विक्रेता क्रेता संपत्ति xq zzkrt " * 4)


def test_exif_turned_photos_come_upright():
    page = pdf_page_to_png(_BANK.pdf, dpi=60)
    original = Image.open(io.BytesIO(page)).size
    opened = open_file(exif_turned_jpg(page, 6))
    assert Image.open(io.BytesIO(opened.first_page_png)).size == original


def test_every_real_format_maps_to_a_brief_format():
    for real in ("pdf", "jpg", "png", "tiff", "docx", "xlsx", "pptx", "eml", "txt", "rtf", "csv", "zip", "ole",
                 "msg", "unknown", "empty"):
        assert BRIEF_FORMAT_OF[real] in BRIEF_FORMAT_SHARES


def test_english_with_apostrophes_and_brackets_is_still_real_text():
    text = "The customer's balance [Rs. 10,000] is as per the Director's report; see [rule 31] of the Act. " * 3
    assert enough_real_words(text)


def test_a_legacy_indian_font_in_accented_letters_is_not_real_text():
    # Page-one text of a real public Tamil loan form (development split): a non-Unicode Tamil font.
    legacy = ("uÛ|£º Phß Âsn¨£¨ £iÁ® }[PÒ öu›¢x öPõÒÍ @Ási¯ •UQ¯ Âå¯[PÒ @uøÁ¨£k® ¤Ó BÁn[PÒ "
              "E[PÒ uÛ|£º PhøÚ ©ØöÓõ¸ Á[Q°¼¸¢x HSBC-US ©õØÓ Â¸®¤ÚõÀ, •Ê •ßTmi@¯ öŒ¾zxÁuØPõÚ Piu® "
              "@uøÁ¨£k®. £À@ÁÖ @uøÁPÐUS, J@µ wºÄ HSBC-°ß uÛ|£º PhßPÒ @uøÁ¯õÚ {v BÁn[PÒ")
    assert not enough_real_words(legacy)
    english = ("Résumé of the applicant: balance ₹10,000 as on 31 March 2024 © Sahyadri Bank. The plot measures "
               "30 × 40 feet. Interest is charged at 8½% a year on the amount outstanding at the end of the month. ") * 2
    assert enough_real_words(english)


def test_garbled_indian_text_layers_from_real_forms_are_not_real_text():
    # A real Hindi template typed in a pre-Unicode font (development split).
    krutidev = ("lkekU; vf/kdkj&i=- eSa ---------------------- vkRet Jh ---------------------- vk;q ------ o\"kZ fuoklh "
                "dk gksdj esjh fofHkUu LFkkuksa ij py ,oa vpy lEifRr gS rFkk O;kikj ,oa O;olk; Hkh dkQh QSyk gqvk gS] "
                "ftlds dkj.k eSa viuh laifRr ,oa O;olk; dk u rks Vhd ls ns[kHkky dj ikrk gwa")
    assert not enough_real_words(krutidev)
    # Real Tamil forms whose text layer holds stray phonetic letters, or vowel signs before their consonant.
    stray = "தனிநபƵ கʀனுகɩ கான இைணபɩ பு தனிநபƵ கʀனுகɩ கான இைணபɩ பு தனிநபƵ கʀனுகɩ கான இைணபɩ பு தனிநபƵ கʀனுகɩ"
    assert not enough_real_words(stray)
    visual_order = ("வங்கி/கிைளயின் ெபயர்: கணக்கு எண்: திட்டத்தின் ெபயர்: ெபறுநர், கிைள ேமலாளர், வங்கி/கிைளயின் "
                    "ெபயர்: கணக்கு எண்: திட்டத்தின் ெபயர்: ெபறுநர், கிைள ேமலாளர்")
    assert not enough_real_words(visual_order)
    # Well-formed Tamil and Hindi stay text.
    assert enough_real_words("இந்த கிரைய பத்திரம் இன்று விற்பவருக்கும் வாங்குபவருக்கும் இடையே எழுதிக் கொடுக்கப்பட்டது " * 2)
    assert enough_real_words("यह विक्रय पत्र आज दिनांक को विक्रेता एवं क्रेता के मध्य निष्पादित किया गया। ज़िला न्यायालय " * 2)
    # English with brand names in mixed capitals stays text.
    assert enough_real_words("HSBC credit card application form: choose Visa Platinum, MasterCard TravelOne or RuPay "
                             "Cashback and complete the eKYC through NetBanking before the due date of the month. " * 2)


def test_a_dynamic_adobe_form_that_only_shows_a_placeholder_cannot_be_opened():
    placeholder = ("Please wait... If this message is not eventually replaced by the proper contents of the document, "
                   "your PDF viewer may not be able to display this type of document. You can upgrade to the latest "
                   "version of Adobe Reader for Windows, Mac, or Linux by visiting http://www.adobe.com/go/reader_download.")
    opened = open_file(typed_pdf(placeholder))
    assert (opened.lane, opened.reason) == (Lane.CANNOT_OPEN, "unsupported")


def test_indian_text_with_stray_marks_and_letters_is_garbled():
    # Page-one text of a real Marathi vehicle-loan form (development split).
    marathi = ("यु͍ नयन माईȀ वाहन कज˕साठ̕ अजर् हȣांतर̏ त कज˕चा तपͥ शल बँकेचे / िवƕीय संȤेचे नाव खाते ͍ नयिमत/थक̛ त आहे का? "
               "ताǔात घेƑाचे कारणͥ शǽक थक̛ त रőम परतफेड˽चा कालावधी म̻ हने कजर् मंजूर झाǼाची तार̏ ख मंजूर रőम Ȇाजाचा दर")
    assert not enough_real_words(marathi)
