import csv
from collections import Counter
from datetime import datetime, timezone

import pymupdf
import pytest
from corpusgen.build import SLICE_TYPES, TruthRow, build_slice, read_truth
from docsort.bucket import Bucket
from docsort.meter import CostMeter
from docsort.taxonomy import DocType as T


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("slice")
    rows = build_slice(out, n_per_type=10, seed=7)
    return out, rows


def test_truth_and_inventory_cover_the_same_keys(built):
    out, rows = built
    inventory = Bucket(out / "bucket", CostMeter()).inventory()
    assert {r.key for r in inventory} == {r.key for r in rows} == set(read_truth(out / "truth.csv"))
    assert all("\\" not in r.key and r.key.startswith("uploads/") for r in rows)
    assert all(datetime(2019, 1, 1, tzinfo=timezone.utc) <= r.modified < datetime(2026, 1, 1, tzinfo=timezone.utc)
               for r in inventory)


def test_every_type_and_layout_is_present(built):
    _, rows = built
    plain = [r for r in rows if not {"copy", "locked", "damaged", "empty"} & set(r.tags)]
    counts = Counter(r.doc_type for r in plain)
    assert all(counts[t] >= 10 for t in SLICE_TYPES)
    assert len({r.layout for r in plain}) == 10


def test_special_cases_exist(built):
    out, rows = built
    tags = Counter(tag for r in rows for tag in r.tags)
    for tag in ["locked", "damaged", "empty", "copy", "wrong_extension", "poor",
                "name:uninformative", "name:informative", "form:typed_pdf", "form:scanned_pdf", "form:jpg"]:
        assert tags[tag] >= 1, tag
    empty = next(r for r in rows if "empty" in r.tags)
    assert empty.doc_type == T.NONE and (out / "bucket" / empty.key).stat().st_size == 0
    locked = next(r for r in rows if "locked" in r.tags)
    assert pymupdf.open(str(out / "bucket" / locked.key)).needs_pass
    assert locked.doc_type in {T.BANK_STATEMENT, T.CREDIT_CARD_STATEMENT}


def test_copies_share_a_checksum_with_their_original(built):
    out, rows = built
    sums = {r.key: r.checksum for r in Bucket(out / "bucket", CostMeter()).inventory()}
    copies = [r for r in rows if r.copy_of]
    assert copies and all(sums[r.key] == sums[r.copy_of] for r in copies)


def test_scanned_pdfs_have_no_text_and_wrong_extension_is_really_a_jpg(built):
    out, rows = built
    scanned = next(r for r in rows if "form:scanned_pdf" in r.tags and not {"locked", "damaged"} & set(r.tags))
    assert pymupdf.open(str(out / "bucket" / scanned.key))[0].get_text().strip() == ""
    wrong = next(r for r in rows if "wrong_extension" in r.tags)
    assert wrong.key.endswith(".pdf") and (out / "bucket" / wrong.key).read_bytes()[:3] == b"\xff\xd8\xff"


def test_damaged_files_differ_from_each_other_and_cannot_be_opened():
    import random
    from corpusgen.build import _unopenable_documents
    from docsort.opener import open_file
    docs = [d for d in _unopenable_documents(300, random.Random(7), seed=7) if "damaged" in d.tags]
    assert len(docs) == 3 and len({d.data for d in docs}) == 3
    assert all(len(d.data) >= 1024 and open_file(d.data).reason == "damaged" for d in docs)


def test_same_seed_same_keys_truth_and_times(tmp_path):
    a = build_slice(tmp_path / "a", n_per_type=4, seed=7)
    b = build_slice(tmp_path / "b", n_per_type=4, seed=7)
    assert a == b                                              # keys, types, layouts, tags, copies
    times = lambda d: [(row[0], row[2]) for row in csv.reader((d / "bucket" / "inventory.csv").open(encoding="utf-8"))]
    assert times(tmp_path / "a") == times(tmp_path / "b")
    assert [r.key for r in build_slice(tmp_path / "c", n_per_type=4, seed=8)] != [r.key for r in a]


def test_extra_items_are_placed_and_tagged(tmp_path):
    item = (b"%PDF-1.7 " + b"x" * 3000, TruthRow("ignored", T.ITR, "ready:itr", "readymade", ("source:readymade",)))
    rows = build_slice(tmp_path, n_per_type=2, seed=7, extra=[item])
    ready = [r for r in rows if r.source == "readymade"]
    assert len(ready) == 1 and ready[0].key.startswith("uploads/") and "source:readymade" in ready[0].tags
    assert any(t.startswith("name:") for t in ready[0].tags)
