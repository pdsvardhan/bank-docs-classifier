from collections import Counter

import pytest

from corpusgen.stress import build_stress
from corpusgen.tags import TAG_GROUPS, check_tags, group_of
from docsort.bucket import Bucket
from docsort.meter import CostMeter

SKIPPED_GROUPS = {"formats", "source"}


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    out = tmp_path_factory.mktemp("stress") / "s"
    return out, build_stress(out, per_group=6, seed=8, workers=6)


def test_every_group_reaches_its_count_and_every_tag_appears(small):
    _, rows = small
    by_group = Counter()
    by_tag = Counter()
    for row in rows:
        check_tags(row.tags)
        for group in {group_of(t) for t in row.tags}:
            by_group[group] += 1
        by_tag.update(row.tags)
    for group, tags in TAG_GROUPS.items():
        if group in SKIPPED_GROUPS:
            continue
        assert by_group[group] >= 6, group
        for tag in tags:
            assert by_tag[tag] >= 1, tag


def test_inventory_matches_truth_and_build_repeats(small, tmp_path):
    out, rows = small
    assert {r.key for r in Bucket(out / "bucket", CostMeter()).inventory()} == {r.key for r in rows}
    assert build_stress(tmp_path / "again", per_group=6, seed=8, workers=6) == rows


def test_stress_rows_are_consistent(small):
    from docsort.taxonomy import DocType as T
    _, rows = small
    by_key = {r.key: r for r in rows}
    for row in rows:
        if row.doc_type in (T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS) and not row.parts:
            assert row.role == ("identity" if row.doc_type == T.PROOF_OF_IDENTITY else "address"), row.key
        if "name:misleading" in row.tags or "name:informative" in row.tags:
            assert not row.key.startswith("scans/")
        if "resaved_copy" in row.tags:
            assert row.copy_of is None
        if "copy" in row.tags:
            assert row.copy_of in by_key
        if any(t.startswith("wrapper:") and t != "wrapper:email_body" for t in row.tags):
            assert row.kind not in ("pan", "aadhaar", "passport", "driving_licence", "voter_id"), row.key


@pytest.mark.slow
def test_parallel_and_serial_stress_builds_match(tmp_path):
    one = build_stress(tmp_path / "one", per_group=2, seed=3, workers=1)
    many = build_stress(tmp_path / "many", per_group=2, seed=3, workers=3)
    assert one == many
    for row in one:
        if "locked" in row.tags:
            continue
        assert (tmp_path / "one" / "bucket" / row.key).read_bytes() == \
               (tmp_path / "many" / "bucket" / row.key).read_bytes(), row.key


def test_an_empty_stress_file_keeps_no_trace_of_a_document(small):
    _, rows = small
    empties = [r for r in rows if "empty" in r.tags]
    assert empties
    for row in empties:
        assert set(row.tags) <= {"empty", "form:typed_pdf", "source:generated", "name:uninformative"}, row.tags
        assert (row.language, row.kind, row.layout) == ("en", "empty", "none")
