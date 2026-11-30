"""The record the pipeline keeps for each file."""
from dataclasses import dataclass
from typing import Literal

from docsort.taxonomy import DocType

Outcome = Literal["accepted", "copied", "review", "set_aside"]

# Outcomes that carry a label, and outcomes that hand the file to a person.
LABELLED: frozenset[str] = frozenset({"accepted", "copied"})
TO_A_PERSON: frozenset[str] = frozenset({"review", "set_aside"})


@dataclass(frozen=True)
class FileResult:
    key: str
    label: DocType | None            # None unless outcome is "accepted" or "copied"
    outcome: Outcome
    reason: str | None = None
    lane: str | None = None
    real_format: str | None = None
    cost: float = 0.0
    steps: tuple[str, ...] = ()
    detail: tuple[str, ...] = ()     # for reason "unsure": which accept conditions failed; for "id_document": the kind
    decided_by: str | None = None    # for a label: "cheap", "llm", "llm+check", "attachments", or how an ID's role was set
    fixes: tuple[str, ...] = ()      # the second looks the file was given, in order
