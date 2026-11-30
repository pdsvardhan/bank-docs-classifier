"""Builds the five-type test bucket: files, a free inventory, and a truth file.

Shares of forms, names, damage, copies and unopenable files follow the design's
assumed rates (design section 8), fitted to a bucket of PDFs and images."""
import csv
import random
import shutil
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Sequence

import pymupdf

from corpusgen.degrade import MILD, POOR, damage, to_jpg
from corpusgen.layouts import generate
from corpusgen.render import images_to_pdf, images_to_tiff, pdf_page_to_png
from docsort.bucket import write_inventory
from docsort.taxonomy import DocType
from docsort.truth import TruthRow, read_truth, write_truth  # noqa: F401  (re-exported)


SLICE_TYPES = (DocType.BANK_STATEMENT, DocType.CREDIT_CARD_STATEMENT, DocType.SALARY_SLIP,
               DocType.ITR, DocType.LOAN_APPLICATION)
# The slice keeps plan 1's ten layouts, so it builds the same documents as before.
LAYOUTS: dict[DocType, tuple[str, ...]] = {
    DocType.BANK_STATEMENT: ("bank_a", "bank_b"),
    DocType.CREDIT_CARD_STATEMENT: ("card_a", "card_b"),
    DocType.SALARY_SLIP: ("slip_a", "slip_b"),
    DocType.ITR: ("itrv_a", "itr1_a"),
    DocType.LOAN_APPLICATION: ("loan_a", "loan_b"),
}

_FORM_SHARES = (("typed_pdf", 0.28), ("scanned_pdf", 0.29), ("jpg", 0.23), ("tiff", 0.12), ("png", 0.08))
_NAME_SHARES = (("uninformative", 0.70), ("informative", 0.25), ("misleading", 0.05))
_EXTENSION = {"typed_pdf": ".pdf", "scanned_pdf": ".pdf", "jpg": ".jpg", "tiff": ".tif", "png": ".png"}
_POOR_SHARE, _TURNED_SHARE, _COPY_SHARE = 0.20, 0.08, 0.06
_LOCKED_PER_DOC, _DAMAGED_PER_DOC, _EMPTY_PER_DOC = 0.02, 0.01, 0.01
_CUT_OFF_BYTES = 2048
_CUT_OFF_MIN_BYTES = 1024      # not smaller, or the file would be set aside as tiny without being opened
_FIRST_UPLOAD = datetime(2019, 1, 1, tzinfo=timezone.utc)
_UPLOAD_SPAN_SECONDS = int((datetime(2026, 1, 1, tzinfo=timezone.utc) - _FIRST_UPLOAD).total_seconds())
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

_INFORMATIVE = {
    DocType.BANK_STATEMENT: ("bank_statement_{n}", "stmt_{mon}{yy}", "account statement {n}"),
    DocType.CREDIT_CARD_STATEMENT: ("cc_statement_{n}", "card_bill_{mon}", "credit card stmt {mon}{yy}"),
    DocType.SALARY_SLIP: ("salary_slip_{mon}", "payslip_{n}", "pay slip {mon} 20{yy}"),
    DocType.ITR: ("itr_ack_{yy}", "ITR-V_20{yy}", "income tax return {n}"),
    DocType.LOAN_APPLICATION: ("loan_form_{n}", "loan application {n}", "home loan application form"),
}


@dataclass
class _Doc:
    data: bytes
    doc_type: DocType
    layout: str
    source: str
    tags: list[str]
    extension: str
    key: str = ""
    when: datetime = _FIRST_UPLOAD
    copy_of: str | None = None


def _allocate(shares: Sequence[tuple[str, float]], n: int, rng: random.Random) -> list[str]:
    """`n` labels in the given proportions (largest remainder), in random order."""
    exact = [(label, share * n) for label, share in shares]
    counts = {label: int(value) for label, value in exact}
    leftover = n - sum(counts.values())
    by_remainder = sorted(exact, key=lambda pair: pair[1] - int(pair[1]), reverse=True)
    for label, _ in by_remainder[:leftover]:
        counts[label] += 1
    labels = [label for label, _ in shares for _ in range(counts[label])]
    rng.shuffle(labels)
    return labels


def _quota(share: float, n: int) -> int:
    return max(1, round(share * n)) if n else 0


def _as_picture(pdf: bytes, pages: int, form: str, harm, rng: random.Random) -> bytes:
    """Turns a typed PDF into a scan-like file of the given form."""
    keep = pages if form in ("scanned_pdf", "tiff") else 1
    images = [damage(pdf_page_to_png(pdf, page=i, dpi=150), harm, rng) for i in range(keep)]
    if form == "scanned_pdf":
        return images_to_pdf(images)
    if form == "tiff":
        return images_to_tiff(images)
    if form == "jpg":
        return to_jpg(images[0], quality=80)
    return images[0]


def _extension_of(data: bytes) -> str:
    if data.startswith(b"%PDF"):
        return ".pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG"):
        return ".png"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tif"
    return ".bin"


def _uninformative(extension: str, when: datetime, rng: random.Random) -> str:
    number = rng.randrange(10000)
    token = f"{rng.getrandbits(32):08x}"
    if extension == ".jpg":
        options = (f"IMG_{number:04d}.jpg",
                   f"WhatsApp Image {when:%Y-%m-%d} at {when:%H.%M.%S}.jpeg", f"{token}.jpg")
    elif extension == ".tif":
        options = (f"scan{number:04d}.tif", f"SCN_{number:05d}.tiff")
    elif extension == ".png":
        options = (f"Screenshot_{when:%Y%m%d}-{when:%H%M%S}.png", f"image{number % 1000:03d}.png")
    else:
        options = (f"doc_{number:05d}{extension}", f"scan{number:04d}{extension}",
                   f"document ({number % 9 + 1}){extension}", f"{token}{extension}")
    return rng.choice(options)


def _informative(doc_type: DocType, extension: str, when: datetime, rng: random.Random) -> str:
    stem = rng.choice(_INFORMATIVE[doc_type]).format(
        n=f"{rng.randrange(10000):04d}", mon=_MONTHS[when.month - 1], yy=f"{when.year % 100:02d}")
    return stem + extension


def _name(doc: _Doc, kind: str, rng: random.Random) -> tuple[str, str]:
    """Returns (file name, the name tag actually used)."""
    if kind != "uninformative" and doc.doc_type not in _INFORMATIVE:
        kind = "uninformative"
    if kind == "informative":
        return _informative(doc.doc_type, doc.extension, doc.when, rng), "name:informative"
    if kind == "misleading":
        other = rng.choice([t for t in _INFORMATIVE if t != doc.doc_type])
        return _informative(other, doc.extension, doc.when, rng), "name:misleading"
    return _uninformative(doc.extension, doc.when, rng), "name:uninformative"


def _place(doc: _Doc, kind: str, used: set[str], rng: random.Random) -> None:
    """Gives the document an upload time, a folder and a unique key."""
    doc.when = _FIRST_UPLOAD + timedelta(seconds=rng.randrange(_UPLOAD_SPAN_SECONDS))
    while True:
        name, tag = _name(doc, kind, rng)
        key = f"uploads/{doc.when:%Y}/{doc.when:%m}/{name}"
        if key not in used:
            break
    used.add(key)
    doc.key = key
    doc.tags.append(tag)


def _generated_documents(n_per_type: int, rng: random.Random) -> list[_Doc]:
    total = n_per_type * len(SLICE_TYPES)
    forms = _allocate(_FORM_SHARES, total, rng)
    pictures = [i for i, form in enumerate(forms) if form != "typed_pdf"]
    poor = set(rng.sample(pictures, min(len(pictures), _quota(_POOR_SHARE, len(pictures)))))
    turned = set(rng.sample(pictures, min(len(pictures), _quota(_TURNED_SHARE, len(pictures)))))
    docs: list[_Doc] = []
    for doc_type in SLICE_TYPES:
        for i in range(n_per_type):
            index = len(docs)
            form = forms[index]
            made = generate(doc_type, LAYOUTS[doc_type][i % len(LAYOUTS[doc_type])], rng)
            tags = [f"form:{form}"]
            data = made.pdf
            if form != "typed_pdf":
                harm = POOR if index in poor else MILD
                if index in poor:
                    tags.append("poor")
                if index in turned:
                    harm = replace(harm, turn=rng.choice((90, 180, 270)))
                    tags.append("turned")
                data = _as_picture(made.pdf, made.pages, form, harm, rng)
            docs.append(_Doc(data, doc_type, made.layout, "generated", tags, _EXTENSION[form]))
    wrong = next((d for d in docs if "form:jpg" in d.tags), None)
    if wrong is not None:
        wrong.extension = ".pdf"
        wrong.tags.append("wrong_extension")
    return docs


def _unopenable_documents(n_generated: int, rng: random.Random, seed: int) -> list[_Doc]:
    docs: list[_Doc] = []
    # Cut-off lengths come from their own generator, so changing them moves no other file.
    cut_rng = random.Random(seed * 1_000_003 + 17)
    cut_lengths: set[int] = set()
    for _ in range(_quota(_LOCKED_PER_DOC, n_generated)):
        doc_type = rng.choice((DocType.BANK_STATEMENT, DocType.CREDIT_CARD_STATEMENT))
        made = generate(doc_type, rng.choice(LAYOUTS[doc_type]), rng)
        with pymupdf.open(stream=made.pdf, filetype="pdf") as pdf:
            locked = pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                                 user_pw=f"{rng.randrange(10**8):08d}", owner_pw="owner-" + str(rng.random()))
        docs.append(_Doc(locked, doc_type, made.layout, "generated", ["locked", "form:typed_pdf"], ".pdf"))
    for _ in range(_quota(_DAMAGED_PER_DOC, n_generated)):
        doc_type = rng.choice(SLICE_TYPES)
        made = generate(doc_type, rng.choice(LAYOUTS[doc_type]), rng)
        # Every cut-off file gets a different length: the first bytes of these PDFs are
        # the same for every document, so equal lengths would make them exact copies.
        length = cut_rng.randrange(_CUT_OFF_MIN_BYTES, _CUT_OFF_BYTES)
        while length in cut_lengths:
            length = cut_rng.randrange(_CUT_OFF_MIN_BYTES, _CUT_OFF_BYTES)
        cut_lengths.add(length)
        docs.append(_Doc(made.pdf[:length], doc_type, made.layout, "generated",
                         ["damaged", "form:typed_pdf"], ".pdf"))
    for _ in range(_quota(_EMPTY_PER_DOC, n_generated)):
        docs.append(_Doc(b"", DocType.NONE, "none", "generated", ["empty"], ".pdf"))
    return docs


def build_slice(out_dir: Path, n_per_type: int = 40, seed: int = 7,
                extra: Sequence[tuple[bytes, TruthRow]] = ()) -> list[TruthRow]:
    """Writes `out_dir/bucket/<key>`, `out_dir/bucket/inventory.csv` and `out_dir/truth.csv`."""
    rng = random.Random(seed)
    out_dir = Path(out_dir)
    bucket = out_dir / "bucket"
    if (bucket / "inventory.csv").exists():
        shutil.rmtree(bucket)                    # a previous build of this same bucket
    bucket.mkdir(parents=True, exist_ok=True)

    generated = _generated_documents(n_per_type, rng)
    docs = generated + _unopenable_documents(len(generated), rng, seed)
    docs += [_Doc(data, row.doc_type, row.layout, row.source, list(row.tags), _extension_of(data))
             for data, row in extra]

    used: set[str] = set()
    for doc, kind in zip(docs, _allocate(_NAME_SHARES, len(docs), rng)):
        _place(doc, kind, used, rng)

    originals = rng.sample(generated, min(len(generated), _quota(_COPY_SHARE, len(generated))))
    for original in originals:
        copy = _Doc(original.data, original.doc_type, original.layout, original.source,
                    [t for t in original.tags if not t.startswith("name:")] + ["copy"],
                    original.extension, copy_of=original.key)
        _place(copy, "uninformative", used, rng)
        docs.append(copy)

    for doc in docs:
        path = bucket / doc.key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(doc.data)
    write_inventory(bucket, modified={doc.key: doc.when for doc in docs})

    rows = [TruthRow(doc.key, doc.doc_type, doc.layout, doc.source, tuple(doc.tags), doc.copy_of)
            for doc in docs]
    write_truth(out_dir / "truth.csv", rows)
    return rows
