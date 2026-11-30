"""OCR bake-off: which reader to use, measured before any test data depends on it.

Pages are generated fresh for this purpose and never enter a bucket, so the
choice does not peek at development or sealed data. Each configuration reads
the same pages, and is scored on how many source words it recovers, whether
the type signs survive reading, and what a page costs at the brief's rates."""
import random
import re
import statistics
import time
from dataclasses import dataclass, field
from typing import Callable, Literal, Sequence

import pymupdf

from corpusgen.degrade import MILD, POOR, damage
from corpusgen.indic import HI, TA
from corpusgen.layouts import LAYOUTS, generate
from corpusgen.render import html_to_pdf, pdf_page_to_png
from docsort.rates import BRIEF_RATES
from docsort.engines import CONFIGS
from docsort.reader import LANGS_FOR_SCRIPT, Reader
from docsort.signs import find_signs, sign_verdict
from docsort.taxonomy import DocType

Tier = Literal["clean", "mild", "poor"]
TIERS: tuple[Tier, ...] = ("clean", "mild", "poor")
LATIN_TYPES = (DocType.BANK_STATEMENT, DocType.CREDIT_CARD_STATEMENT, DocType.SALARY_SLIP,
               DocType.ITR, DocType.LOAN_APPLICATION)
PICTURE_SHARE = 0.45 * 0.5 + 0.18 + 0.10 + 0.06 + (0.08 + 0.015) * 0.2   # about 58% of the bucket
POOR_SHARE = 0.20                                                         # of pictures, design section 8
_WORD = re.compile(r"[^\W\d_][\wऀ-෿]*")


@dataclass(frozen=True)
class Page:
    source_text: str
    png: bytes
    tier: Tier
    script: str
    doc_type: DocType


@dataclass
class ConfigScore:
    word_recall: float
    type_kept: float
    seconds_mean: float
    rupees_per_page: float
    pages: int
    by: dict[str, dict[str, float]] = field(default_factory=dict)   # "tier:poor", "script:Tamil", ...


def source_words(text: str) -> set[str]:
    """Distinct words of three or more letters, lower-cased; Indian-script marks count as letters."""
    return {w for w in (m.group().lower() for m in _WORD.finditer(text)) if len(w) >= 3}


def _indic_html(table: dict[str, str], rng: random.Random) -> str:
    labels = [k for k, v in table.items() if len(v) < 40]
    rng.shuffle(labels)
    rows = "".join(f"<tr><td>{table[k]}</td><td>{rng.randrange(10, 99999)}</td></tr>" for k in labels[:10])
    body = table.get("sale_deed_body", "")
    return f"<h1>{table['sale_deed']}</h1><p>{body}</p><table>{rows}</table><p>{body}</p>"


def _picture(pdf: bytes, tier: Tier, rng: random.Random) -> bytes:
    png = pdf_page_to_png(pdf, page=0, dpi=150)
    if tier == "clean":
        return png
    return damage(png, MILD if tier == "mild" else POOR, rng)


def bakeoff_pages(n_per_cell: int, seed: int) -> list[Page]:
    """`n_per_cell` pages for each of five Latin-script types and two Indian scripts, at each tier."""
    rng = random.Random(seed)
    pages: list[Page] = []
    subjects: list[tuple[str, DocType | None]] = [("Latin", t) for t in LATIN_TYPES]
    subjects += [("Devanagari", None), ("Tamil", None)]
    for script, doc_type in subjects:
        for tier in TIERS:
            for i in range(n_per_cell):
                if doc_type is not None:
                    layouts = LAYOUTS[doc_type]
                    pdf = generate(doc_type, layouts[i % len(layouts)], rng).pdf
                    kind = doc_type
                else:
                    pdf = html_to_pdf(_indic_html(HI if script == "Devanagari" else TA, rng))
                    kind = DocType.PROPERTY_COLLATERAL
                with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                    text = doc[0].get_text()
                pages.append(Page(text, _picture(pdf, tier, rng), tier, script, kind))
    return pages


def _summary(rows: Sequence[tuple[float, float | None, float]]) -> dict[str, float]:
    recalls = [r for r, _, _ in rows]
    kept = [k for _, k, _ in rows if k is not None]
    seconds = [s for _, _, s in rows]
    return {"word_recall": statistics.mean(recalls) if recalls else 0.0,
            "type_kept": statistics.mean(kept) if kept else 0.0,
            "seconds_mean": statistics.mean(seconds) if seconds else 0.0,
            "pages": float(len(rows))}


def score_config(reader: Reader, pages: Sequence[Page], gpu: bool = False,
                 laptop_factor: float = 2.0) -> ConfigScore:
    """Reads every page once, in the page's true script, and scores the reading."""
    rows: list[tuple[Page, float, float | None, float]] = []
    for page in pages:
        langs = LANGS_FOR_SCRIPT.get(page.script, "eng")
        result = reader.read(page.png, langs="auto" if page.script == "Latin" else langs)
        truth = source_words(page.source_text)
        found = source_words(result.text)
        recall = len(truth & found) / len(truth) if truth else 0.0
        expected, _ = sign_verdict(find_signs(page.source_text))
        kept = None
        if expected is not None:
            got, _ = sign_verdict(find_signs(result.text))
            kept = 1.0 if got == expected else 0.0
        rows.append((page, recall, kept, result.seconds))
    overall = _summary([(r, k, s) for _, r, k, s in rows])
    by: dict[str, dict[str, float]] = {}
    for name, key in (("tier", lambda p: p.tier), ("script", lambda p: p.script)):
        for value in sorted({key(p) for p, *_ in rows}):
            by[f"{name}:{value}"] = _summary([(r, k, s) for p, r, k, s in rows if key(p) == value])
    rate = BRIEF_RATES.t4_second if gpu else BRIEF_RATES.core_second
    return ConfigScore(overall["word_recall"], overall["type_kept"], overall["seconds_mean"],
                       overall["seconds_mean"] * laptop_factor * rate, len(rows), by)


def bucket_rupees_per_page(score: ConfigScore) -> float:
    """Cost of a page as the bucket mixes them: 80% mild pictures, 20% poor ones."""
    per_second = score.rupees_per_page / score.seconds_mean if score.seconds_mean else 0.0
    mild = score.by.get("tier:mild", {}).get("seconds_mean", score.seconds_mean)
    poor = score.by.get("tier:poor", {}).get("seconds_mean", score.seconds_mean)
    return ((1 - POOR_SHARE) * mild + POOR_SHARE * poor) * per_second


def render_bakeoff(scores: dict[str, ConfigScore], n_files: int = 5_000_000) -> str:
    lines = ["# OCR bake-off", "",
             "Pages are generated for this test only: five Latin-script types plus Hindi and Tamil pages, "
             "each clean, mildly damaged and poor. Word recall is the share of the page's own words "
             "(three letters or more) found in the reading. Type kept is the share of pages whose "
             "strong type sign survives reading, among pages that have one. Seconds are on one core of "
             "this laptop; rupees double them, as the cost meter does.", "",
             "| Configuration | Pages | Word recall | Type kept | Seconds a page | Rupees a page |",
             "|---|---|---|---|---|---|"]
    for name, score in scores.items():
        lines.append(f"| {name} (all) | {score.pages} | {score.word_recall:.2f} | {score.type_kept:.2f} | "
                     f"{score.seconds_mean:.2f} | {score.rupees_per_page:.5f} |")
        for key, cell in score.by.items():
            lines.append(f"| {name} {key} | {int(cell['pages'])} | {cell['word_recall']:.2f} | "
                         f"{cell['type_kept']:.2f} | {cell['seconds_mean']:.2f} | |")
    lines += ["", "## Projected OCR bill",
              "", f"Page one of every picture ({PICTURE_SHARE:.0%} of {n_files:,} files), "
                  f"with {POOR_SHARE:.0%} of pictures poor.", "",
              "| Configuration | Rupees for the bucket |", "|---|---|"]
    for name, score in scores.items():
        lines.append(f"| {name} | {bucket_rupees_per_page(score) * PICTURE_SHARE * n_files:,.0f} |")
    return "\n".join(lines) + "\n"


def run_config(name: str, n_per_cell: int, seed: int) -> tuple[str, ConfigScore, float]:
    """Builds the pages and scores one configuration; for use in a worker process."""
    pages = bakeoff_pages(n_per_cell, seed)
    start = time.perf_counter()
    score = score_config(CONFIGS[name](), pages)
    return name, score, time.perf_counter() - start
