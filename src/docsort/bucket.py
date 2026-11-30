"""A local folder standing in for the bank's S3 bucket.

The inventory (names, sizes, times, checksums) is free to read. Reading a
file's content is billed as one storage read."""
import csv
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from docsort.meter import CostMeter

INVENTORY_NAME = "inventory.csv"
_COLUMNS = ("key", "size", "modified", "checksum")


@dataclass(frozen=True)
class InventoryRow:
    key: str             # path relative to the bucket root, "/" separators
    size: int
    modified: datetime   # timezone-aware, UTC
    checksum: str        # sha256 hex of the content


def _as_utc(when: datetime) -> datetime:
    if when.tzinfo is None:
        return when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)


def write_inventory(root: Path, modified: Mapping[str, datetime] | None = None) -> list[InventoryRow]:
    """Scans every file under `root` and writes `root/inventory.csv`.

    A time given in `modified` replaces the file's own modification time."""
    root = Path(root)
    given = modified or {}
    keyed = sorted((p.relative_to(root).as_posix(), p) for p in root.rglob("*") if p.is_file())
    rows: list[InventoryRow] = []
    for key, path in keyed:
        if key == INVENTORY_NAME:
            continue
        data = path.read_bytes()
        when = given.get(key) or datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        rows.append(InventoryRow(key, len(data), _as_utc(when), hashlib.sha256(data).hexdigest()))
    with (root / INVENTORY_NAME).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(_COLUMNS)
        for row in rows:
            writer.writerow([row.key, row.size, row.modified.isoformat(), row.checksum])
    return rows


class Bucket:
    def __init__(self, root: Path, meter: CostMeter) -> None:
        self.root = Path(root)
        self.meter = meter
        self._rows: list[InventoryRow] | None = None
        self._keys: frozenset[str] | None = None
        self._paid: set[str] = set()         # keys whose read this run has billed

    def inventory(self) -> list[InventoryRow]:
        """Free: reads only the inventory file, never a document."""
        if self._rows is None:
            with (self.root / INVENTORY_NAME).open(newline="", encoding="utf-8") as f:
                self._rows = [
                    InventoryRow(r["key"], int(r["size"]), datetime.fromisoformat(r["modified"]), r["checksum"])
                    for r in csv.DictReader(f)
                ]
        return list(self._rows)

    def read(self, key: str, step: str = "read") -> bytes:
        """Returns the file's content and bills one storage read under `step`."""
        self.bill_read(key, step)
        return (self.root / key).read_bytes()

    def bill_read(self, key: str, step: str = "read") -> None:
        """Bills one storage read without touching the file: a rerun that replays what an
        earlier run found must still cost what that run cost."""
        if self._keys is None:
            self._keys = frozenset(row.key for row in self.inventory())
        if key not in self._keys:
            raise KeyError(key)
        self.meter.read(key, step=step)
        self._paid.add(key)

    def held(self, key: str) -> bytes:
        """The content of a file this run has already read and paid for, at no further charge.

        A worker that settles a file keeps its bytes in hand from the first read until it is done,
        so a second look at the same file is not a second storage read. A file not read in this
        run is not in hand."""
        if key not in self._paid:
            raise LookupError(f"{key} has not been read in this run")
        return (self.root / key).read_bytes()
