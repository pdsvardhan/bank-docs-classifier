"""The truth file: the right answer for every file in a test bucket.

Only the scoring code and the harness read it. The pipeline never does,
except for the pilot's labels, which stand in for labels a person would give."""
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence

from docsort.taxonomy import DocType

_COLUMNS = ("key", "doc_type", "layout", "source", "tags", "copy_of",
            "kind", "role", "language", "parts", "app_id", "held_out")


@dataclass(frozen=True)
class TruthRow:
    key: str
    doc_type: DocType
    layout: str
    source: Literal["generated", "readymade", "public"]
    tags: tuple[str, ...]
    copy_of: str | None = None
    kind: str = ""                                        # the physical document, e.g. "aadhaar"
    role: Literal["identity", "address", ""] = ""         # for ID documents: the role in their application
    language: str = "en"
    parts: tuple[DocType, ...] = ()                       # every type inside a file holding several documents
    app_id: str = ""                                      # the customer application the file belongs to
    held_out: bool = False                                # its layout never appears in the pilot


_TAG_GROUP = {
    "locked": "cannot_open", "empty": "cannot_open", "damaged": "cannot_open", "zip": "cannot_open",
    "stamp_only_text": "text_traps", "old_font_hindi": "text_traps", "bad_text_layer": "text_traps",
    "wrong_extension": "misleading",
    "turned": "hard_to_read", "exif_turned": "hard_to_read", "skewed": "hard_to_read", "blurred": "hard_to_read",
    "low_res": "hard_to_read", "glare": "hard_to_read", "photocopy": "hard_to_read",
    "stamp_over_text": "hard_to_read", "handwriting": "hard_to_read", "poor": "hard_to_read",
    "bilingual": "language", "copy": "duplicates", "resaved_copy": "duplicates",
    "thumbnail": "size", "very_long": "size", "long": "size",
}
_TAG_GROUP_BY_PREFIX = (("off:", "off_list"), ("form:", "formats"), ("source:", "source"), ("lang:", "language"),
                        ("wrapper:", "wrapper_first"), ("several:", "several"), ("lookalike:", "lookalike"),
                        ("id:", "id_role"), ("name:", "misleading"))


def tag_group(tag: str) -> str:
    """The hard-case group a truth tag belongs to; "" for a tag of no group.

    The full vocabulary lives with the test-data builder (`corpusgen.tags`); this rule lets
    the report group results without importing it."""
    if tag in _TAG_GROUP:
        return _TAG_GROUP[tag]
    return next((group for prefix, group in _TAG_GROUP_BY_PREFIX if tag.startswith(prefix)), "")


def write_truth(path: Path, rows: Sequence[TruthRow]) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(_COLUMNS)
        for row in rows:
            writer.writerow((row.key, int(row.doc_type), row.layout, row.source, "|".join(row.tags),
                             row.copy_of or "", row.kind, row.role, row.language,
                             "|".join(str(int(t)) for t in row.parts), row.app_id, int(row.held_out)))


def read_truth(path: Path) -> dict[str, TruthRow]:
    """Loads a truth file; columns added after plan 1 take their defaults when missing."""
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = {}
        for r in csv.DictReader(f):
            rows[r["key"]] = TruthRow(
                r["key"], DocType(int(r["doc_type"])), r["layout"], r["source"],
                tuple(t for t in r["tags"].split("|") if t), r["copy_of"] or None,
                kind=r.get("kind") or "", role=r.get("role") or "", language=r.get("language") or "en",
                parts=tuple(DocType(int(t)) for t in (r.get("parts") or "").split("|") if t),
                app_id=r.get("app_id") or "", held_out=(r.get("held_out") or "0") == "1")
        return rows
