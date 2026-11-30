"""Pages on demand: how many a file has, the text layer of one, and a picture of one.

The opener looks only at page one. A fix that needs more, such as the pages behind
a wrapper or a page at the scanner's full size, asks here. An email stands for its
first usable attachment, as it does in the opener."""
import io

import numpy as np
import pymupdf
from PIL import Image, ImageOps

from docsort import office
from docsort.opener import MAX_EMAIL_DEPTH, Lane, _png_within, open_file, sniff_format

WORKING_DPI = 150
FULL_DPI = 300                 # branches scan at 200 to 300 dpi; more would only enlarge
FULL_LONG_SIDE = 4000          # no page is rendered larger than this, whatever the file claims
_INK_DARKER_THAN = 128


def _document(data: bytes, depth: int = 0) -> tuple[bytes, str]:
    """(bytes, format) of the document itself: an email is replaced by its first usable attachment."""
    kind = sniff_format(data)
    if kind != "eml" or depth >= MAX_EMAIL_DEPTH:
        return data, kind
    try:
        _, parts = office.email_parts(data)
    except Exception:
        return data, kind
    for _, payload in parts:
        if open_file(payload, _depth=depth + 1).lane is not Lane.CANNOT_OPEN:
            return _document(payload, depth + 1)
    return data, kind


def _pdf(data: bytes) -> "pymupdf.Document | None":
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        return None
    if doc.needs_pass:
        doc.close()
        return None
    return doc


def page_count(data: bytes) -> int:
    """Pages, frames or pasted pictures in the file; 1 for a text file; 0 when it cannot be opened."""
    data, kind = _document(data)
    try:
        if kind == "pdf":
            doc = _pdf(data)
            if doc is None:
                return 0
            with doc:
                return doc.page_count
        if kind in ("jpg", "png", "tiff"):
            with Image.open(io.BytesIO(data)) as image:
                return getattr(image, "n_frames", 1)
        if kind in ("docx", "pptx"):
            return max(1, office.media_count(data))
        if kind in ("xlsx", "txt", "csv", "rtf", "eml"):
            return 1
    except Exception:
        return 0
    return 0


def page_text(data: bytes, page: int) -> str:
    """The text layer of one page (0 is the first); "" when the page has none or does not exist."""
    data, kind = _document(data)
    try:
        if kind == "pdf":
            doc = _pdf(data)
            if doc is None:
                return ""
            with doc:
                return doc[page].get_text() if 0 <= page < doc.page_count else ""
        if page != 0:
            return ""
        if kind == "docx":
            return office.docx_text(data)
        if kind == "xlsx":
            return office.xlsx_text(data)
        if kind == "pptx":
            return office.pptx_text(data)
        if kind in ("txt", "csv"):
            return data.decode("utf-8")
        if kind == "rtf":
            return office.rtf_text(data)
        if kind == "eml":
            return office.email_parts(data)[0]
    except Exception:
        return ""
    return ""


def page_png(data: bytes, page: int, long_side: int | None = 2000) -> bytes | None:
    """A picture of one page, no longer than `long_side`; None when there is no such page.

    `long_side=None` asks for the page at the scanner's own detail: 300 dpi for a PDF and
    every pixel of an image, capped at 4,000 pixels."""
    data, kind = _document(data)
    limit = FULL_LONG_SIDE if long_side is None else long_side
    try:
        if kind == "pdf":
            doc = _pdf(data)
            if doc is None:
                return None
            with doc:
                if not 0 <= page < doc.page_count:
                    return None
                sheet = doc[page]
                dpi = FULL_DPI if long_side is None else WORKING_DPI
                zoom = min(dpi / 72, limit / max(sheet.rect.width, sheet.rect.height, 1.0))
                pixmap = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
                return _png_within(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples), limit)
        if kind in ("jpg", "png", "tiff"):
            image = Image.open(io.BytesIO(data))
            if not 0 <= page < getattr(image, "n_frames", 1):
                return None
            image.seek(page)
            return _png_within(ImageOps.exif_transpose(image), limit)
        if kind in ("docx", "pptx"):
            names = office.media_names(data)
            if not 0 <= page < len(names):
                return None
            with office._archive(data) as archive:
                picture = Image.open(io.BytesIO(archive.read(names[page])))
                picture.load()
            return _png_within(picture, limit)
    except Exception:
        return None
    return None


def crop_to_ink(png: bytes, margin: int = 24, enlarge_to: int = 1800) -> bytes:
    """The printed part of a page, with a margin, enlarged when it is small.

    A card on a scanner's glass fills a tenth of the sheet. Cut out and enlarged, its
    small print is the size the reader works best at. A page with no ink comes back as it was."""
    image = Image.open(io.BytesIO(png))
    grey = np.asarray(image.convert("L"))
    rows = np.flatnonzero((grey < _INK_DARKER_THAN).any(axis=1))
    columns = np.flatnonzero((grey < _INK_DARKER_THAN).any(axis=0))
    if rows.size == 0:
        return png
    box = (max(0, int(columns[0]) - margin), max(0, int(rows[0]) - margin),
           min(image.width, int(columns[-1]) + 1 + margin), min(image.height, int(rows[-1]) + 1 + margin))
    cut = image.crop(box)
    longest = max(cut.size)
    if longest < enlarge_to:
        factor = enlarge_to / longest
        cut = cut.resize((max(1, round(cut.width * factor)), max(1, round(cut.height * factor))),
                         Image.Resampling.LANCZOS)
    if cut.mode not in ("L", "RGB"):
        cut = cut.convert("RGB")
    out = io.BytesIO()
    cut.save(out, format="PNG")
    return out.getvalue()
