"""The identity-or-address rule.

An Aadhaar card, a driving licence and a passport are each on the brief's list twice,
as a Proof of Identity and as a Proof of Address. The document cannot say which it was
handed in as, so its label is decided from what is around it, in this order:

1. words in the file's own name;
2. what else is in its application folder: where the folder holds an identity proof
   and no address proof, this file is the address proof, and the other way round;
3. which side shows: an address means address, the photo side without one means identity;
4. the role this kind of document most often had among the pilot files a person labelled.

A PAN card is always an identity proof and a voter ID always an address proof. Every
label set here says how it was decided, so a person checking it knows what it rests on."""
import re
from collections import Counter
from typing import Mapping, Sequence

from docsort.taxonomy import DocType

ID, ADDRESS = DocType.PROOF_OF_IDENTITY, DocType.PROOF_OF_ADDRESS
EITHER_ROLE = ("aadhaar", "driving_licence", "passport")
FIXED_ROLE = {"pan": ID, "voter_id": ADDRESS}

# Which part of a key is one customer's application. This is the test bucket's layout; a bank
# sets its own here. Scanner batches and shared upload areas mix customers, so they are no context.
APPLICATION_FOLDER = re.compile(r"^(applications/[^/]+)/[^/]")

_IDENTITY_NAME = re.compile(r"\b(?:id proof|idproof|identity|poi|id and address|id address)\b")
_ADDRESS_NAME = re.compile(r"\b(?:address|addr proof|addressproof|poa)\b")
_ADDRESS_SIDE = re.compile(r"\baddress\b|पता|पत्ता|முகவரி")                       # English, Hindi, Marathi, Tamil
_PHOTO_SIDE = re.compile(r"\b(?:dob|yob|date of birth|year of birth|male|female|nationality|place of birth)\b"
                         r"|जन्म|पुरुष|महिला|பிறந்த")


def name_hint(key: str) -> DocType | None:
    """The role the file's own name gives it; None when the name says nothing, or says both."""
    name = key.rsplit("/", 1)[-1]
    stem = name.rsplit(".", 1)[0] if "." in name else name
    words = " ".join(re.sub(r"[^a-z0-9]+", " ", stem.lower()).split())
    identity, address = bool(_IDENTITY_NAME.search(words)), bool(_ADDRESS_NAME.search(words))
    if identity == address:
        return None
    return ID if identity else ADDRESS


def side_hint(text: str, kind: str) -> DocType | None:
    """The role the side that shows suggests; None when the text read does not show which side it is.

    A driving licence carries its photo and its address on one face, so its side says nothing."""
    if kind == "driving_licence":
        return None
    normal = " ".join(text.lower().split())
    if _ADDRESS_SIDE.search(normal):
        return ADDRESS
    if _PHOTO_SIDE.search(normal):
        return ID
    return None


def folder_of(key: str) -> str | None:
    """The application folder a key sits in; None for a scanner batch or a shared upload area."""
    found = APPLICATION_FOLDER.match(key)
    return found.group(1) if found else None


def defaults_from_pilot(pilot: Sequence[tuple[str, DocType]]) -> dict[str, DocType]:
    """For each kind that can be either proof, the role it more often had among the pilot's
    person-labelled files, given as (kind, role). Address on a tie, and for a kind never seen:
    PAN is the usual identity proof in Indian banking, so the other document is more often the address."""
    counts: dict[str, Counter] = {kind: Counter() for kind in EITHER_ROLE}
    for kind, role in pilot:
        if kind in counts and role in (ID, ADDRESS):
            counts[kind][role] += 1
    return {kind: ID if seen[ID] > seen[ADDRESS] else ADDRESS for kind, seen in counts.items()}


def resolve_roles(pending: Mapping[str, tuple[str, str]], labels: Mapping[str, DocType | None],
                  defaults: Mapping[str, DocType]) -> dict[str, tuple[DocType, str]]:
    """The role of every pending ID document and how it was decided.

    `pending` maps a key to (ID kind, text read from the file). `labels` holds the label of every
    other file. The second item of each result is "kind", "name", "context", "side" or "default"."""
    decided: dict[str, tuple[DocType, str]] = {}
    roles_in: dict[str, set[DocType]] = {}
    for key, label in labels.items():
        folder = folder_of(key)
        # A label a pending file was given earlier is what is being decided here, not evidence for it.
        if folder is not None and label in (ID, ADDRESS) and key not in pending:
            roles_in.setdefault(folder, set()).add(label)

    def decide(key: str, role: DocType, how: str) -> None:
        decided[key] = (role, how)
        folder = folder_of(key)
        if folder is not None:
            roles_in.setdefault(folder, set()).add(role)

    def spread_context() -> None:
        """A file whose folder holds exactly one of the two proofs is the other one."""
        changed = True
        while changed:
            changed = False
            for key in sorted(pending):
                held = roles_in.get(folder_of(key) or "", set())
                if key not in decided and len(held) == 1:
                    decide(key, ADDRESS if held == {ID} else ID, "context")
                    changed = True

    for key in sorted(pending):
        kind = pending[key][0]
        if kind in FIXED_ROLE:
            decide(key, FIXED_ROLE[kind], "kind")
        elif name_hint(key) is not None:
            decide(key, name_hint(key), "name")
    spread_context()
    # What is left is decided one file at a time, the stronger hint first; each decision may
    # settle the other ID document in the same folder.
    for how in ("side", "default"):
        for key in sorted(pending):
            if key in decided:
                continue
            kind, text = pending[key]
            role = side_hint(text, kind) if how == "side" else defaults.get(kind, ADDRESS)
            if role is not None:
                decide(key, role, how)
                spread_context()
    return decided
