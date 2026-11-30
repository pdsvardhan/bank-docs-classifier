"""What was found in each distinct file, kept by checksum, so a later run opens nothing.

A run reads every file once and bills that read and the seconds it took. The store
keeps the evidence together with those seconds, so a rerun bills exactly the same
without touching the file. A `stamp` names what produced the evidence (the opener's
settings and the OCR engine); a store written under another stamp is ignored."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from docsort.opener import Lane

if TYPE_CHECKING:
    from docsort.runner import Evidence


@dataclass(frozen=True)
class Stored:
    found: "Evidence"
    open_seconds: float
    ocr_seconds: float | None      # None when no page was read with OCR


class EvidenceStore:
    def __init__(self, path: Path, stamp: str = "") -> None:
        self.path = Path(path)
        self.stamp = stamp
        self._rows: dict[str, dict] = {}
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                saved = {}
            if saved.get("stamp") == stamp:
                self._rows = saved.get("files", {})

    def get(self, checksum: str) -> Stored | None:
        from docsort.runner import Evidence
        row = self._rows.get(checksum)
        if row is None:
            return None
        fields = dict(row["found"])
        fields["lane"] = Lane(fields["lane"])
        return Stored(Evidence(**fields), row["open_seconds"], row["ocr_seconds"])

    def put(self, checksum: str, found: "Evidence", open_seconds: float, ocr_seconds: float | None) -> None:
        fields = asdict(found)
        fields["lane"] = found.lane.value
        self._rows[checksum] = {"found": fields, "open_seconds": open_seconds, "ocr_seconds": ocr_seconds}

    def __len__(self) -> int:
        return len(self._rows)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as f:
                json.dump({"stamp": self.stamp, "files": self._rows}, f, ensure_ascii=False)
            os.replace(temporary, self.path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
