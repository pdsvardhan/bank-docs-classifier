import http.server
import threading
from functools import partial

import pytest

from corpusgen.public import ManifestRow, assign_splits, fetch, read_manifest, register_public, write_manifest
from docsort.taxonomy import DocType as T

PDF = b"%PDF-1.7\n" + b"0" * 4000


@pytest.fixture
def server(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "a.pdf").write_bytes(PDF)
    (root / "b.pdf").write_bytes(PDF + b"b")
    (root / "big.pdf").write_bytes(PDF + b"x" * 6000)
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield root, f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def rows(base, names=("a", "b")):
    return [ManifestRow(f"id_{n}", f"{base}/{n}.pdf", T.LEGAL_CONTRACT, "agreement", "en", "pub", "note")
            for n in names]


def test_splits_are_assigned_by_group_and_never_reassigned():
    many = [ManifestRow(f"r{i}", f"http://x/{i}.pdf", T.GST if i % 2 else T.ITR, "form", "en",
                        "p1" if i < 10 else "p2", "") for i in range(20)]
    first = assign_splits(many, seed=7)
    assert {r.split for r in first} == {"dev", "sealed"}
    assert assign_splits(first, seed=99) == first                  # existing splits stay
    for publisher in ("p1", "p2"):
        for label in (T.GST, T.ITR):
            group = [r for r in first if r.publisher == publisher and r.label == label]
            assert sum(r.split == "dev" for r in group) == -(-len(group) // 2)


def test_manifest_round_trips(tmp_path):
    original = assign_splits(rows("http://h"), seed=7)
    write_manifest(tmp_path / "m.csv", original)
    assert read_manifest(tmp_path / "m.csv") == original


def test_fetch_records_size_and_hash_and_skips_oversize(server, tmp_path):
    root, base = server
    manifest = assign_splits(rows(base, ("a", "b", "big")), seed=7)
    for split in ("dev", "sealed"):
        manifest = fetch(manifest, tmp_path / "data", split, max_bytes=8000)
    by_id = {r.id: r for r in manifest}
    assert by_id["id_a"].bytes == len(PDF) and len(by_id["id_a"].sha256) == 64
    assert by_id["id_big"].sha256 == "" and "too large" in by_id["id_big"].note


def test_a_changed_file_is_reported_and_skipped(server, tmp_path):
    root, base = server
    manifest = assign_splits(rows(base, ("a",)), seed=7)
    split = manifest[0].split
    manifest = fetch(manifest, tmp_path / "data", split)
    (root / "a.pdf").write_bytes(PDF + b"changed")
    (tmp_path / "data" / split / "id_a.pdf").unlink()
    again = fetch(manifest, tmp_path / "data", split)
    assert "changed since" in again[0].note and not (tmp_path / "data" / split / "id_a.pdf").exists()


def test_register_public_builds_truth_rows(server, tmp_path):
    root, base = server
    manifest = assign_splits(rows(base), seed=7)
    for split in ("dev", "sealed"):
        manifest = fetch(manifest, tmp_path / "data", split)
    split = manifest[0].split
    items = register_public(tmp_path / "data" / split, manifest, split)
    assert items and all(row.source == "public" and row.layout == "public:pub" for _, row in items)
    assert all("source:public" in row.tags for _, row in items)
