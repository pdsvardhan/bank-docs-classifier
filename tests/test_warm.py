from docsort.bucket import Bucket
from docsort.meter import CostMeter
from docsort.reader import CachedReader
from docsort.runner import run_slice
from docsort.warm import warm_ocr
from conftest import FakeReader, scanned_pdf, typed_pdf, ENGLISH
from docsort.bucket import write_inventory


def fake_factory():
    return FakeReader("Statement of Account Opening Balance Closing Balance " * 3, engine_id="fake-warm")


def test_warm_fills_the_cache_and_the_run_replays_it(tmp_path):
    root = tmp_path / "bucket"
    root.mkdir()
    for i in range(3):
        (root / f"scan{i}.pdf").write_bytes(scanned_pdf(ENGLISH + str(i)))
    (root / "typed.pdf").write_bytes(typed_pdf(ENGLISH))
    write_inventory(root)
    read = warm_ocr(root, None, tmp_path / "cache", workers=2, reader_factory=fake_factory)
    assert read == 3
    reader = CachedReader(tmp_path / "cache", None, replay_engine_id="fake-warm")
    meter = CostMeter()
    truth = {r.key: 1 for r in Bucket(root, meter).inventory()}
    run_slice(Bucket(root, meter), reader, truth, meter, pilot_share=0.5)
    assert reader.misses == 0 and reader.hits >= 1


def test_a_file_that_breaks_the_opener_does_not_stop_the_warm_up(tmp_path, monkeypatch):
    from docsort import warm
    (tmp_path / "x.pdf").write_bytes(scanned_pdf(ENGLISH))
    warm._start(str(tmp_path / "cache"), fake_factory)

    def explode(data):
        raise RuntimeError("a file no one expected")
    monkeypatch.setattr(warm, "open_file", explode)
    assert warm._read_one((str(tmp_path / "x.pdf"), "abc")) == 0


def weak_factory():
    return FakeReader("Na me", engine_id="fake-weak")


def strong_factory():
    return FakeReader("INCOME TAX DEPARTMENT Permanent Account Number Card", engine_id="fake-strong")


def test_the_second_looks_can_be_read_ahead_in_parallel_and_the_run_replays_them(tmp_path):
    from docsort.fixes import reread_cache_key, strong_cache_key
    from docsort.warm import warm_second_looks
    root = tmp_path / "bucket"
    root.mkdir()
    for i in range(3):
        (root / f"scan{i}.pdf").write_bytes(scanned_pdf(ENGLISH + str(i)))
    (root / "typed.pdf").write_bytes(typed_pdf(ENGLISH))
    write_inventory(root)
    cache = tmp_path / "cache"
    warm_ocr(root, None, cache, workers=2, reader_factory=weak_factory)
    read = warm_second_looks(root, cache, workers=2, reader_factory=weak_factory, strong_factory=strong_factory)
    assert read == 3                                          # the three pictures, none of which showed a sign
    sums = {r.key: r.checksum for r in Bucket(root, CostMeter()).inventory()}
    weak = CachedReader(cache, None, replay_engine_id="fake-weak")
    strong = CachedReader(cache, None, replay_engine_id="fake-strong")
    for key in ("scan0.pdf", "scan1.pdf", "scan2.pdf"):
        assert weak.read(b"", cache_key=reread_cache_key(sums[key])).text == "Na me"
        assert weak.read(b"", cache_key=reread_cache_key(sums[key]) + ":turned").text == "Na me"
        assert strong.read(b"", cache_key=strong_cache_key(sums[key])).text.startswith("INCOME TAX")
