"""One generated document into any file form the bucket holds, plus emails and text-layer traps."""
import csv
import email
import email.policy
import io
import random
import re
import zipfile
from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timedelta, timezone
from typing import Sequence

import pymupdf

from corpusgen.blocks import parse_blocks
from corpusgen.degrade import Damage, damage, to_jpg
from corpusgen.layouts import SPECS, Generated
from corpusgen.layouts.wrappers import email_body
from corpusgen.render import card_on_page, images_to_pdf, images_to_tiff, pdf_page_to_png
from corpusgen.tags import FORMS

MAX_SCANNED_PAGES = 20         # a scanner batch rarely holds more; longer files keep their first 20 pages
MAX_OFFICE_PICTURES = 6

_PICTURES = ("typed_pdf", "scanned_pdf", "jpg", "tiff", "png")
_STATEMENT = _PICTURES + ("xlsx", "csv", "txt", "eml", "docx_pictures", "zip")
_APPLICATION = _PICTURES + ("docx_text", "docx_pictures", "pptx_pictures", "eml", "zip")
_LEGAL = _PICTURES + ("docx_text", "docx_pictures", "eml", "rtf")
_ID = ("scanned_pdf", "jpg", "tiff", "png", "docx_pictures", "eml")

FORMS_BY_KIND: dict[str, tuple[str, ...]] = {
    "bank_statement": _STATEMENT,
    "card_statement": _STATEMENT,
    "salary_slip": _PICTURES + ("eml", "docx_text", "docx_pictures", "txt"),
    "itr": _PICTURES + ("eml", "docx_pictures", "txt"),
    "loan_application": _APPLICATION,
    "card_application": _APPLICATION,
    "audited_statements": _PICTURES + ("xlsx", "pptx_pictures", "docx_text", "eml"),
    "annual_report": _PICTURES + ("pptx_pictures", "docx_text", "eml"),
    "gst_registration": _PICTURES + ("eml", "docx_pictures"),
    "gst_return": _PICTURES + ("eml", "xlsx", "docx_pictures"),
    "marksheet_x": _PICTURES + ("docx_pictures", "eml"),
    "marksheet_xii": _PICTURES + ("docx_pictures", "eml"),
    "pan": _ID, "passport": _ID, "driving_licence": _ID, "voter_id": _ID,
    "aadhaar": _ID + ("typed_pdf",),
    "gst_invoice": _PICTURES + ("xlsx", "eml"),
    "provisional_accounts": _PICTURES + ("xlsx", "docx_text"),
    "salary_certificate": _PICTURES + ("docx_text", "rtf"),
    "house_photo": ("jpg", "png"),
    "blank_page": ("scanned_pdf", "jpg", "tiff"),
}
for _kind in ("rent_agreement", "loan_agreement", "power_of_attorney", "service_agreement", "sale_deed",
              "agreement_to_sell", "valuation_report", "title_report", "mortgage_deed",
              "certificate_of_incorporation", "moa", "aoa", "board_resolution", "partnership_deed"):
    FORMS_BY_KIND[_kind] = _LEGAL

EXTENSION = {"typed_pdf": ".pdf", "scanned_pdf": ".pdf", "jpg": ".jpg", "tiff": ".tif", "png": ".png",
             "docx_text": ".docx", "docx_pictures": ".docx", "xlsx": ".xlsx", "pptx_pictures": ".pptx",
             "eml": ".eml", "txt": ".txt", "rtf": ".rtf", "csv": ".csv", "zip": ".zip"}


_ZIP_TIME = (2024, 1, 1, 0, 0, 0)
_CORE_DATES = re.compile(rb"(<dcterms:(created|modified)[^>]*>)[^<]*(</dcterms:\2>)")


def stable_archive(data: bytes) -> bytes:
    """The same ZIP-based file with fixed timestamps inside, so one document and one seed
    always give the same bytes (and so the same checksum in the inventory)."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename == "docProps/core.xml":
                content = _CORE_DATES.sub(rb"\g<1>2024-01-01T00:00:00Z\g<3>", content)
            info = zipfile.ZipInfo(item.filename, date_time=_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            target.writestr(info, content)
    return out.getvalue()


def forms_for(kind: str) -> tuple[str, ...]:
    return FORMS_BY_KIND.get(kind, _PICTURES)


def page_images(made: Generated, harm: Damage, rng: random.Random, pages: int,
                kind: str = "scan") -> list[bytes]:
    """Damaged pictures of the first `pages` pages; ID cards are shown on a page or a desk."""
    card = SPECS[made.layout].page == "card" if made.layout in SPECS else False
    images = []
    for i in range(min(pages, made.pages)):
        png = pdf_page_to_png(made.pdf, page=i, dpi=300 if card else 150)
        if card:
            png = card_on_page(png, rng, kind)
        images.append(damage(png, harm, rng))
    return images


def _docx_text(made: Generated) -> bytes:
    import docx
    document = docx.Document()
    for block in parse_blocks(made.html):
        if block[0] == "heading":
            document.add_heading(block[1], level=1)
        elif block[0] == "para":
            document.add_paragraph(block[1])
        else:
            rows = block[1]
            width = max(len(row) for row in rows)
            table = document.add_table(rows=len(rows), cols=width)
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    table.cell(r, c).text = cell
    out = io.BytesIO()
    document.save(out)
    return stable_archive(out.getvalue())


def _docx_pictures(images: Sequence[bytes]) -> bytes:
    import docx
    from docx.shared import Inches
    document = docx.Document()
    for png in images:
        document.add_picture(io.BytesIO(to_jpg(png, 80)), width=Inches(6.0))
    out = io.BytesIO()
    document.save(out)
    return stable_archive(out.getvalue())


def _pptx_pictures(images: Sequence[bytes]) -> bytes:
    from pptx import Presentation
    from pptx.util import Inches
    deck = Presentation()
    for png in images:
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_picture(io.BytesIO(to_jpg(png, 80)), Inches(1.5), Inches(0.2), height=Inches(7.0))
    out = io.BytesIO()
    deck.save(out)
    return stable_archive(out.getvalue())


def _xlsx(made: Generated) -> bytes:
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = "Statement"
    for block in parse_blocks(made.html):
        if block[0] == "table":
            for row in block[1]:
                sheet.append(row)
            sheet.append([])
        else:
            sheet.append([block[1]])
    out = io.BytesIO()
    book.save(out)
    return stable_archive(out.getvalue())


def _lines(made: Generated) -> list[str]:
    lines = []
    for block in parse_blocks(made.html):
        if block[0] == "table":
            lines += ["   ".join(row) for row in block[1]]
        else:
            lines.append(block[1])
    return lines


def _csv(made: Generated) -> bytes:
    tables = [block[1] for block in parse_blocks(made.html) if block[0] == "table"]
    rows = max(tables, key=len) if tables else [[line] for line in _lines(made)]
    width = max(len(row) for row in rows)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row in rows:
        writer.writerow(list(row) + [""] * (width - len(row)))
    return out.getvalue().encode("utf-8")


def _rtf_escape(text: str) -> str:
    out = []
    for ch in text:
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ord(ch) < 128:
            out.append(ch)
        else:
            code = ord(ch)
            out.append(f"\\u{code - 65536 if code > 32767 else code}?")
    return "".join(out)


def _rtf(made: Generated) -> bytes:
    body = "".join(f"{_rtf_escape(line)}\\par\n" for line in _lines(made))
    return ("{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}\\f0\\fs20\n" + body + "}").encode("ascii")


def _zip(made: Generated) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"{made.kind or 'document'}.pdf", made.pdf)
    return stable_archive(out.getvalue())


def email_with(attachments: Sequence[tuple[str, bytes]], body: str, rng: random.Random,
               nested: bytes | None = None) -> bytes:
    """An RFC 5322 email with the given attachments; sender and subject are fictional."""
    message = EmailMessage()
    message["From"] = f"customer{rng.randrange(100, 9999)}@mail.example"
    message["To"] = f"loans.branch{rng.randrange(10, 99)}@bank.example"
    message["Subject"] = rng.choice(("Documents for loan application", "KYC documents", "Requested documents",
                                     "Fwd: documents", "Statement and salary slips"))
    when = datetime(2019, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=rng.randrange(7 * 365 * 86400))
    message["Date"] = format_datetime(when)
    message.set_content(body)
    for name, data in attachments:
        maintype, subtype = _mime(name)
        message.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    if nested is not None:
        message.add_attachment(email.message_from_bytes(nested, policy=email.policy.default),
                               filename="forwarded.eml")
    if message.is_multipart():
        message.set_boundary(f"=============={rng.getrandbits(64):020d}==")      # not the library's random one
    return message.as_bytes()


def _mime(name: str) -> tuple[str, str]:
    lower = name.lower()
    for ending, kind in ((".pdf", ("application", "pdf")), (".jpg", ("image", "jpeg")), (".jpeg", ("image", "jpeg")),
                         (".png", ("image", "png")), (".tif", ("image", "tiff")), (".zip", ("application", "zip")),
                         (".docx", ("application", "vnd.openxmlformats-officedocument.wordprocessingml.document")),
                         (".xlsx", ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"))):
        if lower.endswith(ending):
            return kind
    return "application", "octet-stream"


def to_form(made: Generated, form: str, harm: Damage, rng: random.Random) -> tuple[bytes, str]:
    """The document written in `form`; returns the bytes and the usual extension."""
    if form not in FORMS:
        raise KeyError(f"unknown form {form!r}")
    extension = EXTENSION[form]
    if form == "typed_pdf":
        return made.pdf, extension
    if form == "scanned_pdf":
        return images_to_pdf(page_images(made, harm, rng, MAX_SCANNED_PAGES, "scan")), extension
    if form == "tiff":
        images = page_images(made, harm, rng, MAX_SCANNED_PAGES, "scan")
        return images_to_tiff(images, bilevel=len(images) > 2), extension     # long batches are fax-style
    if form == "jpg":
        return to_jpg(page_images(made, harm, rng, 1, "photo")[0], quality=80), extension
    if form == "png":
        return page_images(made, harm, rng, 1, "scan")[0], extension
    if form == "docx_text":
        return _docx_text(made), extension
    if form == "docx_pictures":
        return _docx_pictures(page_images(made, harm, rng, MAX_OFFICE_PICTURES, "scan")), extension
    if form == "pptx_pictures":
        return _pptx_pictures(page_images(made, harm, rng, MAX_OFFICE_PICTURES, "scan")), extension
    if form == "xlsx":
        return _xlsx(made), extension
    if form == "txt":
        return ("\n".join(_lines(made)) + "\n").encode("utf-8"), extension
    if form == "csv":
        return _csv(made), extension
    if form == "rtf":
        return _rtf(made), extension
    if form == "zip":
        return _zip(made), extension
    name = f"{made.kind or 'document'}.pdf"
    return email_with([(name, made.pdf)], email_body(rng, 1), rng), extension


# ------------------------------------------------------------------- text-layer traps

def stamp_only_text(scanned: bytes) -> bytes:
    """A scanned page whose only real text is a download stamp."""
    with pymupdf.open(stream=scanned, filetype="pdf") as doc:
        doc[0].insert_text((40, 30), "Downloaded on 12/03/2021", fontsize=8)
        return doc.tobytes(deflate=True, no_new_id=True)


def _garble(word: str, rng: random.Random) -> str:
    letters = list(word)
    for i in range(0, len(letters) - 1, 2):
        if rng.random() < 0.5:
            letters[i], letters[i + 1] = letters[i + 1], letters[i]
    return "".join(rng.choice("xzqjkvwb") if c.lower() in "aeiou" and rng.random() < 0.6 else c for c in letters)


def bad_text_layer(scanned: bytes, rng: random.Random, source_text: str = "") -> bytes:
    """An invisible text layer of OCR-like nonsense over a scan, as cheap scanner software writes."""
    words = source_text.split() or ["".join(rng.choice("bcdfghklmnprst") for _ in range(6)) for _ in range(150)]
    garbled = " ".join(_garble(w, rng) for w in words)
    with pymupdf.open(stream=scanned, filetype="pdf") as doc:
        page = doc[0]
        page.insert_textbox(page.rect + (30, 30, -30, -30), garbled, fontsize=7, render_mode=3)
        return doc.tobytes(deflate=True, no_new_id=True)


_KRUTIDEV = {
    "क": "d", "ख": "[k", "ग": "x", "घ": "?k", "च": "p", "छ": "N", "ज": "t", "झ": ">", "ट": "V", "ठ": "B",
    "ड": "M", "ढ": "<", "ण": ".k", "त": "r", "थ": "Fk", "द": "n", "ध": "/k", "न": "u", "प": "i", "फ": "Q",
    "ब": "c", "भ": "Hk", "म": "e", "य": ";", "र": "j", "ल": "y", "व": "o", "श": "'k", "ष": '"k', "स": "l",
    "ह": "g", "अ": "v", "आ": "vk", "इ": "b", "ई": "bZ", "उ": "m", "ऊ": "Å", "ए": ",", "ऐ": ",s", "ओ": "vks",
    "औ": "vkS", "ा": "k", "ि": "f", "ी": "h", "ु": "q", "ू": "w", "े": "s", "ै": "S", "ो": "ks", "ौ": "kS",
    "ं": "a", "ँ": "¡", "्": "~", "ः": "%", "ृ": "`", "।": "A", "़": "+", "ॅ": "W", "ऋ": "_", "ञ": "¥",
    "ङ": "³", "ळ": "G",
}


def to_legacy_font(text: str) -> str:
    """Devanagari as a pre-Unicode font stores it: Latin letters that are not words."""
    return "".join(_KRUTIDEV.get(ch, ch if not ("ऀ" <= ch <= "ॿ") else "~") for ch in text)


def old_font_hindi_pdf(made: Generated) -> bytes:
    """A Hindi document typed in an old font: it looks right but its text extracts as Latin gibberish."""
    out = pymupdf.open()
    with pymupdf.open(stream=made.pdf, filetype="pdf") as source:
        for page in source:
            text = to_legacy_font(page.get_text())
            png = page.get_pixmap(dpi=150).tobytes("png")
            target = out.new_page(width=page.rect.width, height=page.rect.height)
            target.insert_image(target.rect, stream=png)
            target.insert_textbox(target.rect + (36, 36, -36, -36), text, fontsize=8, fontname="helv", render_mode=3)
    data = out.tobytes(deflate=True, no_new_id=True)
    out.close()
    return data
