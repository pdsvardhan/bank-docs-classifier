"""Real public documents: blank bank forms, templates, government forms and company filings.

The manifest (`sources/public_documents.csv`) is committed; the files are not. Each
row's split is assigned before anything is downloaded, and never changed after.
A first fetch records each file's size and SHA-256, so a later fetch can tell
when a publisher has changed the file."""
import csv
import hashlib
import shutil
import urllib.request
from dataclasses import dataclass, replace
from math import ceil
from pathlib import Path
from typing import Sequence

from corpusgen.readymade import choose_split
from corpusgen.tags import language_tags
from docsort.taxonomy import DocType
from docsort.truth import TruthRow

USER_AGENT = "docsort-prototype/0.2"
_COLUMNS = ("id", "url", "label", "kind", "language", "publisher", "note", "split", "bytes", "sha256")


@dataclass(frozen=True)
class ManifestRow:
    id: str
    url: str
    label: DocType
    kind: str
    language: str
    publisher: str
    note: str
    split: str = ""
    bytes: int = 0
    sha256: str = ""


def read_manifest(path: Path) -> list[ManifestRow]:
    with Path(path).open(newline="", encoding="utf-8") as f:
        return [ManifestRow(r["id"], r["url"], DocType(int(r["label"])), r["kind"], r["language"], r["publisher"],
                            r["note"], r["split"], int(r["bytes"] or 0), r["sha256"])
                for r in csv.DictReader(f)]


def write_manifest(path: Path, rows: Sequence[ManifestRow]) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(_COLUMNS)
        for r in rows:
            writer.writerow((r.id, r.url, int(r.label), r.kind, r.language, r.publisher, r.note, r.split,
                             r.bytes or "", r.sha256))


def assign_splits(rows: Sequence[ManifestRow], seed: int = 7) -> list[ManifestRow]:
    """Splits each (publisher, label) group in half, development first. Assigned splits never change."""
    pending: dict[tuple[str, int], list[str]] = {}
    for r in rows:
        if not r.split:
            pending.setdefault((r.publisher, int(r.label)), []).append(r.id)
    chosen: dict[str, str] = {}
    for ids in pending.values():
        picked = choose_split(ids, per_split=ceil(len(ids) / 2), seed=seed)
        for split, names in picked.items():
            for name in names:
                chosen[name] = split
    return [r if r.split else replace(r, split=chosen[r.id]) for r in rows]


def _extension(url: str, data: bytes) -> str:
    if data.startswith(b"%PDF"):
        return ".pdf"
    if data.startswith(b"PK"):
        return ".docx"
    return Path(url.split("?")[0]).suffix or ".bin"


def fetch(rows: Sequence[ManifestRow], dest: Path, split: str, max_bytes: int = 25_000_000) -> list[ManifestRow]:
    """Downloads this split's files into `dest/<split>/<id>.<ext>` and records size and SHA-256.

    A file larger than `max_bytes` is skipped and noted. A file whose hash differs from
    the one recorded earlier is reported in its note and not kept."""
    folder = Path(dest) / split
    folder.mkdir(parents=True, exist_ok=True)
    out: list[ManifestRow] = []
    for r in rows:
        if r.split != split:
            out.append(r)
            continue
        existing = next(iter(folder.glob(f"{r.id}.*")), None)
        if existing is not None and r.sha256:
            out.append(r)
            continue
        try:
            request = urllib.request.Request(r.url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read(max_bytes + 1)
        except Exception as error:                     # a dead link is noted, never fatal
            out.append(replace(r, note=f"{r.note}; fetch failed: {type(error).__name__}"))
            continue
        if len(data) > max_bytes:
            out.append(replace(r, note=f"{r.note}; too large, skipped"))
            continue
        digest = hashlib.sha256(data).hexdigest()
        if r.sha256 and digest != r.sha256:
            out.append(replace(r, note=f"{r.note}; changed since first fetch, skipped"))
            continue
        target = folder / (r.id + _extension(r.url, data))
        partial = target.with_suffix(target.suffix + ".partial")
        partial.write_bytes(data)
        shutil.move(str(partial), str(target))
        out.append(replace(r, bytes=len(data), sha256=digest))
    return out


def register_public(folder: Path, rows: Sequence[ManifestRow], split: str) -> list[tuple[bytes, TruthRow]]:
    """Every fetched file of this split, with the truth row the bucket builders need."""
    folder = Path(folder)
    items: list[tuple[bytes, TruthRow]] = []
    for r in rows:
        if r.split != split or not r.sha256:
            continue
        path = next(iter(folder.glob(f"{r.id}.*")), None)
        if path is None:
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != r.sha256:
            continue
        tags = ["source:public"] + language_tags(r.language)
        items.append((data, TruthRow(path.name, r.label, f"public:{r.publisher}", "public", tuple(tags),
                                     kind=r.kind, language=r.language)))
    return items
