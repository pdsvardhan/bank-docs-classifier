"""The bucket-like stream: a test bucket that looks like the real one.

Types, formats and hard cases come at the design's assumed real-life rates
(design section 8), generated as customer applications. Outside documents
(ready-made synthetic sets and real public documents) replace up to a quarter of
their type's files. The build writes into a `.partial` folder and renames it into
place only when complete, so a half-written build never leaves stale files.

The order of planning matters and is fixed: types, applications, outside
documents, layouts, files that cannot be opened, files holding several
documents, forms (fitted to the brief's format shares around everything already
decided), wrapper pages, long files, and last the per-document options."""
import io
import random
import shutil
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Sequence

import pymupdf
from PIL import Image

from corpusgen import degrade
from corpusgen.apps import Application, make_applications, place_named
from corpusgen.build import _allocate
from corpusgen.fit import FORM_TARGET, fit_counts
from corpusgen.formats import email_with, forms_for, page_images, to_form
from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, Generated, generate
from corpusgen.layouts.wrappers import email_body, make_wrapper
from corpusgen.render import CARD_SCAN_DPI, images_to_pdf, images_to_tiff, pdf_page_to_png
from corpusgen.tags import check_tags, language_tags
from docsort.bucket import write_inventory
from docsort.opener import Lane, open_file
from docsort.taxonomy import CRITICAL, KYC_FAMILY, DocType
from docsort.truth import TruthRow, write_truth

T = DocType
MIN_PER_TYPE = 60

TYPE_MIX: dict[DocType, float] = {
    T.BANK_STATEMENT: 0.14, T.PROOF_OF_IDENTITY: 0.13, T.PROOF_OF_ADDRESS: 0.13, T.SALARY_SLIP: 0.09,
    T.LOAN_APPLICATION: 0.08, T.ITR: 0.07, T.CREDIT_CARD_STATEMENT: 0.05, T.CREDIT_CARD_APPLICATION: 0.04,
    T.LEGAL_CONTRACT: 0.04, T.PROPERTY_COLLATERAL: 0.04, T.GST: 0.03, T.AUDITED_FINANCIALS: 0.025,
    T.CLASS_10_MARKSHEET: 0.02, T.CLASS_12_MARKSHEET: 0.02, T.COMPANY_CONSTITUTION: 0.015, T.NONE: 0.08,
}
INDIAN_LANGUAGE: dict[DocType, float] = {
    T.PROPERTY_COLLATERAL: 0.40, T.CLASS_10_MARKSHEET: 0.30, T.CLASS_12_MARKSHEET: 0.30,
    T.LOAN_APPLICATION: 0.15, T.CREDIT_CARD_APPLICATION: 0.15, T.LEGAL_CONTRACT: 0.10,
    T.BANK_STATEMENT: 0.08, T.SALARY_SLIP: 0.08,
}
# Layouts that grow with `min_pages`; a long file is one of these in a form that keeps its pages.
LONG_LAYOUTS = frozenset({"bank_a", "bank_c", "bank_d", "bank_e", "card_c", "card_d", "card_e", "itr_comp_a",
                          "rent_agreement", "leave_licence", "loan_agreement", "power_of_attorney",
                          "service_agreement", "sale_deed_en", "sale_deed_hi", "sale_deed_mr", "sale_deed_ta",
                          "agreement_to_sell", "mortgage_deed", "moa", "aoa", "partnership_deed", "audit_full",
                          "annual_report", "audit_consolidated"})
VERY_LONG_LAYOUTS = frozenset({"audit_full", "annual_report", "audit_consolidated"})   # 100 pages and more
LONG_FORMS = ("typed_pdf", "scanned_pdf", "tiff", "docx_text", "xlsx", "txt", "eml", "zip", "rtf", "csv")
PDF_FORMS = ("typed_pdf", "scanned_pdf", "tiff")
PICTURE_FORMS = ("scanned_pdf", "jpg", "tiff", "png", "docx_pictures", "pptx_pictures")
# Documents that reach a bank password-protected: e-statements, e-Aadhaar, tax and insurance PDFs.
LOCKABLE_KINDS = frozenset({"bank_statement", "card_statement", "itr", "salary_slip", "aadhaar", "form16",
                            "form26as", "insurance_policy"})
_LOOKALIKE = {T.BANK_STATEMENT: "lookalike:bank_card", T.CREDIT_CARD_STATEMENT: "lookalike:bank_card",
              T.CLASS_10_MARKSHEET: "lookalike:x_xii", T.CLASS_12_MARKSHEET: "lookalike:x_xii",
              T.LOAN_APPLICATION: "lookalike:loan_ccapp", T.CREDIT_CARD_APPLICATION: "lookalike:loan_ccapp",
              T.LEGAL_CONTRACT: "lookalike:legal_family", T.PROPERTY_COLLATERAL: "lookalike:legal_family",
              T.COMPANY_CONSTITUTION: "lookalike:legal_family", T.ITR: "lookalike:itr_audit",
              T.AUDITED_FINANCIALS: "lookalike:itr_audit"}
_LOOKALIKE_KIND = {"gst_invoice": "lookalike:gst_invoice", "provisional_accounts": "lookalike:provisional"}
_AADHAAR_SIDE = {"aadhaar_front": "id:front_only", "aadhaar_back": "id:back_only", "aadhaar_both": "id:both_sides",
                 "eaadhaar_letter": "id:both_sides"}
POOR_VARIANTS = (("poor", degrade.POOR), ("low_res", degrade.LOW_RES), ("glare", degrade.GLARE),
                 ("photocopy", degrade.PHOTOCOPY), ("blurred", degrade.BLURRED), ("skewed", degrade.SKEWED),
                 ("stamp_over_text", degrade.STAMPED))
SEVERAL_KINDS = ("several:pan_aadhaar", "several:loan_file", "several:email_attachments")


@dataclass(frozen=True)
class StreamSettings:
    """Every assumed rate of design section 8, as a setting."""
    mix: dict = field(default_factory=lambda: dict(TYPE_MIX))
    indian_language: dict = field(default_factory=lambda: dict(INDIAN_LANGUAGE))
    copies: float = 0.06
    cannot_open: float = 0.03
    poor: float = 0.20                 # of pictures
    turned: float = 0.08               # of pictures
    wrapper: float = 0.05              # files with a wrapper first page, overall (emails are counted apart)
    wrapper_legal: float = 0.30        # of contracts and property documents
    several: float = 0.04
    long: float = 0.12
    names: tuple = (("uninformative", 0.70), ("informative", 0.25), ("misleading", 0.05))
    wrong_extension: float = 0.005
    ready_share: float = 0.25          # most of a type's files that outside documents may fill
    masked_aadhaar: float = 0.10
    handwritten: float = 0.20          # of scanned application forms (my assumption; not in the design's table)


@dataclass(frozen=True)
class Sources:
    readymade: Sequence[tuple[bytes, TruthRow]] = ()
    aadhaar_images: Sequence[tuple[bytes, dict]] = ()
    public: Sequence[tuple[bytes, TruthRow]] = ()


@dataclass(eq=False)
class Doc:
    """One file being built."""
    doc_type: DocType
    app: Application
    layout: str = ""
    kind: str = ""
    role: str = ""
    language: str = "en"
    source: str = "generated"
    form: str = "typed_pdf"
    tags: list[str] = field(default_factory=list)
    options: GenOptions = GenOptions()
    outside: bytes | None = None       # bytes of a ready-made or public document
    data: bytes = b""
    extension: str = ".pdf"
    key: str = ""
    when: datetime | None = None
    parts: tuple[DocType, ...] = ()
    copy_of: str | None = None
    special: str = ""                  # "locked", "damaged", "empty" or one of SEVERAL_KINDS
    harm: degrade.Damage = degrade.MILD
    cut_bytes: int = 0                 # for "damaged": where the file is cut off
    name_kind: str = ""                # a name kind this file must have, whatever the bucket's shares say
    copy_source: "Doc | None" = None   # the file this one is an exact copy of
    seed: int = 0                      # this file's own randomness, so files can be built in any order


# ------------------------------------------------------------------ small pieces, shared with the stress set

def several_label(parts: Sequence[DocType]) -> DocType:
    """The most critical type inside; with none, or two critical types tied, the first part's type."""
    critical = {p for p in parts if p in CRITICAL}
    return next(iter(critical)) if len(critical) == 1 else parts[0]


def pick_layout(doc_type: DocType, rng: random.Random, indian: float = 0.0, kind: str = "") -> str:
    """A layout of the type. ID documents are drawn evenly (their bilingual print is not a language
    choice); other types use an Indian-language layout with probability `indian`."""
    names = [n for n in LAYOUTS[doc_type] if not kind or SPECS[n].kind == kind]
    if kind or doc_type in KYC_FAMILY:
        return rng.choice(names)
    indic = [n for n in names if SPECS[n].language != "en"]
    plain = [n for n in names if SPECS[n].language == "en"] or names
    if indic and rng.random() < indian:
        return rng.choice(indic)
    return rng.choice(plain)


def harm_for(form: str, rng: random.Random, settings: StreamSettings, tags: list[str]) -> degrade.Damage:
    """Damage for a picture form, at the stream's rates; adds the matching tags.

    A sideways phone photo is turned either in its pixels or, half the time, by an EXIF tag
    that is written onto the finished JPEG (tag `exif_turned`)."""
    harm = degrade.MILD
    if form not in PICTURE_FORMS:
        return harm
    if rng.random() < settings.poor:
        name, harm = rng.choice(POOR_VARIANTS)
        tags.append("poor")
        if name != "poor":
            tags.append(name)
    if rng.random() < settings.turned:
        if form == "jpg" and rng.random() < 0.5:
            tags.append("exif_turned")
        else:
            harm = replace(harm, turn=rng.choice((90, 180, 270)))
            tags.append("turned")
    return harm


def file_pages(pages: int, form: str) -> int:
    """How many pages of the document end up in a file of this form."""
    if form in ("jpg", "png"):
        return 1
    if form in ("scanned_pdf", "tiff"):
        return min(pages, 20)
    if form in ("docx_pictures", "pptx_pictures"):
        return min(pages, 6)
    return pages


def merge_pdfs(pdfs: Sequence[bytes]) -> bytes:
    out = pymupdf.open()
    for data in pdfs:
        with pymupdf.open(stream=data, filetype="pdf") as part:
            out.insert_pdf(part)
    merged = out.tobytes(deflate=True, no_new_id=True)
    out.close()
    return merged


def with_wrapper(made: Generated, wrapper: str, rng: random.Random) -> Generated:
    pdf = merge_pdfs([make_wrapper(wrapper, rng, made.language), made.pdf])
    return replace(made, pdf=pdf, pages=made.pages + 1)


def locked(pdf: bytes, rng: random.Random) -> bytes:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=f"{rng.randrange(10**8):08d}",
                           owner_pw="owner-" + str(rng.random()))


def cut_off(pdf: bytes, cut_bytes: int) -> bytes:
    """The start of a file whose upload stopped part-way; never under 1,024 bytes."""
    return pdf[:max(1024, min(cut_bytes, len(pdf) * 2 // 3))]


def card_sheet(cards: Sequence[Generated], rng: random.Random) -> bytes:
    """Several ID cards photocopied onto one A4 sheet, at the scanner's resolution."""
    width, height = round(8.27 * CARD_SCAN_DPI), round(11.69 * CARD_SCAN_DPI)
    page = Image.new("RGB", (width, height), "white")
    y = rng.randrange(120, 400)
    for made in cards:
        card = Image.open(io.BytesIO(pdf_page_to_png(made.pdf, dpi=CARD_SCAN_DPI))).convert("RGB")
        page.paste(card, (rng.randrange(120, max(121, width - card.width - 120)), y))
        y += card.height + rng.randrange(120, 400)
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def picture_form(png: bytes, form: str, harm: degrade.Damage, rng: random.Random) -> tuple[bytes, str]:
    damaged = degrade.damage(png, harm, rng)
    if form == "jpg":
        return degrade.to_jpg(damaged, 80), ".jpg"
    if form == "png":
        return damaged, ".png"
    if form == "tiff":
        return images_to_tiff([damaged]), ".tif"
    return images_to_pdf([damaged]), ".pdf"


def outside_form(data: bytes) -> tuple[str, int, str]:
    """(form, pages, problem) of a ready-made or public file, found by opening it:
    typed or scanned, how long, and whether it is locked or damaged."""
    try:
        opened = open_file(data)
    except Exception:                       # whatever the file is, the build goes on
        return "typed_pdf", 1, "damaged"
    pages = opened.page_count or 1
    if opened.real_format == "docx":
        form = "docx_pictures" if opened.lane is Lane.PICTURE else "docx_text"
    else:
        form = "scanned_pdf" if opened.lane is Lane.PICTURE else "typed_pdf"
    problem = opened.reason if opened.lane is Lane.CANNOT_OPEN and opened.reason in ("locked", "damaged") else ""
    return form, pages, problem


def several_form(kind: str, rng: random.Random) -> str:
    if kind == "several:pan_aadhaar":
        return rng.choice(("scanned_pdf", "jpg", "png"))
    return "scanned_pdf" if kind == "several:loan_file" else "eml"


def write_bucket(out_dir: Path, docs: Sequence[Doc]) -> list[TruthRow]:
    """Writes files, inventory and truth into `<out_dir>.partial`, then renames it into place."""
    out_dir = Path(out_dir)
    partial = out_dir.with_name(out_dir.name + ".partial")
    if partial.exists():
        shutil.rmtree(partial)
    bucket = partial / "bucket"
    bucket.mkdir(parents=True)
    for doc in docs:
        path = bucket / doc.key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(doc.data)
    write_inventory(bucket, modified={doc.key: doc.when for doc in docs if doc.when is not None})
    rows = []
    for doc in docs:
        check_tags(doc.tags)
        held = bool(doc.layout in SPECS and SPECS[doc.layout].held_out)
        rows.append(TruthRow(doc.key, doc.doc_type, doc.layout or "none", doc.source, tuple(dict.fromkeys(doc.tags)),
                             doc.copy_of, kind=doc.kind, role=doc.role, language=doc.language,
                             parts=tuple(doc.parts), app_id=doc.app.app_id, held_out=held))
    write_truth(partial / "truth.csv", rows)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    partial.rename(out_dir)
    return rows


def name_and_place(docs: Sequence[Doc], rng: random.Random, shares: Sequence[tuple[str, float]] | None = None) -> None:
    """Gives every file an upload time and a key no other file has, tags the kind of name it
    really got, and points each exact copy at the file it copies.

    `shares` spreads name kinds over the files; without it every name is uninformative.
    A file's own `name_kind` always wins."""
    used: set[str] = set()
    wanted = _allocate(shares, len(docs), rng) if shares else ["uninformative"] * len(docs)
    for doc, name_kind in zip(docs, wanted):
        doc.when = doc.app.upload_time(rng)
        doc.key, actual = place_named(doc.app, doc.name_kind or name_kind, doc.doc_type, doc.kind, doc.extension,
                                      doc.role, doc.when, used, rng)
        doc.tags = [t for t in doc.tags if not t.startswith("name:")] + [f"name:{actual}"]
    for doc in docs:
        if doc.copy_source is not None:
            doc.copy_of = doc.copy_source.key


# ------------------------------------------------------------------ building one document

def materialise(doc: Doc, rng: random.Random, settings: StreamSettings) -> None:
    """Turns a planned document into bytes, in its form, with its hard cases."""
    if doc.outside is not None:
        doc.data, doc.extension = doc.outside, (".docx" if doc.form.startswith("docx") else ".pdf")
        return
    if doc.special == "empty":
        doc.data, doc.extension = b"", ".pdf"
        return
    made = generate(doc.doc_type, doc.layout, rng, doc.options)
    if "masked" in made.applied:
        doc.tags.append("id:masked")
    if doc.special == "damaged":
        doc.data, doc.extension = cut_off(made.pdf, doc.cut_bytes), ".pdf"
        doc.tags += ["damaged", "form:typed_pdf"]
        return
    pages = file_pages(made.pages, doc.form)
    if pages >= 10:
        doc.tags.append("very_long" if pages >= 100 else "long")
    if doc.special == "locked":
        doc.data, doc.extension = locked(made.pdf, rng), ".pdf"
        doc.tags += ["locked", "form:typed_pdf"]
        return
    if "handwritten" in made.applied:
        doc.tags.append("handwriting")
    wrapper = next((t.split(":", 1)[1] for t in doc.tags if t.startswith("wrapper:") and t != "wrapper:email_body"),
                   None)
    if wrapper is not None:
        made = with_wrapper(made, wrapper, rng)
    doc.harm = harm_for(doc.form, rng, settings, doc.tags)
    doc.data, doc.extension = to_form(made, doc.form, doc.harm, rng)
    if "exif_turned" in doc.tags:
        doc.data = degrade.exif_turned_jpg(doc.data, rng.choice((3, 6, 8)))
    doc.tags.append(f"form:{doc.form}")
    if doc.form == "eml":
        doc.tags.append("wrapper:email_body")


def make_several(kind: str, app: Application, rng: random.Random, form: str = "") -> Doc:
    """A file holding several documents."""
    form = form or several_form(kind, rng)
    if kind == "several:pan_aadhaar":
        pan = generate(T.PROOF_OF_IDENTITY, pick_layout(T.PROOF_OF_IDENTITY, rng, kind="pan"), rng)
        aadhaar = generate(T.PROOF_OF_ADDRESS, rng.choice(("aadhaar_front", "aadhaar_back")), rng)
        data, extension = picture_form(card_sheet([pan, aadhaar], rng), form, degrade.MILD, rng)
        parts = (T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS)
        return Doc(several_label(parts), app, "", "pan_aadhaar_sheet", "identity", "hi+en", form=form,
                   tags=[kind, f"form:{form}", "source:generated"],
                   data=data, extension=extension, parts=parts)
    if kind == "several:loan_file":
        form_doc = generate(T.LOAN_APPLICATION, pick_layout(T.LOAN_APPLICATION, rng), rng)
        pan = generate(T.PROOF_OF_IDENTITY, pick_layout(T.PROOF_OF_IDENTITY, rng, kind="pan"), rng)
        aadhaar = generate(T.PROOF_OF_ADDRESS, rng.choice(("aadhaar_front", "aadhaar_back")), rng)
        slips = [generate(T.SALARY_SLIP, pick_layout(T.SALARY_SLIP, rng), rng) for _ in range(rng.randrange(1, 4))]
        images = page_images(form_doc, degrade.MILD, rng, 3)
        images.append(degrade.damage(card_sheet([pan, aadhaar], rng), degrade.MILD, rng))
        for slip in slips:
            images += page_images(slip, degrade.MILD, rng, 1)
        parts = (T.LOAN_APPLICATION, T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS) + (T.SALARY_SLIP,) * len(slips)
        return Doc(several_label(parts), app, "", "loan_file", "", "en", form="scanned_pdf",
                   tags=[kind, "form:scanned_pdf", "source:generated"],
                   data=images_to_pdf(images), extension=".pdf", parts=parts)
    types = rng.sample([T.BANK_STATEMENT, T.SALARY_SLIP, T.ITR, T.PROOF_OF_IDENTITY, T.CREDIT_CARD_STATEMENT,
                        T.PROPERTY_COLLATERAL], 3)
    attachments = []
    for i, doc_type in enumerate(types):
        made = generate(doc_type, pick_layout(doc_type, rng), rng)
        if doc_type in KYC_FAMILY:                       # people attach a photo of a card, not a PDF of one
            attachments.append((f"{made.kind}_{i + 1}.jpg", to_form(made, "jpg", degrade.MILD, rng)[0]))
        else:
            attachments.append((f"{made.kind}_{i + 1}.pdf", made.pdf))
    parts = tuple(types)
    return Doc(several_label(parts), app, "", "email_bundle", "", "en", form="eml",
               tags=[kind, "form:eml", "wrapper:email_body", "source:generated"],
               data=email_with(attachments, email_body(rng, 3), rng), extension=".eml", parts=parts)


# ------------------------------------------------------------------ the stream

def _outside_for(sources: Sources) -> dict[DocType, list[tuple[bytes, TruthRow]]]:
    by_type: dict[DocType, list[tuple[bytes, TruthRow]]] = {}
    for data, row in list(sources.readymade) + list(sources.public):
        by_type.setdefault(row.doc_type, []).append((data, row))
    return by_type


def _type_counts(n_core: int, n_files: int, rng: random.Random, settings: StreamSettings) -> tuple[Counter, int]:
    counts = Counter(_allocate(list(settings.mix.items()), n_core, rng))
    counts[T.PROOF_OF_ADDRESS] = counts[T.PROOF_OF_IDENTITY]          # one of each per application
    counts[T.NONE] = n_core - sum(c for t, c in counts.items() if t != T.NONE)
    floor = MIN_PER_TYPE if n_files >= 4000 else 0
    # The design asks for at least 60 of every type; the rarest types are raised to that
    # floor, taking files from the largest type, which barely moves its share.
    for doc_type in T:
        while counts[doc_type] < floor:
            largest = max((t for t in T if t not in KYC_FAMILY), key=lambda t: counts[t])
            counts[largest] -= 1
            counts[doc_type] += 1
    return counts, floor


def plan_stream(n_files: int, rng: random.Random, settings: StreamSettings, sources: Sources) -> list[Doc]:
    """Decides every file of the stream, without building any of them."""
    n_copies = round(settings.copies * n_files)
    n_several = round(settings.several * n_files)
    counts, floor = _type_counts(n_files - n_copies - n_several, n_files, rng, settings)

    # Applications: an identity proof and an address proof each, then the supporting documents.
    apps = make_applications(counts[T.PROOF_OF_IDENTITY], rng)
    docs: list[Doc] = []
    for app in apps:
        for role, doc_type, kind in (("identity", T.PROOF_OF_IDENTITY, app.identity_kind),
                                     ("address", T.PROOF_OF_ADDRESS, app.address_kind)):
            doc = Doc(doc_type, app, role=role, kind=kind)
            doc.tags.append("id:context" if app.place == "folder" else "id:no_context")
            if app.same_doc_both_roles:
                doc.tags.append("id:same_doc_both_roles")
            docs.append(doc)
    supporting = [t for t, c in counts.items() if t not in KYC_FAMILY for _ in range(c)]
    rng.shuffle(supporting)
    docs += [Doc(t, rng.choice(apps)) for t in supporting]

    # Outside documents take up to a quarter of their type's files, as they are.
    for doc_type, items in _outside_for(sources).items():
        items = list(items)
        rng.shuffle(items)
        slots = [d for d in docs if d.doc_type == doc_type]
        for doc, (data, row) in zip(slots[:int(settings.ready_share * len(slots))], items):
            form, pages, problem = outside_form(data)
            doc.outside, doc.source, doc.layout, doc.kind, doc.language, doc.form = \
                data, row.source, row.layout, row.kind, row.language, form
            doc.tags += list(row.tags) + [f"form:{form}"]
            if pages >= 10:
                doc.tags.append("very_long" if pages >= 100 else "long")
            if problem:
                doc.tags.append(problem)

    # Layouts.
    generated = [d for d in docs if d.outside is None]
    for doc in generated:
        doc.layout = pick_layout(doc.doc_type, rng, settings.indian_language.get(doc.doc_type, 0.0),
                                 kind=doc.kind if doc.role else "")
        spec = SPECS[doc.layout]
        doc.kind, doc.language = spec.kind, spec.language
        doc.tags += language_tags(spec.language, spec.kind) + ["source:generated"]
        if doc.layout in _AADHAAR_SIDE:
            doc.tags.append(_AADHAAR_SIDE[doc.layout])
        if doc.doc_type in _LOOKALIKE:
            doc.tags.append(_LOOKALIKE[doc.doc_type])
        if doc.kind in _LOOKALIKE_KIND:
            doc.tags.append(_LOOKALIKE_KIND[doc.kind])
        if doc.doc_type == T.NONE:
            doc.tags.append(f"off:{doc.kind}")

    # Files that cannot be opened. An empty file stops counting toward its type, so it is
    # never taken from a type already at the floor.
    n_bad = round(settings.cannot_open * n_files)
    tally = Counter(d.doc_type for d in docs)
    pool = list(generated)
    rng.shuffle(pool)
    taken: set[int] = set()
    cuts: set[int] = set()
    for special in _allocate((("locked", 0.5), ("damaged", 0.25), ("empty", 0.25)), n_bad, rng):
        doc = next((d for d in pool if id(d) not in taken
                    and (special != "locked" or d.kind in LOCKABLE_KINDS)
                    and (special != "empty" or tally[d.doc_type] > floor)), None)
        if doc is None:
            continue
        taken.add(id(doc))
        doc.special, doc.form = special, "typed_pdf"
        if special == "locked" and doc.kind == "aadhaar":       # the password-protected one is the e-Aadhaar letter
            doc.layout = "eaadhaar_letter"
            doc.tags = [t for t in doc.tags if t not in _AADHAAR_SIDE.values()] + ["id:both_sides"]
        elif special == "damaged":
            doc.cut_bytes = rng.randrange(1100, 6000)
            while doc.cut_bytes in cuts:                        # equal cuts of similar files could be exact copies
                doc.cut_bytes = rng.randrange(1100, 6000)
            cuts.add(doc.cut_bytes)
        elif special == "empty":
            tally[doc.doc_type] -= 1
            doc.doc_type, doc.layout, doc.kind, doc.role, doc.language = T.NONE, "", "empty", "", "en"
            doc.tags = ["empty", "form:typed_pdf", "source:generated"]

    # Files holding several documents.
    several = []
    for kind in _allocate(tuple((k, 1 / len(SEVERAL_KINDS)) for k in SEVERAL_KINDS), n_several, rng):
        several.append(Doc(T.NONE, rng.choice(apps), special=kind, form=several_form(kind, rng)))

    # Forms: fitted per kind so the whole bucket matches the brief's format shares, counting
    # the files whose form is already fixed (outside documents, unopenable files, bundles).
    fitted = [d for d in generated if not d.special]
    fixed = Counter(d.form for d in docs if d.outside is not None or d.special)
    fixed.update(d.form for d in several)
    total = len(docs) + len(several)
    want = {form: max(0.0, share * total - fixed.get(form, 0)) for form, share in FORM_TARGET.items()}
    scale = sum(want.values()) or 1.0
    target = {form: amount / scale for form, amount in want.items()}
    by_kind: dict[str, list[Doc]] = {}
    for doc in fitted:
        by_kind.setdefault(doc.kind, []).append(doc)
    cells = fit_counts({k: len(v) for k, v in by_kind.items()}, {k: forms_for(k) for k in by_kind}, target)
    for kind, group in by_kind.items():
        forms = [f for f in target for _ in range(cells.get((kind, f), 0))]
        rng.shuffle(forms)
        for doc, form in zip(group, forms):
            doc.form = form

    # Wrapper first pages: 30% of contracts and property documents, then others up to 5% of all files.
    legal_types = (T.LEGAL_CONTRACT, T.PROPERTY_COLLATERAL)
    usable = [d for d in fitted if d.form in PDF_FORMS]
    legal = [d for d in usable if d.doc_type in legal_types]
    n_legal = round(settings.wrapper_legal * sum(1 for d in fitted if d.doc_type in legal_types))
    chosen = rng.sample(legal, min(len(legal), n_legal))
    others = [d for d in usable if d.doc_type not in legal_types + (T.NONE,) and not d.role]
    chosen += rng.sample(others, max(0, min(len(others), round(settings.wrapper * n_files) - len(chosen))))
    for doc in chosen:
        if doc.doc_type in legal_types:
            wrapper = "stamp_paper"
        elif doc.doc_type == T.AUDITED_FINANCIALS:
            wrapper = "report_cover"
        else:
            wrapper = rng.choice(("cover_letter", "fax_sheet"))
        doc.tags.append(f"wrapper:{wrapper}")

    # Long files: 12% of all files have ten pages or more, counting long outside documents.
    already_long = sum(1 for d in docs if d.outside is not None and ("long" in d.tags or "very_long" in d.tags))
    eligible = [d for d in generated if d.special in ("", "locked") and d.layout in LONG_LAYOUTS
                and d.form in LONG_FORMS]
    n_long = max(0, min(len(eligible), round(settings.long * n_files) - already_long))
    long_ids = {id(d) for d in rng.sample(eligible, n_long)}

    # Options.
    for doc in generated:
        if doc.special == "empty":
            continue
        options = GenOptions()
        if id(doc) in long_ids:
            if doc.layout in VERY_LONG_LAYOUTS and rng.random() < 0.4:
                options = replace(options, min_pages=rng.choice((100, 150, 200)))
            else:
                options = replace(options, min_pages=rng.choice((10, 12, 15, 20, 30)))
        if doc.kind == "aadhaar" and rng.random() < settings.masked_aadhaar:
            options = replace(options, masked=True)
        if doc.doc_type in (T.LOAN_APPLICATION, T.CREDIT_CARD_APPLICATION) and doc.form in PICTURE_FORMS \
                and rng.random() < settings.handwritten:
            options = replace(options, handwritten=True)
        doc.options = options
    planned = docs + several
    for doc in planned:
        doc.seed = rng.getrandbits(64)
    return planned


def build_all(jobs: Sequence, build_one: Callable, workers: int) -> list:
    """Builds every job, in order. Each job carries its own seed, so the result does not
    depend on how many processes share the work."""
    if workers <= 1:
        return [build_one(job) for job in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(build_one, jobs, chunksize=4))


def _build_one(job: tuple[Doc, StreamSettings]) -> Doc:
    doc, settings = job
    rng = random.Random(doc.seed)
    if doc.special in SEVERAL_KINDS:
        return make_several(doc.special, doc.app, rng, doc.form)
    materialise(doc, rng, settings)
    return doc


def _pair_same_documents(built: Sequence[Doc]) -> None:
    """The same Aadhaar submitted as both proofs: the address file becomes an exact copy of the identity file."""
    by_app: dict[str, list[Doc]] = {}
    for doc in built:
        if doc.role and "id:same_doc_both_roles" in doc.tags:
            by_app.setdefault(doc.app.app_id, []).append(doc)
    for group in by_app.values():
        if len(group) != 2:                                    # its twin became an empty file
            for doc in group:
                doc.tags.remove("id:same_doc_both_roles")
            continue
        first, second = sorted(group, key=lambda d: d.role != "identity")
        second.data, second.extension, second.form = first.data, first.extension, first.form
        second.layout, second.kind, second.language = first.layout, first.kind, first.language
        second.tags, second.copy_source = list(first.tags), first


def build_stream(out_dir: Path, n_files: int = 4000, seed: int = 7, sources: Sources = Sources(),
                 settings: StreamSettings = StreamSettings(), workers: int = 1) -> list[TruthRow]:
    """Writes `out_dir/bucket/`, its inventory and `out_dir/truth.csv`."""
    rng = random.Random(seed)
    planned = plan_stream(n_files, rng, settings, sources)
    for doc in planned:
        if doc.outside is not None:                 # nothing to generate; keep large files out of the workers
            materialise(doc, rng, settings)
    made = iter(build_all([(doc, settings) for doc in planned if doc.outside is None], _build_one, workers))
    built = [doc if doc.outside is not None else next(made) for doc in planned]
    _pair_same_documents(built)

    # Wrong extensions: a picture saved as .pdf, or a PDF saved as .jpg.
    candidates = [d for d in built if d.extension in (".jpg", ".pdf") and d.data and d.special != "locked"]
    for doc in rng.sample(candidates, min(len(candidates), round(settings.wrong_extension * n_files))):
        doc.extension = ".pdf" if doc.extension == ".jpg" else ".jpg"
        doc.tags.append("wrong_extension")

    # Exact copies: the same bytes uploaded again, half the time in the same application.
    apps = list({d.app.app_id: d.app for d in built}.values())
    pool = [d for d in built if len(d.data) >= 1024]
    for original in rng.sample(pool, min(len(pool), round(settings.copies * n_files))):
        app = original.app if rng.random() < 0.5 else rng.choice(apps)
        tags = [t for t in original.tags if t not in ("id:context", "id:no_context")] + ["copy"]
        if original.role:
            tags.append("id:context" if app.place == "folder" else "id:no_context")
        built.append(Doc(original.doc_type, app, original.layout, original.kind, original.role, original.language,
                         original.source, original.form, tags, data=original.data, extension=original.extension,
                         parts=original.parts, name_kind="uninformative", copy_source=original))

    name_and_place(built, rng, settings.names)
    return write_bucket(out_dir, built)
