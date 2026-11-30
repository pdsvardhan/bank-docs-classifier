"""Generated documents: every layout of every type, through one registry.

`generate(doc_type, layout, rng)` builds one document. Each layout module
registers its layouts when imported; this package imports them all."""
import io
import math
import random
from dataclasses import dataclass, replace

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from corpusgen.layouts.registry import BUILDERS, LAYOUTS, SPECS, GenOptions, LayoutSpec, register
from corpusgen.render import html_to_pdf
from docsort.taxonomy import DocType


@dataclass(frozen=True)
class Generated:
    doc_type: DocType
    layout: str
    pdf: bytes
    pages: int
    kind: str = ""
    language: str = "en"
    html: str = ""
    applied: frozenset[str] = frozenset()


# Generated ID-style documents carry a visible diagonal SPECIMEN mark on every page.
_MAX_LENGTHENING = 4
SPECIMEN_KINDS = frozenset({"pan", "aadhaar", "passport", "driving_licence", "voter_id"})


_MARK = "SPECIMEN"
_MARK_TURN = 25.0                              # degrees
# Real cards carry no such mark, so it must be seen by a person without deciding what the reader
# finds. Tried on eight seeds of eight ID layouts: with the mark at 0.35 the reader found a sign
# on 18 of 64 scans and 19 of 64 photos; at 0.20 on 45 and 29; at 0.12 on 47 and 29; with no mark
# on 49 and 28. 0.20 is the strongest of these that reads about as well as no mark.
_MARK_OPACITY = 0.20
_MARK_EM = pymupdf.get_text_length(_MARK, fontname="helv", fontsize=1.0)
# Half the height and half the width of the turned mark, per point of font size.
_MARK_HALF_HEIGHT = (_MARK_EM * math.sin(math.radians(_MARK_TURN)) + math.cos(math.radians(_MARK_TURN))) / 2
_MARK_HALF_WIDTH = (_MARK_EM * math.cos(math.radians(_MARK_TURN)) + math.sin(math.radians(_MARK_TURN))) / 2


_MARK_COLOUR = (217, 51, 51)
_MARK_PIXELS_PER_POINT = 4                     # the mark is drawn at this scale and placed at its true size


def _mark_picture(size: float) -> bytes:
    """The word as a see-through PNG, turned, for a font size in points.

    It is a picture, not text: as text it reached the text layer of typed ID documents, where
    no real card has such a word, and the small model learnt it."""
    font = ImageFont.load_default(size=size * _MARK_PIXELS_PER_POINT)
    left, top, right, bottom = font.getbbox(_MARK)
    word = Image.new("RGBA", (right - left + 8, bottom - top + 8), (0, 0, 0, 0))
    ImageDraw.Draw(word).text((4 - left, 4 - top), _MARK, font=font,
                              fill=_MARK_COLOUR + (round(255 * _MARK_OPACITY),))
    turned = word.rotate(-_MARK_TURN, expand=True, resample=Image.Resampling.BICUBIC)
    out = io.BytesIO()
    turned.save(out, format="PNG")
    return out.getvalue()


def _stamp_specimen(pdf: bytes) -> bytes:
    """Lays the mark across what is printed on each page: centred on the page's text, as wide
    as the text allows, and never so large that it leaves the page."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        for page in doc:
            words = page.get_text("words")
            if words:
                printed = pymupdf.Rect(min(w[0] for w in words), min(w[1] for w in words),
                                       max(w[2] for w in words), max(w[3] for w in words))
            else:
                printed = page.rect
            centre = (printed.tl + printed.br) / 2
            size = max(10.0, min(0.85 * printed.width / _MARK_EM,
                                 min(centre.y, page.rect.height - centre.y) / _MARK_HALF_HEIGHT,
                                 min(centre.x, page.rect.width - centre.x) / _MARK_HALF_WIDTH))
            picture = _mark_picture(size)
            with Image.open(io.BytesIO(picture)) as drawn:
                half_width = drawn.width / _MARK_PIXELS_PER_POINT / 2
                half_height = drawn.height / _MARK_PIXELS_PER_POINT / 2
            page.insert_image(pymupdf.Rect(centre.x - half_width, centre.y - half_height,
                                           centre.x + half_width, centre.y + half_height),
                              stream=picture, overlay=True)
        return doc.tobytes(deflate=True, garbage=3, no_new_id=True)


def generate(doc_type: DocType, layout: str, rng: random.Random,
             options: GenOptions = GenOptions()) -> Generated:
    """Builds one document. Raises KeyError when the layout is not one of the type's."""
    if layout not in LAYOUTS.get(doc_type, ()):
        raise KeyError(f"{layout!r} is not a layout of {doc_type.name}")
    spec = SPECS[layout]
    start = rng.getstate()
    asked = options
    for _ in range(_MAX_LENGTHENING):
        built = BUILDERS[layout](rng, asked)
        html, applied = built if isinstance(built, tuple) else (built, frozenset())
        pdf = html_to_pdf(html, page=spec.page)
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            pages = doc.page_count
        if "min_pages" not in applied or pages >= options.min_pages:
            break
        # Builders estimate how much text fills a page; when short, ask again from the same random
        # state for proportionally more, so the result stays the same for the same seed.
        rng.setstate(start)
        asked = replace(asked, min_pages=math.ceil(asked.min_pages * options.min_pages / max(pages, 1) * 1.1))
    if spec.kind in SPECIMEN_KINDS:
        pdf = _stamp_specimen(pdf)
    return Generated(doc_type, layout, pdf, pages, spec.kind, spec.language, html, frozenset(applied))


# Registration happens on import; the order fixes the order of each type's layouts.
from corpusgen.layouts import finance, kyc, legal, offlist, school, tax  # noqa: E402,F401
from corpusgen.layouts.finance import _bank_transactions  # noqa: E402,F401  (used by tests)

__all__ = ["Generated", "GenOptions", "LAYOUTS", "LayoutSpec", "SPECS", "generate", "register"]
