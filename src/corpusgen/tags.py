"""The hard-case tag vocabulary. Every tag on a truth row must come from here,
and the report groups results by these groups."""
from typing import Iterable

from corpusgen.layouts import LAYOUTS
from docsort.taxonomy import DocType

FORMS = ("typed_pdf", "scanned_pdf", "jpg", "tiff", "png", "docx_text", "docx_pictures", "xlsx",
         "pptx_pictures", "eml", "txt", "rtf", "csv", "zip")

TAG_GROUPS: dict[str, tuple[str, ...]] = {
    "cannot_open": ("locked", "empty", "damaged", "zip"),
    "text_traps": ("stamp_only_text", "old_font_hindi", "bad_text_layer"),
    "misleading": ("wrong_extension", "name:misleading", "name:uninformative", "name:informative"),
    "hard_to_read": ("turned", "exif_turned", "skewed", "blurred", "low_res", "glare", "photocopy",
                     "stamp_over_text", "handwriting", "poor"),
    "language": ("lang:hi", "lang:mr", "lang:ta", "bilingual"),
    "wrapper_first": ("wrapper:stamp_paper", "wrapper:cover_letter", "wrapper:fax_sheet", "wrapper:report_cover",
                      "wrapper:email_body"),
    "several": ("several:pan_aadhaar", "several:loan_file", "several:email_attachments"),
    "lookalike": ("lookalike:bank_card", "lookalike:x_xii", "lookalike:loan_ccapp", "lookalike:legal_family",
                  "lookalike:itr_audit", "lookalike:gst_invoice", "lookalike:provisional"),
    "id_role": ("id:same_doc_both_roles", "id:front_only", "id:back_only", "id:both_sides", "id:masked",
                "id:context", "id:no_context"),
    "off_list": tuple(f"off:{name}" for name in LAYOUTS[DocType.NONE]),
    "duplicates": ("copy", "resaved_copy"),
    "size": ("thumbnail", "very_long", "long"),
    "formats": tuple(f"form:{form}" for form in FORMS),
    "source": ("source:generated", "source:readymade", "source:public"),
}
_GROUP_OF = {tag: group for group, tags in TAG_GROUPS.items() for tag in tags}


_ID_KINDS = frozenset({"pan", "aadhaar", "passport", "driving_licence", "voter_id", "pan_aadhaar_sheet"})


def language_tags(language: str, kind: str = "") -> list[str]:
    """`lang:hi`, `lang:mr` or `lang:ta` for a file mainly in that language; `bilingual` for one
    that mixes an Indian language with English. ID cards get neither: every such card is
    printed in two languages, and its kind already says so."""
    if kind in _ID_KINDS or language == "en":
        return []
    if "+" in language:
        return ["bilingual"]
    return [f"lang:{language}"] if language in ("hi", "mr", "ta") else []


def check_tags(tags: Iterable[str]) -> None:
    """Raises ValueError naming every tag that is not in the vocabulary."""
    unknown = sorted(set(tags) - set(_GROUP_OF))
    if unknown:
        raise ValueError(f"unknown tags: {', '.join(unknown)}")


def group_of(tag: str) -> str:
    return _GROUP_OF[tag]
