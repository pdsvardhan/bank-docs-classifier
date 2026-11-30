import hashlib
from datetime import datetime, timezone

import pytest
from docsort.bucket import Bucket, write_inventory
from docsort.meter import CostMeter


def make(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.pdf").write_bytes(b"%PDF-1.7 hello")
    (tmp_path / "y.jpg").write_bytes(b"\xff\xd8\xff" + b"0" * 2000)
    write_inventory(tmp_path)
    meter = CostMeter()
    return Bucket(tmp_path, meter), meter


def test_inventory_is_free_and_reads_are_billed(tmp_path):
    bucket, meter = make(tmp_path)
    rows = {r.key: r for r in bucket.inventory()}
    assert set(rows) == {"a/x.pdf", "y.jpg"} and meter.total() == 0
    assert rows["a/x.pdf"].size == 14
    assert rows["a/x.pdf"].checksum == hashlib.sha256(b"%PDF-1.7 hello").hexdigest()
    assert rows["a/x.pdf"].modified.tzinfo is not None
    assert bucket.read("a/x.pdf") == b"%PDF-1.7 hello"
    assert meter.total() == pytest.approx(0.000033)
    assert meter.by_file() == {"a/x.pdf": pytest.approx(0.000033)}


def test_a_read_can_be_billed_under_another_step_name(tmp_path):
    bucket, meter = make(tmp_path)
    bucket.read("y.jpg", step="pilot:read")
    assert set(meter.by_step()) == {"pilot:read"}


def test_odd_names_round_trip(tmp_path):
    names = ["WhatsApp Image 2021-03-04 at 10.15.22.jpeg", "दस्तावेज़.pdf", "scan, final (2).tif"]
    for n in names:
        (tmp_path / n).write_bytes(n.encode("utf-8") * 200)
    write_inventory(tmp_path)
    bucket = Bucket(tmp_path, CostMeter())
    assert {r.key for r in bucket.inventory()} == set(names)
    for n in names:
        assert bucket.read(n) == n.encode("utf-8") * 200


def test_keys_never_contain_backslashes(tmp_path):
    bucket, _ = make(tmp_path)
    assert all("\\" not in r.key for r in bucket.inventory())


def test_unlisted_files_cannot_be_read(tmp_path):
    bucket, _ = make(tmp_path)
    (tmp_path / "late.pdf").write_bytes(b"x" * 2000)
    with pytest.raises(KeyError):
        bucket.read("late.pdf")
    with pytest.raises(KeyError):
        bucket.read("inventory.csv")


def test_given_upload_times_are_used(tmp_path):
    (tmp_path / "y.jpg").write_bytes(b"0" * 2000)
    when = datetime(2021, 3, 4, 10, 15, tzinfo=timezone.utc)
    rows = write_inventory(tmp_path, modified={"y.jpg": when})
    assert rows[0].modified == when
    assert Bucket(tmp_path, CostMeter()).inventory()[0].modified == when


# ---- plan 3: looking again at a file already read ----
def test_a_file_already_paid_for_can_be_looked_at_again_for_nothing(tmp_path):
    bucket, meter = make(tmp_path)
    with pytest.raises(LookupError):
        bucket.held("a/x.pdf")                      # not read in this run: there is nothing in hand
    assert bucket.read("a/x.pdf") == b"%PDF-1.7 hello"
    paid = meter.total()
    assert bucket.held("a/x.pdf") == b"%PDF-1.7 hello" and meter.total() == paid
    bucket.bill_read("y.jpg")                       # a replayed first look counts as the read
    assert bucket.held("y.jpg").startswith(b"\xff\xd8\xff") and len(meter.charges) == 2
