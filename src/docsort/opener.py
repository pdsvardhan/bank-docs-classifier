"""Stage 1: open a file and sort it into one of three lanes.

The lane is chosen from the file's bytes, never from its extension:
usable text, picture (no usable text but it can be shown as an image),
or cannot open (locked, damaged, empty, or a format that is not read).

Word, Excel and PowerPoint files go to the text lane when they hold real words,
and to the picture lane when they hold only pasted pictures. An email is
judged by its first usable attachment, its body being only a wrapper; with no
usable attachment, its body is the document."""
import csv
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from enum import Enum

import pymupdf
from PIL import Image, ImageOps

from docsort import office

pymupdf.TOOLS.mupdf_display_errors(False)      # broken files are expected; keep the console quiet
pymupdf.TOOLS.mupdf_display_warnings(False)

_PICTURE_FORMATS = ("jpg", "png", "tiff")
_OFFICE = ("docx", "xlsx", "pptx")
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MAX_EMAIL_DEPTH = 2          # an email inside an email is followed; one inside that is not
_PDF_RENDER_DPI = 150

_LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
_INDIC_WORD = re.compile(r"[ऀ-෿]{2,}")     # Devanagari through Sinhala
_VOWEL = re.compile(r"[aeiou]", re.IGNORECASE)
_FOUR_CONSONANTS = re.compile(r"[b-df-hj-np-tv-z]{4,}", re.IGNORECASE)
_LEGACY_FONT_TOKEN = re.compile(r"[A-Za-z][~;`\"|^{}%][A-Za-z]|^[~`][A-Za-z]")   # not apostrophes or brackets
_LATIN_1_SYMBOL = re.compile("[\u00a1-\u00ff\u0180-\u02af]")   # accented and phonetic letters old Indian fonts map to
_INNER_CAPITAL = re.compile("[a-z][A-Z]")                     # "vkRet", "lEifRr": a capital inside a word
_INDIC = re.compile("[\u0900-\u0dff]")
_STRAY_IN_INDIC = re.compile("[\u00a1-\u036f]")                # Latin, phonetic or combining marks inside an Indian word
_VOWEL_SIGN = "[\u093e-\u094c\u0bbe-\u0bcc]"                  # Devanagari and Tamil dependent vowel signs
_INDIC_ILL_FORMED = re.compile(f"^[^\u0900-\u0dff]*{_VOWEL_SIGN}|{_VOWEL_SIGN}{{2}}")
_XFA_PLACEHOLDER = re.compile(r"please wait.{0,400}pdf viewer may not be able to display this type of document",
                              re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f]")
_MAIL_HEADERS = (re.compile(r"^from:", re.IGNORECASE | re.MULTILINE),
                 re.compile(r"^subject:", re.IGNORECASE | re.MULTILINE))


class Lane(str, Enum):
    TEXT = "text"
    PICTURE = "picture"
    CANNOT_OPEN = "cannot_open"


@dataclass(frozen=True)
class Opened:
    lane: Lane
    real_format: str               # "pdf", "jpg", "png", "tiff", "docx", "xlsx", "pptx", "zip", "eml", "txt",
                                   # "rtf", "csv", "ole", "empty", "unknown"
    text: str                      # page-one text when the lane is TEXT, otherwise ""
    page_count: int | None
    first_page_png: bytes | None   # set when the lane is PICTURE
    reason: str | None             # set when the lane is CANNOT_OPEN: "empty", "locked", "damaged",
                                   # "unsupported", "no_usable_part"
    parts: int = 1                 # attachments of an email, pages of a PDF, pictures in an Office file
    container: str | None = None   # "eml" when the evidence came from inside an email


def sniff_format(data: bytes) -> str:
    """The file's real format, read from its bytes alone."""
    if not data:
        return "empty"
    # Signatures at the very start of the file come first: a ZIP or an email can
    # hold the letters "%PDF" further in without being a PDF.
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if data.startswith(b"PK\x03\x04"):
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except Exception:                 # a corrupt archive is still an archive
            return "zip"
        for folder, kind in (("word/", "docx"), ("xl/", "xlsx"), ("ppt/", "pptx")):
            if any(name.startswith(folder) for name in names):
                return kind
        return "zip"
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(_OLE):
        return "ole"
    if data.startswith(b"{\\rtf"):
        return "rtf"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = None
    if text is not None and not _CONTROL.search(text):
        head = text[:2000]
        if all(pattern.search(head) for pattern in _MAIL_HEADERS):
            return "eml"
        if _looks_like_csv(text):
            return "csv"
        return "txt"
    if b"%PDF" in data[:1024]:            # a PDF with stray bytes before its header
        return "pdf"
    return "unknown"


def _looks_like_csv(text: str) -> bool:
    """The first 20 non-empty lines parse as comma-separated rows of one width, at least three fields."""
    lines = [line for line in text.splitlines()[:40] if line.strip()][:20]
    if len(lines) < 3:
        return False
    try:
        widths = {len(row) for row in csv.reader(lines)}
    except csv.Error:
        return False
    return len(widths) == 1 and widths.pop() >= 3


def _garbled(token: str) -> bool:
    """True for a word as a broken text layer gives it: symbols or capitals inside Latin letters,
    accented or phonetic letters standing in for an Indian script, or an Indian-script word whose
    vowel signs are out of order (one opens the word, or two follow each other)."""
    if _INDIC.search(token):
        return bool(_STRAY_IN_INDIC.search(token) or _INDIC_ILL_FORMED.search(unicodedata.normalize("NFC", token)))
    return bool(_LEGACY_FONT_TOKEN.search(token) or _LATIN_1_SYMBOL.search(token) or _INNER_CAPITAL.search(token))


def _wordlike(word: str) -> bool:
    return bool(_VOWEL.search(word)) and not _FOUR_CONSONANTS.search(word)


def enough_real_words(text: str, min_chars: int = 80, min_wordlike: float = 0.5,
                      max_legacy_share: float = 0.2) -> bool:
    """True when the text is long enough and most of its words look like real words.

    A word in an Indian script counts as real. A Latin word counts as real when it
    has a vowel and no run of four or more consonants."""
    if sum(1 for c in text if c.isalnum()) < min_chars:
        return False
    latin = _LATIN_WORD.findall(text)
    indic = _INDIC_WORD.findall(text)
    total = len(latin) + len(indic)
    if total == 0:
        return False
    real = len(indic) + sum(1 for word in latin if _wordlike(word))
    if real / total < min_wordlike:
        return False
    # Text typed in a pre-Unicode Indian font extracts as Latin letters broken up by symbols,
    # like "ofd~j;" (Hindi), or as accented letters and signs, like "uÛ|£º" (Tamil).
    tokens = [t for t in text.split() if any(c.isalpha() for c in t)]
    junk = sum(1 for t in tokens if _garbled(t))
    return not tokens or junk / len(tokens) < max_legacy_share


def _png_within(image: Image.Image, long_side: int) -> bytes:
    """PNG bytes of the image, shrunk so its longer side is at most `long_side`."""
    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    longest = max(image.size)
    if longest > long_side:
        factor = long_side / longest
        image = image.resize((max(1, round(image.width * factor)), max(1, round(image.height * factor))),
                             Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _is_blank(image: Image.Image, max_ink_share: float = 0.0005) -> bool:
    """True when almost no pixel is dark: there is nothing on the page to read."""
    histogram = image.convert("L").histogram()
    return sum(histogram[:200]) / max(1, sum(histogram)) < max_ink_share


def _cannot(real_format: str, reason: str, page_count: int | None = None) -> Opened:
    return Opened(Lane.CANNOT_OPEN, real_format, "", page_count, None, reason)


def _open_pdf(data: bytes, long_side: int) -> Opened:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        return _cannot("pdf", "damaged")
    try:
        if doc.needs_pass:
            return _cannot("pdf", "locked")
        pages = doc.page_count
        if pages == 0:
            return _cannot("pdf", "damaged")
        page = doc[0]
        text = page.get_text()
        if _XFA_PLACEHOLDER.search(" ".join(text.split())):
            # A dynamic Adobe form: the file holds only a "Please wait..." page for other viewers.
            return _cannot("pdf", "unsupported", pages)
        if enough_real_words(text):
            return Opened(Lane.TEXT, "pdf", text, pages, None, None, parts=pages)
        # Render straight to the working size. A page can be far larger than A4,
        # and rendering it at full resolution first is slow or impossible.
        zoom = min(_PDF_RENDER_DPI / 72, long_side / max(page.rect.width, page.rect.height, 1.0))
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        if doc.is_repaired and _is_blank(image):
            # A cut-off file can be patched up into an empty page. That is damage, not a scan.
            return _cannot("pdf", "damaged", pages)
        return Opened(Lane.PICTURE, "pdf", "", pages, _png_within(image, long_side), None, parts=pages)
    except Exception:
        return _cannot("pdf", "damaged")
    finally:
        doc.close()


def _open_image(data: bytes, real_format: str, long_side: int) -> Opened:
    try:
        image = Image.open(io.BytesIO(data))
        frames = getattr(image, "n_frames", 1)
        image.seek(0)
        image = ImageOps.exif_transpose(image)          # a phone photo stored turned, with a tag to set it upright
        return Opened(Lane.PICTURE, real_format, "", frames, _png_within(image, long_side), None, parts=frames)
    except Exception:
        return _cannot(real_format, "damaged")


def _open_office(data: bytes, real_format: str, long_side: int) -> Opened:
    try:
        reader = {"docx": office.docx_text, "xlsx": office.xlsx_text, "pptx": office.pptx_text}[real_format]
        text = reader(data)
        pictures = office.media_count(data)
        if enough_real_words(text):
            return Opened(Lane.TEXT, real_format, text, None, None, None, parts=max(1, pictures))
        png = office.first_media_png(data, long_side)
    except Exception:                                   # OfficeDamaged, or anything else a broken file raises
        return _cannot(real_format, "damaged")
    if png is not None:
        return Opened(Lane.PICTURE, real_format, "", None, png, None, parts=pictures)
    return _cannot(real_format, "empty")


def _open_email(data: bytes, long_side: int, depth: int) -> Opened:
    try:
        body, attachments = office.email_parts(data)
    except Exception:
        return _cannot("eml", "damaged")
    if depth < MAX_EMAIL_DEPTH:
        for _, payload in attachments:
            inner = open_file(payload, long_side, _depth=depth + 1)
            if inner.lane is not Lane.CANNOT_OPEN:
                return Opened(inner.lane, "eml", inner.text, inner.page_count, inner.first_page_png, None,
                              parts=len(attachments), container="eml")
    if enough_real_words(body):
        return Opened(Lane.TEXT, "eml", body, 1, None, None, parts=len(attachments), container="eml")
    return Opened(Lane.CANNOT_OPEN, "eml", "", None, None, "no_usable_part", parts=len(attachments),
                  container="eml")


def _open_text(text: str, real_format: str) -> Opened:
    if enough_real_words(text):
        return Opened(Lane.TEXT, real_format, text, 1, None, None)
    return _cannot(real_format, "empty")


def open_file(data: bytes, working_long_side: int = 2000, _depth: int = 0) -> Opened:
    """Opens a file from its bytes and chooses its lane."""
    real_format = sniff_format(data)
    if real_format == "empty":
        return _cannot("empty", "empty")
    if real_format == "pdf":
        return _open_pdf(data, working_long_side)
    if real_format in _PICTURE_FORMATS:
        return _open_image(data, real_format, working_long_side)
    if real_format in _OFFICE:
        return _open_office(data, real_format, working_long_side)
    if real_format == "eml":
        return _open_email(data, working_long_side, _depth)
    if real_format in ("txt", "csv"):
        return _open_text(data.decode("utf-8"), real_format)
    if real_format == "rtf":
        return _open_text(office.rtf_text(data), "rtf")
    if real_format == "ole":
        return _cannot("ole", "locked" if office.ole_is_encrypted(data) else "unsupported")
    return _cannot(real_format, "unsupported")
