"""Turning HTML into PDFs, PDF pages into images, and images into scans.

Pages holding Indian-script text get special treatment. MuPDF shapes and draws
Devanagari and Tamil correctly, but the text layer it writes for shaped glyphs
extracts as nonsense. So such pages are redrawn as outlines and given an
invisible text layer holding the real Unicode text, element by element, the way
a well-made PDF from a word processor reads back."""
import io
import random
import re
from html import escape
from html.parser import HTMLParser
from typing import Literal, Sequence

import pymupdf
from PIL import Image, ImageFilter

from corpusgen.fonts import FONT_FILES, font_archive, font_css, fonts_dir

_BASE_CSS = """
body { font-family: sans-serif; font-size: 10pt; }
h1 { font-size: 16pt; margin: 0 0 6pt 0; }
h2 { font-size: 12pt; margin: 8pt 0 4pt 0; }
p { margin: 2pt 0; }
table { border-collapse: collapse; width: 100%; }
td, th { border: 1px solid #777777; padding: 2pt 4pt; text-align: left; }
"""
_EXTRA_CSS = """
.hand { font-family: "Caveat"; font-size: 13pt; }
.hi { font-family: "Noto Sans Devanagari"; }
.ta { font-family: "Noto Sans Tamil"; }
"""

_A4_WIDTH_PT = 595.0
_MARGIN_PT = 36
CARD_SIZE_PT = (243.0, 153.0)          # 85.6 by 54 mm
_CARD_MARGIN_PT = 10
CARD_SCAN_DPI = 300                    # branches scan KYC documents at 200 to 300 dpi

_INDIC = re.compile(r"[ऀ-෿]")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_TAMIL = re.compile(r"[஀-௿]")
_NEEDS_FONTS = re.compile(r'class="[^"]*\b(hand|hi|ta)\b')
_TAGGED = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "li", "div"}   # blocks: Story reports their positions
_VOID = {"br", "img", "hr", "meta", "input"}


class _Tagger(HTMLParser):
    """Rewrites HTML so every text-bearing element has an id, and records each id's own text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.texts: dict[str, list[str]] = {}
        self._count = 0
        self._stack: list[str | None] = []

    @staticmethod
    def _attrs(attrs) -> str:
        return "".join(f' {k}="{escape(v or "", quote=True)}"' for k, v in attrs)

    def handle_starttag(self, tag, attrs):
        element_id = None
        if tag in _TAGGED:
            element_id = dict(attrs).get("id")
            if element_id is None:
                element_id = f"tl{self._count}"
                attrs = list(attrs) + [("id", element_id)]
            self._count += 1
            self.texts[element_id] = []
        self.out.append(f"<{tag}{self._attrs(attrs)}>")
        if tag not in _VOID:
            self._stack.append(element_id)

    def handle_startendtag(self, tag, attrs):
        self.out.append(f"<{tag}{self._attrs(attrs)}/>")

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if self._stack:
            self._stack.pop()
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        self.out.append(escape(data, quote=False))
        owner = next((e for e in reversed(self._stack) if e is not None), None)
        if owner is not None and data.strip():
            self.texts[owner].append(data)


def _font_for(word: str) -> str:
    if _DEVANAGARI.search(word):
        return "Noto Sans Devanagari"
    if _TAMIL.search(word):
        return "Noto Sans Tamil"
    return "helv"


def _pymupdf_fonts() -> dict[str, pymupdf.Font]:
    fonts = {"helv": pymupdf.Font("helv")}
    for family, (regular, _) in FONT_FILES.items():
        path = fonts_dir() / regular
        if path.is_file():
            fonts[family] = pymupdf.Font(fontfile=str(path))
    return fonts


def _write_invisible(page: pymupdf.Page, rect: pymupdf.Rect, text: str,
                     fonts: dict[str, pymupdf.Font]) -> None:
    """Writes `text` invisibly, word by word, flowing inside `rect` (overflow is allowed)."""
    size = 8.0
    writer = pymupdf.TextWriter(page.rect)
    x, y = rect.x0, rect.y0 + size
    for word in text.split():
        font = fonts.get(_font_for(word), fonts["helv"])
        width = font.text_length(word + " ", fontsize=size)
        if x > rect.x0 and x + width > max(rect.x1, rect.x0 + 40):
            x, y = rect.x0, y + size * 1.2
        writer.append((x, y), word + " ", font=font, fontsize=size)
        x += width
    writer.write_text(page, render_mode=3)


def _as_outlines_with_text(pdf: bytes, positions: dict[str, tuple[int, pymupdf.Rect]],
                           texts: dict[str, str]) -> bytes:
    """Redraws every page holding Indian-script text as outlines plus an invisible Unicode layer."""
    fonts = _pymupdf_fonts()
    source = pymupdf.open(stream=pdf, filetype="pdf")
    out = pymupdf.open()
    for number, page in enumerate(source):
        here = [(element_id, rect) for element_id, (page_no, rect) in positions.items() if page_no == number]
        if not any(_INDIC.search(texts.get(element_id, "")) for element_id, _ in here):
            out.insert_pdf(source, from_page=number, to_page=number)
            continue
        svg = page.get_svg_image(text_as_path=True)
        with pymupdf.open("svg", svg.encode("utf-8")) as drawn:
            with pymupdf.open("pdf", drawn.convert_to_pdf()) as as_pdf:
                out.insert_pdf(as_pdf)
        target = out[-1]
        for element_id, rect in here:
            if texts.get(element_id, "").strip():
                _write_invisible(target, rect, texts[element_id], fonts)
    data = out.tobytes(deflate=True, garbage=3, no_new_id=True)
    out.close()
    source.close()
    return data


def html_to_pdf(html: str, css: str = "", page: Literal["a4", "card"] = "a4") -> bytes:
    """Lays the HTML out on A4 or card-size pages and returns a PDF with a real text layer."""
    special = bool(_INDIC.search(html) or _NEEDS_FONTS.search(html))
    texts: dict[str, str] = {}
    if special:
        tagger = _Tagger()
        tagger.feed(html)
        tagger.close()
        html = "".join(tagger.out)
        texts = {element_id: " ".join(parts) for element_id, parts in tagger.texts.items()}
        story = pymupdf.Story(html=html, user_css=font_css() + _BASE_CSS + _EXTRA_CSS + css,
                              archive=font_archive())
    else:
        story = pymupdf.Story(html=html, user_css=_BASE_CSS + css)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    if page == "card":
        mediabox = pymupdf.Rect(0, 0, *CARD_SIZE_PT)
        margin = _CARD_MARGIN_PT
    else:
        mediabox = pymupdf.paper_rect("a4")
        margin = _MARGIN_PT
    where = mediabox + (margin, margin, -margin, -margin)
    positions: dict[str, tuple[int, pymupdf.Rect]] = {}
    page_number = 0

    def remember(position) -> None:
        if position.id and position.open_close & 1:
            positions.setdefault(position.id, (position.page_num, pymupdf.Rect(position.rect)))

    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        if special:
            story.element_positions(remember, {"page_num": page_number})
        story.draw(device)
        writer.end_page()
        page_number += 1
    writer.close()
    if special and any(_INDIC.search(t) for t in texts.values()):
        return _as_outlines_with_text(buffer.getvalue(), positions, texts)
    return buffer.getvalue()


def pdf_page_to_png(pdf: bytes, page: int = 0, dpi: int = 150) -> bytes:
    """Renders one page of a PDF as a PNG image."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return doc[page].get_pixmap(dpi=dpi).tobytes("png")


def images_to_pdf(pngs: Sequence[bytes]) -> bytes:
    """A PDF with one image per page and no text layer, like a scanner makes."""
    doc = pymupdf.open()
    for png in pngs:
        with Image.open(io.BytesIO(png)) as image:
            width, height = image.size
            jpeg = io.BytesIO()
            image.convert("RGB").save(jpeg, format="JPEG", quality=80)
        page = doc.new_page(width=_A4_WIDTH_PT, height=_A4_WIDTH_PT * height / width)
        page.insert_image(page.rect, stream=jpeg.getvalue())
    data = doc.tobytes(deflate=True, no_new_id=True)   # no random file id: same input, same bytes
    doc.close()
    return data


def images_to_tiff(pngs: Sequence[bytes], bilevel: bool = False) -> bytes:
    """A TIFF with one frame per image.

    `bilevel` makes it black-and-white with fax (Group 4) compression, the way document
    scanners store long batches: a fraction of the size of a greyscale page."""
    frames = [Image.open(io.BytesIO(png)).convert("L") for png in pngs]
    buffer = io.BytesIO()
    if bilevel:
        frames = [_black_and_white(frame) for frame in frames]
        frames[0].save(buffer, format="TIFF", save_all=True, append_images=frames[1:], compression="group4")
    else:
        frames[0].save(buffer, format="TIFF", save_all=True, append_images=frames[1:],
                       compression="tiff_deflate")
    return buffer.getvalue()


def _black_and_white(grey: Image.Image) -> Image.Image:
    """Otsu's threshold: the split between ink and paper that best separates the two."""
    histogram = grey.histogram()
    total = sum(histogram)
    weighted = sum(i * count for i, count in enumerate(histogram))
    best, threshold, below, below_weighted = -1.0, 128, 0, 0
    for level, count in enumerate(histogram):
        below += count
        below_weighted += level * count
        above = total - below
        if below == 0 or above == 0:
            continue
        gap = below_weighted / below - (weighted - below_weighted) / above
        score = below * above * gap * gap
        if score > best:
            best, threshold = score, level
    return grey.point(lambda value: 255 if value > threshold else 0).convert("1")


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _background(width: int, height: int, rng: random.Random) -> Image.Image:
    """A mottled desk-like surface for a phone photo."""
    base = rng.choice(((120, 120, 120), (140, 110, 80), (95, 85, 75), (170, 165, 150)))
    small = Image.new("RGB", (max(2, width // 40), max(2, height // 40)))
    small.putdata([tuple(max(0, min(255, c + rng.randint(-18, 18))) for c in base)
                   for _ in range(small.width * small.height)])
    return small.resize((width, height), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(6))


def _resized(image: Image.Image, scale: float) -> Image.Image:
    return image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                        Image.Resampling.LANCZOS)


def card_on_page(card_png: bytes, rng: random.Random, kind: Literal["scan", "photo"]) -> bytes:
    """A card as it reaches a bank: on a scanner's A4 page, or photographed on a desk."""
    card = Image.open(io.BytesIO(card_png)).convert("RGB")
    if kind == "scan":
        page_w, page_h = round(8.27 * CARD_SCAN_DPI), round(11.69 * CARD_SCAN_DPI)
        card = _resized(card, (85.6 / 25.4 * CARD_SCAN_DPI) / card.width)   # true size on the scanner glass
        card = card.rotate(rng.uniform(-3, 3), expand=True, fillcolor=(255, 255, 255),
                           resample=Image.Resampling.BICUBIC)
        canvas = Image.new("RGB", (page_w, page_h), (255, 255, 255))
        x = rng.randrange(40, max(41, page_w - card.width - 40))
        y = rng.randrange(40, max(41, page_h // 2 - card.height))
        canvas.paste(card, (x, y))
        return _png(canvas)
    page_w, page_h = 1600, 1200
    card = _resized(card, rng.uniform(0.4, 0.7) * page_w / card.width)
    angle = rng.uniform(-12, 12)
    mask = Image.new("L", card.size, 255).rotate(angle, expand=True)
    card = card.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    canvas = _background(page_w, page_h, rng)
    canvas.paste(card, (rng.randrange(0, max(1, page_w - card.width)),
                        rng.randrange(0, max(1, page_h - card.height))), mask)
    return _png(canvas)
