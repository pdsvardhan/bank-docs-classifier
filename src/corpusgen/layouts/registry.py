"""The layout registry: what each layout is, which types it can be, and how to build it."""
import random
from dataclasses import dataclass
from typing import Callable, Literal

from docsort.taxonomy import DocType


@dataclass(frozen=True)
class LayoutSpec:
    name: str
    types: frozenset[DocType]      # usually one; an ID layout lists each role it can play
    kind: str                      # the physical document: "bank_statement", "aadhaar", "form16", ...
    language: str                  # "en", "hi", "mr", "ta", "hi+en", "ta+en", ...
    held_out: bool                 # appears only after the pilot, never in it
    page: Literal["a4", "card"]


@dataclass(frozen=True)
class GenOptions:
    handwritten: bool = False      # field values in a handwriting font
    masked: bool = False           # an Aadhaar number shown as XXXX XXXX 1234
    min_pages: int = 1             # lengthen tables or text until the document has this many pages


Builder = Callable[[random.Random, GenOptions], "str | tuple[str, frozenset[str]]"]

SPECS: dict[str, LayoutSpec] = {}
BUILDERS: dict[str, Builder] = {}
LAYOUTS: dict[DocType, tuple[str, ...]] = {t: () for t in DocType}


def register(spec: LayoutSpec, builder: Builder) -> None:
    """Adds a layout. A builder returns HTML, or (HTML, the options it honoured)."""
    if spec.name in SPECS:
        raise ValueError(f"layout {spec.name!r} is registered twice")
    SPECS[spec.name] = spec
    BUILDERS[spec.name] = builder
    for doc_type in spec.types:
        LAYOUTS[doc_type] = LAYOUTS[doc_type] + (spec.name,)
