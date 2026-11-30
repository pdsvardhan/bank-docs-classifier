"""Fixes for a file the cheap checks could not settle.

Each fix looks at the file again in one particular way. The doubt router picks the
fix that matches why the file is unsure, and each fix is billed to a step of its
own, so the report shows what every kind of second look cost."""
import io
import re
import time
from typing import Sequence

from PIL import Image

from docsort import office
from docsort.meter import CostMeter
from docsort.opener import MAX_EMAIL_DEPTH, Lane, Opened, enough_real_words, open_file, sniff_format
from docsort.pages import crop_to_ink, page_count, page_png, page_text
from docsort.reader import CachedReader, ReadResult
from docsort.runner import PREP_VERSION, Evidence, SecondsCache
from docsort.signs import SignHit, find_signs, is_wrapper

# A first page with fewer words than this, on a file with more pages, is taken for a sheet in front
# of the document: a cover, a divider, a stamp. Reading on costs little when that guess is wrong.
SHORT_FIRST_PAGE_WORDS = 40


def reread_cache_key(checksum: str) -> str:
    """Where the sharper reading of page one is saved; apart from the first look's place."""
    return f"{checksum}:p0:full{PREP_VERSION}"


def needs_reread(found: Evidence, hits: Sequence[SignHit], below_words: int) -> bool:
    """A picture that gave no strong sign and fewer words than settled pictures usually give."""
    return (found.lane is Lane.PICTURE and found.reason is None
            and not any(hit.strong for hit in hits)
            and len(found.text.split()) < below_words)


def sharper_reread(data: bytes, checksum: str, reader: CachedReader, meter: CostMeter, file_key: str,
                   timings: SecondsCache | None = None, step: str = "fix:reread") -> ReadResult | None:
    """Reads page one again at the scanner's own detail, cut down to its printed part.

    The first look shrinks every page to a working size, which leaves the print on a card
    lying on a scanner's glass too small to read. None when the file has no picture to read.
    The seconds spent cutting the page out are billed with the seconds of the read, as `step`."""
    start = time.perf_counter()
    png = page_png(data, 0, long_side=None)
    if png is None:
        return None
    cut = crop_to_ink(png)
    cutting = time.perf_counter() - start
    if timings is not None:
        cutting = timings.remember(f"reread:{checksum}:{PREP_VERSION}", cutting)
    read = reader.read(cut, langs="auto", cache_key=reread_cache_key(checksum))
    seconds = read.seconds
    if not any(hit.strong for hit in find_signs(read.text)):
        # Still nothing to go on: the page may be the wrong way up, which the reader's own check
        # misses on a small cutting. It is read once more turned round, and the better reading kept.
        turned = reader.read(_turned_round(cut), langs="auto", cache_key=reread_cache_key(checksum) + ":turned")
        seconds += turned.seconds
        if _real_words(turned.text) > _real_words(read.text):
            read = turned
    meter.cpu(step, cutting + seconds, file_key)
    return read


def strong_cache_key(checksum: str) -> str:
    return f"{checksum}:p0:strong{PREP_VERSION}"


def strong_reread(data: bytes, checksum: str, strong: CachedReader, meter: CostMeter, file_key: str,
                  timings: SecondsCache | None = None, step: str = "fix:strong") -> ReadResult | None:
    """Page one at the scanner's own detail, cut to its printed part, read by the stronger reader.

    The stronger reader takes several times as long as the everyday one, so it is kept for
    pictures the sharper re-read could not settle. Measured on 193 such development pictures,
    it brought out a right sign on 108 where the everyday reader managed 31. It reads the
    page upright only: turning it round as well added 3 files for twice the time."""
    start = time.perf_counter()
    png = page_png(data, 0, long_side=None)
    if png is None:
        return None
    cut = crop_to_ink(png)
    cutting = time.perf_counter() - start
    if timings is not None:
        cutting = timings.remember(f"strong:{checksum}:{PREP_VERSION}", cutting)
    read = strong.read(cut, langs="auto", cache_key=strong_cache_key(checksum))
    meter.cpu(step, cutting + read.seconds, file_key)
    return read


_LATIN_WORD = re.compile(r"[A-Za-z]{4,}")
_INDIC_WORD = re.compile("[\u0900-\u0dff]{3,}")


def _real_words(text: str) -> int:
    """Words that look like words: a page read the wrong way up gives letters in jumbled case."""
    latin = sum(1 for word in _LATIN_WORD.findall(text)
                if (word.isupper() or word.islower() or word.istitle()) and re.search("[aeiouAEIOU]", word))
    return latin + len(_INDIC_WORD.findall(text))


def _turned_round(png: bytes) -> bytes:
    out = io.BytesIO()
    Image.open(io.BytesIO(png)).rotate(180).save(out, format="PNG")
    return out.getvalue()


def looks_like_a_wrapper(found: Evidence) -> bool:
    """Whether the first page may be a sheet in front of the document, with the document behind it."""
    if (found.page_count or 1) < 2:
        return False
    return is_wrapper(found.text) or len(found.text.split()) < SHORT_FIRST_PAGE_WORDS


def page_cache_key(checksum: str, page: int) -> str:
    """Where the reading of a later page is saved. Page one keeps the place the first look gave it."""
    return f"{checksum}:p{page}:prep{PREP_VERSION}"


def next_pages(data: bytes, checksum: str, reader: CachedReader, meter: CostMeter, file_key: str,
               pages: int = 2, timings: SecondsCache | None = None, step: str = "fix:pages") -> str:
    """The text of the `pages` pages after the first: the text layer where a page has one, OCR where not.

    Each page looked at is one charge under `step`. "" when the file has no later page."""
    texts: list[str] = []
    for page in range(1, min(page_count(data), pages + 1)):
        start = time.perf_counter()
        text = page_text(data, page)
        read_seconds = 0.0
        png = None if enough_real_words(text) else page_png(data, page)
        looking = time.perf_counter() - start
        if timings is not None:
            looking = timings.remember(f"page{page}:{checksum}:{PREP_VERSION}", looking)
        if png is not None:
            read = reader.read(png, langs="auto", cache_key=page_cache_key(checksum, page))
            text, read_seconds = read.text, read.seconds
        meter.cpu(step, looking + read_seconds, file_key)
        if text.strip():
            texts.append(text)
    return "\n".join(texts)


def open_attachments(data: bytes, _depth: int = 0) -> list[tuple[str, bytes, Opened]]:
    """(name, bytes, how it opened) for each attachment of an email that can be opened, in order.

    An email attached to the email is followed, as the opener follows it; one inside that is not."""
    if sniff_format(data) != "eml":
        return []
    try:
        _, parts = office.email_parts(data)
    except Exception:
        return []
    usable: list[tuple[str, bytes, Opened]] = []
    for name, payload in parts:
        if sniff_format(payload) == "eml":
            if _depth + 1 < MAX_EMAIL_DEPTH:
                usable += open_attachments(payload, _depth + 1)
            continue
        try:
            opened = open_file(payload, _depth=_depth + 1)
        except Exception:
            continue
        if opened.lane is not Lane.CANNOT_OPEN:
            usable.append((name, payload, opened))
    return usable


def attachments(data: bytes) -> list[tuple[str, bytes]]:
    """(name, bytes) of each usable attachment of an email; none for any other file."""
    return [(name, payload) for name, payload, _ in open_attachments(data)]
