"""The stress set: every hard case over-represented, each file tagged.

It is never used for the headline scores or the bill, only for accuracy per hard
case (design section 8). For each tag group except formats and sources, at least
`per_group` files carry a tag of that group, and every tag in the group appears
at least five times (once, for very small builds). Base documents are spread
evenly across the types."""
import random
from dataclasses import replace
from pathlib import Path
from typing import Callable

import pymupdf

from corpusgen import degrade
from corpusgen.apps import Application, make_applications
from corpusgen.formats import bad_text_layer, old_font_hindi_pdf, stamp_only_text, to_form
from corpusgen.layouts import LAYOUTS, SPECS, GenOptions, generate
from corpusgen.stream import (Doc, build_all, cut_off, locked, make_several, name_and_place, pick_layout,
                              with_wrapper, write_bucket)
from corpusgen.tags import TAG_GROUPS, language_tags
from docsort.taxonomy import KYC_FAMILY, DocType
from docsort.truth import TruthRow

T = DocType
_TYPES = tuple(DocType)
_NOT_NONE = tuple(t for t in DocType if t != DocType.NONE)
_PAGE_TYPES = tuple(t for t in _NOT_NONE if t not in KYC_FAMILY)      # documents that are pages, not cards
_SKIPPED = ("formats", "source")
_HARM = {"skewed": degrade.SKEWED, "blurred": degrade.BLURRED, "low_res": degrade.LOW_RES, "glare": degrade.GLARE,
         "photocopy": degrade.PHOTOCOPY, "stamp_over_text": degrade.STAMPED, "poor": degrade.POOR}
_HINDI_LAYOUTS = ("sale_deed_hi", "x_board_b", "xii_board_b")
_PAIRS = {"lookalike:bank_card": (T.BANK_STATEMENT, T.CREDIT_CARD_STATEMENT),
          "lookalike:x_xii": (T.CLASS_10_MARKSHEET, T.CLASS_12_MARKSHEET),
          "lookalike:loan_ccapp": (T.LOAN_APPLICATION, T.CREDIT_CARD_APPLICATION),
          "lookalike:legal_family": (T.LEGAL_CONTRACT, T.PROPERTY_COLLATERAL, T.COMPANY_CONSTITUTION),
          "lookalike:itr_audit": (T.ITR, T.AUDITED_FINANCIALS)}


class _Maker:
    """Builds one stress file for a tag, cycling base types evenly."""

    def __init__(self, rng: random.Random, apps: list[Application], turn: int = 0):
        self.rng = rng
        self.apps = apps
        self._turn = turn

    def _type(self, allowed=_TYPES) -> DocType:
        self._turn += 1
        return allowed[self._turn % len(allowed)]

    def _app(self, place: str | None = None) -> Application:
        pool = [a for a in self.apps if place is None or a.place == place]
        return self.rng.choice(pool or self.apps)

    def base(self, doc_type: DocType | None = None, layout: str | None = None, options=GenOptions(),
             role: str = "", kind: str = "") -> tuple[Doc, object]:
        rng = self.rng
        doc_type = doc_type if doc_type is not None else self._type()
        if layout is None:
            if doc_type in (T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS):
                kinds = sorted({SPECS[n].kind for n in LAYOUTS[doc_type]})
                kind = kind or rng.choice(kinds)
                layout = pick_layout(doc_type, rng, kind=kind)
                role = role or ("identity" if doc_type == T.PROOF_OF_IDENTITY else "address")
            else:
                layout = pick_layout(doc_type, rng, 0.2)
        if doc_type in KYC_FAMILY and not role:
            role = "identity" if doc_type == T.PROOF_OF_IDENTITY else "address"
        made = generate(doc_type, layout, rng, options)
        spec = SPECS[layout]
        doc = Doc(doc_type, self._app(), layout, spec.kind, role, spec.language,
                  tags=language_tags(spec.language, spec.kind) + ["source:generated"])
        if doc_type == T.NONE:
            doc.tags.append(f"off:{spec.kind}")
        return doc, made

    def converted(self, tag_list: list[str], form: str, harm=degrade.MILD, **base_args) -> Doc:
        doc, made = self.base(**base_args)
        doc.data, doc.extension = to_form(made, form, harm, self.rng)
        doc.tags += tag_list + [f"form:{form}"]
        return doc

    def make(self, tag: str) -> list[Doc]:
        rng = self.rng
        if tag in ("locked", "damaged", "empty"):
            doc, made = self.base(self._type(_NOT_NONE))
            if tag == "locked":
                doc.data = locked(made.pdf, rng)
            elif tag == "damaged":
                doc.data = cut_off(made.pdf, rng.randrange(1100, 6000))
            else:
                doc.data, doc.doc_type, doc.layout, doc.kind, doc.role = b"", T.NONE, "", "empty", ""
                doc.language, doc.tags = "en", ["source:generated"]       # nothing of the document is left
            doc.extension = ".pdf"
            doc.tags.append(tag)
            doc.tags.append("form:typed_pdf")
            return [doc]
        if tag == "zip":
            return [self.converted(["zip"], "zip")]
        if tag == "stamp_only_text":
            doc, made = self.base()
            scanned, _ = to_form(made, "scanned_pdf", degrade.MILD, rng)
            doc.data, doc.extension = stamp_only_text(scanned), ".pdf"
            doc.tags += [tag, "form:scanned_pdf"]
            return [doc]
        if tag == "bad_text_layer":
            doc, made = self.base()
            scanned, _ = to_form(made, "scanned_pdf", degrade.MILD, rng)
            with pymupdf.open(stream=made.pdf, filetype="pdf") as source:
                text = source[0].get_text()
            doc.data, doc.extension = bad_text_layer(scanned, rng, text), ".pdf"
            doc.tags += [tag, "form:scanned_pdf"]
            return [doc]
        if tag == "old_font_hindi":
            layout = _HINDI_LAYOUTS[self._turn % len(_HINDI_LAYOUTS)]
            self._turn += 1
            doc, made = self.base(next(iter(SPECS[layout].types)), layout)
            doc.data, doc.extension = old_font_hindi_pdf(made), ".pdf"
            doc.tags += [tag, "form:typed_pdf"]
            return [doc]
        if tag.startswith("name:"):
            doc = self.converted([], rng.choice(("typed_pdf", "jpg", "scanned_pdf")))
            doc.name_kind = tag.split(":", 1)[1]
            doc.app = self._app(rng.choice(("folder", "flat")))      # a scanner batch would rename the file
            return [doc]
        if tag == "wrong_extension":
            doc = self.converted([tag], rng.choice(("jpg", "typed_pdf")))
            doc.extension = ".pdf" if doc.extension == ".jpg" else ".jpg"
            return [doc]
        if tag in _HARM:
            extra = [] if tag == "poor" else ["poor"]
            return [self.converted([tag] + extra, rng.choice(("jpg", "scanned_pdf", "tiff", "png")), _HARM[tag])]
        if tag == "turned":
            harm = replace(degrade.MILD, turn=rng.choice((90, 180, 270)))
            return [self.converted([tag], rng.choice(("scanned_pdf", "tiff", "png")), harm)]
        if tag == "exif_turned":
            doc, made = self.base()
            photo = to_form(made, "jpg", degrade.MILD, rng)[0]
            doc.data, doc.extension = degrade.exif_turned_jpg(photo, rng.choice((3, 6, 8))), ".jpg"
            doc.tags += [tag, "form:jpg"]
            return [doc]
        if tag == "handwriting":
            doc_type = rng.choice((T.LOAN_APPLICATION, T.CREDIT_CARD_APPLICATION))
            layout = {T.LOAN_APPLICATION: rng.choice(("loan_a", "loan_d")), T.CREDIT_CARD_APPLICATION: "ccapp_d"}[doc_type]
            return [self.converted([tag], rng.choice(("scanned_pdf", "jpg")), doc_type=doc_type, layout=layout,
                                   options=GenOptions(handwritten=True))]
        if tag in ("lang:hi", "lang:mr", "lang:ta", "bilingual"):
            names = [n for n in SPECS if language_tags(SPECS[n].language, SPECS[n].kind) == [tag]]
            layout = names[self._turn % len(names)]
            self._turn += 1
            return [self.converted([], rng.choice(("typed_pdf", "scanned_pdf", "jpg")),
                                   doc_type=next(iter(sorted(SPECS[layout].types))), layout=layout)]
        if tag.startswith("wrapper:"):
            name = tag.split(":", 1)[1]
            if name == "email_body":
                return [self.converted([tag], "eml")]
            doc, made = self.base(self._type(_PAGE_TYPES))
            made = with_wrapper(made, name, rng)
            form = rng.choice(("typed_pdf", "scanned_pdf"))
            doc.data, doc.extension = to_form(made, form, degrade.MILD, rng)
            doc.tags += [tag, f"form:{form}"]
            return [doc]
        if tag.startswith("several:"):
            return [make_several(tag, self._app(), rng)]
        if tag in _PAIRS:
            doc_type = _PAIRS[tag][self._turn % len(_PAIRS[tag])]
            self._turn += 1
            return [self.converted([tag], rng.choice(("typed_pdf", "scanned_pdf", "jpg")), doc_type=doc_type)]
        if tag in ("lookalike:gst_invoice", "lookalike:provisional"):
            layout = "gst_invoice" if tag == "lookalike:gst_invoice" else "provisional_accounts"
            return [self.converted([tag], rng.choice(("typed_pdf", "scanned_pdf")), doc_type=T.NONE, layout=layout)]
        if tag.startswith("id:"):
            return self._id(tag)
        if tag.startswith("off:"):
            kind = tag.split(":", 1)[1]
            return [self.converted([], rng.choice(("typed_pdf", "scanned_pdf", "jpg")), doc_type=T.NONE, layout=kind)]
        if tag in ("copy", "resaved_copy"):
            original = self.converted([], rng.choice(("typed_pdf", "jpg", "scanned_pdf")))
            copy = Doc(original.doc_type, self._app(), original.layout, original.kind, original.role,
                       original.language, tags=[t for t in original.tags] + [tag],
                       data=original.data if tag == "copy" else degrade.resave(original.data, rng),
                       extension=original.extension)
            if tag == "copy":                       # a re-saved copy has other bytes: to the pipeline it is a new file
                copy.copy_source = original
            return [original, copy]
        if tag == "thumbnail":
            doc, made = self.base()
            doc.data, doc.extension = degrade.thumbnail(to_form(made, "png", degrade.MILD, rng)[0]), ".jpg"
            doc.tags += [tag, "form:jpg"]
            return [doc]
        if tag in ("long", "very_long"):
            pages = 12 if tag == "long" else 200
            layout = rng.choice(("audit_full", "annual_report")) if tag == "very_long" else \
                rng.choice(("bank_a", "moa", "sale_deed_en", "loan_agreement", "itr_comp_a", "card_c"))
            doc_type = next(iter(SPECS[layout].types))
            doc, made = self.base(doc_type, layout, GenOptions(min_pages=pages))
            doc.data, doc.extension = made.pdf, ".pdf"
            doc.tags += [tag, "form:typed_pdf"]
            return [doc]
        raise KeyError(f"no recipe for tag {tag!r}")

    def _id(self, tag: str) -> list[Doc]:
        rng = self.rng
        if tag == "id:same_doc_both_roles":
            doc, made = self.base(T.PROOF_OF_IDENTITY, kind="aadhaar", role="identity")
            doc.app = self._app("folder")
            doc.data, doc.extension = to_form(made, "jpg", degrade.MILD, rng)
            doc.tags += [tag, "form:jpg", "id:context"]
            twin = Doc(T.PROOF_OF_ADDRESS, doc.app, doc.layout, doc.kind, "address", doc.language,
                       tags=list(doc.tags), data=doc.data, extension=doc.extension, copy_source=doc)
            return [doc, twin]
        layout = {"id:front_only": "aadhaar_front", "id:back_only": "aadhaar_back",
                  "id:both_sides": "aadhaar_both", "id:masked": rng.choice(("aadhaar_front", "aadhaar_both"))}.get(tag)
        doc_type = rng.choice((T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS))
        if layout is None:                                  # id:context or id:no_context
            doc, made = self.base(doc_type)
        else:
            doc, made = self.base(doc_type, layout, GenOptions(masked=tag == "id:masked"), kind="aadhaar")
            doc.role = "identity" if doc_type == T.PROOF_OF_IDENTITY else "address"
        place = "folder" if tag == "id:context" else ("flat" if tag == "id:no_context" else None)
        doc.app = self._app(place)
        form = rng.choice(("jpg", "scanned_pdf", "png"))
        doc.data, doc.extension = to_form(made, form, degrade.MILD, rng)
        context = "id:context" if doc.app.place == "folder" else "id:no_context"
        doc.tags += [tag, f"form:{form}", context]
        if "masked" in made.applied and tag != "id:masked":
            doc.tags.append("id:masked")
        return [doc]


def _make_one(job: tuple[str, int, int, list[Application]]) -> list[Doc]:
    tag, seed, turn, apps = job
    return _Maker(random.Random(seed), apps, turn).make(tag)


def build_stress(out_dir: Path, per_group: int = 60, seed: int = 8, workers: int = 1) -> list[TruthRow]:
    """Writes `out_dir/bucket/`, its inventory and `out_dir/truth.csv`."""
    rng = random.Random(seed)
    apps = make_applications(max(30, per_group), rng)
    each = 5 if per_group >= 30 else 1
    jobs: list[tuple[str, int, int, list[Application]]] = []
    counts: dict[str, int] = {}
    for group, tags in TAG_GROUPS.items():
        if group in _SKIPPED:
            continue
        made_here = 0
        turn = 0
        while made_here < per_group or any(counts.get(t, 0) < each for t in tags):
            tag = tags[turn % len(tags)]
            turn += 1
            if made_here >= per_group and counts.get(tag, 0) >= each:
                continue
            # Each file has its own seed, and its place in the list picks its base type in turn.
            jobs.append((tag, rng.getrandbits(64), len(jobs), apps))
            counts[tag] = counts.get(tag, 0) + 1
            made_here += 1
    docs = [doc for made in build_all(jobs, _make_one, workers) for doc in made]
    name_and_place(docs, rng)                       # uninformative names, except where a recipe asks otherwise
    return write_bucket(out_dir, docs)
