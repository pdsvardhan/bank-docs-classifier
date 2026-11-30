"""Wrapper pages: what sits in front of the real document in many files.

A wrapper page never decides the file's type; the document behind it does."""
import random
from html import escape
from typing import Literal

from corpusgen.fake import make_person
from corpusgen.indic import HI
from corpusgen.layouts.common import _day, _ref
from corpusgen.render import html_to_pdf

WRAPPERS = ("stamp_paper", "cover_letter", "fax_sheet", "report_cover")
_STAMP_STATES = ("Kaveri Pradesh", "Vindhyachal", "Sahyadri State", "Narmada Pradesh")


def _when(rng: random.Random):
    from datetime import date
    return date(rng.randrange(2012, 2026), rng.randrange(1, 13), rng.randrange(1, 28))


def wrapper_html(name: str, rng: random.Random, language: str = "en") -> str:
    p = make_person(rng)
    if name == "stamp_paper":
        hindi = f"<p>{HI['government_of_india']}</p>" if language.startswith("hi") else ""
        return (f"<h1>INDIA NON JUDICIAL</h1>{hindi}<h2>{escape(rng.choice(_STAMP_STATES))}</h2>"
                f"<p>e-Stamp &nbsp; Certificate No. IN-{rng.choice(('KV', 'VD', 'SH'))}{_ref(rng, 14)}</p>"
                f"<p>Certificate Issued Date: {_day(_when(rng))}</p>"
                f"<p>Stamp Duty Amount (Rs.): {rng.choice((100, 500, 1000, 5000))}</p>"
                f"<p>First Party: {escape(p.name)} &nbsp; Purchased by: {escape(make_person(rng).name)}</p>"
                "<p>Please write or type below this line</p>")
    if name == "cover_letter":
        return (f"<p>{_day(_when(rng))}</p><p>To<br/>The Branch Manager<br/>{escape(p.bank)}<br/>{escape(p.city)}</p>"
                f"<p>Subject: Submission of documents</p><p>Dear Sir/Madam,</p>"
                "<p>Please find enclosed the documents requested by you for processing my application. "
                "Kindly acknowledge receipt.</p>"
                f"<p>Yours faithfully,<br/>{escape(p.name)}<br/>Mobile: {p.phone}</p>")
    if name == "fax_sheet":
        return (f"<h1>FAX</h1><p>To: {escape(p.bank)}, {escape(p.city)} &nbsp; From: {escape(p.employer)}</p>"
                f"<p>Date: {_day(_when(rng))} &nbsp; Pages including cover: {rng.randrange(2, 12)}</p>"
                "<p>Re: documents as discussed</p><p>If you do not receive all pages, please call the sender.</p>")
    if name == "report_cover":
        return (f"<h1>{escape(p.employer)}</h1><h1>{rng.choice(('Annual Report', 'Integrated Annual Report'))} "
                f"{_when(rng).year}</h1><p>{rng.choice(('Building for tomorrow', 'Growth with purpose', 'Rooted in trust'))}</p>")
    raise KeyError(f"unknown wrapper {name!r}")


def make_wrapper(name: Literal["stamp_paper", "cover_letter", "fax_sheet", "report_cover"],
                 rng: random.Random, language: str = "en") -> bytes:
    """A one-page PDF of the wrapper."""
    return html_to_pdf(wrapper_html(name, rng, language))


def email_body(rng: random.Random, attachments: int) -> str:
    """The text of an email that carries documents."""
    p = make_person(rng)
    noun = "document" if attachments == 1 else "documents"
    return (f"Dear Sir/Madam,\n\nPlease find attached the {noun} for my loan application.\n"
            f"Kindly let me know if anything else is needed.\n\nRegards,\n{p.name}\n{p.phone}\n")
