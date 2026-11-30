import pytest

from conftest import ENGLISH, FakeReader, locked_pdf, scanned_pdf, typed_pdf
from docsort.bucket import Bucket, write_inventory
from docsort.evidence import EvidenceStore
from docsort.meter import CostMeter
from docsort.opener import Lane
from docsort.reader import CachedReader
from docsort.runner import Evidence, gather_evidence


def test_the_store_keeps_what_was_found_between_runs(tmp_path):
    store = EvidenceStore(tmp_path / "e.json", stamp="v1")
    found = Evidence("k", Lane.PICTURE, "jpg", "some text", 0.8, None, page_count=2, parts=2,
                     script="Latin", langs="eng", container="eml")
    store.put("abc", found, open_seconds=0.25, ocr_seconds=1.5)
    store.save()
    again = EvidenceStore(tmp_path / "e.json", stamp="v1").get("abc")
    assert again.found == found and (again.open_seconds, again.ocr_seconds) == (0.25, 1.5)
    assert EvidenceStore(tmp_path / "e.json", stamp="v2").get("abc") is None       # another reader: start again
    assert EvidenceStore(tmp_path / "missing.json", stamp="v1").get("abc") is None


def test_a_stored_file_is_not_opened_again_and_costs_the_same(tmp_path):
    folder = tmp_path / "bucket"
    folder.mkdir()
    files = {"typed.pdf": typed_pdf(ENGLISH), "scan.pdf": scanned_pdf(ENGLISH), "locked.pdf": locked_pdf()}
    for name, data in files.items():
        (folder / name).write_bytes(data)
    write_inventory(folder)

    first_meter = CostMeter()
    bucket = Bucket(folder, first_meter)
    store = EvidenceStore(tmp_path / "e.json", stamp="v1")
    reader = CachedReader(tmp_path / "cache", FakeReader(ENGLISH))
    first = {row.key: gather_evidence(bucket, row, reader, first_meter, store=store) for row in bucket.inventory()}
    store.save()
    assert {found.lane for found in first.values()} == {Lane.TEXT, Lane.PICTURE, Lane.CANNOT_OPEN}

    for name in files:
        (folder / name).unlink()                              # the second run must not need the files
    second_meter = CostMeter()
    again = Bucket(folder, second_meter)
    kept = EvidenceStore(tmp_path / "e.json", stamp="v1")
    no_engine = CachedReader(tmp_path / "other-cache", None, replay_engine_id="none")
    second = {row.key: gather_evidence(again, row, no_engine, second_meter, store=kept) for row in again.inventory()}

    assert second == first
    assert [(c.step, c.kind, c.file_key) for c in second_meter.charges] == \
           [(c.step, c.kind, c.file_key) for c in first_meter.charges]
    assert second_meter.by_file() == pytest.approx(first_meter.by_file())


def test_a_file_the_reader_could_not_read_is_tried_again_next_time(tmp_path):
    folder = tmp_path / "bucket"
    folder.mkdir()
    (folder / "scan.pdf").write_bytes(scanned_pdf(ENGLISH))
    write_inventory(folder)
    meter = CostMeter()
    bucket = Bucket(folder, meter)
    store = EvidenceStore(tmp_path / "e.json", stamp="v1")
    no_engine = CachedReader(tmp_path / "cache", None, replay_engine_id="none")
    row = bucket.inventory()[0]
    assert gather_evidence(bucket, row, no_engine, meter, store=store).reason == "reader_unavailable"
    assert store.get(row.checksum) is None                    # a missing OCR program is not a fact about the file
